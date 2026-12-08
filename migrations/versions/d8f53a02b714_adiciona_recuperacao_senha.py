"""adiciona tabela de recuperacao de senha"""

from alembic import op
import sqlalchemy as sa


revision = "d8f53a02b714"
down_revision = "b7e42c91a603"
branch_labels = None
depends_on = None


def upgrade():

    op.create_table(
        "recuperacoes_senha",

        sa.Column("id", sa.Integer(), nullable=False),

        sa.Column("usuario_id", sa.Integer(), nullable=False),

        sa.Column("codigo_hash", sa.String(255), nullable=False),

        sa.Column("tentativas", sa.Integer(), nullable=False),

        sa.Column("expira_em", sa.DateTime(), nullable=False),

        sa.Column("utilizado", sa.Boolean(), nullable=False),

        sa.Column("criado_em", sa.DateTime(), nullable=False),

        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuarios.id"]
        ),

        sa.PrimaryKeyConstraint("id")
    )

    op.create_index(
        "ix_recuperacoes_senha_usuario_id",
        "recuperacoes_senha",
        ["usuario_id"],
        unique=False
    )


def downgrade():

    op.drop_index(
        "ix_recuperacoes_senha_usuario_id",
        table_name="recuperacoes_senha"
    )

    op.drop_table("recuperacoes_senha")