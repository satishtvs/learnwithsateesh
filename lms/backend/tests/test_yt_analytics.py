"""YouTube Analytics panel with Google mocked: success, invalid_grant, API error, empty rows."""
import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select

from app import yt_analytics
from app.config import settings
from app.db import async_session_maker
from app.models import Part, YtAnalyticsCache
from app.promote import promote
from app.seed import seed

OWNER = {"email": "owner@example.com", "password": "S3cure-passw0rd!"}
SECRET = "SECRET-VALUE-123"


@pytest_asyncio.fixture(autouse=True)
async def setup(fresh_db, monkeypatch):
    await seed()
    for k in ("yt_analytics_client_id", "yt_analytics_client_secret", "yt_analytics_refresh_token"):
        monkeypatch.setattr(settings, k, SECRET)
    yt_analytics._token_cache.update(value=None, until=0.0)

    async def no_background(days):  # the endpoint's lazy refresh would open its own session; tests refresh inline
        return None

    monkeypatch.setattr(yt_analytics, "refresh_in_background", no_background)


async def admin(client):
    client.cookies.clear()
    await client.post("/api/auth/register", json=OWNER)
    await promote(OWNER["email"], "admin")
    await client.post("/api/auth/login", data={"username": OWNER["email"], "password": OWNER["password"]})


def fake_query_factory(video_id, calls=None, fail=(), empty=()):
    async def fake_query(_client, _token, **p):
        dims = p.get("dimensions", "")
        if calls is not None:
            calls.append(p)
        if dims in fail:
            raise yt_analytics.AnalyticsError("YouTube Analytics answered 403: not allowed")
        if dims in empty:
            return {"columnHeaders": [], "rows": []}
        if dims == "":
            return {"columnHeaders": [{"name": n} for n in ("views", "estimatedMinutesWatched", "averageViewDuration", "averageViewPercentage", "subscribersGained", "subscribersLost", "likes")],
                    "rows": [[120, 600, 95, 41.26, 5, 1, 9]]}
        if dims == "day":
            return {"columnHeaders": [{"name": "day"}, {"name": "views"}, {"name": "estimatedMinutesWatched"}], "rows": [["2026-11-28", 10, 50], ["2026-11-29", 20, 90]]}
        if dims == "insightTrafficSourceType":
            return {"columnHeaders": [{"name": "insightTrafficSourceType"}, {"name": "views"}, {"name": "estimatedMinutesWatched"}],
                    "rows": [["YT_SEARCH", 70, 300], ["EXT_URL", 30, 100], ["WEIRD_NEW_ONE", 1, 1]]}
        if dims == "insightTrafficSourceDetail":
            assert p["filters"] == "insightTrafficSourceType==EXT_URL"
            return {"columnHeaders": [{"name": "insightTrafficSourceDetail"}, {"name": "views"}, {"name": "estimatedMinutesWatched"}], "rows": [["wa.me", 12, 30]]}
        if dims == "video":
            assert p["maxResults"] == 15
            return {"columnHeaders": [{"name": n} for n in ("video", "views", "estimatedMinutesWatched", "averageViewDuration", "averageViewPercentage")],
                    "rows": [[video_id, 50, 200, 240, 55.5], ["zzzzzzzzzzz", 3, 4, 20, 10.0]]}
        if dims == "deviceType":
            return {"columnHeaders": [{"name": "deviceType"}, {"name": "views"}], "rows": [["MOBILE", 90], ["DESKTOP", 30]]}
        if dims == "ageGroup,gender":
            return {"columnHeaders": [{"name": "ageGroup"}, {"name": "gender"}, {"name": "viewerPercentage"}], "rows": [["age18-24", "male", 60.5]]}
        raise AssertionError(dims)

    return fake_query


async def yt_id():
    async with async_session_maker() as s:
        return (await s.execute(select(Part.youtube_id).limit(1))).scalar_one()


async def run_refresh(days=30, **kw):
    async with async_session_maker() as s:
        return await yt_analytics.refresh(s, days, **kw)


async def test_not_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "yt_analytics_refresh_token", "")
    await admin(client)
    r = (await client.get("/api/admin/growth/analytics?days=30")).json()
    assert r["configured"] is False and r["state"] == "not_configured"
    assert "not configured" in await run_refresh()


async def test_admin_only(client):
    assert (await client.get("/api/admin/growth/analytics")).status_code == 401
    await client.post("/api/auth/register", json={"email": "s@example.com", "password": "S3cure-passw0rd!"})
    await client.post("/api/auth/login", data={"username": "s@example.com", "password": "S3cure-passw0rd!"})
    assert (await client.get("/api/admin/growth/analytics")).status_code == 403
    await admin(client)
    assert (await client.get("/api/admin/growth/analytics?days=5")).status_code == 422


async def test_loading_before_first_refresh(client):
    await admin(client)
    r = (await client.get("/api/admin/growth/analytics?days=7")).json()
    assert r["state"] == "loading" and r["refreshing"] is True and r["totals"] is None


async def test_success_all_reports(client, monkeypatch):
    vid = await yt_id()
    calls = []

    async def fake_token(_c):
        return "tok"

    monkeypatch.setattr(yt_analytics, "_token", fake_token)
    monkeypatch.setattr(yt_analytics, "_query", fake_query_factory(vid, calls))
    msg = await run_refresh()
    assert msg.startswith("updated") and "unavailable" not in msg
    assert "skipped" in await run_refresh()  # fresh cache
    assert len(calls) == 7

    await admin(client)
    r = (await client.get("/api/admin/growth/analytics?days=30")).json()
    assert r["state"] == "ok" and r["refreshing"] is False and r["unavailable"] == []
    assert r["totals"] == {"views": 120, "watch_hours": 10.0, "avg_view_seconds": 95, "avg_view_percent": 41.3, "subs_gained": 5, "subs_lost": 1, "likes": 9}
    assert [d["views"] for d in r["daily"]] == [10, 20]
    names = [s["name"] for s in r["sources"]]
    assert names[:2] == ["YouTube search", "External websites and apps"] and names[2] == "Weird New One"
    assert r["referrers"][0]["name"] == "wa.me"
    assert r["videos"][0]["title"] and r["videos"][0]["course_slug"]  # mapped to our part
    assert "title" not in r["videos"][1]  # unknown video stays unmapped
    assert [d["name"] for d in r["devices"]] == ["Phone", "Computer"]
    assert r["demographics"] == [{"age": "18-24", "gender": "male", "percent": 60.5}]
    assert SECRET not in str(r)
    async with async_session_maker() as s:
        assert len((await s.execute(select(YtAnalyticsCache))).scalars().all()) == 8  # 7 reports + status


async def test_invalid_grant_shows_reconnect(client):
    def handler(request):
        return httpx.Response(400, json={"error": "invalid_grant", "error_description": "Token has been expired or revoked."})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
        with pytest.raises(yt_analytics.NeedsReconnect):
            await yt_analytics._token(c)

    async def refused(_c):
        raise yt_analytics.NeedsReconnect("invalid_grant")

    import app.yt_analytics as mod

    orig = mod._token
    mod._token = refused
    try:
        assert "reconnect" in await run_refresh()
    finally:
        mod._token = orig
    await admin(client)
    r = await client.get("/api/admin/growth/analytics?days=30")
    assert r.status_code == 200 and r.json()["state"] == "reconnect" and SECRET not in r.text


async def test_token_network_error_is_not_a_500(client, monkeypatch):
    async def down(_c):
        raise yt_analytics.AnalyticsError("Could not reach Google (ConnectError)")

    monkeypatch.setattr(yt_analytics, "_token", down)
    assert "failed" in await run_refresh()
    await admin(client)
    r = (await client.get("/api/admin/growth/analytics?days=30")).json()
    assert r["state"] == "error" and "Could not reach Google" in r["message"]


async def test_one_report_rejected_others_still_show(client, monkeypatch):
    vid = await yt_id()

    async def fake_token(_c):
        return "tok"

    monkeypatch.setattr(yt_analytics, "_token", fake_token)
    monkeypatch.setattr(yt_analytics, "_query", fake_query_factory(vid, fail=("insightTrafficSourceDetail",)))
    msg = await run_refresh()
    assert "unavailable: referrers" in msg
    await admin(client)
    r = (await client.get("/api/admin/growth/analytics?days=30")).json()
    assert r["state"] == "ok" and r["referrers"] is None and r["unavailable"] == ["referrers"] and r["totals"]["views"] == 120


async def test_empty_rows(client, monkeypatch):
    vid = await yt_id()

    async def fake_token(_c):
        return "tok"

    monkeypatch.setattr(yt_analytics, "_token", fake_token)
    monkeypatch.setattr(yt_analytics, "_query", fake_query_factory(vid, empty=("", "day", "ageGroup,gender", "deviceType")))
    await run_refresh()
    await admin(client)
    r = (await client.get("/api/admin/growth/analytics?days=30")).json()
    assert r["state"] == "ok" and r["totals"] is None and r["daily"] is None and r["demographics"] is None and r["devices"] is None
    assert r["sources"] and set(r["unavailable"]) == {"totals", "daily", "devices", "demographics"}


async def test_query_http_errors_hide_secrets(monkeypatch):
    def handler(request):
        return httpx.Response(403, json={"error": {"message": "Forbidden"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
        with pytest.raises(yt_analytics.AnalyticsError) as e:
            await yt_analytics._query(c, SECRET, metrics="views")
    assert SECRET not in str(e.value) and "403" in str(e.value)

    def unauth(request):
        return httpx.Response(401, json={})

    async with httpx.AsyncClient(transport=httpx.MockTransport(unauth)) as c:
        with pytest.raises(yt_analytics.NeedsReconnect):
            await yt_analytics._query(c, "t", metrics="views")
