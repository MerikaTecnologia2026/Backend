
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_RIGHT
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
                escape(str(valor or "—")),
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
            [[paragrafo(iniciais, 22, True, branco)]],
            colWidths=[55],
            rowHeights=[55]
        )

        logo.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), azul),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 12)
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

        endereco_empresa = ", ".join(
            str(valor)
            for valor in [
                empresa.endereco,
                empresa.cidade,
                empresa.estado,
                empresa.cep
            ]
            if valor
        )

        contato_empresa = " | ".join(
            str(valor)
            for valor in [
                empresa.telefone,
                empresa.email
            ]
            if valor
        )

        dados_empresa = [
            paragrafo(empresa.nome, 15, True, azul),
            paragrafo(f"CNPJ: {empresa.cnpj}", 9),
            paragrafo(endereco_empresa, 8),
            paragrafo(contato_empresa, 8)
        ]

        emissao = (
            orcamento.criado_em.strftime("%d/%m/%Y")
            if orcamento.criado_em
            else "—"
        )

        identificacao = Table([
            [paragrafo("ORÇAMENTO", 11, True, branco)],
            [paragrafo(
                f"Nº {orcamento.id:04d}",
                18,
                True,
                branco
            )],
            [paragrafo(
                f"Emitido em {emissao}",
                8,
                False,
                branco
            )]
        ], colWidths=[125])

        identificacao.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), azul),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5)
        ]))

        cabecalho = Table(
            [[logo, dados_empresa, identificacao]],
            colWidths=[65, 321, 137]
        )

        cabecalho.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6)
        ]))

        elementos.append(cabecalho)
        elementos.append(Spacer(1, 25))

        # ======================================
        # DADOS DO CLIENTE
        # ======================================

        def campo(rotulo, valor):
            return [
                paragrafo(rotulo, 8, True),
                paragrafo(valor, 10)
            ]

        cliente = Table([
            [
                campo("Cliente", orcamento.cliente_nome),
                campo("CNPJ / CPF", orcamento.cliente_cnpj_cpf),
                campo("Emissão", emissao)
            ],
            [
                campo("Endereço", orcamento.cliente_endereco),
                campo("Contato", orcamento.cliente_contato),
                campo(
                    "Situação",
                    (orcamento.status or "").capitalize()
                )
            ]
        ], colWidths=[245, 165, 113])

        cliente.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), cinza),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10)
        ]))

        elementos.append(cliente)
        elementos.append(Spacer(1, 24))

        # ======================================
        # ITENS DO ORÇAMENTO
        # ======================================

        elementos.append(
            paragrafo("Itens do orçamento", 13, True, azul)
        )

        elementos.append(Spacer(1, 10))

        linhas = [[
            paragrafo("Descrição", 9, True, branco),
            paragrafo("Qtd.", 9, True, branco, TA_RIGHT),
            paragrafo("Valor unit.", 9, True, branco, TA_RIGHT),
            paragrafo("Total", 9, True, branco, TA_RIGHT)
        ]]

        for item in orcamento.itens:

            linhas.append([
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
            colWidths=[253, 50, 110, 110],
            repeatRows=1
        )

        tabela.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), azul),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
                branco, cinza
            ]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 11),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 11),
            ("LINEBELOW", (0, 1), (-1, -1),
             0.5, colors.HexColor("#E2E8F0"))
        ]))

        elementos.append(tabela)
        elementos.append(Spacer(1, 25))

        # ======================================
        # CONDIÇÕES E TOTAIS
        # ======================================

        condicoes = [
            paragrafo("Condições", 12, True, azul),
            Spacer(1, 6),
            paragrafo(
                orcamento.observacao
                or "Nenhuma condição adicional informada.",
                9
            )
        ]

        valores = [
            [
                paragrafo("Subtotal", 9, True),
                paragrafo(
                    moeda(orcamento.subtotal),
                    10, alinhamento=TA_RIGHT
                )
            ],
            [
                paragrafo("Frete", 9, True),
                paragrafo(
                    moeda(orcamento.frete),
                    10, alinhamento=TA_RIGHT
                )
            ]
        ]

        if orcamento.desconto:
            valores.append([
                paragrafo("Desconto", 9, True),
                paragrafo(
                    moeda(orcamento.desconto),
                    10, alinhamento=TA_RIGHT
                )
            ])

        valores.append([
            paragrafo("Total", 13, True, branco),
            paragrafo(
                moeda(orcamento.total),
                15, True, branco, TA_RIGHT
            )
        ])

        totais = Table(
            valores,
            colWidths=[90, 125]
        )

        totais.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -2), cinza),
            ("BACKGROUND", (0, -1), (-1, -1), azul),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10)
        ]))

        resumo = Table(
            [[condicoes, totais]],
            colWidths=[296, 227]
        )

        resumo.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP")
        ]))

        elementos.append(resumo)
        elementos.append(Spacer(1, 65))

        # ======================================
        # ASSINATURA
        # ======================================

        assinatura = Table([
            ["", ""],
            [
                paragrafo("Assinatura do cliente", 9),
                paragrafo("Data do aceite", 9)
            ]
        ], colWidths=[330, 193])

        assinatura.setStyle(TableStyle([
            ("LINEABOVE", (0, 1), (0, 1), 0.7, texto),
            ("LINEABOVE", (1, 1), (1, 1), 0.7, texto),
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
