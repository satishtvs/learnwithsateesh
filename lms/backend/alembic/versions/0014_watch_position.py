"""watch position and coverage: resume a video where the learner left it; count each part of the video once

position_seconds/position_at: where the learner last was in the video (resume).
watched_map: base64 bitmap of the 5-second blocks the learner has played (watched % without double counting).
Adds nullable/defaulted columns only.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-02 10:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("part_progress", sa.Column("position_seconds", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("part_progress", sa.Column("position_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("part_progress", sa.Column("watched_map", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("part_progress", "watched_map")
    op.drop_column("part_progress", "position_at")
    op.drop_column("part_progress", "position_seconds")
