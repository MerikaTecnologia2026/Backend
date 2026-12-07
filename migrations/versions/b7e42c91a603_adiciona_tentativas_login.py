"""adiciona tabela de tentativas de login"""

from alembic import op
import sqlalchemy as sa


revision = "b7e42c91a603"
down_revision = "9c9742fa7557"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "tentativas_login",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(150), nullable=False),
        sa.Column("tentativas", sa.Integer(), nullable=False),
        sa.Column("ultima_tentativa", sa.DateTime(), nullable=True),
        sa.Column("bloqueado_ate", sa.DateTime(), nullable=True),
        sa.Column("criado_em", sa.DateTime(), nullable=True),
        sa.Column("atualizado_em", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id")
    )

    op.create_index(
        "ix_tentativas_login_email",
        "tentativas_login",
        ["email"],
        unique=True
    )


def downgrade():
    op.drop_index(
        "ix_tentativas_login_email",
        table_name="tentativas_login"
    )

    op.drop_table("tentativas_login")