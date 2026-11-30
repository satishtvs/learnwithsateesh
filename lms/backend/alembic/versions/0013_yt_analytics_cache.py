"""cache for the YouTube Analytics panel

Additive: one new table, created only if it does not exist yet.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-01 12:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "yt_analytics_cache" in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "yt_analytics_cache",
        sa.Column("report", sa.String(30), primary_key=True),
        sa.Column("range_days", sa.Integer(), primary_key=True),
        sa.Column("end_date", sa.String(10), primary_key=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    if "yt_analytics_cache" in sa.inspect(op.get_bind()).get_table_names():
        op.drop_table("yt_analytics_cache")
