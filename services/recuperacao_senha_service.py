import secrets
import hashlib
import hmac

from datetime import datetime, timedelta

from flask import current_app
from werkzeug.security import generate_password_hash
from werkzeug.exceptions import TooManyRequests

from extensions import db
from models.usuario import Usuario
from models.recuperacao_senha import RecuperacaoSenha
from services.email_service import EmailService
from services.auth_service import validar_senha
from exceptions.api_exception import BadRequest


class RecuperacaoSenhaService:

    VALIDADE_MINUTOS = 10
    MAX_TENTATIVAS = 5
    INTERVALO_SEGUNDOS = 60

    MENSAGEM_SOLICITACAO = (
        "Se o e-mail estiver cadastrado, "
        "você receberá um código de recuperação."
    )

    @staticmethod
    def gerar_codigo():

        return f"{secrets.randbelow(1000000):06d}"

    @staticmethod
    def gerar_hash(codigo, usuario_id):

        chave = current_app.config["SECRET_KEY"].encode(
            "utf-8"
        )

        mensagem = (
            f"recuperacao-senha:{usuario_id}:{codigo}"
        ).encode("utf-8")

        return hmac.new(
            chave,
            mensagem,
            hashlib.sha256
        ).hexdigest()

    @staticmethod
    def solicitar_codigo(dados):

        if not isinstance(dados, dict):
            raise BadRequest("Dados inválidos.")

        email = dados.get("email")

        if not isinstance(email, str) or not email.strip():
            raise BadRequest("Informe o e-mail.")

        email = email.strip().lower()

        if len(email) > 150:
            raise BadRequest("E-mail inválido.")

        try:

            usuario = Usuario.query.filter_by(
                email=email,
                ativo=True,
                deletado_em=None
            ).with_for_update().first()

            if not usuario:

                db.session.rollback()

                return {
                    "mensagem": (
                        RecuperacaoSenhaService
                        .MENSAGEM_SOLICITACAO
                    )
                }

            agora = datetime.utcnow()

            ultima_recuperacao = (
                RecuperacaoSenha.query
                .filter_by(usuario_id=usuario.id)
                .order_by(
                    RecuperacaoSenha.criado_em.desc(),
                    RecuperacaoSenha.id.desc()
                )
                .first()
            )

            if ultima_recuperacao:

                intervalo = (
                    agora - ultima_recuperacao.criado_em
                ).total_seconds()

                if intervalo < (
                    RecuperacaoSenhaService.INTERVALO_SEGUNDOS
                ):

                    db.session.rollback()

                    return {
                        "mensagem": (
                            RecuperacaoSenhaService
                            .MENSAGEM_SOLICITACAO
                        )
                    }

            RecuperacaoSenha.query.filter_by(
                usuario_id=usuario.id,
                utilizado=False
            ).update({"utilizado": True})

            codigo = RecuperacaoSenhaService.gerar_codigo()

            recuperacao = RecuperacaoSenha(
                usuario_id=usuario.id,
                codigo_hash=(
                    RecuperacaoSenhaService.gerar_hash(
                        codigo,
                        usuario.id
                    )
                ),
                tentativas=0,
                expira_em=agora + timedelta(
                    minutes=RecuperacaoSenhaService.VALIDADE_MINUTOS
                ),
                utilizado=False,
                criado_em=agora
            )

            db.session.add(recuperacao)
            db.session.commit()

        except Exception:

            db.session.rollback()
            raise

        try:

            EmailService.enviar_email(
                destinatario=email,
                assunto="ANOTA - Recuperação de senha",
                mensagem=(
                    "Olá!\n\n"
                    "Recebemos uma solicitação para "
                    "redefinir sua senha no ANOTA.\n\n"
                    f"Seu código de segurança é: {codigo}\n\n"
                    "Este código é válido por 10 minutos.\n\n"
                    "Não compartilhe este código com ninguém.\n\n"
                    "Se você não solicitou a recuperação, "
                    "ignore este e-mail.\n\n"
                    "Equipe ANOTA"
                )
            )

        except Exception as erro:

            current_app.logger.error(
                "Falha no envio do e-mail de recuperação. "
                "Tipo do erro: %s",
                type(erro).__name__
            )

        return {
            "mensagem": (
                RecuperacaoSenhaService
                .MENSAGEM_SOLICITACAO
            )
        }

    @staticmethod
    def redefinir_senha(dados):

        if not isinstance(dados, dict):
            raise BadRequest("Dados inválidos.")

        email = dados.get("email")
        codigo = dados.get("codigo")
        nova_senha = dados.get("nova_senha")

        if not isinstance(email, str) or not email.strip():
            raise BadRequest("Informe o e-mail.")

        email = email.strip().lower()

        if len(email) > 150:
            raise BadRequest("E-mail inválido.")

        if (
            not isinstance(codigo, str)
            or len(codigo) != 6
            or not codigo.isascii()
            or not codigo.isdigit()
        ):
            raise BadRequest(
                "Informe um código de seis dígitos."
            )

        validar_senha(nova_senha)

        try:

            usuario = Usuario.query.filter_by(
                email=email,
                ativo=True,
                deletado_em=None
            ).with_for_update().first()

            if not usuario:
                raise BadRequest(
                    "Código inválido ou expirado."
                )

            recuperacao = (
                RecuperacaoSenha.query
                .filter_by(
                    usuario_id=usuario.id,
                    utilizado=False
                )
                .order_by(
                    RecuperacaoSenha.criado_em.desc(),
                    RecuperacaoSenha.id.desc()
                )
                .with_for_update()
                .first()
            )

            if not recuperacao:
                raise BadRequest(
                    "Código inválido ou expirado."
                )

            if recuperacao.expira_em <= datetime.utcnow():

                recuperacao.utilizado = True
                db.session.commit()

                raise BadRequest("Código expirado.")

            if recuperacao.tentativas >= (
                RecuperacaoSenhaService.MAX_TENTATIVAS
            ):

                raise TooManyRequests(
                    "Limite de tentativas atingido. "
                    "Solicite um novo código."
                )

            codigo_hash = (
                RecuperacaoSenhaService.gerar_hash(
                    codigo,
                    usuario.id
                )
            )

            if not hmac.compare_digest(
                recuperacao.codigo_hash,
                codigo_hash
            ):

                recuperacao.tentativas += 1

                limite_atingido = (
                    recuperacao.tentativas >=
                    RecuperacaoSenhaService.MAX_TENTATIVAS
                )

                if limite_atingido:
                    recuperacao.utilizado = True

                db.session.commit()

                if limite_atingido:
                    raise TooManyRequests(
                        "Limite de tentativas atingido. "
                        "Solicite um novo código."
                    )

                raise BadRequest("Código inválido.")

            usuario.senha_hash = generate_password_hash(
                nova_senha
            )

            usuario.token_version += 1

            RecuperacaoSenha.query.filter_by(
                usuario_id=usuario.id,
                utilizado=False
            ).update({"utilizado": True})

            db.session.commit()

            return {
                "mensagem": (
                    "Senha redefinida com sucesso!"
                )
            }

        except Exception:

            db.session.rollback()
            raise