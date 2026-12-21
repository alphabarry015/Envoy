"""templates: optional React Email TSX source

Revision ID: 0025_template_react_source
Revises: 0024_access_expiry
Create Date: 2026-12-20

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0025_template_react_source"
down_revision: Union[str, Sequence[str], None] = "0024_access_expiry"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "templates",
        sa.Column("react_source", sa.Text(), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_column("templates", "react_source")