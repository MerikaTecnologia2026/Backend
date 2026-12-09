import os
import json
import base64

from flask import current_app
from email.message import EmailMessage
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build


class EmailService:

    SCOPES = [
        "https://www.googleapis.com/auth/gmail.send"
    ]

    REMETENTE = "suporteanota@gmail.com"

    @staticmethod
    def obter_credenciais():

        token_json = os.getenv("GMAIL_TOKEN_JSON")

        if not token_json:
            raise RuntimeError(
                "Credenciais do Gmail não configuradas."
            )

        try:
            dados = json.loads(token_json)

        except json.JSONDecodeError:
            current_app.logger.error(
                "GMAIL_TOKEN_JSON possui formato JSON inválido."
            )

            raise ValueError(
                "Formato das credenciais inválido."
            ) from None

        if not isinstance(dados, dict):
            current_app.logger.error(
                "GMAIL_TOKEN_JSON não contém um objeto JSON."
            )

            raise ValueError(
                "Estrutura das credenciais inválida."
            )

        campos_obrigatorios = [
            "refresh_token",
            "client_id",
            "client_secret",
            "token_uri"
        ]

        campos_ausentes = [
            campo
            for campo in campos_obrigatorios
            if not isinstance(dados.get(campo), str)
            or not dados[campo].strip()
        ]

        if campos_ausentes:

            current_app.logger.error(
                "Campos ausentes ou inválidos no Gmail: %s",
                ", ".join(campos_ausentes)
            )

            raise ValueError(
                "Credenciais do Gmail incompletas."
            )

        current_app.logger.info(
            "Estrutura das credenciais Gmail validada."
        )

        try:

            credenciais = Credentials.from_authorized_user_info(
                dados,
                EmailService.SCOPES
            )

        except Exception as erro:

            current_app.logger.error(
                "Erro ao carregar credenciais Gmail: %s",
                type(erro).__name__
            )

            raise

        if not credenciais.valid:

            current_app.logger.info(
                "Renovando token de acesso do Gmail."
            )

            try:

                credenciais.refresh(Request())

            except Exception as erro:

                current_app.logger.error(
                    "Erro ao renovar token Gmail: %s",
                    type(erro).__name__
                )

                raise

        current_app.logger.info(
            "Autenticação Gmail realizada com sucesso."
        )

        return credenciais

    @staticmethod
    def enviar_email(destinatario, assunto, mensagem):

        credenciais = EmailService.obter_credenciais()

        servico = build(
            "gmail",
            "v1",
            credentials=credenciais,
            cache_discovery=False
        )

        email = EmailMessage()

        email["From"] = f"ANOTA <{EmailService.REMETENTE}>"
        email["To"] = destinatario
        email["Subject"] = assunto

        email.set_content(mensagem)

        mensagem_codificada = base64.urlsafe_b64encode(
            email.as_bytes()
        ).decode("utf-8")

        resultado = servico.users().messages().send(
            userId="me",
            body={"raw": mensagem_codificada}
        ).execute()

        current_app.logger.info(
            "E-mail enviado com sucesso pela Gmail API."
        )

        return resultado