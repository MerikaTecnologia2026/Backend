
from io import BytesIO
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_RIGHT, TA_CENTER
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image
)

from models.orcamento import Orcamento
from exceptions.api_exception import NotFound


class OrcamentoPDFService:

    @staticmethod
    def gerar(orcamento_id, empresa_id):

        orcamento = Orcamento.query.filter_by(
            id=orcamento_id,
            empresa_id=empresa_id,
            deletado_em=None
        ).first()

        if not orcamento:
            raise NotFound("Orçamento não encontrado")

        empresa = orcamento.empresa
        buffer = BytesIO()

        azul = colors.HexColor("#142B45")
        cinza = colors.HexColor("#F1F4F7")
        texto = colors.HexColor("#334155")
        branco = colors.white

        documento = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=45
        )

        elementos = []
        largura_util = documento.width - 12

        def formatar_documento(valor):
            n = re.sub(r"\D", "", str(valor or ""))
            if len(n) == 14:
                return f"{n[:2]}.{n[2:5]}.{n[5:8]}/{n[8:12]}-{n[12:]}"
            if len(n) == 11:
                return f"{n[:3]}.{n[3:6]}.{n[6:9]}-{n[9:]}"
            return valor or "—"

        def formatar_telefone(valor):
            n = re.sub(r"\D", "", str(valor or ""))
            if len(n) in (10, 11):
                return f"({n[:2]}) {n[2:-4]}-{n[-4:]}"
            return valor or "—"

        def formatar_cep(valor):
            n = re.sub(r"\D", "", str(valor or ""))
            return f"{n[:5]}-{n[5:]}" if len(n) == 8 else (valor or "—")

        def moeda(valor):
            valor = valor or 0
            formatado = f"{valor:,.2f}"
            formatado = formatado.replace(
                ",", "X"
            ).replace(".", ",").replace("X", ".")

            return f"R$ {formatado}"

        def paragrafo(
            valor,
            tamanho=10,
            negrito=False,
            cor=texto,
            alinhamento=0
        ):
            estilo = ParagraphStyle(
                "Personalizado",
                fontName=(
                    "Helvetica-Bold"
                    if negrito
                    else "Helvetica"
                ),
                fontSize=tamanho,
                leading=tamanho + 4,
                textColor=cor,
                alignment=alinhamento
            )

            return Paragraph(
                escape(str(valor if valor is not None and valor != "" else "—")).replace("\n", "<br/>"),
                estilo
            )

        # ======================================
        # LOGOTIPO
        # ======================================

        iniciais = "".join(
            palavra[0].upper()
            for palavra in empresa.nome.split()[:2]
        )

        logo = Table(
            [[paragrafo(iniciais, 22, True, branco, TA_CENTER)]],
            colWidths=[55],
            rowHeights=[55]
        )

        logo.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), azul),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0)
        ]))

        if empresa.logo:
            try:
                imagem = BytesIO(bytes(empresa.logo))
                leitor = ImageReader(imagem)
                largura, altura = leitor.getSize()

                escala = min(
                    55 / largura,
                    55 / altura
                )

                imagem.seek(0)

                logo = Image(
                    imagem,
                    width=largura * escala,
                    height=altura * escala
                )

            except Exception:
                # Usa as iniciais se a imagem for inválida.
                pass

        # ======================================
        # DADOS DA EMPRESA
        # ======================================

        cidade_estado = " - ".join(
            str(v).strip() for v in (empresa.cidade, empresa.estado) if v
        )
        dados_empresa = [
            paragrafo(empresa.nome, 17, True, azul),
            Spacer(1, 3),
            paragrafo(f"CNPJ: {formatar_documento(empresa.cnpj)}", 9),
            Spacer(1, 4),
        ]
        if empresa.endereco:
            dados_empresa.append(paragrafo(empresa.endereco, 9))
        if cidade_estado:
            dados_empresa.append(paragrafo(cidade_estado, 9))
        if empresa.cep:
            dados_empresa.append(paragrafo(f"CEP: {formatar_cep(empresa.cep)}", 9))
        if empresa.telefone or empresa.email:
            dados_empresa.append(Spacer(1, 4))
        if empresa.telefone:
            dados_empresa.append(paragrafo(f"Telefone: {formatar_telefone(empresa.telefone)}", 9))
        if empresa.email:
            dados_empresa.append(paragrafo(empresa.email, 9))

        emissao = (
            orcamento.criado_em.strftime("%d/%m/%Y")
            if orcamento.criado_em
            else "—"
        )

        identificacao = [
            paragrafo(f"Orçamento nº {orcamento.id:04d}", 10, True, azul, TA_RIGHT),
            paragrafo(emissao, 9, alinhamento=TA_RIGHT)
        ]

        cabecalho = Table(
            [[logo, dados_empresa, identificacao]],
            colWidths=[68, largura_util - 199, 131]
        )

        cabecalho.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (2, 0), (2, 0), 0),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 12)
        ]))

        elementos.append(cabecalho)
        elementos.append(Spacer(1, 18))

        # ======================================
        # DADOS DO CLIENTE
        # ======================================

        def campo(rotulo, valor):
            return [
                paragrafo(rotulo, 8, True),
                paragrafo(valor, 10)
            ]

        campos_cliente = [campo("Cliente", orcamento.cliente_nome)]
        for rotulo, valor, formatador in [
            ("CNPJ / CPF", orcamento.cliente_cnpj_cpf, formatar_documento),
            ("Endereço", orcamento.cliente_endereco, lambda v: v),
            ("Contato", orcamento.cliente_contato, formatar_telefone),
        ]:
            if valor and str(valor).strip():
                campos_cliente.append(campo(rotulo, formatador(valor)))

        linhas_cliente = [[paragrafo("Dados do cliente", 11, True, azul), ""]]
        for i in range(0, len(campos_cliente), 2):
            linha = campos_cliente[i:i + 2]
            linhas_cliente.append(linha + [""] * (2 - len(linha)))

        cliente = Table(linhas_cliente, colWidths=[largura_util * 0.60, largura_util * 0.40])

        cliente.setStyle(TableStyle([
            ("SPAN", (0, 0), (1, 0)),
            ("BACKGROUND", (0, 0), (-1, -1), cinza),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4)
        ]))

        elementos.append(cliente)
        elementos.append(Spacer(1, 16))

        # ======================================
        # ITENS DO ORÇAMENTO
        # ======================================

        elementos.append(
            paragrafo("Itens do orçamento", 13, True, azul)
        )

        elementos.append(Spacer(1, 10))

        linhas = [[
            paragrafo("Item", 9, True, branco, TA_CENTER),
            paragrafo("Descrição", 9, True, branco),
            paragrafo("Qtd.", 9, True, branco, TA_RIGHT),
            paragrafo("Valor unit.", 9, True, branco, TA_RIGHT),
            paragrafo("Total", 9, True, branco, TA_RIGHT)
        ]]

        for indice, item in enumerate(orcamento.itens, start=1):

            linhas.append([
                paragrafo(f"{indice:02d}", 9, alinhamento=TA_CENTER),
                paragrafo(item.descricao, 9),
                paragrafo(
                    item.quantidade, 9,
                    alinhamento=TA_RIGHT
                ),
                paragrafo(
                    moeda(item.preco_unitario), 9,
                    alinhamento=TA_RIGHT
                ),
                paragrafo(
                    moeda(item.valor_total), 9,
                    alinhamento=TA_RIGHT
                )
            ])

        tabela = Table(
            linhas,
            colWidths=[35, largura_util - 285, 45, 100, 105],
            repeatRows=1
        )

        tabela.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), azul),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
                branco, cinza
            ]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LINEBELOW", (0, 1), (-1, -1),
             0.5, colors.HexColor("#E2E8F0"))
        ]))

        elementos.append(tabela)
        elementos.append(Spacer(1, 16))

        # ======================================
        # CONDIÇÕES E TOTAIS
        # ======================================

        condicoes = []

        if orcamento.observacao and orcamento.observacao.strip():
            condicoes = [
                paragrafo("Informações adicionais", 12, True, azul),
                Spacer(1, 6),
                paragrafo(orcamento.observacao.strip(), 9)
            ]

        valores = [
            [
                paragrafo("Subtotal", 9, True),
                paragrafo(
                    moeda(orcamento.subtotal),
                    10, alinhamento=TA_RIGHT
                )
            ],
        ]

        if orcamento.frete and orcamento.frete > 0:
            valores.append([
                paragrafo("Frete", 9, True),
                paragrafo(moeda(orcamento.frete), 10, alinhamento=TA_RIGHT)
            ])

        if orcamento.desconto and orcamento.desconto > 0:
            valores.append([
                paragrafo("Desconto", 9, True),
                paragrafo(
                    moeda(orcamento.desconto),
                    10, alinhamento=TA_RIGHT
                )
            ])

        valores.append([
            paragrafo("Total", 11, True, branco),
            paragrafo(
                moeda(orcamento.total),
                12, True, branco, TA_RIGHT
            )
        ])

        totais = Table(
            valores,
            colWidths=[70, 110]
        )

        totais.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -2), cinza),
            ("BACKGROUND", (0, -1), (-1, -1), azul),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5)
        ]))

        resumo = Table(
            [[condicoes, totais]],
            colWidths=[largura_util - 192, 192]
        )

        resumo.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP")
        ]))

        elementos.append(resumo)
        elementos.append(Spacer(1, 42))

        # ======================================
        # ASSINATURA
        # ======================================

        assinatura = Table([
            ["", "", ""],
            [
                paragrafo("Assinatura do cliente", 9, alinhamento=TA_CENTER),
                "",
                paragrafo("Data", 9, alinhamento=TA_CENTER)
            ]
        ], colWidths=[largura_util - 170, 30, 140])

        assinatura.setStyle(TableStyle([
            ("LINEABOVE", (0, 1), (0, 1), 0.7, texto),
            ("LINEABOVE", (2, 1), (2, 1), 0.7, texto),
            ("TOPPADDING", (0, 1), (-1, 1), 8)
        ]))

        elementos.append(assinatura)

        # ======================================
        # RODAPÉ
        # ======================================

        def rodape(canvas, doc):

            largura, _ = A4

            canvas.setStrokeColor(
                colors.HexColor("#CBD5E1")
            )

            canvas.line(
                36, 35,
                largura - 36, 35
            )

            canvas.setFont("Helvetica", 8)
            canvas.setFillColor(texto)

            canvas.drawString(
                36, 22,
                f"{empresa.nome} | {empresa.email or ''}"
            )

            canvas.drawRightString(
                largura - 36,
                22,
                f"Página {doc.page}"
            )

        documento.build(
            elementos,
            onFirstPage=rodape,
            onLaterPages=rodape
        )

        buffer.seek(0)

        return buffer
