"""Persist the workspace collection schedule and last batch."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade():
    timestamp = sa.DateTime(timezone=True)
    schedule = op.create_table(
        "collection_schedule",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=False),
        sa.CheckConstraint("id = 1"),
        sa.Column("settings", JSONB, nullable=False),
        sa.Column("next_run", timestamp),
        sa.Column("batch", sa.Integer, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("trigger", sa.Text),
        sa.Column("started_at", timestamp),
        sa.Column("finished_at", timestamp),
        sa.Column("result", JSONB),
    )
    now = datetime.now(UTC).astimezone(ZoneInfo("Asia/Tokyo"))
    slot = now.replace(hour=22, minute=40, second=0, microsecond=0)
    slot += timedelta(days=(-now.weekday()) % 7)
    if slot <= now:
        slot += timedelta(weeks=1)
    op.get_bind().execute(
        schedule.insert().values(
            id=1,
            settings={"cadence": "weekly", "weekday": 0, "clock": "22:40"},
            next_run=slot,
            batch=0,
            status="idle",
        )
    )


def downgrade():
    op.drop_table("collection_schedule")
