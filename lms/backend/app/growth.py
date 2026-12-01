"""Growth: the owner's dashboard (admin only), the optional public counters, and the public site config.

Admin:   GET /api/admin/growth?days=7|30|90   own-platform numbers (from page_events and the learning tables)
         GET /api/admin/growth/youtube        cached public YouTube statistics (see app/youtube_stats.py)
Public:  GET /api/stats/public                {enabled:false}, or the three counters when SHOW_PUBLIC_COUNTERS is on
         GET /api/site-config                 YouTube channel for the Subscribe button
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import yt_analytics, youtube_stats
from app.config import settings
from app.db import get_async_session
from app.models import (
    ChannelStat, Course, PageEvent, Part, PartLike, PartProgress, QuizAttempt, User, VideoStat,
)
from app.users import current_active_user

MIN_VIEWS = 3  # a part needs this many views in the period before its rates are ranked


async def require_admin(user: User = Depends(current_active_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Admin access required")
    return user


router = APIRouter(prefix="/admin/growth", tags=["admin"], dependencies=[Depends(require_admin)])
public_router = APIRouter(tags=["growth"])


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------- own-platform numbers
class Totals(BaseModel):
    visitors: int
    visits: int
    signups: int
    preview_starts: int
    parts_completed: int
    quiz_attempts: int
    quiz_pass_rate: int | None
    likes: int
    share_clicks: int


class SourceRow(BaseModel):
    source: str
    visits: int
    signups: int
    completions: int


class PartRow(BaseModel):
    part_id: int
    course_slug: str
    part_slug: str
    title: str
    course_title: str
    views: int
    completions: int
    completion_rate: int | None  # percent
    likes: int
    helpful_ratio: int | None  # likes per 100 views


class DayCount(BaseModel):
    date: str
    count: int


class GrowthOut(BaseModel):
    days: int
    since: datetime
    totals: Totals
    by_source: list[SourceRow]
    top_viewed: list[PartRow]
    top_completion: list[PartRow]
    lowest_helpful: list[PartRow]
    signups_per_day: list[DayCount]
    tracking_started: datetime | None  # the first event ever recorded (numbers before it do not exist)


async def _count(session: AsyncSession, type_: str, since: datetime) -> int:
    return (
        await session.execute(select(func.count()).select_from(PageEvent).where(PageEvent.type == type_, PageEvent.ts >= since))
    ).scalar_one()


async def _by_part(session: AsyncSession, type_: str, since: datetime) -> dict[int, int]:
    q = (
        select(PageEvent.part_id, func.count()).where(PageEvent.type == type_, PageEvent.ts >= since, PageEvent.part_id.is_not(None))
        .group_by(PageEvent.part_id)
    )
    return dict((await session.execute(q)).all())


@router.get("", response_model=GrowthOut)
async def growth(days: int = Query(30), session: AsyncSession = Depends(get_async_session)):
    if days not in (7, 30, 90):
        raise HTTPException(422, "days must be 7, 30 or 90")
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=days)

    visitors = (
        await session.execute(
            select(func.count(func.distinct(PageEvent.visitor_id)))
            .where(PageEvent.type == "visit", PageEvent.ts >= since, PageEvent.visitor_id.is_not(None))
        )
    ).scalar_one()
    completed = (
        await session.execute(select(func.count()).select_from(PartProgress).where(PartProgress.completed_at >= since))
    ).scalar_one()
    attempts, passed = (
        await session.execute(
            select(func.count(), func.coalesce(func.sum(case((QuizAttempt.passed, 1), else_=0)), 0))
            .select_from(QuizAttempt).where(QuizAttempt.created_at >= since)
        )
    ).one()
    likes_total = (await session.execute(select(func.count()).select_from(PartLike).where(PartLike.created_at >= since))).scalar_one()
    totals = Totals(
        visitors=visitors, visits=await _count(session, "visit", since), signups=await _count(session, "signup", since),
        preview_starts=await _count(session, "preview_start", since), parts_completed=completed, quiz_attempts=attempts,
        quiz_pass_rate=round(100 * passed / attempts) if attempts else None, likes=likes_total,
        share_clicks=await _count(session, "share_click", since),
    )

    # By source tag (?src=...). Events without a tag are "direct / unknown".
    src_rows = (
        await session.execute(
            # Group by the plain column (Postgres treats two bound "(none)" literals as different expressions);
            # missing tags are named in Python.
            select(
                PageEvent.source,
                func.sum(case((PageEvent.type == "visit", 1), else_=0)),
                func.sum(case((PageEvent.type == "signup", 1), else_=0)),
                func.sum(case((PageEvent.type == "part_complete", 1), else_=0)),
            )
            .where(PageEvent.ts >= since, PageEvent.type.in_(("visit", "signup", "part_complete")))
            .group_by(PageEvent.source)
        )
    ).all()
    merged: dict[str, list[int]] = {}
    for s, v, g, c in src_rows:
        m = merged.setdefault(s or "(none)", [0, 0, 0])
        m[0] += int(v or 0); m[1] += int(g or 0); m[2] += int(c or 0)
    by_source = sorted(
        (SourceRow(source=s, visits=v, signups=g, completions=c) for s, (v, g, c) in merged.items()),
        key=lambda r: (-r.visits, -r.signups, r.source),
    )

    # Per part
    views = await _by_part(session, "part_view", since)
    done = await _by_part(session, "part_complete", since)
    likes = dict(
        (
            await session.execute(
                select(PartLike.part_id, func.count()).where(PartLike.created_at >= since).group_by(PartLike.part_id)
            )
        ).all()
    )
    ids = set(views) | set(done)
    info = {}
    if ids:
        info = {
            p.id: (p, c)
            for p, c in (
                await session.execute(select(Part, Course).join(Course, Course.id == Part.course_id).where(Part.id.in_(ids)))
            ).all()
        }

    def row(pid: int) -> PartRow | None:
        if pid not in info:
            return None
        p, c = info[pid]
        v, d, k = views.get(pid, 0), done.get(pid, 0), likes.get(pid, 0)
        return PartRow(
            part_id=pid, course_slug=c.slug, part_slug=p.slug, title=p.title, course_title=c.title, views=v, completions=d,
            completion_rate=min(100, round(100 * d / v)) if v else None, likes=k,
            helpful_ratio=round(100 * k / v) if v else None,
        )

    rows = [r for r in (row(i) for i in views) if r is not None]
    ranked = [r for r in rows if r.views >= MIN_VIEWS]
    top_viewed = sorted(rows, key=lambda r: (-r.views, r.title))[:10]
    top_completion = sorted(ranked, key=lambda r: (-(r.completion_rate or 0), -r.views, r.title))[:10]
    lowest_helpful = sorted(ranked, key=lambda r: ((r.helpful_ratio or 0), -r.views, r.title))[:10]

    # Signups per day (zero-filled)
    stamps = (
        await session.execute(select(PageEvent.ts).where(PageEvent.type == "signup", PageEvent.ts >= since))
    ).scalars().all()
    per_day: dict[str, int] = {}
    for i in range(days):
        per_day[(since + timedelta(days=i + 1)).date().isoformat()] = 0
    for ts in stamps:
        key = _aware(ts).date().isoformat()
        if key in per_day:
            per_day[key] += 1

    first = (await session.execute(select(func.min(PageEvent.ts)))).scalar_one_or_none()
    return GrowthOut(
        days=days, since=since, totals=totals, by_source=by_source, top_viewed=top_viewed, top_completion=top_completion,
        lowest_helpful=lowest_helpful, signups_per_day=[DayCount(date=d, count=n) for d, n in per_day.items()],
        tracking_started=_aware(first) if first else None,
    )


# ---------------------------------------------------------------- YouTube block
class VideoRow(BaseModel):
    youtube_id: str
    title: str
    course_title: str
    views: int
    likes: int
    comments: int


class ChannelOut(BaseModel):
    title: str
    subscribers: int | None
    views: int
    videos: int


class YouTubeOut(BaseModel):
    configured: bool
    channel: ChannelOut | None = None
    videos: list[VideoRow] = []
    total_views: int = 0
    fetched_at: datetime | None = None
    refreshing: bool = False  # the cache was old: a refresh was started, reload in a moment
    # Reserved for the later "YouTube Analytics" panel (watch time, traffic sources): needs the owner's sign-in.
    analytics_connected: bool = False


@router.get("/youtube", response_model=YouTubeOut)
async def youtube(background: BackgroundTasks, session: AsyncSession = Depends(get_async_session)):
    if not youtube_stats.configured():
        return YouTubeOut(configured=False)
    refreshing = await youtube_stats.is_stale(session, youtube_stats.LAZY_MAX_AGE)
    if refreshing:
        background.add_task(youtube_stats.refresh_in_background)
    rows = (
        await session.execute(
            select(VideoStat, Part, Course)
            .join(Part, Part.youtube_id == VideoStat.youtube_id).join(Course, Course.id == Part.course_id)
            .order_by(VideoStat.views.desc())
        )
    ).all()
    seen: set[str] = set()
    videos = []
    for v, p, c in rows:
        if v.youtube_id in seen:
            continue
        seen.add(v.youtube_id)
        videos.append(VideoRow(youtube_id=v.youtube_id, title=p.title, course_title=c.title, views=v.views, likes=v.likes, comments=v.comments))
    ch = await session.get(ChannelStat, 1)
    return YouTubeOut(
        configured=True,
        channel=ChannelOut(title=ch.title, subscribers=ch.subscribers, views=ch.views, videos=ch.videos) if ch else None,
        videos=videos,
        total_views=sum(v.views for v in videos),
        fetched_at=await youtube_stats.newest_fetch(session),
        refreshing=refreshing,
        analytics_connected=yt_analytics.configured(),
    )


# ---------------------------------------------------------------- YouTube Analytics (owner OAuth, cached)
class AnalyticsOut(BaseModel):
    configured: bool
    state: str  # not_configured | loading | ok | reconnect | error
    message: str | None = None
    days: int
    end_date: str | None = None
    fetched_at: datetime | None = None
    refreshing: bool = False
    totals: dict | None = None
    daily: list[dict] | None = None
    sources: list[dict] | None = None
    referrers: list[dict] | None = None
    videos: list[dict] | None = None
    devices: list[dict] | None = None
    demographics: list[dict] | None = None
    unavailable: list[str] = []  # reports the API refused or returned no rows for


@router.get("/analytics", response_model=AnalyticsOut)
async def analytics(*, days: int = Query(30), background: BackgroundTasks, session: AsyncSession = Depends(get_async_session)):
    if days not in (7, 30, 90):
        raise HTTPException(422, "days must be 7, 30 or 90")
    if not yt_analytics.configured():
        return AnalyticsOut(configured=False, state="not_configured", days=days)
    refreshing = await yt_analytics.is_stale(session, days)
    if refreshing:  # never wait for Google: show what is cached and refresh behind the scenes
        background.add_task(yt_analytics.refresh_in_background, days)
    cache = await yt_analytics.read_cache(session, days)
    status = cache.get(yt_analytics.STATUS)
    st = status.payload.get("state") if status else None
    out = AnalyticsOut(configured=True, state="loading", days=days, refreshing=refreshing)
    if st == "reconnect":
        out.state = "reconnect"
        return out
    sections = {k: v for k, v in cache.items() if k != yt_analytics.STATUS}
    if not sections:
        if st == "error":
            out.state, out.message = "error", status.payload.get("message")
        return out
    out.state = "ok"
    out.end_date = max(r.end_date for r in sections.values())
    out.fetched_at = max(yt_analytics._aware(r.fetched_at) for r in sections.values())
    if st == "error":
        out.message = status.payload.get("message")
    for name, row in sections.items():
        if row.payload.get("state") == "ok":
            setattr(out, name, row.payload["data"])
        else:
            out.unavailable.append(name)
    if out.videos:
        ids = [v["youtube_id"] for v in out.videos]
        info = {
            p.youtube_id: (p, c)
            for p, c in (await session.execute(select(Part, Course).join(Course, Course.id == Part.course_id).where(Part.youtube_id.in_(ids)))).all()
        }
        for v in out.videos:
            if v["youtube_id"] in info:
                p, c = info[v["youtube_id"]]
                v.update(title=p.title, course_title=c.title, course_slug=c.slug, part_slug=p.slug)
    return out


# ---------------------------------------------------------------- public
class PublicStats(BaseModel):
    enabled: bool
    students: int | None = None
    videos_watched: int | None = None
    quizzes_taken: int | None = None


@public_router.get("/stats/public", response_model=PublicStats)
async def public_stats(session: AsyncSession = Depends(get_async_session)):
    if not settings.show_public_counters:
        return PublicStats(enabled=False)
    students = (await session.execute(select(func.count()).select_from(User).where(User.role == "student"))).scalar_one()
    watched = (
        await session.execute(select(func.count()).select_from(PartProgress).where(PartProgress.watched_at.is_not(None)))
    ).scalar_one()
    quizzes = (await session.execute(select(func.count()).select_from(QuizAttempt))).scalar_one()
    return PublicStats(enabled=True, students=students, videos_watched=watched, quizzes_taken=quizzes)


class SiteConfig(BaseModel):
    youtube_channel_id: str
    youtube_handle: str
    whatsapp_channel_url: str = ""
    telegram_channel_url: str = ""


@public_router.get("/site-config", response_model=SiteConfig)
async def site_config():
    return SiteConfig(
        youtube_channel_id=settings.youtube_channel_id, youtube_handle=settings.youtube_handle,
        whatsapp_channel_url=settings.whatsapp_channel_url, telegram_channel_url=settings.telegram_channel_url,
    )
