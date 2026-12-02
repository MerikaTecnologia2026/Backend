
from datetime import datetime
from decimal import Decimal, InvalidOperation

from extensions import db
from models.produto import Produto

from exceptions.api_exception import (
    BadRequest,
    NotFound
)


class ProdutoService:

    # ======================================================
    # VALIDAÇÕES
    # ======================================================

    @staticmethod
    def validar_empresa(empresa_id):

        if not empresa_id:
            raise BadRequest(
                "Empresa não identificada."
            )

    @staticmethod
    def validar_dados(dados):

        if not isinstance(dados, dict):
            raise BadRequest(
                "Dados do cadastro inválidos."
            )

    @staticmethod
    def validar_nome(nome):

        if not isinstance(nome, str) or not nome.strip():
            raise BadRequest(
                "Nome é obrigatório."
            )

        nome = nome.strip()

        if len(nome) > 150:
            raise BadRequest(
                "O nome deve possuir até 150 caracteres."
            )

        return nome

    @staticmethod
    def validar_valor(valor):

        try:
            valor = Decimal(str(valor))

            if not valor.is_finite():
                raise ValueError()

            if valor < 0:
                raise BadRequest(
                    "O valor não pode ser negativo."
                )

            if valor > Decimal("99999999.99"):
                raise BadRequest(
                    "Valor acima do limite permitido."
                )

            if valor != valor.quantize(Decimal("0.01")):
                raise BadRequest(
                    "Informe um valor com até duas casas decimais."
                )

        except (InvalidOperation, ValueError, TypeError):
            raise BadRequest(
                "Valor unitário inválido."
            )

        return valor

    # ======================================================
    # CADASTRAR
    # ======================================================

    @staticmethod
    def registrar(dados, empresa_id):

        ProdutoService.validar_empresa(empresa_id)
        ProdutoService.validar_dados(dados)

        nome = ProdutoService.validar_nome(
            dados.get("nome")
        )

        valor_unitario = ProdutoService.validar_valor(
            dados.get("valor_unitario")
        )

        produto_existente = Produto.query.filter(
            Produto.empresa_id == empresa_id,
            db.func.lower(Produto.nome) == nome.lower(),
            Produto.deletado_em.is_(None)
        ).first()

        if produto_existente:
            raise BadRequest(
                "Já existe um cadastro com esse nome."
            )

        produto = Produto(
            empresa_id=empresa_id,
            nome=nome,
            valor_unitario=valor_unitario,
            ativo=True
        )

        try:

            db.session.add(produto)
            db.session.commit()

            return produto

        except Exception:

            db.session.rollback()

            raise BadRequest(
                "Não foi possível realizar o cadastro."
            )

    # ======================================================
    # LISTAR
    # ======================================================

    @staticmethod
    def listar(empresa_id):

        ProdutoService.validar_empresa(empresa_id)

        return Produto.query.filter_by(
            empresa_id=empresa_id,
            deletado_em=None
        ).order_by(
            Produto.nome.asc()
        ).all()

    # ======================================================
    # BUSCAR POR ID
    # ======================================================

    @staticmethod
    def buscar_por_id(produto_id, empresa_id):

        ProdutoService.validar_empresa(empresa_id)

        produto = Produto.query.filter_by(
            id=produto_id,
            empresa_id=empresa_id,
            deletado_em=None
        ).first()

        if not produto:
            raise NotFound(
                "Produto ou serviço não encontrado."
            )

        return produto

    # ======================================================
    # ATUALIZAR
    # ======================================================

    @staticmethod
    def atualizar(produto_id, dados, empresa_id):

        ProdutoService.validar_dados(dados)

        produto = ProdutoService.buscar_por_id(
            produto_id,
            empresa_id
        )

        try:

            if "nome" in dados:

                nome = ProdutoService.validar_nome(
                    dados["nome"]
                )

                produto_existente = Produto.query.filter(
                    Produto.id != produto_id,
                    Produto.empresa_id == empresa_id,
                    db.func.lower(Produto.nome) == nome.lower(),
                    Produto.deletado_em.is_(None)
                ).first()

                if produto_existente:
                    raise BadRequest(
                        "Já existe um cadastro com esse nome."
                    )

                produto.nome = nome

            if "valor_unitario" in dados:

                produto.valor_unitario = (
                    ProdutoService.validar_valor(
                        dados["valor_unitario"]
                    )
                )

            db.session.commit()

            return produto

        except BadRequest:

            db.session.rollback()
            raise

        except Exception:

            db.session.rollback()

            raise BadRequest(
                "Não foi possível atualizar o cadastro."
            )

    # ======================================================
    # DELETAR
    # ======================================================

    @staticmethod
    def deletar(produto_id, empresa_id):

        produto = ProdutoService.buscar_por_id(
            produto_id,
            empresa_id
        )

        try:

            produto.deletado_em = datetime.utcnow()
            produto.ativo = False

            db.session.commit()

            return True

        except Exception:

            db.session.rollback()

            raise BadRequest(
                "Não foi possível excluir o cadastro."
            )
