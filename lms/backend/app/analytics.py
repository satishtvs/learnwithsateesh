"""First-party, privacy-friendly analytics: no cookies, no third party, no IP address and no user agent stored.

What is kept per event (table page_events): time, event type, the signed-in user (if any), the part and course it
is about, the ?src= tag the visitor arrived with, a random visitor id that only lives in the visitor's browser
(localStorage), the referring website's host name, and a device class (mobile or desktop).

The frontend tracker sends visit, part_view, preview_start and share_click to POST /api/events. The events that
must not be trusted to the browser (signup, part_complete, quiz_attempt, like) are written by the server when
the real thing happens; they pick up the src tag and visitor id from two small request headers (X-LWS-Src,
X-LWS-Vid) that the frontend adds to its API calls.
"""
import re
import time
from contextvars import ContextVar
from typing import Literal
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_async_session
from app.models import Course, PageEvent, Part, User
from app.users import optional_user

SRC_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
VID_RE = re.compile(r"^[A-Za-z0-9]{8,40}$")
HOST_RE = re.compile(r"^[a-z0-9.-]{1,100}$")
BOT_RE = re.compile(
    r"bot|crawl|spider|slurp|headless|lighthouse|facebookexternalhit|whatsapp|telegram|preview|monitor|curl|wget|python-requests|httpx",
    re.I,
)
MOBILE_RE = re.compile(r"mobi|android|iphone|ipad|ipod", re.I)

CLIENT_TYPES = ("visit", "part_view", "preview_start", "share_click")


class _Ctx:
    __slots__ = ("src", "vid", "device", "bot")

    def __init__(self, src: str | None, vid: str | None, device: str, bot: bool):
        self.src, self.vid, self.device, self.bot = src, vid, device, bot


_ctx: ContextVar[_Ctx | None] = ContextVar("lws_event_ctx", default=None)


def _clean_src(v: str | None) -> str | None:
    v = (v or "").strip().lower()
    return v if SRC_RE.match(v) else None


def _clean_vid(v: str | None) -> str | None:
    v = (v or "").strip()
    return v if VID_RE.match(v) else None


class EventContextMiddleware:
    """Reads the tracking headers (and the user agent, only to classify bots and devices) for the request and keeps
    them for the request's lifetime. Nothing from the user agent is stored."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            h = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
            ua = h.get("user-agent", "")
            token = _ctx.set(
                _Ctx(
                    _clean_src(h.get("x-lws-src")),
                    _clean_vid(h.get("x-lws-vid")),
                    "mobile" if MOBILE_RE.search(ua) else "desktop",
                    bool(BOT_RE.search(ua)) or not ua,
                )
            )
            try:
                await self.app(scope, receive, send)
            finally:
                _ctx.reset(token)
        else:
            await self.app(scope, receive, send)


def _referrer_host(value: str | None) -> str | None:
    if not value:
        return None
    try:
        host = (urlparse(value if "//" in value else f"//{value}").hostname or "").lower()
    except ValueError:
        return None
    own = (urlparse(settings.public_url).hostname or "").lower()
    if not host or host == own or not HOST_RE.match(host):
        return None
    return host


async def record_event(
    session: AsyncSession,
    type: str,
    *,
    user: User | None = None,
    part: Part | None = None,
    course_id: int | None = None,
    source: str | None = None,
    visitor_id: str | None = None,
    referrer: str | None = None,
) -> None:
    """Write one event. Never raises: analytics must not break the thing the learner is doing."""
    ctx = _ctx.get()
    if ctx is not None and ctx.bot:
        return
    try:
        session.add(
            PageEvent(
                type=type,
                user_id=user.id if user is not None else None,
                part_id=part.id if part is not None else None,
                course_id=part.course_id if part is not None else course_id,
                source=source or (ctx.src if ctx else None),
                visitor_id=visitor_id or (ctx.vid if ctx else None),
                referrer_host=_referrer_host(referrer),
                device=ctx.device if ctx else None,
            )
        )
        await session.commit()
    except Exception:  # pragma: no cover - defensive
        await session.rollback()


# ---------------------------------------------------------------- the public endpoint
router = APIRouter(prefix="/events", tags=["analytics"])

RATE_LIMIT = 60  # events per key per window
RATE_WINDOW = 60.0  # seconds
_hits: dict[str, list[float]] = {}


def _client_key(request: Request) -> str:
    # Only held in memory for a minute to count requests; never written anywhere.
    fwd = request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return fwd or (request.client.host if request.client else "?")


def _rate_ok(key: str) -> bool:
    now = time.monotonic()
    if len(_hits) > 5000:  # keep the table small
        for k in [k for k, v in _hits.items() if not v or now - v[-1] > RATE_WINDOW]:
            _hits.pop(k, None)
    window = [t for t in _hits.get(key, []) if now - t < RATE_WINDOW]
    if len(window) >= RATE_LIMIT:
        _hits[key] = window
        return False
    window.append(now)
    _hits[key] = window
    return True


class EventIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    type: Literal["visit", "part_view", "preview_start", "share_click"]
    visitor_id: str = Field(pattern=r"^[A-Za-z0-9]{8,40}$")
    src: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9_-]{0,31}$")
    course: str | None = Field(default=None, max_length=100)
    part: str | None = Field(default=None, max_length=100)
    referrer: str | None = Field(default=None, max_length=300)


@router.post("", status_code=204)
async def post_event(
    body: EventIn,
    request: Request,
    session: AsyncSession = Depends(get_async_session),
    user: User | None = Depends(optional_user),
):
    if not _rate_ok(_client_key(request)):
        raise HTTPException(429, "Too many events")
    ctx = _ctx.get()
    if ctx is None or ctx.bot:
        return Response(status_code=204)
    part: Part | None = None
    course_id: int | None = None
    if body.course:
        course = (
            await session.execute(select(Course).where(Course.slug == body.course, Course.published.is_(True)))
        ).scalar_one_or_none()
        if course is not None:
            course_id = course.id
            if body.part:
                part = (
                    await session.execute(
                        select(Part).where(Part.course_id == course.id, Part.slug == body.part, Part.published.is_(True))
                    )
                ).scalar_one_or_none()
    if body.type in ("part_view", "preview_start") and part is None:
        return Response(status_code=204)  # unknown part: nothing to count
    await record_event(
        session,
        body.type,
        user=user,
        part=part,
        course_id=course_id,
        source=body.src,
        visitor_id=body.visitor_id,
        referrer=body.referrer if body.type == "visit" else None,
    )
    return Response(status_code=204)
