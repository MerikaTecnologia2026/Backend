
"""altera logo da empresa para bytea

Revision ID: 67de2e3ddc54
Revises: e9a64b13c825
Create Date: 2026-12-11 23:41:59.193835
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '67de2e3ddc54'
down_revision = 'e9a64b13c825'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()

    data_type = bind.execute(sa.text("""
        SELECT data_type
        FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'empresas'
          AND column_name = 'logo'
    """)).scalar()

    if data_type == "bytea":
        # A coluna já está correta. Não altera os dados.
        return

    if data_type == "character varying":
        quantidade = bind.execute(sa.text("""
            SELECT COUNT(*)
            FROM empresas
            WHERE logo IS NOT NULL
        """)).scalar()

        if quantidade:
            raise RuntimeError(
                "A coluna empresas.logo contém dados. "
                "Faça um backup antes de alterar o tipo."
            )

        op.alter_column(
            "empresas",
            "logo",
            existing_type=sa.String(length=255),
            type_=sa.LargeBinary(),
            existing_nullable=True,
            postgresql_using="NULL",
        )
        return

    raise RuntimeError(
        f"Tipo inesperado para empresas.logo: {data_type}"
    )


def downgrade():
    raise RuntimeError(
        "Migração irreversível: não é seguro converter BYTEA "
        "de volta para VARCHAR sem risco de perder as imagens."
    )
