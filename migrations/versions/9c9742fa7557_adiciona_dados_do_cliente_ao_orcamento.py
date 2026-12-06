"""Torna o orçamento independente do cadastro de clientes."""

from alembic import op
import sqlalchemy as sa


revision = "9c9742fa7557"
down_revision = "3a469ae7a22f"
branch_labels = None
depends_on = None


def upgrade():

    # Adicionar dados próprios do orçamento

    op.add_column(
        "orcamentos",
        sa.Column("cliente_nome", sa.String(150), nullable=True)
    )

    op.add_column(
        "orcamentos",
        sa.Column("cliente_cnpj_cpf", sa.String(20), nullable=True)
    )

    op.add_column(
        "orcamentos",
        sa.Column("cliente_contato", sa.String(30), nullable=True)
    )

    op.add_column(
        "orcamentos",
        sa.Column("cliente_endereco", sa.String(255), nullable=True)
    )

    # Preservar os dados dos orçamentos antigos

    op.execute("""
        UPDATE orcamentos AS o
        SET
            cliente_nome = c.nome,
            cliente_cnpj_cpf = c.cpf_cnpj,
            cliente_contato = c.telefone,
            cliente_endereco = c.endereco
        FROM clientes AS c
        WHERE o.cliente_id = c.id
          AND o.empresa_id = c.empresa_id
    """)

    # Verificar se todos os orçamentos possuem nome

    conexao = op.get_bind()

    pendentes = conexao.execute(sa.text("""
        SELECT COUNT(*)
        FROM orcamentos
        WHERE cliente_nome IS NULL
           OR TRIM(cliente_nome) = ''
    """)).scalar()

    if pendentes:
        raise RuntimeError(
            "Existem orçamentos antigos sem nome de cliente. "
            "Corrija esses registros antes de continuar."
        )

    # Tornar o nome obrigatório

    op.alter_column(
        "orcamentos",
        "cliente_nome",
        existing_type=sa.String(150),
        nullable=False
    )

    # Remover definitivamente o vínculo com clientes

    op.drop_column("orcamentos", "cliente_id")


def downgrade():

    raise RuntimeError(
        "Esta migration não possui reversão automática, "
        "pois o vínculo original com clientes foi removido."
    )