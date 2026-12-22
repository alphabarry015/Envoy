"""idempotent sends, template logs and template versions

Revision ID: 0026_idempotency_template_versions
Revises: 0025_template_react_source
Create Date: 2026-12-22

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op

from app.schema_0026 import (
    SCHEMA_0026_DOWNGRADE_STATEMENTS,
    SCHEMA_0026_STATEMENTS,
)

revision: str = "0026_idempotency_template_versions"
down_revision: Union[str, Sequence[str], None] = "0025_template_react_source"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for statement in SCHEMA_0026_STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    for statement in SCHEMA_0026_DOWNGRADE_STATEMENTS:
        op.execute(statement)
