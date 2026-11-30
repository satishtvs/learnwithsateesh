"""The "Helpful" heart on a part. Anyone can see the count; signed-in students can add or remove their own like."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.analytics import record_event
from app.db import get_async_session
from app.models import Course, Part, PartLike, User
from app.users import current_learner, optional_user

router = APIRouter(prefix="/parts", tags=["likes"])


class LikeOut(BaseModel):
    count: int
    liked: bool = False  # for the signed-in user; always False for visitors


async def like_counts(session: AsyncSession, part_ids: list[int]) -> dict[int, int]:
    if not part_ids:
        return {}
    q = select(PartLike.part_id, func.count()).where(PartLike.part_id.in_(part_ids)).group_by(PartLike.part_id)
    return dict((await session.execute(q)).all())


async def _visible_part(session: AsyncSession, part_id: int) -> Part:
    part = (
        await session.execute(
            select(Part).join(Course, Course.id == Part.course_id)
            .where(Part.id == part_id, Part.published.is_(True), Course.published.is_(True))
        )
    ).scalar_one_or_none()
    if part is None:
        raise HTTPException(404, "Part not found")
    return part


async def like_state(session: AsyncSession, part_id: int, user: User | None) -> LikeOut:
    count = (await like_counts(session, [part_id])).get(part_id, 0)
    liked = user is not None and await session.get(PartLike, (user.id, part_id)) is not None
    return LikeOut(count=count, liked=liked)


@router.get("/{part_id}/likes", response_model=LikeOut)
async def get_likes(
    part_id: int, session: AsyncSession = Depends(get_async_session), user: User | None = Depends(optional_user)
):
    await _visible_part(session, part_id)
    return await like_state(session, part_id, user)


@router.post("/{part_id}/like", response_model=LikeOut)
async def like(part_id: int, session: AsyncSession = Depends(get_async_session), user: User = Depends(current_learner)):
    part = await _visible_part(session, part_id)
    if await session.get(PartLike, (user.id, part_id)) is None:
        session.add(PartLike(user_id=user.id, part_id=part_id))
        try:
            await session.commit()
        except IntegrityError:  # a double click raced itself: the like exists, which is what was asked
            await session.rollback()
        else:
            await record_event(session, "like", user=user, part=part)
    return await like_state(session, part_id, user)


@router.delete("/{part_id}/like", response_model=LikeOut)
async def unlike(part_id: int, session: AsyncSession = Depends(get_async_session), user: User = Depends(current_learner)):
    await _visible_part(session, part_id)
    await session.execute(delete(PartLike).where(PartLike.user_id == user.id, PartLike.part_id == part_id))
    await session.commit()
    return await like_state(session, part_id, user)
