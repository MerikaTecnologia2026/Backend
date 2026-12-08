import os
import json
import base64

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

        credenciais = Credentials.from_authorized_user_info(
            json.loads(token_json),
            EmailService.SCOPES
        )

        if not credenciais.valid:
            credenciais.refresh(Request())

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

        return resultado