"""Bring the TEXT of quizzes and part notes that are already in the database in line with the content files.

    python -m app.content_sync            # dry run: lists what would change
    python -m app.content_sync --apply    # writes the changes

The importers only create new content, so a wording fix in content/ never reaches existing rows. This tool updates,
in place (question ids, attempts and scores are untouched):
  * question prompt, options and explanation, matched by course, quiz slug and position;
  * part notes, matched by course and part slug.
A question is skipped, and reported, when its correct answer or its number of options differs from the file, and a
quiz is skipped when its number of questions differs: those changes belong in the instructor area.
"""
import argparse
import asyncio
import sys
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db import async_session_maker, engine
from app.models import Course, Part, Quiz
from app.part_import import NAMESPACED_NOTES, NOTES_DIR, PARTS_DIR
from app.quiz_import import CONTENT_DIR as QUIZ_DIR
from app.quiz_import import parse_quiz_file


def _short(s: str, n: int = 90) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


async def sync(apply: bool, quiz_dir: Path = QUIZ_DIR, notes_dir: Path = NOTES_DIR, parts_dir: Path = PARTS_DIR) -> dict:
    stats = {"questions": 0, "notes": 0, "skipped": 0}
    async with async_session_maker() as session:
        for path in sorted(quiz_dir.glob("*.yaml")):
            data = parse_quiz_file(yaml.safe_load(path.read_text(encoding="utf-8")), path.name)
            course = (await session.execute(select(Course).where(Course.slug == data["course"]["slug"]))).scalar_one_or_none()
            if course is None:
                continue
            for qd in data["quizzes"]:
                quiz = (
                    await session.execute(
                        select(Quiz).where(Quiz.course_id == course.id, Quiz.slug == qd["slug"]).options(selectinload(Quiz.questions))
                    )
                ).scalar_one_or_none()
                if quiz is None:
                    continue  # not imported yet: the importer will create it with the new text
                rows = sorted(quiz.questions, key=lambda q: q.position)
                if len(rows) != len(qd["questions"]):
                    print(f"SKIP {course.slug}/{quiz.slug}: {len(rows)} questions in the database, {len(qd['questions'])} in {path.name}")
                    stats["skipped"] += 1
                    continue
                for n, (row, q) in enumerate(zip(rows, qd["questions"]), 1):
                    prompt = q["q"].strip()
                    options = [str(o).strip() for o in q["options"]]
                    explanation = str(q.get("explain", "")).strip()
                    if row.correct_index != q["correct_index"] or len(row.options) != len(options):
                        print(f"SKIP {course.slug}/{quiz.slug} q{n}: answer or option count differs")
                        stats["skipped"] += 1
                        continue
                    if (row.prompt, list(row.options), row.explanation) == (prompt, options, explanation):
                        continue
                    print(f"QUIZ {course.slug}/{quiz.slug} q{n}: {_short(prompt)}")
                    stats["questions"] += 1
                    if apply:
                        row.prompt, row.options, row.explanation = prompt, options, explanation

        # Only courses that have a parts file (the same courses the part importer created notes for).
        with_files = {
            str((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("course", {}).get("slug"))
            for p in sorted(parts_dir.glob("*.yaml"))
        }
        parts = (await session.execute(select(Part, Course.slug).join(Course, Part.course_id == Course.id))).all()
        for part, course_slug in parts:
            if course_slug not in with_files:
                continue
            f = notes_dir / (f"{course_slug}__{part.slug}.md" if course_slug in NAMESPACED_NOTES else f"{part.slug}.md")
            if not f.exists():
                continue
            text = f.read_text(encoding="utf-8")
            if text == (part.notes_md or ""):
                continue
            print(f"NOTES {course_slug}/{part.slug}")
            stats["notes"] += 1
            if apply:
                part.notes_md = text
        if apply:
            await session.commit()
    return stats


async def main(apply: bool) -> dict:
    try:
        return await sync(apply)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    args = ap.parse_args()
    s = asyncio.run(main(args.apply))
    verb = "updated" if args.apply else "would update"
    print(f"{verb}: {s['questions']} questions, {s['notes']} notes; skipped {s['skipped']}")
    sys.exit(0)
