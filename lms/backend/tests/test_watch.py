"""A part is complete only when the video is watched AND its quiz (if any) is passed."""
import pytest_asyncio
from sqlalchemy import select

from app import progress
from app.db import async_session_maker
from app.models import Part, Question, Quiz
from app.seed import seed
from tests.helpers import watch

A = {"email": "asha@example.com", "password": "S3cure-passw0rd!"}
C = "/api/courses/ai-y3s1"
PART = "syllabus"


@pytest_asyncio.fixture(autouse=True)
async def seeded(fresh_db):
    await seed()


async def signin(client):
    client.cookies.clear()
    await client.post("/api/auth/register", json=A)
    await client.post("/api/auth/login", data={"username": A["email"], "password": A["password"]})


async def add_quiz():
    async with async_session_maker() as s:
        part = (await s.execute(select(Part).where(Part.slug == PART))).scalar_one()
        quiz = Quiz(course_id=part.course_id, slug=PART, title="Q", published=True, pass_percent=50)
        quiz.questions = [Question(position=1, prompt="2+2?", options=["3", "4"], correct_index=1, explanation="")]
        s.add(quiz)
        await s.commit()


async def test_cannot_complete_without_watching(client):
    await signin(client)
    r = await client.put(f"{C}/parts/{PART}/progress", json={"completed": True})
    assert r.status_code == 409 and "Watch" in r.json()["detail"]
    assert (await client.get(f"{C}/progress")).json()["completed"] == 0


async def test_partial_watch_is_not_enough(client):
    await signin(client)
    r = (await watch(client, C, PART, seconds=300, duration=600)).json()
    assert r["watched"] is False and r["watched_seconds"] == 300
    r = (await watch(client, C, PART, seconds=100, duration=600)).json()  # never goes backwards
    assert r["watched_seconds"] == 300
    assert (await client.put(f"{C}/parts/{PART}/progress", json={"completed": True})).status_code == 409


async def test_watching_a_part_without_quiz_completes_it(client):
    await signin(client)
    r = (await watch(client, C, PART)).json()
    assert r["watched"] and r["completed"] and not r["quiz_pending"]
    assert (await client.get(f"{C}/progress")).json()["completed_slugs"] == [PART]
    part = (await client.get(f"{C}/parts/{PART}")).json()
    assert part["watched"] and part["completed"] and part["duration_seconds"] == 600


async def test_quiz_part_needs_both_in_either_order(client):
    await add_quiz()
    await signin(client)
    quiz = (await client.get(f"{C}/quizzes/{PART}")).json()
    qid = quiz["questions"][0]["id"]
    # watch first: not complete until the quiz is passed
    r = (await watch(client, C, PART)).json()
    assert r["watched"] and not r["completed"] and r["quiz_pending"]
    assert (await client.put(f"{C}/parts/{PART}/progress", json={"completed": True})).status_code == 409
    wrong = (await client.post(f"{C}/quizzes/{PART}/attempts", json={"answers": {str(qid): 0}})).json()
    assert wrong["passed"] is False
    assert (await client.get(f"{C}/progress")).json()["completed"] == 0
    ok = (await client.post(f"{C}/quizzes/{PART}/attempts", json={"answers": {str(qid): 1}})).json()
    assert ok["passed"] is True
    assert (await client.get(f"{C}/progress")).json()["completed_slugs"] == [PART]


async def test_passing_quiz_without_watching_does_not_complete(client):
    await add_quiz()
    await signin(client)
    quiz = (await client.get(f"{C}/quizzes/{PART}")).json()
    qid = quiz["questions"][0]["id"]
    ok = (await client.post(f"{C}/quizzes/{PART}/attempts", json={"answers": {str(qid): 1}})).json()
    assert ok["passed"] is True
    assert (await client.get(f"{C}/progress")).json()["completed"] == 0
    r = (await watch(client, C, PART)).json()  # now the video finishes the job
    assert r["completed"] is True


async def test_watch_needs_enough_real_time(client, monkeypatch):
    monkeypatch.setattr(progress, "WALL_CLOCK_CHECK", True)
    await signin(client)
    r = (await watch(client, C, PART)).json()  # claims 10 minutes of video in 0 seconds of real time
    assert r["watched"] is False and not r["completed"]


async def test_watch_requires_a_learner_and_a_known_length(client):
    assert (await watch(client, C, PART)).status_code == 401
    await signin(client)
    assert (await watch(client, C, PART, seconds=5, duration=5)).status_code == 422
    assert (await watch(client, C, "nope")).status_code == 404


async def blocks(client, covered, position=None, duration=600):
    body = {"duration": duration, "covered": covered}
    if position is not None:
        body["position"] = position
    return (await client.post(f"{C}/parts/{PART}/watch", json=body)).json()


async def test_rewatching_counts_each_block_once(client):
    await signin(client)
    r = await blocks(client, list(range(0, 24)))  # the first 2 minutes
    assert r["watched_seconds"] == 120 and r["watched_map"]
    r = await blocks(client, list(range(0, 24)))  # the same 2 minutes again
    assert r["watched_seconds"] == 120
    r = await blocks(client, list(range(60, 72)))  # 5:00 to 6:00 after skipping ahead
    assert r["watched_seconds"] == 180
    r = await blocks(client, [-1, 500, 120])  # out-of-range blocks are ignored
    assert r["watched_seconds"] == 180
    part = (await client.get(f"{C}/parts/{PART}")).json()
    assert part["watched_seconds"] == 180 and part["watched_map"] == r["watched_map"]


async def test_last_block_is_shorter(client):
    await signin(client)
    r = await blocks(client, list(range(0, 121)), duration=603)  # 120 full blocks + one 3-second block
    assert r["watched_seconds"] == 603


async def test_covering_the_video_completes_it(client):
    await signin(client)
    r = await blocks(client, list(range(0, 108)))  # 540 s = 90%
    assert r["watched"] and r["completed"]


async def test_position_is_saved_for_resume(client):
    await signin(client)
    r = await blocks(client, [0, 1, 2], position=754)
    assert r["position_seconds"] == 600  # clamped to the video length
    r = await blocks(client, [], position=312)
    assert r["position_seconds"] == 312
    part = (await client.get(f"{C}/parts/{PART}")).json()
    assert part["position_seconds"] == 312 and part["position_at"]
    r = (await watch(client, C, PART, seconds=0, duration=600)).json()  # an old player sends no position
    assert r["position_seconds"] == 312


async def test_rewatching_never_changes_completion(client):
    await signin(client)
    r = await blocks(client, list(range(0, 120)))  # the whole video
    assert r["watched"] and r["completed"]
    before = (await client.get(f"{C}/progress")).json()
    r = await blocks(client, [0, 1, 2], position=15)  # revision: a few blocks from the start again
    assert r["watched"] and r["completed"] and r["watched_seconds"] == 600 and r["position_seconds"] == 15
    r = (await watch(client, C, PART, seconds=10, duration=600)).json()  # even an old-style small report
    assert r["watched"] and r["completed"] and r["watched_seconds"] == 600
    after = (await client.get(f"{C}/progress")).json()
    assert after["percent"] == before["percent"] and after["completed_slugs"] == before["completed_slugs"]
    part = (await client.get(f"{C}/parts/{PART}")).json()
    assert part["watched"] and part["completed"]


async def test_old_count_is_kept_when_blocks_start(client):
    await signin(client)
    await watch(client, C, PART, seconds=300, duration=600)  # counted by an older player
    r = await blocks(client, [0, 1])
    assert r["watched_seconds"] == 300  # never goes backwards


async def test_percent_blends_minutes_watched_and_quizzes_passed(client):
    await add_quiz()
    await signin(client)
    base = (await client.get(f"{C}/progress")).json()
    assert base["percent"] == 0 and base["quizzes_total"] >= 1
    await watch(client, C, PART, seconds=300, duration=600)  # half of one of two equal-length parts
    p = (await client.get(f"{C}/progress")).json()
    assert p["minutes_total"] == 20 and p["minutes_watched"] == 5
    assert 0 < p["percent"] < 30  # a quarter of the watch half, no quiz yet
    await watch(client, C, PART)
    qid = (await client.get(f"{C}/quizzes/{PART}")).json()["questions"][0]["id"]
    await client.post(f"{C}/quizzes/{PART}/attempts", json={"answers": {str(qid): 1}})
    p = (await client.get(f"{C}/progress")).json()
    assert p["completed"] == 1 and p["quizzes_passed"] == 1 and p["minutes_watched"] == 10
