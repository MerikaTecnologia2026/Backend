from datetime import datetime

from flask_jwt_extended import create_access_token
from werkzeug.security import check_password_hash, generate_password_hash
from email_validator import validate_email, EmailNotValidError
from sqlalchemy.exc import IntegrityError

from extensions import db
from models.usuario import Usuario
from exceptions.api_exception import BadRequest, Unauthorized


# ========================================
# VALIDAÇÃO DE SENHA
# ========================================

def validar_senha(senha):

    if not isinstance(senha, str):
        raise BadRequest("Informe uma senha válida.")

    if len(senha) < 6:
        raise BadRequest(
            "A senha deve ter no mínimo 6 caracteres."
        )

    if len(senha) > 128:
        raise BadRequest(
            "A senha deve ter no máximo 128 caracteres."
        )

    if len(set(senha)) == 1:
        raise BadRequest(
            "A senha não pode conter apenas caracteres repetidos."
        )

    senhas_comuns = [
        "123456",
        "12345678",
        "123456789",
        "1234567890",
        "123456789012345",
        "123456789123456",
        "1234567890123456",
        "654321",
        "abcdef",
        "senha123",
        "senha1234567890",
        "password",
        "password123",
        "password123456789",
        "qwerty",
        "qwerty123456789",
        "abcdefghijklmnop",
        "admin123",
        "abc123"
    ]

    if senha.lower() in senhas_comuns:
        raise BadRequest(
            "Senha muito comum. Escolha uma senha mais segura."
        )


# ========================================
# VALIDAÇÃO DE E-MAIL
# ========================================

def validar_email(email, verificar_dominio=True):

    if not isinstance(email, str) or not email.strip():
        raise BadRequest("Informe um e-mail válido.")

    try:
        resultado = validate_email(
            email.strip().lower(),
            check_deliverability=verificar_dominio
        )

        email_normalizado = resultado.normalized

        if len(email_normalizado) > 150:
            raise BadRequest(
                "O e-mail deve ter no máximo 150 caracteres."
            )

        return email_normalizado

    except EmailNotValidError:
        raise BadRequest(
            "Informe um endereço de e-mail válido."
        )


# ========================================
# SERVIÇO DE AUTENTICAÇÃO
# ========================================

class AuthService:

    # ========================================
    # LOGIN
    # ========================================

    @staticmethod
    def login(dados):

        if not isinstance(dados, dict):
            raise BadRequest("Dados de login inválidos.")

        email = dados.get("email")
        senha = dados.get("senha")

        if not isinstance(email, str) or not email.strip():
            raise BadRequest("E-mail é obrigatório.")

        if not isinstance(senha, str) or not senha:
            raise BadRequest("Senha é obrigatória.")

        if len(senha) > 128:
            raise Unauthorized("E-mail ou senha inválidos.")

        # Validar e normalizar e-mail sem consultar DNS
        email_validado = validar_email(
            email,
            verificar_dominio=False
        )

        # Buscar usuário
        usuario = Usuario.query.filter_by(
            email=email_validado
        ).first()

        # Validar credenciais
        if not usuario or not check_password_hash(
            usuario.senha_hash,
            senha
        ):
            raise Unauthorized("E-mail ou senha inválidos.")

        # Verificar situação do usuário
        if not usuario.ativo or usuario.deletado_em is not None:
            raise Unauthorized("Usuário desativado.")

        # Verificar situação da empresa
        if usuario.empresa and (
            not usuario.empresa.ativo
            or usuario.empresa.deletado_em is not None
        ):
            raise Unauthorized("Empresa desativada.")

        # Gerar token de acesso
        token = create_access_token(
            identity=str(usuario.id),
            additional_claims={
                "empresa_id": usuario.empresa_id,
                "tipo": usuario.tipo
            }
        )

        # Atualizar último acesso
        try:
            usuario.ultimo_login = datetime.utcnow()
            db.session.commit()

        except Exception:
            db.session.rollback()
            raise

        # Retornar dados de autenticação
        return {
            "access_token": token,
            "usuario": {
                "id": usuario.id,
                "nome": usuario.nome
            }
        }

    # ========================================
    # CADASTRO DE USUÁRIO
    # ========================================

    @staticmethod
    def register(dados):

        if not isinstance(dados, dict):
            raise BadRequest("Dados de cadastro inválidos.")

        nome = dados.get("nome")
        email = dados.get("email")
        senha = dados.get("senha")

        # Validar nome
        if not isinstance(nome, str) or not nome.strip():
            raise BadRequest("Nome é obrigatório.")

        nome = nome.strip()

        if len(nome) > 150:
            raise BadRequest(
                "O nome deve ter no máximo 150 caracteres."
            )

        # Validar e-mail
        email_validado = validar_email(email)

        # Validar senha
        validar_senha(senha)

        # Verificar se o usuário já existe
        usuario_existente = Usuario.query.filter_by(
            email=email_validado
        ).first()

        if usuario_existente:
            raise BadRequest("E-mail já cadastrado.")

        # Criar usuário com permissões definidas pelo servidor
        usuario = Usuario(
            nome=nome,
            email=email_validado,
            senha_hash=generate_password_hash(senha),
            tipo="usuario",
            ativo=True,
            empresa_id=None
        )

        try:
            db.session.add(usuario)
            db.session.commit()

            return usuario

        except IntegrityError:
            db.session.rollback()

            raise BadRequest(
                "Não foi possível concluir o cadastro. "
                "Verifique os dados informados."
            )

        except Exception:
            db.session.rollback()
            raise