"""YouTube Analytics panel for the owner dashboard (watch time, traffic sources, per-video retention, devices).

Unlike app/youtube_stats.py (public numbers, plain API key), these reports are private to the channel owner. They need
an OAuth refresh token with the yt-analytics.readonly + youtube.readonly scopes, created once by the owner in the
pipeline folder (python -m lws.yt_analytics_auth auth / finish). The server gets three env vars:
YT_ANALYTICS_CLIENT_ID, YT_ANALYTICS_CLIENT_SECRET, YT_ANALYTICS_REFRESH_TOKEN. Plain httpx, no Google client library.

Never blocks the page on Google: the dashboard endpoint answers from the cache table (yt_analytics_cache, 6 hours) and
starts a background refresh when it is stale. Errors never contain the credentials.
YouTube Analytics data lags about 2-3 days, so the newest days always look low.
"""
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import YtAnalyticsCache

TOKEN_URL = "https://oauth2.googleapis.com/token"
REPORTS_URL = "https://youtubeanalytics.googleapis.com/v2/reports"
MAX_AGE = timedelta(hours=6)
STATUS = "_status"

TRAFFIC_NAMES = {
    "YT_SEARCH": "YouTube search", "RELATED_VIDEO": "Suggested videos", "EXT_URL": "External websites and apps",
    "PLAYLIST": "Playlists", "YT_CHANNEL": "Channel pages", "SUBSCRIBER": "Browse features (home, subscriptions)",
    "NOTIFICATION": "Notifications", "SHORTS": "Shorts feed", "END_SCREEN": "End screens", "ANNOTATION": "Cards and annotations",
    "HASHTAGS": "Hashtag pages", "YT_OTHER_PAGE": "Other YouTube pages", "NO_LINK_EMBEDDED": "Embedded players (no link)",
    "NO_LINK_OTHER": "Direct or unknown", "ADVERTISING": "YouTube advertising", "PROMOTED": "Promoted", "LIVE_REDIRECT": "Live redirects",
    "CAMPAIGN_CARD": "Campaign cards", "VIDEO_REMIXES": "Remixes", "SOUND_PAGE": "Sound pages", "RELATED_PLAYLIST": "Related playlists",
}
DEVICE_NAMES = {
    "MOBILE": "Phone", "DESKTOP": "Computer", "TABLET": "Tablet", "TV": "TV", "GAME_CONSOLE": "Game console",
    "UNKNOWN_PLATFORM": "Unknown",
}


class NeedsReconnect(RuntimeError):
    """The refresh token was revoked or expired (invalid_grant): the owner must sign in again."""


class AnalyticsError(RuntimeError):
    """A failure whose message is safe to show (never contains credentials)."""


def configured() -> bool:
    return bool(settings.yt_analytics_client_id and settings.yt_analytics_client_secret and settings.yt_analytics_refresh_token)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------- Google calls (the two functions tests replace)
_token_cache: dict[str, Any] = {"value": None, "until": 0.0}


async def _token(client: httpx.AsyncClient) -> str:
    if _token_cache["value"] and time.monotonic() < _token_cache["until"]:
        return _token_cache["value"]
    try:
        resp = await client.post(
            TOKEN_URL,
            data={
                "client_id": settings.yt_analytics_client_id, "client_secret": settings.yt_analytics_client_secret,
                "refresh_token": settings.yt_analytics_refresh_token, "grant_type": "refresh_token",
            },
        )
    except httpx.HTTPError as exc:
        raise AnalyticsError(f"Could not reach Google ({type(exc).__name__})") from None
    if resp.status_code != 200:
        code = ""
        try:
            code = str(resp.json().get("error", ""))
        except Exception:  # noqa: BLE001
            pass
        if code in ("invalid_grant", "invalid_client", "unauthorized_client") or resp.status_code in (400, 401):
            raise NeedsReconnect(code or "token refused")
        raise AnalyticsError(f"Google sign-in answered {resp.status_code}")
    data = resp.json()
    _token_cache["value"] = data["access_token"]
    _token_cache["until"] = time.monotonic() + max(60, int(data.get("expires_in", 3600)) - 120)
    return data["access_token"]


async def _query(client: httpx.AsyncClient, token: str, **params) -> dict:
    try:
        resp = await client.get(REPORTS_URL, params={"ids": "channel==MINE", **params}, headers={"Authorization": f"Bearer {token}"})
    except httpx.HTTPError as exc:
        raise AnalyticsError(f"Could not reach YouTube Analytics ({type(exc).__name__})") from None
    if resp.status_code == 401:
        _token_cache["value"] = None
        raise NeedsReconnect("access refused")
    if resp.status_code != 200:
        reason = ""
        try:
            reason = resp.json()["error"]["message"][:120]
        except Exception:  # noqa: BLE001
            pass
        raise AnalyticsError(f"YouTube Analytics answered {resp.status_code}{f': {reason}' if reason else ''}")
    return resp.json()


def _rows(data: dict) -> list[dict]:
    names = [h["name"] for h in data.get("columnHeaders", [])]
    return [dict(zip(names, r)) for r in data.get("rows") or []]


# ---------------------------------------------------------------- the reports
def _num(v) -> float:
    return float(v) if isinstance(v, (int, float)) else 0.0


async def _fetch_section(client, token, name: str, start: str, end: str):
    base = {"startDate": start, "endDate": end}
    if name == "totals":
        rows = _rows(await _query(client, token, **base, metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost,likes"))
        r = rows[0] if rows else {}
        if not r:
            return None
        return {
            "views": int(_num(r.get("views"))), "watch_hours": round(_num(r.get("estimatedMinutesWatched")) / 60, 1),
            "avg_view_seconds": int(_num(r.get("averageViewDuration"))), "avg_view_percent": round(_num(r.get("averageViewPercentage")), 1),
            "subs_gained": int(_num(r.get("subscribersGained"))), "subs_lost": int(_num(r.get("subscribersLost"))), "likes": int(_num(r.get("likes"))),
        }
    if name == "daily":
        rows = _rows(await _query(client, token, **base, dimensions="day", metrics="views,estimatedMinutesWatched", sort="day"))
        return [{"date": r["day"], "views": int(_num(r.get("views"))), "watch_minutes": int(_num(r.get("estimatedMinutesWatched")))} for r in rows] or None
    if name == "sources":
        rows = _rows(await _query(client, token, **base, dimensions="insightTrafficSourceType", metrics="views,estimatedMinutesWatched", sort="-views"))
        return [
            {"key": r["insightTrafficSourceType"], "name": TRAFFIC_NAMES.get(r["insightTrafficSourceType"], r["insightTrafficSourceType"].replace("_", " ").title()),
             "views": int(_num(r.get("views"))), "watch_minutes": int(_num(r.get("estimatedMinutesWatched")))}
            for r in rows
        ] or None
    if name == "referrers":
        rows = _rows(await _query(client, token, **base, dimensions="insightTrafficSourceDetail", filters="insightTrafficSourceType==EXT_URL",
                                  metrics="views,estimatedMinutesWatched", sort="-views", maxResults=10))
        return [{"name": r["insightTrafficSourceDetail"], "views": int(_num(r.get("views"))), "watch_minutes": int(_num(r.get("estimatedMinutesWatched")))} for r in rows] or None
    if name == "videos":
        rows = _rows(await _query(client, token, **base, dimensions="video", metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage", sort="-views", maxResults=15))
        return [
            {"youtube_id": r["video"], "views": int(_num(r.get("views"))), "watch_minutes": int(_num(r.get("estimatedMinutesWatched"))),
             "avg_view_seconds": int(_num(r.get("averageViewDuration"))), "avg_view_percent": round(_num(r.get("averageViewPercentage")), 1)}
            for r in rows
        ] or None
    if name == "devices":
        rows = _rows(await _query(client, token, **base, dimensions="deviceType", metrics="views", sort="-views"))
        return [{"name": DEVICE_NAMES.get(r["deviceType"], r["deviceType"].replace("_", " ").title()), "views": int(_num(r.get("views")))} for r in rows] or None
    if name == "demographics":
        rows = _rows(await _query(client, token, **base, dimensions="ageGroup,gender", metrics="viewerPercentage", sort="ageGroup,gender"))
        return [
            {"age": r["ageGroup"].replace("age", ""), "gender": r["gender"], "percent": round(_num(r.get("viewerPercentage")), 1)} for r in rows
        ] or None
    raise ValueError(name)


SECTIONS = ("totals", "daily", "sources", "referrers", "videos", "devices", "demographics")


async def _put(session: AsyncSession, report: str, days: int, end: str, payload: dict) -> None:
    await session.merge(YtAnalyticsCache(report=report, range_days=days, end_date=end, payload=payload, fetched_at=datetime.now(timezone.utc)))


async def refresh(session: AsyncSession, days: int, *, force: bool = False) -> str:
    """Fetch every report for the range and cache it. Sections the API rejects are stored as unavailable; a revoked
    token stores the 'reconnect' state. Returns a one-line summary."""
    if not configured():
        return "not configured"
    end_d = date.today()
    end = end_d.isoformat()
    start = (end_d - timedelta(days=days)).isoformat()
    if not force:
        newest = await _latest(session, days)
        if newest and end == newest["end"] and datetime.now(timezone.utc) - newest["fetched"] < MAX_AGE:
            return "cache is fresh: skipped"
    got, failed = [], []
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            token = await _token(client)
            for name in SECTIONS:
                try:
                    data = await _fetch_section(client, token, name, start, end)
                    await _put(session, name, days, end, {"state": "ok" if data is not None else "empty", "data": data})
                    got.append(name)
                except NeedsReconnect:
                    raise
                except AnalyticsError as exc:
                    await _put(session, name, days, end, {"state": "unavailable", "message": str(exc)})
                    failed.append(name)
        await _put(session, STATUS, days, end, {"state": "ok"})
        await session.commit()
        return f"updated {', '.join(got) or 'nothing'}" + (f"; unavailable: {', '.join(failed)}" if failed else "")
    except NeedsReconnect:
        await _put(session, STATUS, days, end, {"state": "reconnect"})
        await session.commit()
        return "reconnect needed (token revoked or expired)"
    except AnalyticsError as exc:
        await _put(session, STATUS, days, end, {"state": "error", "message": str(exc)})
        await session.commit()
        return f"failed: {exc}"


async def _latest(session: AsyncSession, days: int) -> dict | None:
    """The newest cached row of any report for this range: {'end': str, 'fetched': datetime}."""
    rows = (await session.execute(select(YtAnalyticsCache).where(YtAnalyticsCache.range_days == days))).scalars().all()
    if not rows:
        return None
    best = max(rows, key=lambda r: (r.end_date, _aware(r.fetched_at)))
    return {"end": best.end_date, "fetched": _aware(best.fetched_at)}


async def read_cache(session: AsyncSession, days: int) -> dict:
    """Newest cached payload per report for the range, whatever end date it was fetched for."""
    rows = (await session.execute(select(YtAnalyticsCache).where(YtAnalyticsCache.range_days == days))).scalars().all()
    out: dict[str, YtAnalyticsCache] = {}
    for r in rows:
        if r.report not in out or (r.end_date, _aware(r.fetched_at)) > (out[r.report].end_date, _aware(out[r.report].fetched_at)):
            out[r.report] = r
    return out


async def is_stale(session: AsyncSession, days: int) -> bool:
    newest = await _latest(session, days)
    return newest is None or newest["end"] != date.today().isoformat() or datetime.now(timezone.utc) - newest["fetched"] >= MAX_AGE


_running: set[int] = set()


async def refresh_in_background(days: int) -> None:
    from app.db import async_session_maker

    if days in _running:  # one refresh per range at a time
        return
    _running.add(days)
    try:
        async with async_session_maker() as session:
            await refresh(session, days, force=True)
    except Exception:  # noqa: BLE001 - the old numbers stay on screen
        pass
    finally:
        _running.discard(days)
