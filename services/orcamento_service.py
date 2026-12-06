from decimal import Decimal, InvalidOperation

from exceptions.api_exception import BadRequest, NotFound
from models.orcamento import Orcamento
from extensions import db
from models.item_orcamento import ItemOrcamento


class OrcamentoService:

    @staticmethod
    def validar_status(status):
        permitidos = {"RASCUNHO", "ENVIADO", "APROVADO", "RECUSADO", "CANCELADO"}
        if not isinstance(status, str) or status not in permitidos:
            raise BadRequest("Status inválido")
        return status

    @staticmethod
    def validar_valor(valor, campo):
        try:
            valor = Decimal(str(valor))
        except (InvalidOperation, ValueError, TypeError):
            raise BadRequest(f"{campo} inválido")

        if not valor.is_finite():
            raise BadRequest(f"{campo} inválido")

        if valor < 0:
            raise BadRequest(f"{campo} não pode ser negativo")

        if valor > Decimal("99999999.99"):
            raise BadRequest(f"{campo} excede o valor permitido")

        if valor != valor.quantize(Decimal("0.01")):
            raise BadRequest(
                f"{campo} deve ter até duas casas decimais"
            )

        return valor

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

    # CADASTRAR ORÇAMENTO

    @staticmethod
    def registrar(dados, empresa_id):

        cliente_nome = OrcamentoService.validar_texto(
            dados.get("cliente_nome"),
            "Nome do cliente",
            150
        )

        if not cliente_nome:
            raise BadRequest("Informe o nome do cliente")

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

        frete = OrcamentoService.validar_valor(
            dados.get("frete", 0),
            "Frete"
        )

        desconto = OrcamentoService.validar_valor(
            dados.get("desconto", 0),
            "Desconto"
        )

        subtotal = Decimal("0.00")
        total = subtotal - desconto + frete

        if total < 0:
            raise BadRequest(
                "Desconto não pode gerar um total negativo"
            )

        orcamento = Orcamento(
            empresa_id=empresa_id,
            cliente_nome=cliente_nome,
            cliente_cnpj_cpf=cliente_cnpj_cpf,
            cliente_contato=cliente_contato,
            cliente_endereco=cliente_endereco,
            frete=frete,
            desconto=desconto,
            subtotal=subtotal,
            total=total,
            status=OrcamentoService.validar_status(dados.get("status", "RASCUNHO")),
            observacao=dados.get("observacao")
        )

        db.session.add(orcamento)
        db.session.commit()

        return orcamento

    # LISTAR ORÇAMENTOS

    @staticmethod
    def listar(empresa_id):

        return Orcamento.query.filter_by(
            empresa_id=empresa_id,
            deletado_em=None
        ).order_by(
            Orcamento.id.desc()
        ).all()

    # BUSCAR ORÇAMENTO

    @staticmethod
    def buscar_por_id(orcamento_id, empresa_id):

        orcamento = Orcamento.query.filter_by(
            id=orcamento_id,
            empresa_id=empresa_id,
            deletado_em=None
        ).first()

        if not orcamento:
            raise NotFound("Orçamento não encontrado")

        return orcamento

    # ATUALIZAR ORÇAMENTO

    @staticmethod
    def atualizar(orcamento_id, dados, empresa_id):

        orcamento = OrcamentoService.buscar_por_id(
            orcamento_id,
            empresa_id
        )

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

        if not cliente_nome:
            raise BadRequest("Informe o nome do cliente")

        frete = orcamento.frete or Decimal("0.00")
        desconto = orcamento.desconto or Decimal("0.00")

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

        if subtotal > Decimal("99999999.99"):
            raise BadRequest("Subtotal excede o valor permitido")

        if total > Decimal("99999999.99"):
            raise BadRequest("Total excede o valor permitido")

        for campo, valor in valores_cliente.items():
            setattr(orcamento, campo, valor)

        orcamento.frete = frete
        orcamento.desconto = desconto
        orcamento.subtotal = subtotal
        orcamento.total = total

        if "status" in dados:
            orcamento.status = OrcamentoService.validar_status(dados["status"])

        if "observacao" in dados:
            orcamento.observacao = dados["observacao"]

        db.session.commit()

        return orcamento

        # ======================================================
    # ATUALIZAR ORÇAMENTO COMPLETO
    # ======================================================

    @staticmethod
    def atualizar_completo(orcamento_id, dados, empresa_id):

        try:

            orcamento = OrcamentoService.buscar_por_id(
                orcamento_id,
                empresa_id
            )

            if not isinstance(dados, dict):
                raise BadRequest("Dados inválidos")

            cliente_nome = OrcamentoService.validar_texto(
                dados.get("cliente_nome"),
                "Nome do cliente",
                150
            )

            if not cliente_nome:
                raise BadRequest("Informe o nome do cliente")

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

            frete = OrcamentoService.validar_valor(
                dados.get("frete", 0),
                "Frete"
            )

            desconto = OrcamentoService.validar_valor(
                dados.get(
                    "desconto",
                    orcamento.desconto or 0
                ),
                "Desconto"
            )

            observacao = dados.get("observacao")

            if observacao is not None and not isinstance(
                observacao, str
            ):
                raise BadRequest("Observação inválida")

            itens = dados.get("itens")

            if not isinstance(itens, list) or not itens:
                raise BadRequest(
                    "Adicione pelo menos um item ao orçamento"
                )

            itens_existentes = {
                item.id: item
                for item in orcamento.itens
            }

            ids_recebidos = set()
            subtotal = Decimal("0.00")

            # VALIDAR ITENS

            for dados_item in itens:

                if not isinstance(dados_item, dict):
                    raise BadRequest("Item inválido")

                item_id = dados_item.get("id")

                descricao = dados_item.get("descricao")

                if (
                    not isinstance(descricao, str)
                    or not descricao.strip()
                ):
                    raise BadRequest("Descrição é obrigatória")

                descricao = descricao.strip()

                quantidade = dados_item.get("quantidade")

                if (
                    type(quantidade) is not int
                    or quantidade < 1
                ):
                    raise BadRequest("Quantidade inválida")

                preco_unitario = OrcamentoService.validar_valor(
                    dados_item.get("preco_unitario"),
                    "Preço unitário"
                )

                valor_total = quantidade * preco_unitario

                if valor_total > Decimal("99999999.99"):
                    raise BadRequest(
                        "Valor do item excede o limite permitido"
                    )

                # ATUALIZAR ITEM EXISTENTE

                if item_id is not None:

                    if (
                        type(item_id) is not int
                        or item_id not in itens_existentes
                        or item_id in ids_recebidos
                    ):
                        raise BadRequest("Item do orçamento inválido")

                    item = itens_existentes[item_id]

                    ids_recebidos.add(item_id)

                # ADICIONAR NOVO ITEM

                else:

                    item = ItemOrcamento(
                        orcamento_id=orcamento.id
                    )

                    db.session.add(item)

                item.descricao = descricao
                item.quantidade = quantidade
                item.preco_unitario = preco_unitario
                item.valor_total = valor_total

                # Preserva o vínculo de produtos existentes.
                # Novos itens podem ser registrados manualmente.

                subtotal += valor_total

            # EXCLUIR ITENS REMOVIDOS DO FORMULÁRIO

            for item_id, item in itens_existentes.items():

                if item_id not in ids_recebidos:
                    db.session.delete(item)

            # RECALCULAR TOTAL

            total = subtotal - desconto + frete

            if total < 0:
                raise BadRequest(
                    "Desconto não pode gerar um total negativo"
                )

            if subtotal > Decimal("99999999.99"):
                raise BadRequest(
                    "Subtotal excede o valor permitido"
                )

            if total > Decimal("99999999.99"):
                raise BadRequest(
                    "Total excede o valor permitido"
                )

            # ATUALIZAR DADOS DO ORÇAMENTO

            orcamento.cliente_nome = cliente_nome
            orcamento.cliente_cnpj_cpf = cliente_cnpj_cpf
            orcamento.cliente_contato = cliente_contato
            orcamento.cliente_endereco = cliente_endereco

            orcamento.observacao = observacao

            orcamento.frete = frete
            orcamento.desconto = desconto
            orcamento.subtotal = subtotal
            orcamento.total = total

            db.session.commit()

            return orcamento

        except Exception:

            db.session.rollback()

            raise

    # RECALCULAR ORÇAMENTO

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

        desconto = orcamento.desconto or Decimal("0.00")
        frete = orcamento.frete or Decimal("0.00")

        total = subtotal - desconto + frete

        if total < 0:
            raise BadRequest(
                "Desconto não pode gerar um total negativo"
            )

        if subtotal > Decimal("99999999.99"):
            raise BadRequest("Subtotal excede o valor permitido")

        if total > Decimal("99999999.99"):
            raise BadRequest("Total excede o valor permitido")

        orcamento.subtotal = subtotal
        orcamento.total = total

        db.session.commit()

        return orcamento

    # EXCLUIR ORÇAMENTO

    @staticmethod
    def excluir(orcamento_id, empresa_id):

        orcamento = OrcamentoService.buscar_por_id(
            orcamento_id,
            empresa_id
        )

        orcamento.deletado_em = db.func.now()

        db.session.commit()

        return orcamento