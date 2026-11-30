"""Public YouTube statistics (views, likes, comments, subscribers) for the owner dashboard.

Uses the YouTube Data API v3 with a plain API key (YOUTUBE_API_KEY): no OAuth, nothing from students. One
videos.list call covers 50 video ids (1 quota unit), so the daily quota (10,000) is never an issue.

The numbers are cached in the video_stats and channel_stats tables. They are refreshed by the CLI
(python -m app.refresh_youtube_stats, at most once per 12 hours) and lazily when the dashboard is opened and the
cache is older than 24 hours.

A later "YouTube Analytics" panel (watch time, traffic sources) needs the owner's OAuth sign-in and is not part of this module.
"""
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import ChannelStat, Course, Part, VideoStat

API = "https://www.googleapis.com/youtube/v3"
CLI_MIN_AGE = timedelta(hours=12)
LAZY_MAX_AGE = timedelta(hours=24)


class YouTubeError(RuntimeError):
    """Raised with a message that is safe to show (it never contains the API key)."""


def configured() -> bool:
    """An API key, or else the owner's YouTube Analytics sign-in (its youtube.readonly scope covers these calls)."""
    return bool(settings.youtube_api_key) or _oauth()


def _oauth() -> bool:
    from app import yt_analytics

    return not settings.youtube_api_key and yt_analytics.configured()


def _aware(dt: datetime | None) -> datetime | None:
    return dt if dt is None or dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


async def _get(client: httpx.AsyncClient, path: str, **params) -> dict:
    headers = {}
    if _oauth():
        from app import yt_analytics

        try:
            headers["Authorization"] = f"Bearer {await yt_analytics._token(client)}"
        except (yt_analytics.AnalyticsError, yt_analytics.NeedsReconnect) as exc:  # messages never hold secrets
            raise YouTubeError(f"YouTube sign-in failed: {exc}") from None
    else:
        params = {**params, "key": settings.youtube_api_key}
    try:
        resp = await client.get(f"{API}/{path}", params=params, headers=headers)
    except httpx.HTTPError as exc:
        raise YouTubeError(f"Could not reach the YouTube API ({type(exc).__name__})") from None
    if resp.status_code != 200:
        reason = ""
        try:
            reason = resp.json()["error"]["errors"][0]["reason"]
        except Exception:  # noqa: BLE001 - the error body is optional detail only
            pass
        raise YouTubeError(f"YouTube API answered {resp.status_code}{f' ({reason})' if reason else ''}")
    return resp.json()


def _int(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


async def newest_fetch(session: AsyncSession) -> datetime | None:
    return _aware((await session.execute(select(func.max(VideoStat.fetched_at)))).scalar_one_or_none())


async def is_stale(session: AsyncSession, max_age: timedelta) -> bool:
    last = await newest_fetch(session)
    return last is None or datetime.now(timezone.utc) - last > max_age


async def refresh(session: AsyncSession, *, force: bool = False) -> str:
    """Fetch and cache the numbers. Returns a one-line summary. Raises YouTubeError when the API fails."""
    if not configured():
        return "neither YOUTUBE_API_KEY nor the YouTube Analytics sign-in is set: nothing to do"
    if not force and not await is_stale(session, CLI_MIN_AGE):
        return "cache is younger than 12 hours: skipped (use --force to refresh anyway)"
    ids = sorted(
        set(
            (
                await session.execute(
                    select(Part.youtube_id).join(Course, Course.id == Part.course_id)
                    .where(Part.published.is_(True), Course.published.is_(True), Part.youtube_id != "")
                )
            ).scalars()
        )
    )
    now = datetime.now(timezone.utc)
    seen = 0
    async with httpx.AsyncClient(timeout=10) as client:
        for i in range(0, len(ids), 50):
            data = await _get(client, "videos", part="statistics", id=",".join(ids[i : i + 50]), maxResults=50)
            for item in data.get("items", []):
                st = item.get("statistics", {})
                await session.merge(
                    VideoStat(
                        youtube_id=item["id"], views=_int(st.get("viewCount")), likes=_int(st.get("likeCount")),
                        comments=_int(st.get("commentCount")), fetched_at=now,
                    )
                )
                seen += 1
        channel = None
        if _oauth():
            data = await _get(client, "channels", part="statistics,snippet", mine="true")
        elif settings.youtube_channel_id:
            data = await _get(client, "channels", part="statistics,snippet", id=settings.youtube_channel_id)
        elif settings.youtube_handle:
            data = await _get(client, "channels", part="statistics,snippet", forHandle=settings.youtube_handle)
        else:
            data = {}
        if data.get("items"):
            channel = data["items"][0]
    if channel is not None:
        st = channel.get("statistics", {})
        await session.merge(
            ChannelStat(
                id=1, channel_id=channel.get("id", ""), title=channel.get("snippet", {}).get("title", ""),
                subscribers=None if st.get("hiddenSubscriberCount") else _int(st.get("subscriberCount")),
                views=_int(st.get("viewCount")), videos=_int(st.get("videoCount")), fetched_at=now,
            )
        )
    await session.commit()
    return f"{seen} of {len(ids)} videos updated" + (", channel updated" if channel is not None else ", channel not found")


async def refresh_in_background() -> None:
    """For the dashboard's lazy refresh: its own session, and failures are swallowed (the old numbers stay)."""
    from app.db import async_session_maker

    try:
        async with async_session_maker() as session:
            await refresh(session, force=True)
    except Exception:  # noqa: BLE001
        pass
