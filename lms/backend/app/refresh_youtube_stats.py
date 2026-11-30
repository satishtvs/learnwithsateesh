"""Refresh the cached YouTube statistics (views, likes, comments, subscribers).

    python -m app.refresh_youtube_stats [--force]
    docker compose -f docker-compose.prod.yml --env-file .env exec -T backend python -m app.refresh_youtube_stats

Needs YOUTUBE_API_KEY (and optionally YOUTUBE_CHANNEL_ID or YOUTUBE_HANDLE). Skips when the cache is younger than
12 hours, so it is safe to run from cron several times a day. Costs 1 API quota unit per 50 videos.
"""
import argparse
import asyncio
import sys

from app.db import async_session_maker, engine
from app.youtube_stats import YouTubeError, refresh


async def main(force: bool) -> int:
    try:
        async with async_session_maker() as session:
            print(await refresh(session, force=force))
        return 0
    except YouTubeError as exc:
        print(f"YouTube refresh failed: {exc}", file=sys.stderr)
        return 1
    finally:
        await engine.dispose()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true", help="refresh even if the cache is younger than 12 hours")
    sys.exit(asyncio.run(main(ap.parse_args().force)))
