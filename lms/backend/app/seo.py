"""Search and share metadata that works without JavaScript.

WhatsApp, Telegram and Google's first pass do not run the React app, so they would all see the same static <title>.
These routes return small server-rendered pages with the right title, description and og: tags for one course or
one part, plus a redirect for humans, and the sitemap.xml and robots.txt files.

    GET /share/course/{course}               the link the Share button copies for a course
    GET /share/part/{course}/{part}          ... for a part
    GET /sitemap.xml, GET /robots.txt

Every route is also served under /api/ (the nginx setup already proxies /api/ to the backend), so it works before
nginx is taught about /share/, /sitemap.xml and /robots.txt (see deploy/README.md, "Share previews and SEO").
"""
import re
from html import escape
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.courses import _course_query, _ordered_parts
from app.db import get_async_session
from app.models import Course

router = APIRouter(tags=["seo"], include_in_schema=False)

SITE = "Learn With Sateesh"
DEFAULT_DESC = (
    "Clear, syllabus-aligned video parts for B.Tech students, free to start: key points to revise and quizzes to "
    "check yourself, by Sateesh Kumar Talupuri."
)
SRC_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")


def base_url() -> str:
    return settings.public_url.rstrip("/")


def short_title(title: str) -> str:
    """Same rule as the frontend: "Machine Learning: JNTUH R22 B.Tech ..." -> "Machine Learning"."""
    return re.split(r":|\s[—–-]\s", title)[0].strip() or title


def _clip(text: str, n: int = 200) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def page(*, title: str, description: str, image: str, share_url: str, target: str, canonical: str) -> HTMLResponse:
    e = escape
    body = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{e(title)}</title>
<meta name="description" content="{e(description, quote=True)}">
<link rel="canonical" href="{e(canonical, quote=True)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE}">
<meta property="og:title" content="{e(title, quote=True)}">
<meta property="og:description" content="{e(description, quote=True)}">
<meta property="og:url" content="{e(share_url, quote=True)}">
<meta property="og:image" content="{e(image, quote=True)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title, quote=True)}">
<meta name="twitter:description" content="{e(description, quote=True)}">
<meta name="twitter:image" content="{e(image, quote=True)}">
<meta http-equiv="refresh" content="0; url={e(target, quote=True)}">
<script>location.replace({target!r});</script>
</head>
<body>
<p><a href="{e(target, quote=True)}">{e(title)}</a></p>
</body>
</html>
"""
    return HTMLResponse(body, headers={"Cache-Control": "public, max-age=300"})


def _og_image(youtube_id: str | None) -> str:
    return f"https://i.ytimg.com/vi/{youtube_id}/hqdefault.jpg" if youtube_id else f"{base_url()}/og-image.png"


async def _course(session: AsyncSession, slug: str) -> Course:
    course = (await session.execute(_course_query(Course.slug == slug))).scalar_one_or_none()
    if course is None:
        raise HTTPException(404, "Course not found")
    return course


def _src(value: str | None) -> str:
    value = (value or "").strip().lower()
    return value if SRC_RE.match(value) else "share"


@router.get("/share/course/{slug}")
async def share_course(slug: str, src: str | None = Query(default=None), session: AsyncSession = Depends(get_async_session)):
    course = await _course(session, slug)
    parts = _ordered_parts(course)
    free = next((p for p in parts if p.is_preview), None)
    name = short_title(course.title)
    bits = [b for b in (course.subject_code, ", ".join(r.code for r in course.regulations)) if b]
    title = f"{name}{' (' + ' · '.join(bits) + ')' if bits else ''} | {SITE}"
    desc = _clip(course.description) if course.description.strip() else DEFAULT_DESC
    canonical = f"{base_url()}/courses/{quote(course.slug)}"
    return page(
        title=title, description=desc, image=_og_image(free.youtube_id if free else None),
        share_url=f"{base_url()}/share/course/{quote(course.slug)}", canonical=canonical,
        target=f"{canonical}?src={_src(src)}",
    )


@router.get("/share/part/{slug}/{part_slug}")
async def share_part(
    slug: str, part_slug: str, src: str | None = Query(default=None), session: AsyncSession = Depends(get_async_session)
):
    course = await _course(session, slug)
    part = next((p for p in _ordered_parts(course) if p.slug == part_slug), None)
    if part is None:
        raise HTTPException(404, "Part not found")
    name = short_title(course.title)
    title = f"{part.title} | {name} | {SITE}"
    if part.is_preview:
        desc = f"Watch this part of {name} free, no account needed. Short, exam-ready video parts by Sateesh Kumar Talupuri."
    else:
        desc = f"{part.title}: a part of {name}. Create a free account to watch it, with key points and a quiz."
    canonical = f"{base_url()}/courses/{quote(course.slug)}/parts/{quote(part.slug)}"
    return page(
        title=title, description=desc,
        # Locked parts never advertise their video, so they get the site image.
        image=_og_image(part.youtube_id if part.is_preview else None),
        share_url=f"{base_url()}/share/part/{quote(course.slug)}/{quote(part.slug)}", canonical=canonical,
        target=f"{canonical}?src={_src(src)}",
    )


@router.get("/sitemap.xml")
async def sitemap(session: AsyncSession = Depends(get_async_session)):
    base = base_url()
    urls = [f"{base}/", f"{base}/courses"]
    courses = (await session.execute(_course_query().order_by(Course.position, Course.title))).scalars().all()
    for c in courses:
        urls.append(f"{base}/courses/{quote(c.slug)}")
        urls += [f"{base}/courses/{quote(c.slug)}/parts/{quote(p.slug)}" for p in _ordered_parts(c)]
    xml = "".join(f"<url><loc>{escape(u)}</loc></url>\n" for u in urls)
    return Response(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{xml}</urlset>\n',
        media_type="application/xml",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.get("/robots.txt")
async def robots():
    return PlainTextResponse(
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        "Disallow: /dashboard\n"
        "Disallow: /api/\n"
        "Allow: /api/sitemap.xml\n"
        f"\nSitemap: {base_url()}/sitemap.xml\n",
        headers={"Cache-Control": "public, max-age=3600"},
    )
