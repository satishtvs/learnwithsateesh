"""content_sync updates the text of existing questions in place and never changes answers."""
import copy

import yaml
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.content_sync import sync
from app.db import async_session_maker
from app.models import Quiz
from app.quiz_import import import_quiz_data, parse_quiz_file

DOC = {
    "course": {"slug": "sync-course", "title": "Sync course", "published": True},
    "unit": {"code": "U1", "title": "Unit one"},
    "quizzes": [
        {
            "slug": "u1-p1",
            "title": "Part 1",
            "status": "approved",
            "questions": [
                {"q": "w = inverse(X^T X) X^T y is:", "options": ["closed form", "a loss"], "answer": "A", "explain": "old"},
                {"q": "Second?", "options": ["x", "y"], "answer": "B", "explain": ""},
            ],
        }
    ],
}


async def questions():
    async with async_session_maker() as s:
        quiz = (await s.execute(select(Quiz).where(Quiz.slug == "u1-p1").options(selectinload(Quiz.questions)))).scalar_one()
        return {q.position: (q.id, q.prompt, q.options, q.correct_index, q.explanation) for q in quiz.questions}


async def test_text_is_updated_in_place_and_answers_are_protected(fresh_db, tmp_path):
    async with async_session_maker() as s:
        await import_quiz_data(s, parse_quiz_file(copy.deepcopy(DOC)))
        await s.commit()
    before = await questions()

    new = copy.deepcopy(DOC)
    new["quizzes"][0]["questions"][0].update(q=r"$w = (X^\top X)^{-1} X^\top y$ is:", explain=r"new $x^2$")
    new["quizzes"][0]["questions"][1].update(q="Second, reworded?", answer="A")  # answer changed: must be skipped
    (tmp_path / "q.yaml").write_text(yaml.safe_dump(new), encoding="utf-8")

    dry = await sync(False, quiz_dir=tmp_path, notes_dir=tmp_path, parts_dir=tmp_path)
    assert dry == {"questions": 1, "notes": 0, "skipped": 1}
    assert await questions() == before  # a dry run writes nothing

    done = await sync(True, quiz_dir=tmp_path, notes_dir=tmp_path, parts_dir=tmp_path)
    assert done["questions"] == 1 and done["skipped"] == 1
    after = await questions()
    assert after[0][0] == before[0][0]  # same question id: attempts stay attached
    assert after[0][1] == r"$w = (X^\top X)^{-1} X^\top y$ is:" and after[0][4] == r"new $x^2$"
    assert after[1] == before[1]  # the question whose answer differs is untouched

    again = await sync(True, quiz_dir=tmp_path, notes_dir=tmp_path, parts_dir=tmp_path)
    assert again["questions"] == 0  # nothing left to do
