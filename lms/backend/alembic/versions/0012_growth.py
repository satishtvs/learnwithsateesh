"""growth release: part likes, first-party page events, cached YouTube stats, free first part per course

Additive and idempotent: it only creates tables that do not exist yet, and it only switches the free-preview
flag ON for the first part of a course that has no free-preview part at all (the instructor can still switch any
part's flag in the admin area; nothing is ever switched off here).

Revision ID: 0012
Revises: 0011
Create Date: 2026-11-30 12:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def _tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    have = _tables()
    if "part_likes" not in have:
        op.create_table(
            "part_likes",
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("user.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("part_id", sa.Integer(), sa.ForeignKey("part.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_part_likes_part_id", "part_likes", ["part_id"])
    if "page_events" not in have:
        op.create_table(
            "page_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("ts", sa.DateTime(timezone=True), nullable=False),
            sa.Column("type", sa.String(20), nullable=False),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("user.id", ondelete="SET NULL"), nullable=True),
            sa.Column("part_id", sa.Integer(), sa.ForeignKey("part.id", ondelete="SET NULL"), nullable=True),
            sa.Column("course_id", sa.Integer(), sa.ForeignKey("course.id", ondelete="SET NULL"), nullable=True),
            sa.Column("source", sa.String(32), nullable=True),
            sa.Column("visitor_id", sa.String(40), nullable=True),
            sa.Column("referrer_host", sa.String(100), nullable=True),
            sa.Column("device", sa.String(10), nullable=True),
        )
        op.create_index("ix_page_events_ts", "page_events", ["ts"])
        op.create_index("ix_page_events_type", "page_events", ["type"])
        op.create_index("ix_page_events_part_id", "page_events", ["part_id"])
    if "video_stats" not in have:
        op.create_table(
            "video_stats",
            sa.Column("youtube_id", sa.String(11), primary_key=True),
            sa.Column("views", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("likes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("comments", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        )
    if "channel_stats" not in have:
        op.create_table(
            "channel_stats",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("channel_id", sa.String(40), nullable=False, server_default=""),
            sa.Column("title", sa.String(200), nullable=False, server_default=""),
            sa.Column("subscribers", sa.Integer(), nullable=True),
            sa.Column("views", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("videos", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        )

    # Data step: part 1 of every course is a free preview (unless the course already has one).
    # "Part 1" = watching order: parts outside a unit first, then unit by unit (same order as the site).
    bind = op.get_bind()
    meta = sa.MetaData()
    course = sa.Table("course", meta, autoload_with=bind)
    unit = sa.Table("unit", meta, autoload_with=bind)
    part = sa.Table("part", meta, autoload_with=bind)
    for (course_id,) in bind.execute(sa.select(course.c.id)).all():
        already = bind.execute(
            sa.select(sa.func.count()).select_from(part).where(
                part.c.course_id == course_id, part.c.published.is_(True), part.c.is_preview.is_(True)
            )
        ).scalar_one()
        if already:
            continue
        first = bind.execute(
            sa.select(part.c.id)
            .select_from(part.outerjoin(unit, unit.c.id == part.c.unit_id))
            .where(part.c.course_id == course_id, part.c.published.is_(True))
            .order_by(
                sa.case((part.c.unit_id.is_(None), 0), else_=1),
                sa.func.coalesce(unit.c.position, 0),
                part.c.position,
                part.c.id,
            )
            .limit(1)
        ).scalar_one_or_none()
        if first is not None:
            bind.execute(part.update().where(part.c.id == first).values(is_preview=True))


def downgrade() -> None:
    # The free-preview flags are left as they are: they are content the instructor may have edited since.
    for name in ("channel_stats", "video_stats", "page_events", "part_likes"):
        if name in _tables():
            op.drop_table(name)
