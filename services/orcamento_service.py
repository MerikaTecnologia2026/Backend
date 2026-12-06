from decimal import Decimal, InvalidOperation

from exceptions.api_exception import BadRequest, NotFound

from models.orcamento import Orcamento
from models.cliente import Cliente

from extensions import db


class OrcamentoService:

    # ==========================================================
    # VALIDAR VALORES MONETÁRIOS
    # ==========================================================

    @staticmethod
    def validar_valor(valor, campo):

        try:
            valor = Decimal(str(valor))

        except (InvalidOperation, ValueError, TypeError):
            raise BadRequest(f"{campo} inválido")

        if not valor.is_finite():
            raise BadRequest(f"{campo} inválido")

        if valor < 0:
            raise BadRequest(
                f"{campo} não pode ser negativo"
            )

        if valor > Decimal("99999999.99"):
            raise BadRequest(
                f"{campo} excede o valor permitido"
            )

        if valor != valor.quantize(Decimal("0.01")):
            raise BadRequest(
                f"{campo} deve ter até duas casas decimais"
            )

        return valor

    # ==========================================================
    # VALIDAR DADOS MANUAIS DO CLIENTE
    # ==========================================================

    @staticmethod
    def validar_texto(valor, campo, limite):

        if valor is None:
            return None

        if not isinstance(valor, str):
            raise BadRequest(f"{campo} inválido")

        valor = valor.strip()

        if len(valor) > limite:
            raise BadRequest(
                f"{campo} deve ter até {limite} caracteres"
            )

        return valor or None

    # ==========================================================
    # CADASTRAR ORÇAMENTO
    # ==========================================================

    @staticmethod
    def registrar(dados, empresa_id):

        cliente_id = dados.get("cliente_id") or None

        # Cliente cadastrado é opcional
        if cliente_id is not None:

            cliente = Cliente.query.filter_by(
                id=cliente_id,
                empresa_id=empresa_id
            ).first()

            if not cliente:
                raise NotFound("Cliente não encontrado")

        # Dados informados diretamente no orçamento
        cliente_nome = OrcamentoService.validar_texto(
            dados.get("cliente_nome"),
            "Nome do cliente",
            150
        )

        cliente_cnpj_cpf = OrcamentoService.validar_texto(
            dados.get("cliente_cnpj_cpf"),
            "CPF ou CNPJ",
            20
        )

        cliente_contato = OrcamentoService.validar_texto(
            dados.get("cliente_contato"),
            "Contato",
            30
        )

        cliente_endereco = OrcamentoService.validar_texto(
            dados.get("cliente_endereco"),
            "Endereço",
            255
        )

        # Exige apenas o nome quando não houver cliente cadastrado
        if cliente_id is None and not cliente_nome:
            raise BadRequest(
                "Informe o nome do cliente"
            )

        frete = OrcamentoService.validar_valor(
            dados.get("frete", 0),
            "Frete"
        )

        desconto = OrcamentoService.validar_valor(
            dados.get("desconto", 0),
            "Desconto"
        )

        # Um orçamento novo começa sem itens
        subtotal = Decimal("0.00")

        total = subtotal - desconto + frete

        if total < 0:
            raise BadRequest(
                "Desconto não pode gerar um total negativo"
            )

        orcamento = Orcamento(
            empresa_id=empresa_id,

            # Cliente cadastrado opcional
            cliente_id=cliente_id,

            # Dados manuais do cliente
            cliente_nome=cliente_nome,
            cliente_cnpj_cpf=cliente_cnpj_cpf,
            cliente_contato=cliente_contato,
            cliente_endereco=cliente_endereco,

            frete=frete,
            desconto=desconto,
            subtotal=subtotal,
            total=total,

            status=dados.get(
                "status",
                "RASCUNHO"
            ),

            observacao=dados.get("observacao")
        )

        db.session.add(orcamento)
        db.session.commit()

        return orcamento

    # ==========================================================
    # LISTAR ORÇAMENTOS
    # ==========================================================

    @staticmethod
    def listar(empresa_id):

        orcamentos = Orcamento.query.filter_by(
            empresa_id=empresa_id,
            deletado_em=None
        ).order_by(
            Orcamento.id.desc()
        ).all()

        return orcamentos

    # ==========================================================
    # BUSCAR ORÇAMENTO POR ID
    # ==========================================================

    @staticmethod
    def buscar_por_id(orcamento_id, empresa_id):

        orcamento = Orcamento.query.filter_by(
            id=orcamento_id,
            empresa_id=empresa_id,
            deletado_em=None
        ).first()

        if not orcamento:
            raise NotFound(
                "Orçamento não encontrado"
            )

        return orcamento

    # ==========================================================
    # ATUALIZAR ORÇAMENTO
    # ==========================================================

    @staticmethod
    def atualizar(orcamento_id, dados, empresa_id):

        orcamento = OrcamentoService.buscar_por_id(
            orcamento_id,
            empresa_id
        )

        cliente_id = orcamento.cliente_id

        if "cliente_id" in dados:

            cliente_id = dados["cliente_id"] or None

            if cliente_id is not None:

                cliente = Cliente.query.filter_by(
                    id=cliente_id,
                    empresa_id=empresa_id
                ).first()

                if not cliente:
                    raise NotFound(
                        "Cliente não encontrado"
                    )

        # Atualizar os dados manuais do cliente
        campos_cliente = {
            "cliente_nome": ("Nome do cliente", 150),
            "cliente_cnpj_cpf": ("CPF ou CNPJ", 20),
            "cliente_contato": ("Contato", 30),
            "cliente_endereco": ("Endereço", 255)
        }

        valores_cliente = {}

        for campo, (descricao, limite) in campos_cliente.items():

            if campo in dados:

                valores_cliente[campo] = (
                    OrcamentoService.validar_texto(
                        dados[campo],
                        descricao,
                        limite
                    )
                )

        cliente_nome = valores_cliente.get(
            "cliente_nome",
            orcamento.cliente_nome
        )

        if cliente_id is None and not cliente_nome:
            raise BadRequest(
                "Informe o nome do cliente"
            )

        frete = orcamento.frete or Decimal("0.00")

        desconto = (
            orcamento.desconto or Decimal("0.00")
        )

        if "frete" in dados:

            frete = OrcamentoService.validar_valor(
                dados["frete"],
                "Frete"
            )

        if "desconto" in dados:

            desconto = OrcamentoService.validar_valor(
                dados["desconto"],
                "Desconto"
            )

        # Recalcular usando os itens atuais
        subtotal = sum(
            (
                item.valor_total or Decimal("0.00")
                for item in orcamento.itens
            ),
            Decimal("0.00")
        )

        total = subtotal - desconto + frete

        if total < 0:
            raise BadRequest(
                "Desconto não pode gerar um total negativo"
            )

        if total > Decimal("99999999.99"):
            raise BadRequest(
                "Total excede o valor permitido"
            )

        # Aplicar alterações após as validações
        orcamento.cliente_id = cliente_id

        for campo, valor in valores_cliente.items():
            setattr(orcamento, campo, valor)

        orcamento.frete = frete
        orcamento.desconto = desconto
        orcamento.subtotal = subtotal
        orcamento.total = total

        if "status" in dados:
            orcamento.status = dados["status"]

        if "observacao" in dados:
            orcamento.observacao = dados["observacao"]

        db.session.commit()

        return orcamento

    # ==========================================================
    # RECALCULAR ORÇAMENTO
    # ==========================================================

    @staticmethod
    def recalcular(orcamento_id, empresa_id):

        orcamento = OrcamentoService.buscar_por_id(
            orcamento_id,
            empresa_id
        )

        subtotal = sum(
            (
                item.valor_total or Decimal("0.00")
                for item in orcamento.itens
            ),
            Decimal("0.00")
        )

        desconto = (
            orcamento.desconto
            or Decimal("0.00")
        )

        frete = (
            orcamento.frete
            or Decimal("0.00")
        )

        total = subtotal - desconto + frete

        if total < 0:
            raise BadRequest(
                "Desconto não pode gerar um total negativo"
            )

        if total > Decimal("99999999.99"):
            raise BadRequest(
                "Total excede o valor permitido"
            )

        orcamento.subtotal = subtotal
        orcamento.total = total

        db.session.commit()

        return orcamento

    # ==========================================================
    # EXCLUIR ORÇAMENTO
    # ==========================================================

    @staticmethod
    def excluir(orcamento_id, empresa_id):

        orcamento = OrcamentoService.buscar_por_id(
            orcamento_id,
            empresa_id
        )

        orcamento.deletado_em = db.func.now()

        db.session.commit()

        return orcamento