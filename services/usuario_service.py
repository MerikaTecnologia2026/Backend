from exceptions.api_exception import BadRequest
from werkzeug.security import generate_password_hash, check_password_hash

from models.usuario import Usuario
from models.recuperacao_senha import RecuperacaoSenha
from services.auth_service import AuthService, validar_senha

from extensions import db


class UsuarioService:

    @staticmethod
    def registrar(dados, empresa_id=None):

        if empresa_id is not None:
            raise BadRequest(
                "Não é permitido vincular uma empresa pelo cadastro público."
            )

        return AuthService.register(dados)

    @staticmethod
    def buscar_por_id(usuario_id):

        usuario = Usuario.query.get(usuario_id)

        if not usuario:
            raise ValueError(
                "Usuário não encontrado."
            )

        return usuario

    @staticmethod
    def atualizar(usuario_id, dados):

        usuario = db.session.get(Usuario, usuario_id)

        if not usuario:
            raise ValueError("Usuário não encontrado.")

        if not isinstance(dados, dict):
            raise BadRequest("Dados inválidos.")

        nome = str(dados.get("nome") or "").strip()
        email = str(dados.get("email") or "").strip().lower()

        telefone = "".join(
            c for c in str(dados.get("telefone") or "")
            if c.isdigit()
        )

        cpf = "".join(
            c for c in str(dados.get("cpf") or "")
            if c.isdigit()
        )

        if not nome:
            raise BadRequest("Nome é obrigatório.")

        if not email:
            raise BadRequest("E-mail é obrigatório.")

        if cpf and len(cpf) != 11:
            raise BadRequest("CPF deve conter 11 números.")

        if telefone and len(telefone) not in (10, 11):
            raise BadRequest("Telefone inválido.")

        outro_usuario = Usuario.query.filter(
            Usuario.email == email,
            Usuario.id != usuario.id
        ).first()

        if outro_usuario:
            raise BadRequest("E-mail já cadastrado.")

        if cpf:
            cpf_existente = Usuario.query.filter(
                Usuario.cpf == cpf,
                Usuario.id != usuario.id
            ).first()

            if cpf_existente:
                raise BadRequest("CPF já cadastrado.")

        usuario.nome = nome
        usuario.email = email
        usuario.telefone = telefone or None
        usuario.cpf = cpf or None

        try:
            db.session.commit()
            return usuario

        except Exception:
            db.session.rollback()
            raise

    # ========================================
    # ALTERAÇÃO DE SENHA
    # ========================================

    @staticmethod
    def alterar_senha(usuario_id, dados):

        if not isinstance(dados, dict):
            raise BadRequest("Dados inválidos.")

        senha_atual = dados.get("senha_atual")
        nova_senha = dados.get("nova_senha")

        if not isinstance(senha_atual, str) or not senha_atual:
            raise BadRequest("Informe sua senha atual.")

        if len(senha_atual) > 128:
            raise BadRequest("Senha atual incorreta.")

        # Utilizar a mesma validação do cadastro
        validar_senha(nova_senha)

        try:

            # Buscar usuário com proteção de concorrência
            usuario = Usuario.query.filter_by(
                id=usuario_id
            ).populate_existing().with_for_update().first()

            if not usuario:
                raise ValueError("Usuário não encontrado.")

            if not usuario.ativo or usuario.deletado_em is not None:
                raise BadRequest("Usuário desativado.")

            # Validar senha atual
            if not check_password_hash(
                usuario.senha_hash,
                senha_atual
            ):
                raise BadRequest("Senha atual incorreta.")

            # Impedir utilização da mesma senha
            if senha_atual == nova_senha:
                raise BadRequest(
                    "A nova senha deve ser diferente da senha atual."
                )

            # Atualizar senha
            usuario.senha_hash = generate_password_hash(
                nova_senha
            )

            # Invalidar todos os tokens anteriores
            usuario.token_version += 1

            # Invalidar códigos de recuperação pendentes
            RecuperacaoSenha.query.filter_by(
                usuario_id=usuario.id,
                utilizado=False
            ).update({
                "utilizado": True
            })

            db.session.commit()

            return True

        except Exception:
            db.session.rollback()
            raise