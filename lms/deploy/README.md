# Deploying to the shared EC2 instance (temporary)

The instance also runs the TurnIt portfolio (nginx site `tai_portfolio`, systemd `pfolioapi` on :8001,
native Postgres on 127.0.0.1:5432). The LMS is kept separate from it:

| | Portfolio | LMS |
|---|---|---|
| nginx site | `tai_portfolio` | `learnwithsateesh` (new file, never edit the other) |
| API | systemd, :8001 | docker, 127.0.0.1:8000 |
| Database | host Postgres :5432 | its own container, no published port |
| Static files | `/home/ubuntu/projects/...` | `/var/www/lws/dist` |

## One-time setup

1. **DNS** (at the domain's DNS host): `A learnwithsateesh.in -> <instance public IP>`, `A www -> same IP`.
   Use an Elastic IP so the address survives a stop/start. Wait until `dig +short learnwithsateesh.in` shows it.
2. Security group: 80 and 443 open to the world; SSH only from your IP.
3. On the server:

       git clone https://github.com/satishtvs/learnwithsateesh.git ~/projects/learnwithsateesh
       cd ~/projects/learnwithsateesh/lms
       cp .env.example .env && nano .env     # see "Production .env" below
       sudo cp deploy/nginx-learnwithsateesh.conf /etc/nginx/sites-available/learnwithsateesh
       sudo ln -s /etc/nginx/sites-available/learnwithsateesh /etc/nginx/sites-enabled/
       sudo nginx -t && sudo systemctl reload nginx      # never reload if -t fails
       bash deploy/deploy.sh
       sudo certbot --nginx -d learnwithsateesh.in -d www.learnwithsateesh.in --redirect
       (crontab -l; echo '17 2 * * * /home/ubuntu/projects/learnwithsateesh/lms/deploy/backup.sh >> /var/backups/lws/backup.log 2>&1') | crontab -

## Production .env

    POSTGRES_PASSWORD=<openssl rand -hex 24>      # hex only: it is embedded in a URL
    SECRET=<openssl rand -hex 32>
    FRONTEND_URL=https://learnwithsateesh.in
    PUBLIC_URL=https://learnwithsateesh.in
    CORS_ORIGINS=["https://learnwithsateesh.in"]
    COOKIE_SECURE=true
    REQUIRE_VERIFIED_EMAIL=false                  # set true once real email sending exists
    GOOGLE_CLIENT_ID= / GOOGLE_CLIENT_SECRET=     # redirect URI: https://learnwithsateesh.in/api/auth/google/callback

## Updating

    ssh ubuntu@<host> 'bash ~/projects/learnwithsateesh/lms/deploy/deploy.sh'

## Rollback / removal

    docker compose -f docker-compose.prod.yml down          # keeps data (volume pgdata)
    sudo rm /etc/nginx/sites-enabled/learnwithsateesh && sudo nginx -t && sudo systemctl reload nginx

The portfolio is untouched by either.

## Growth release: configuration, migration and nginx

**New settings** (all optional, in `.env`; see `.env.example`):

| Variable | Purpose |
|---|---|
| `YOUTUBE_CHANNEL_ID` | The channel id (`UC...`) for the Subscribe button. Empty: the button links to `https://www.youtube.com/@<handle>?sub_confirmation=1` |
| `YOUTUBE_HANDLE` | Channel handle without `@` (default `learnwithsateesh`; also used to look the channel up for the dashboard) |
| `YOUTUBE_API_KEY` | Public YouTube Data API key for the Growth dashboard's YouTube block (subscribers, views, likes, comments). Empty: the block says "not configured" |
| `SHOW_PUBLIC_COUNTERS` | `true` shows "students / videos watched / quizzes taken" on the home page. Default `false` |

**Database.** Migration `0012` (`alembic upgrade head`, run by the container start) is additive: it creates `part_likes`,
`page_events`, `video_stats` and `channel_stats`, and switches `is_preview` ON for the first part of each course that has
no free-preview part (nothing is switched off). Back up first: `bash deploy/backup.sh`. Downgrade drops the four new
tables and leaves the preview flags alone.

**YouTube numbers.** Refreshed lazily when the owner opens Growth (cache older than 24 h) and by
`docker compose -f docker-compose.prod.yml --env-file .env exec -T backend python -m app.refresh_youtube_stats`
(skips when the cache is younger than 12 h; `--force` overrides). Suggested cron: `7 */12 * * *`.

**Share previews and SEO (nginx).** `deploy/nginx-growth-snippet.conf` routes `/share/`, `/sitemap.xml` and `/robots.txt`
to the backend and serves the server-rendered preview pages to link-preview bots on ordinary course/part URLs. It is not
applied automatically: add it to the site file by hand, then `sudo nginx -t && sudo systemctl reload nginx`. Without it
everything still works (the same pages are under `/api/share/...` and `/api/sitemap.xml`); only `robots.txt` and the
sitemap are not at the site root, and pasted normal links preview generically.

## YouTube Analytics panel (Growth tab)

Owner-only private YouTube Analytics: views, watch time, average view duration and percentage, subscribers gained/lost,
traffic sources, top external websites, devices, per-video retention and (when YouTube returns it) viewer age and gender.
YouTube Analytics runs 2 to 3 days behind, so the newest days always look low.

**Server `.env`** (all three empty = the panel shows "Not connected"):

    YT_ANALYTICS_CLIENT_ID=...
    YT_ANALYTICS_CLIENT_SECRET=...
    YT_ANALYTICS_REFRESH_TOKEN=...

They are the `client_id`, `client_secret` and `refresh_token` fields of the owner's token file
(`secrets/yt_analytics_token.json` in the pipeline folder, scopes `yt-analytics.readonly` + `youtube.readonly`). Copy the three
values by hand into the server `.env`; never commit them. Then `docker compose -f docker-compose.prod.yml --env-file .env up -d`.

**Reconnect.** If Google revokes the sign-in (password change, 6 months unused, access removed) the panel shows "Reconnect
needed" instead of numbers. In the pipeline folder run `python -m lws.yt_analytics_auth auth`, sign in as the channel owner, then
`python -m lws.yt_analytics_auth finish`, copy the three new values into the server `.env`, and restart the backend.

**Database.** Migration `0013` adds one table, `yt_analytics_cache` (back up first with `deploy/backup.sh`). Reports are cached
for 6 hours per range; opening Growth refreshes a stale cache in the background (the page never waits for Google). Optional cron:
`docker compose -f docker-compose.prod.yml --env-file .env exec -T backend python -m app.refresh_youtube_analytics`
(`--force` ignores the cache; exit code 2 means reconnect needed).
