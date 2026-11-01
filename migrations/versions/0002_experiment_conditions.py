"""experiment kinds and observation conditions (Domains H and V)

Observations from the lab controller and from experiments record the conditions they were
measured under (factor values, plate well), the replicate and who entered them.

Revision ID: 0002_experiment_conditions
Revises: 0001_initial
Create Date: 2026-11-01 12:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_experiment_conditions"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("experiments", schema=None) as batch_op:
        batch_op.add_column(sa.Column("kind", sa.String(length=40), nullable=False, server_default="experiment"))
    with op.batch_alter_table("observations", schema=None) as batch_op:
        batch_op.add_column(sa.Column("conditions", sa.JSON(), nullable=False, server_default="{}"))
        batch_op.add_column(sa.Column("replicate", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("recorded_by", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("notes", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("observations", schema=None) as batch_op:
        batch_op.drop_column("notes")
        batch_op.drop_column("recorded_by")
        batch_op.drop_column("replicate")
        batch_op.drop_column("conditions")
    with op.batch_alter_table("experiments", schema=None) as batch_op:
        batch_op.drop_column("kind")
