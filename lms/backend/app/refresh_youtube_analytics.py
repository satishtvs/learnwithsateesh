"""Refresh the cached YouTube Analytics reports (7, 30 and 90 day ranges).

    python -m app.refresh_youtube_analytics [--force]
    docker compose -f docker-compose.prod.yml --env-file .env exec -T backend python -m app.refresh_youtube_analytics

Needs YT_ANALYTICS_CLIENT_ID, YT_ANALYTICS_CLIENT_SECRET and YT_ANALYTICS_REFRESH_TOKEN. Skips ranges whose cache is
younger than 6 hours (and fetched today), so it is safe to run from cron. Exit code 2 means "reconnect needed".
"""
import argparse
import asyncio
import sys

from app.db import async_session_maker, engine
from app.yt_analytics import configured, refresh


async def main(force: bool) -> int:
    if not configured():
        print("YouTube Analytics is not configured (YT_ANALYTICS_* variables are empty)")
        return 1
    code = 0
    try:
        async with async_session_maker() as session:
            for days in (7, 30, 90):
                msg = await refresh(session, days, force=force)
                print(f"{days} days: {msg}")
                if msg.startswith("reconnect"):
                    code = 2
                    break
    finally:
        await engine.dispose()
    return code


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true", help="refresh even if the cache is fresh")
    sys.exit(asyncio.run(main(ap.parse_args().force)))
