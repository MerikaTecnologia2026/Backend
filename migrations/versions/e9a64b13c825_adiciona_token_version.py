"""adiciona token_version ao usuario

Revision ID: e9a64b13c825
Revises: d8f53a02b714
"""

from alembic import op
import sqlalchemy as sa


revision = "e9a64b13c825"
down_revision = "d8f53a02b714"
branch_labels = None
depends_on = None


def upgrade():

    op.add_column(
        "usuarios",
        sa.Column(
            "token_version",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False
        )
    )


def downgrade():

    op.drop_column(
        "usuarios",
        "token_version"
    )