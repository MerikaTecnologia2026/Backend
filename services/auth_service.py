from datetime import datetime, timedelta

from flask_jwt_extended import create_access_token
from werkzeug.security import check_password_hash, generate_password_hash
from email_validator import validate_email, EmailNotValidError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.dialects.postgresql import insert
from werkzeug.exceptions import TooManyRequests

from extensions import db
from models.usuario import Usuario
from models.tentativa_login import TentativaLogin
from exceptions.api_exception import BadRequest, Unauthorized


# ========================================
# CONFIGURAÇÕES DE SEGURANÇA
# ========================================

MAX_TENTATIVAS = 5
TEMPO_BLOQUEIO = 5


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
# CONTROLE DE TENTATIVAS DE LOGIN
# ========================================

def buscar_controle_login(email):

    agora = datetime.utcnow()

    comando = insert(TentativaLogin).values(
        email=email,
        tentativas=0,
        criado_em=agora,
        atualizado_em=agora
    ).on_conflict_do_nothing(
        index_elements=["email"]
    )

    db.session.execute(comando)

    controle = TentativaLogin.query.filter_by(
        email=email
    ).with_for_update().one()

    return controle


def verificar_bloqueio(controle):

    agora = datetime.utcnow()

    if controle.bloqueado_ate:

        if controle.bloqueado_ate > agora:

            segundos = (
                controle.bloqueado_ate - agora
            ).total_seconds()

            minutos = max(
                1,
                int((segundos + 59) // 60)
            )

            db.session.rollback()

            raise TooManyRequests(
                f"Muitas tentativas de login. "
                f"Tente novamente em {minutos} minuto(s)."
            )

        controle.tentativas = 0
        controle.bloqueado_ate = None

    elif controle.ultima_tentativa:

        limite = agora - timedelta(
            minutes=TEMPO_BLOQUEIO
        )

        if controle.ultima_tentativa <= limite:
            controle.tentativas = 0


def registrar_falha_login(controle):

    agora = datetime.utcnow()

    controle.tentativas += 1
    controle.ultima_tentativa = agora

    bloqueado = controle.tentativas >= MAX_TENTATIVAS

    if bloqueado:
        controle.bloqueado_ate = agora + timedelta(
            minutes=TEMPO_BLOQUEIO
        )

    db.session.commit()

    if bloqueado:
        raise TooManyRequests(
            "Muitas tentativas de login. "
            f"Tente novamente em {TEMPO_BLOQUEIO} minutos."
        )

    raise Unauthorized(
        "E-mail ou senha inválidos."
    )


def limpar_tentativas_login(controle):

    controle.tentativas = 0
    controle.bloqueado_ate = None
    controle.ultima_tentativa = None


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

        email_validado = validar_email(
            email,
            verificar_dominio=False
        )

        try:

            # Buscar controle de tentativas
            controle = buscar_controle_login(
                email_validado
            )

            # Verificar bloqueio temporário
            verificar_bloqueio(controle)

            # Buscar usuário com proteção de concorrência
            usuario = Usuario.query.filter_by(
                email=email_validado
            ).with_for_update().first()

            # Validar credenciais
            if (
                len(senha) > 128
                or not usuario
                or not check_password_hash(
                    usuario.senha_hash,
                    senha
                )
            ):
                registrar_falha_login(controle)

            # Verificar situação do usuário
            if (
                not usuario.ativo
                or usuario.deletado_em is not None
            ):
                raise Unauthorized(
                    "Usuário desativado."
                )

            # Verificar situação da empresa
            if usuario.empresa and (
                not usuario.empresa.ativo
                or usuario.empresa.deletado_em is not None
            ):
                raise Unauthorized(
                    "Empresa desativada."
                )

            # Gerar token de acesso com controle de versão
            token = create_access_token(
                identity=str(usuario.id),
                additional_claims={
                    "empresa_id": usuario.empresa_id,
                    "tipo": usuario.tipo,
                    "token_version": usuario.token_version
                }
            )

            # Limpar tentativas após login bem-sucedido
            limpar_tentativas_login(controle)

            # Atualizar último acesso
            usuario.ultimo_login = datetime.utcnow()

            db.session.commit()

            return {
                "access_token": token,
                "usuario": {
                    "id": usuario.id,
                    "nome": usuario.nome
                }
            }

        except Exception:
            db.session.rollback()
            raise

    # ========================================
    # CADASTRO DE USUÁRIO
    # ========================================

    @staticmethod
    def register(dados):

        if not isinstance(dados, dict):
            raise BadRequest(
                "Dados de cadastro inválidos."
            )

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

        # Criar usuário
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