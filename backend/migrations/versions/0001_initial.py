"""Initial schema: app_meta, settings; create the installation's instance_id.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.core.ids import new_id

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    app_meta = op.create_table(
        "app_meta",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
    )
    op.create_table(
        "settings",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("value_json", sa.Text(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
    )
    # instance_id identifies this DPRS installation to other systems (ADR-21).
    # Generated once, here, so it never changes across restarts.
    op.bulk_insert(app_meta, [{"key": "instance_id", "value": new_id()}])


def downgrade() -> None:
    op.drop_table("settings")
    op.drop_table("app_meta")
