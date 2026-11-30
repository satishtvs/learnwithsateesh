# Catalogue API (backend reference for the frontend)

Browsing path: **University > Branch > Course** (> Unit > Part). A **regulation** (R18, R20, R22, R25) is not a
level: it is an attribute of a course (a course can list several) and a filter. All paths are under `/api`.
Everything is public except `/me/syllabus` (needs the `lws_auth` cookie, else `401`).

Identifiers used in requests: university **slug** (`jntuh`), regulation **code** (`R22`, case-insensitive),
branch **slug** (`cse-aiml`, `cse-ds`, `cse`), year `1-4`, semester `1-2`.
Launch data: JNTUH; branches in this order CSE (AI and ML), CSE (Data Science), CSE; regulations R18, R20, R22, R25.

## GET /catalogue

Universities with their regulations and branches, in display order.

```json
{
  "universities": [
    {
      "slug": "jntuh",
      "name": "Jawaharlal Nehru Technological University Hyderabad",
      "short_name": "JNTUH",
      "regulations": [
        {"code": "R18", "label": "R18 (joined 2018-2019)", "joined_year": 2018},
        {"code": "R20", "label": "R20 (joined 2020-2021)", "joined_year": 2020},
        {"code": "R22", "label": "R22 (joined 2022-2024)", "joined_year": 2022},
        {"code": "R25", "label": "R25 (joined 2025 onwards)", "joined_year": 2025}
      ],
      "branches": [
        {"slug": "cse-aiml", "name": "Computer Science and Engineering (Artificial Intelligence and Machine Learning)", "short_name": "CSE (AI and ML)"},
        {"slug": "cse-ds", "name": "Computer Science and Engineering (Data Science)", "short_name": "CSE (Data Science)"},
        {"slug": "cse", "name": "Computer Science and Engineering", "short_name": "CSE"}
      ]
    }
  ]
}
```

## GET /catalogue/matrix?university=jntuh[&regulation=R22]

Branches across, semesters down. `regulation` is optional (omitted = all regulations).
Counts **published** courses mapped to that branch with that year and semester.
`cells` lists only non-empty cells: **a missing cell means 0**. Cells are sorted by year, semester, branch order.
Errors: `404` unknown university or regulation, `422` missing `university`.

```json
{
  "university": "jntuh",
  "regulation": "R22",
  "branches": [{"slug": "cse-aiml", "short_name": "CSE (AI and ML)"}, {"slug": "cse-ds", "short_name": "CSE (Data Science)"}, {"slug": "cse", "short_name": "CSE"}],
  "semesters": [
    {"key": "1-1", "label": "I-I", "year": 1, "semester": 1},
    {"key": "1-2", "label": "I-II", "year": 1, "semester": 2},
    {"key": "2-1", "label": "II-I", "year": 2, "semester": 1},
    {"key": "2-2", "label": "II-II", "year": 2, "semester": 2},
    {"key": "3-1", "label": "III-I", "year": 3, "semester": 1},
    {"key": "3-2", "label": "III-II", "year": 3, "semester": 2},
    {"key": "4-1", "label": "IV-I", "year": 4, "semester": 1},
    {"key": "4-2", "label": "IV-II", "year": 4, "semester": 2}
  ],
  "cells": [{"branch": "cse-aiml", "year": 3, "semester": 1, "count": 1}]
}
```

`regulation` in the response is the canonical code (or `null` when not filtered). A cell links to
`GET /courses?university=jntuh&branch=cse-aiml&year=3&semester=1[&regulation=R22]`.

## GET /catalogue/suggest-regulation?university=jntuh&joined_year=2022

The regulation with the greatest `joined_year` that is `<=` the given year (for pre-filling "My syllabus").
`joined_year` must be 2015-2035 (else `422`); unknown university `404`.

```json
{"regulation": "R22"}
```
2018-2019 -> R18, 2020-2021 -> R20, 2022-2024 -> R22, 2025+ -> R25, before 2018 -> `null`.

## GET /courses

Published courses, ordered by course position then title. All query parameters are optional and combine with AND;
without any, the result is exactly what it was before (plus the new fields).

| param | meaning |
|---|---|
| `university` | university slug |
| `regulation` | regulation code (case-insensitive); course lists that regulation |
| `branch` | branch slug; course is mapped to that branch |
| `year` | 1-4 (`422` otherwise) |
| `semester` | 1-2 (`422` otherwise) |
| `q` | case-insensitive substring of the title or subject code (max 100 chars; `%`/`_` are literal) |

When `university` is given, `regulation` and `branch` are matched within that university. Unknown values return `[]`.
"Also show other regulations" = simply leave `regulation` out.

Each item (counts in this example are illustrative):

```json
{
  "slug": "machine-learning-r22",
  "title": "Machine Learning: JNTUH R22 B.Tech CSE (AI&ML), III-I",
  "description": "...",
  "previews": [{"slug": "u1-p1", "title": "Part 1: ...", "is_preview": true}],
  "university": {"slug": "jntuh", "name": "Jawaharlal Nehru Technological University Hyderabad", "short_name": "JNTUH"},
  "regulations": [{"code": "R22", "label": "R22 (joined 2022-2024)"}],
  "branches": [{"slug": "cse-aiml", "name": "Computer Science and Engineering (Artificial Intelligence and Machine Learning)", "short_name": "CSE (AI and ML)"}],
  "year": 3,
  "semester": 1,
  "subject_code": "AM502PC",
  "unit_count": 5,
  "part_count": 26,
  "quiz_count": 2,
  "has_preview": true
}
```

- `university` may be `null`; `regulations`/`branches` may be `[]`; `year`, `semester`, `subject_code` may be `null`.
- `unit_count`: units of the course (same list as the course page). `part_count`: published parts.
  `quiz_count`: published quizzes. `has_preview`: at least one published free-preview part.

## GET /courses/{slug}

Unchanged fields (`slug`, `title`, `description`, `overview_parts`, `units`) plus the same metadata fields as
above: `university`, `regulations`, `branches`, `year`, `semester`, `subject_code`, `unit_count`, `part_count`,
`quiz_count`, `has_preview`. `404` for unknown or unpublished courses.

## GET /me/syllabus (signed in)

The student's default filter. Every field may be `null` (nothing saved yet).

```json
{
  "university": "jntuh", "university_name": "Jawaharlal Nehru Technological University Hyderabad", "university_short_name": "JNTUH",
  "regulation": "R22", "regulation_label": "R22 (joined 2022-2024)",
  "branch": "cse-aiml", "branch_name": "Computer Science and Engineering (Artificial Intelligence and Machine Learning)", "branch_short_name": "CSE (AI and ML)",
  "joined_year": 2023, "year": 3, "semester": 1
}
```

## PUT /me/syllabus (signed in)

Body (all optional), **replaces** the whole syllabus: fields left out or `null` are cleared.

```json
{"university": "jntuh", "regulation": "R22", "branch": "cse-aiml", "joined_year": 2023, "year": 3, "semester": 1}
```

Returns the same shape as GET. Errors (nothing is saved):

| status | `detail` | cause |
|---|---|---|
| 401 | | not signed in |
| 422 | `unknown_university` | no such university slug |
| 422 | `regulation_needs_university` / `branch_needs_university` | regulation or branch without a university |
| 422 | `unknown_regulation` / `unknown_branch` | not found in that university (also: belongs to another university) |
| 422 | (pydantic list) | `year` not 1-4, `semester` not 1-2, `joined_year` not 2015-2035 |

Suggested flow: user picks university + year of joining -> call suggest-regulation -> pre-select it -> PUT.

## Data source

`content/catalogue.yaml`, loaded by `app/catalogue_import.py` in `python -m app.seed` (the deploy seed step).
Create-only for universities, regulations and branches; course metadata is only filled while empty, so values
changed later in the database are kept. Add branches (ECE, EEE, ME, CE, ...) by appending them to that file.

---

# Growth endpoints

All under `/api` unless noted. `src` tags match `^[a-z0-9][a-z0-9_-]{0,31}$`.

## Free preview

`is_preview` on a part means "watch without an account". Migration `0012` and the part importer switch it on for the first
part of every course (the instructor can change it per part in the admin area). `GET /courses/{slug}/parts/{part}` answers
`401 login_required` for other parts when nobody is signed in; watch reporting (`POST .../watch`) needs a student account,
so visitors are never recorded as watchers.

`CourseSummary` / `CourseOut` gained `thumbnail_id` (YouTube id of the first free-preview part, never a locked one) and
`total_seconds` (sum of part lengths, `null` until every length is known). `PartSummary` gained `likes` (filled on
`GET /courses/{slug}`). `PartOut` gained `id`, `like_count`, `liked`.

## POST /parts/{id}/like, DELETE /parts/{id}/like, GET /parts/{id}/likes

Helpful heart. `POST`/`DELETE` need a student account (`401` visitor, `403` instructor/admin), are idempotent, and return
`{"count": 3, "liked": true}`. `GET` is public (`liked` is `false` for visitors). Unique per (user, part), table `part_likes`.

## POST /events

First-party analytics, `204` on success, `422` on invalid input, `429` above 60 events per minute per client (counted in
memory only). Body (extra fields are rejected):

```json
{"type": "visit|part_view|preview_start|share_click", "visitor_id": "20 random chars", "src": "whatsapp",
 "course": "machine-learning-r22", "part": "u1-p1", "referrer": "https://www.google.com/"}
```

`signup`, `part_complete`, `quiz_attempt` and `like` are written by the server itself when the real thing happens (never
accepted from the browser); they take `src` and visitor id from the `X-LWS-Src` / `X-LWS-Vid` request headers the frontend
adds. Bots (user agent looks like a crawler or link previewer) are ignored. Stored columns of `page_events`: `ts, type,
user_id, part_id, course_id, source, visitor_id, referrer_host (host only), device (mobile|desktop)`. No IP address and no
user agent are stored. The frontend sends nothing when the browser sends Do Not Track or Global Privacy Control.

## GET /share/course/{slug}, GET /share/part/{course}/{part}  (also at `/api/share/...`)

HTML with `<title>`, description, `og:*`, `twitter:card`, canonical link, and an immediate redirect to the SPA page with
`?src=<src>` (default `share`). `og:image` is the part's YouTube thumbnail for free-preview parts, else `/og-image.png`.
`404` for unknown or unpublished items. See `deploy/nginx-growth-snippet.conf` to serve them for ordinary URLs to crawlers.

## GET /sitemap.xml, GET /robots.txt  (also at `/api/...`)

Sitemap: home, `/courses`, every published course and published part. robots.txt disallows `/admin`, `/dashboard`, `/api/`.

## GET /stats/public

`{"enabled": false}` unless `SHOW_PUBLIC_COUNTERS=true`; then
`{"enabled": true, "students": 120, "videos_watched": 800, "quizzes_taken": 340}`.

## GET /site-config

`{"youtube_channel_id": "UC...", "youtube_handle": "learnwithsateesh"}` for the Subscribe button.

## GET /admin/growth?days=7|30|90  (role `admin` only: `401`/`403` otherwise)

`totals` (visitors, visits, signups, preview_starts, parts_completed, quiz_attempts, quiz_pass_rate, likes, share_clicks),
`by_source[]` (visits, signups, completions per src tag, `"(none)"` for untagged), `top_viewed[]`, `top_completion[]` and
`lowest_helpful[]` (10 rows each; the last two need at least 3 views), `signups_per_day[]` (zero-filled),
`tracking_started`. Parts completed, quiz attempts and likes come from the learning tables; the rest from `page_events`.

## GET /admin/growth/youtube  (role `admin` only)

`{"configured": false}` without `YOUTUBE_API_KEY`. Otherwise cached public statistics: `channel` (title, subscribers,
views, videos), `videos[]` (views, likes, comments per course video), `total_views`, `fetched_at`, `refreshing` (the cache
was older than 24 h, a background refresh started: ask again shortly) and `analytics_connected` (reserved for the later
YouTube Analytics panel, always `false` now). Cache tables: `video_stats`, `channel_stats`.
Refresh by CLI: `python -m app.refresh_youtube_stats [--force]` (skips if younger than 12 h).

## GET /admin/growth/analytics?days=7|30|90  (role `admin` only)

Private YouTube Analytics for the channel, read from the `yt_analytics_cache` table (6 hour cache); it never waits for
Google. `state` is `not_configured` (the three `YT_ANALYTICS_*` variables are empty), `loading` (nothing cached yet, a
background refresh started: ask again in a few seconds), `ok`, `reconnect` (Google refused the saved token: revoked or
expired, sign in again) or `error` (`message` says why). When `ok`, each section is a value or `null`; `unavailable` lists
reports the API refused or returned no rows for: `totals` (views, watch_hours, avg_view_seconds, avg_view_percent, subs_gained,
subs_lost, likes), `daily` (date, views, watch_minutes), `sources` (traffic source type with a friendly name), `referrers`
(external websites), `videos` (top 15 with avg_view_seconds, avg_view_percent and, when known, title/course_slug/part_slug),
`devices`, `demographics` (age group x gender). `end_date`, `fetched_at` and `refreshing` describe the cache. Data lags 2-3
days. CLI: `python -m app.refresh_youtube_analytics [--force]`.
