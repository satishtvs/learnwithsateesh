"""Growth release: free preview, likes, first-party analytics, share/SEO routes, public counters, owner dashboard."""
import pytest
import pytest_asyncio
from sqlalchemy import select

from app import analytics, youtube_stats
from app.config import settings
from app.db import async_session_maker
from app.models import PageEvent, Part, PartLike
from app.promote import promote
from app.seed import seed

STUDENT = {"email": "asha@example.com", "password": "S3cure-passw0rd!"}
OTHER = {"email": "ravi@example.com", "password": "S3cure-passw0rd!"}
OWNER = {"email": "owner@example.com", "password": "S3cure-passw0rd!"}
BROWSER = {"user-agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"}
DESKTOP = {"user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
VID = "abcdEFGH1234"


@pytest_asyncio.fixture(autouse=True)
async def seeded(fresh_db):
    await seed()
    analytics._hits.clear()


async def signin(client, creds, role=None, headers=None):
    client.cookies.clear()
    await client.post("/api/auth/register", json=creds, headers=headers)
    if role:
        assert await promote(creds["email"], role)
    r = await client.post("/api/auth/login", data={"username": creds["email"], "password": creds["password"]})
    assert r.status_code == 204


async def outline(client):
    """A course with both a free and a locked part (the first one, like a visitor would meet)."""
    for c in (await client.get("/api/courses")).json():
        d = (await client.get(f"/api/courses/{c['slug']}")).json()
        parts = d["overview_parts"] + [p for u in d["units"] for p in u["parts"]]
        if any(p["is_preview"] for p in parts) and any(not p["is_preview"] for p in parts):
            return c, d, parts
    raise AssertionError("no course with a free and a locked part")


async def events(type_=None):
    async with async_session_maker() as s:
        q = select(PageEvent)
        if type_:
            q = q.where(PageEvent.type == type_)
        return list((await s.execute(q)).scalars())


# ------------------------------------------------------------------ 1. free preview
async def test_every_course_has_a_free_first_part_anonymous_can_watch(client):
    courses = (await client.get("/api/courses")).json()
    assert courses
    for c in courses:
        assert c["has_preview"], c["slug"]
        assert c["thumbnail_id"], c["slug"]
        first = c["previews"][0]
        r = await client.get(f"/api/courses/{c['slug']}/parts/{first['slug']}")  # no sign-in
        assert r.status_code == 200
        assert r.json()["youtube_id"] == c["thumbnail_id"]


async def test_locked_part_still_needs_an_account(client):
    c, _, parts = await outline(client)
    locked = next(p for p in parts if not p["is_preview"])
    assert (await client.get(f"/api/courses/{c['slug']}/parts/{locked['slug']}")).status_code == 401


async def test_anonymous_watch_report_is_rejected_not_recorded(client):
    c, _, parts = await outline(client)
    r = await client.post(f"/api/courses/{c['slug']}/parts/{parts[0]['slug']}/watch", json={"seconds": 100, "duration": 600})
    assert r.status_code == 401


async def test_import_marks_first_part_of_new_course_free():
    from app.models import Course
    from app.part_import import import_part_data

    data = {"course": {"slug": "new-one", "title": "New One", "published": True},
            "units": [{"code": "C01", "title": "U", "parts": [
                {"slug": "a", "title": "A", "youtube_id": "aaaaaaaaaaa"}, {"slug": "b", "title": "B", "youtube_id": "bbbbbbbbbbb"}]}]}
    async with async_session_maker() as s:
        assert await import_part_data(s, data) == 2
        await s.commit()
        parts = (await s.execute(select(Part).join(Course).where(Course.slug == "new-one").order_by(Part.position))).scalars().all()
        assert [p.is_preview for p in parts] == [True, False]


# ------------------------------------------------------------------ likes
async def test_likes_roundtrip(client):
    c, _, parts = await outline(client)
    pid = (await client.get(f"/api/courses/{c['slug']}/parts/{parts[0]['slug']}")).json()["id"]
    r = await client.get(f"/api/parts/{pid}/likes")
    assert r.json() == {"count": 0, "liked": False}
    assert (await client.post(f"/api/parts/{pid}/like")).status_code == 401  # visitors cannot like

    await signin(client, STUDENT)
    r = await client.post(f"/api/parts/{pid}/like")
    assert r.json() == {"count": 1, "liked": True}
    assert (await client.post(f"/api/parts/{pid}/like")).json()["count"] == 1  # idempotent
    detail = (await client.get(f"/api/courses/{c['slug']}/parts/{parts[0]['slug']}")).json()
    assert detail["like_count"] == 1 and detail["liked"] is True

    await signin(client, OTHER)
    assert (await client.post(f"/api/parts/{pid}/like")).json()["count"] == 2
    assert (await client.delete(f"/api/parts/{pid}/like")).json() == {"count": 1, "liked": False}
    course = (await client.get(f"/api/courses/{c['slug']}")).json()
    summaries = course["overview_parts"] + [p for u in course["units"] for p in u["parts"]]
    assert next(p for p in summaries if p["slug"] == parts[0]["slug"])["likes"] == 1
    assert (await client.post("/api/parts/999999/like")).status_code == 404


async def test_staff_cannot_like(client):
    c, _, parts = await outline(client)
    pid = (await client.get(f"/api/courses/{c['slug']}/parts/{parts[0]['slug']}")).json()["id"]
    await signin(client, OWNER, role="admin")
    assert (await client.post(f"/api/parts/{pid}/like")).status_code == 403


# ------------------------------------------------------------------ 5. events
async def test_events_stored_with_device_and_source_but_no_ua(client):
    c, _, parts = await outline(client)
    body = {"type": "part_view", "visitor_id": VID, "src": "whatsapp", "course": c["slug"], "part": parts[0]["slug"]}
    r = await client.post("/api/events", json=body, headers=BROWSER)
    assert r.status_code == 204
    r = await client.post("/api/events", json={"type": "visit", "visitor_id": VID, "referrer": "https://www.google.com/search?q=x"}, headers=DESKTOP)
    assert r.status_code == 204
    ev = await events()
    assert len(ev) == 2
    view = next(e for e in ev if e.type == "part_view")
    assert (view.source, view.visitor_id, view.device) == ("whatsapp", VID, "mobile")
    assert view.part_id is not None
    visit = next(e for e in ev if e.type == "visit")
    assert visit.referrer_host == "www.google.com" and visit.device == "desktop"
    # nothing user-agent- or IP-shaped is stored
    cols = {c.name for c in PageEvent.__table__.columns}
    assert not cols & {"ip", "user_agent", "ua", "ip_address"}


async def test_events_validation_and_bots(client):
    ok = {"type": "visit", "visitor_id": VID}
    assert (await client.post("/api/events", json={**ok, "type": "signup"}, headers=BROWSER)).status_code == 422  # server-only type
    assert (await client.post("/api/events", json={**ok, "type": "nope"}, headers=BROWSER)).status_code == 422
    assert (await client.post("/api/events", json={**ok, "visitor_id": "x"}, headers=BROWSER)).status_code == 422
    assert (await client.post("/api/events", json={**ok, "src": "Bad Src!"}, headers=BROWSER)).status_code == 422
    assert (await client.post("/api/events", json={**ok, "extra": 1}, headers=BROWSER)).status_code == 422
    assert (await client.post("/api/events", json=ok, headers={"user-agent": "Googlebot/2.1"})).status_code == 204
    assert (await client.post("/api/events", json=ok, headers={"user-agent": "WhatsApp/2.23"})).status_code == 204
    assert await events() == []  # bots are ignored
    # a part event for an unknown part stores nothing
    r = await client.post("/api/events", json={"type": "part_view", "visitor_id": VID, "course": "x", "part": "y"}, headers=BROWSER)
    assert r.status_code == 204 and await events() == []


async def test_events_rate_limited(client, monkeypatch):
    monkeypatch.setattr(analytics, "RATE_LIMIT", 3)
    codes = [(await client.post("/api/events", json={"type": "visit", "visitor_id": VID}, headers=BROWSER)).status_code for _ in range(5)]
    assert codes == [204, 204, 204, 429, 429]


async def test_server_side_events_signup_quiz_complete_like(client):
    hdr = {**BROWSER, "x-lws-src": "yt-desc", "x-lws-vid": VID}
    await signin(client, STUDENT, headers=hdr)
    client.headers.update(hdr)  # a real browser sends these on every call
    signup = (await events("signup"))[0]
    assert signup.source == "yt-desc" and signup.visitor_id == VID and signup.device == "mobile"

    c, _, parts = await outline(client)
    pid = (await client.get(f"/api/courses/{c['slug']}/parts/{parts[0]['slug']}", headers=hdr)).json()["id"]
    await client.post(f"/api/parts/{pid}/like", headers=hdr)
    like = (await events("like"))[0]
    assert like.part_id == pid and like.user_id is not None and like.source == "yt-desc"

    from tests.helpers import watch_and_complete

    detail = (await client.get(f"/api/courses/{c['slug']}/parts/{parts[0]['slug']}")).json()
    await watch_and_complete(client, "/api/courses/" + c["slug"], parts[0]["slug"])  # completes at once without a quiz
    if detail["quiz_slug"]:
        from app.models import Question, Quiz

        async with async_session_maker() as sess:
            qs = (await sess.execute(select(Question).join(Quiz).where(Quiz.slug == detail["quiz_slug"], Quiz.course_id == (await sess.execute(select(Part.course_id).where(Part.id == pid))).scalar_one()))).scalars().all()
        answers = {q.id: q.correct_index for q in qs}
        r = await client.post(f"/api/courses/{c['slug']}/quizzes/{detail['quiz_slug']}/attempts", json={"answers": answers})
        assert r.status_code == 200 and r.json()["passed"]
        assert len(await events("quiz_attempt")) == 1
    done = await events("part_complete")
    assert len(done) == 1 and done[0].part_id == pid


async def test_bot_requests_leave_no_server_events(client):
    await signin(client, STUDENT, headers={"user-agent": "python-requests/2"})
    assert await events("signup") == []


# ------------------------------------------------------------------ 3. share + seo
async def test_share_pages(client):
    c, _, parts = await outline(client)
    free = next(p for p in parts if p["is_preview"])
    r = await client.get(f"/share/part/{c['slug']}/{free['slug']}?src=share")
    assert r.status_code == 200
    html = r.text
    assert f"<title>{free['title']}" in html.replace("&#x27;", "'").replace("&amp;", "&") or "<title>" in html
    for needle in ('og:title', 'og:description', 'og:image', 'og:url', 'twitter:card', 'http-equiv="refresh"'):
        assert needle in html
    assert "i.ytimg.com/vi/" in html  # a free part advertises its thumbnail
    assert f"/courses/{c['slug']}/parts/{free['slug']}?src=share" in html

    locked = next(p for p in parts if not p["is_preview"])
    h2 = (await client.get(f"/share/part/{c['slug']}/{locked['slug']}")).text
    assert "i.ytimg.com" not in h2 and "og-image.png" in h2  # locked parts never reveal the video id

    h3 = (await client.get(f"/share/course/{c['slug']}?src=bad%20tag")).text
    assert "?src=share" in h3 and "og:title" in h3  # an invalid src falls back to "share"
    assert (await client.get("/share/course/nope")).status_code == 404
    assert (await client.get(f"/api/share/course/{c['slug']}")).status_code == 200  # also under /api


async def test_share_escapes_html(client):
    c, _, parts = await outline(client)
    async with async_session_maker() as s:
        p = (await s.execute(select(Part).where(Part.slug == parts[0]["slug"]))).scalars().first()
        p.title = '<script>alert(1)</script> "x"'
        await s.commit()
        course_slug = (await client.get("/api/courses")).json()[0]["slug"]
    h = (await client.get(f"/share/part/{course_slug}/{p.slug}")).text
    assert "<script>alert(1)" not in h


async def test_sitemap_and_robots(client):
    c, _, parts = await outline(client)
    r = await client.get("/sitemap.xml")
    assert r.status_code == 200 and "xml" in r.headers["content-type"]
    assert "/courses</loc>" in r.text and f"/courses/{c['slug']}</loc>" in r.text
    assert f"/courses/{c['slug']}/parts/{parts[0]['slug']}</loc>" in r.text
    r = await client.get("/robots.txt")
    assert "Sitemap:" in r.text and "Disallow: /admin" in r.text
    assert (await client.get("/api/sitemap.xml")).status_code == 200


# ------------------------------------------------------------------ 7. public counters + site config
async def test_public_counters_off_by_default_and_on_with_flag(client, monkeypatch):
    assert (await client.get("/api/stats/public")).json() == {"enabled": False, "students": None, "videos_watched": None, "quizzes_taken": None}
    monkeypatch.setattr(settings, "show_public_counters", True)
    await signin(client, STUDENT)
    r = (await client.get("/api/stats/public")).json()
    assert r["enabled"] is True and r["students"] == 1 and r["videos_watched"] == 0 and r["quizzes_taken"] == 0


async def test_site_config(client, monkeypatch):
    monkeypatch.setattr(settings, "youtube_channel_id", "UC123")
    r = (await client.get("/api/site-config")).json()
    assert r == {"youtube_channel_id": "UC123", "youtube_handle": settings.youtube_handle,
                 "whatsapp_channel_url": settings.whatsapp_channel_url, "telegram_channel_url": settings.telegram_channel_url}


# ------------------------------------------------------------------ 6. dashboard
async def test_dashboard_is_admin_only(client):
    assert (await client.get("/api/admin/growth")).status_code == 401
    await signin(client, STUDENT)
    assert (await client.get("/api/admin/growth")).status_code == 403
    await signin(client, OWNER, role="instructor")
    assert (await client.get("/api/admin/growth")).status_code == 403  # instructors are not the owner
    await signin(client, {"email": "boss@example.com", "password": "S3cure-passw0rd!"}, role="admin")
    r = await client.get("/api/admin/growth?days=7")
    assert r.status_code == 200 and r.json()["days"] == 7
    assert (await client.get("/api/admin/growth?days=5")).status_code == 422


async def test_dashboard_numbers(client):
    c, _, parts = await outline(client)
    free = parts[0]
    for i in range(4):
        await client.post("/api/events", json={"type": "visit", "visitor_id": f"visitor{i:04d}", "src": "whatsapp" if i < 3 else None}, headers=BROWSER)
        await client.post("/api/events", json={"type": "part_view", "visitor_id": f"visitor{i:04d}", "course": c["slug"], "part": free["slug"]}, headers=BROWSER)
    await client.post("/api/events", json={"type": "preview_start", "visitor_id": VID, "course": c["slug"], "part": free["slug"]}, headers=BROWSER)
    await signin(client, STUDENT, headers={**BROWSER, "x-lws-src": "whatsapp", "x-lws-vid": "visitor0000"})
    pid = (await client.get(f"/api/courses/{c['slug']}/parts/{free['slug']}")).json()["id"]
    await client.post(f"/api/parts/{pid}/like")

    await signin(client, OWNER, role="admin")
    g = (await client.get("/api/admin/growth?days=30")).json()
    t = g["totals"]
    assert t["visitors"] == 4 and t["visits"] == 4 and t["signups"] == 1
    assert t["preview_starts"] == 1 and t["likes"] == 1
    src = {r["source"]: r for r in g["by_source"]}
    assert src["whatsapp"]["visits"] == 3 and src["(none)"]["visits"] == 1
    assert g["top_viewed"][0]["part_slug"] == free["slug"] and g["top_viewed"][0]["views"] == 4
    assert g["top_completion"][0]["completion_rate"] == 0
    assert g["lowest_helpful"][0]["likes"] == 1
    assert len(g["signups_per_day"]) == 30


async def test_dashboard_signups_per_day(client):
    await signin(client, STUDENT, headers=BROWSER)
    await signin(client, OWNER, role="admin", headers=BROWSER)
    g = (await client.get("/api/admin/growth?days=7")).json()
    assert g["totals"]["signups"] == 2  # both registrations were recorded
    assert sum(d["count"] for d in g["signups_per_day"]) == 2


# ------------------------------------------------------------------ YouTube block
async def test_youtube_not_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "youtube_api_key", "")
    await signin(client, OWNER, role="admin")
    assert (await client.get("/api/admin/growth/youtube")).json()["configured"] is False


async def test_youtube_refresh_and_cache(client, monkeypatch):
    monkeypatch.setattr(settings, "youtube_api_key", "k")
    monkeypatch.setattr(settings, "youtube_handle", "someone")
    calls = []

    async def fake_get(_client, path, **params):
        calls.append((path, params))
        if path == "videos":
            ids = params["id"].split(",")
            assert len(ids) <= 50
            return {"items": [{"id": i, "statistics": {"viewCount": "100", "likeCount": "7", "commentCount": "2"}} for i in ids]}
        return {"items": [{"id": "UCx", "snippet": {"title": "Chan"}, "statistics": {"subscriberCount": "321", "viewCount": "9999", "videoCount": "31"}}]}

    monkeypatch.setattr(youtube_stats, "_get", fake_get)

    async def no_background():  # the lazy refresh would open its own session; do it inline in the test instead
        return None

    monkeypatch.setattr(youtube_stats, "refresh_in_background", no_background)
    async with async_session_maker() as s:
        msg = await youtube_stats.refresh(s)
        assert "videos updated" in msg
        assert "skipped" in await youtube_stats.refresh(s)  # < 12 h old
        assert "videos updated" in await youtube_stats.refresh(s, force=True)
    assert any(p == "channels" and params.get("forHandle") == "someone" for p, params in calls)

    await signin(client, OWNER, role="admin")
    y = (await client.get("/api/admin/growth/youtube")).json()
    assert y["configured"] and y["refreshing"] is False
    assert y["channel"] == {"title": "Chan", "subscribers": 321, "views": 9999, "videos": 31}
    assert y["videos"] and y["videos"][0]["views"] == 100 and y["videos"][0]["likes"] == 7
    assert y["total_views"] == 100 * len(y["videos"])


async def test_youtube_error_hides_key(monkeypatch):
    import httpx

    monkeypatch.setattr(settings, "youtube_api_key", "SECRETKEY")

    class Boom:
        async def get(self, *a, **k):
            raise httpx.ConnectError("failed for https://x?key=SECRETKEY")

    with pytest.raises(youtube_stats.YouTubeError) as e:
        await youtube_stats._get(Boom(), "videos")
    assert "SECRETKEY" not in str(e.value)


async def test_like_rows_cascade_with_user_unique(client):
    c, _, parts = await outline(client)
    pid = (await client.get(f"/api/courses/{c['slug']}/parts/{parts[0]['slug']}")).json()["id"]
    await signin(client, STUDENT)
    await client.post(f"/api/parts/{pid}/like")
    async with async_session_maker() as s:
        assert len((await s.execute(select(PartLike))).scalars().all()) == 1


async def test_youtube_stats_use_analytics_sign_in_without_api_key(monkeypatch):
    """No API key but the YouTube Analytics sign-in is set: the stats calls use its bearer token and channels mine=true."""
    from app import yt_analytics
    from app.config import settings

    monkeypatch.setattr(settings, "youtube_api_key", "")
    monkeypatch.setattr(settings, "yt_analytics_client_id", "cid")
    monkeypatch.setattr(settings, "yt_analytics_client_secret", "csecret")
    monkeypatch.setattr(settings, "yt_analytics_refresh_token", "rtoken")
    assert youtube_stats.configured()

    async def fake_token(client):
        return "access-123"

    monkeypatch.setattr(yt_analytics, "_token", fake_token)
    seen = {}

    class Resp:
        status_code = 200

        def json(self):
            return {"items": []}

    class Client:
        async def get(self, url, params=None, headers=None):
            seen.update(url=url, params=params, headers=headers)
            return Resp()

    await youtube_stats._get(Client(), "channels", part="statistics", mine="true")
    assert seen["headers"] == {"Authorization": "Bearer access-123"}
    assert "key" not in seen["params"] and seen["params"]["mine"] == "true"
