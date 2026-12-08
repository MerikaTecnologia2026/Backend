from flask import Blueprint, request, jsonify

from services.auth_service import AuthService
from services.recuperacao_senha_service import RecuperacaoSenhaService
from exceptions.api_exception import BadRequest


auth_bp = Blueprint("auth", __name__)


# ========================================
# LOGIN
# ========================================

@auth_bp.route("/login", methods=["POST"])
def login():

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        raise BadRequest("Dados de login inválidos.")

    resultado = AuthService.login(dados)

    return jsonify(resultado), 200


# ========================================
# CADASTRO DE USUÁRIO
# ========================================

@auth_bp.route("/register", methods=["POST"])
def register():

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        raise BadRequest("Dados de cadastro inválidos.")

    usuario = AuthService.register(dados)

    return jsonify({
        "mensagem": "Usuário cadastrado com sucesso.",
        "id": usuario.id
    }), 201


# ========================================
# SOLICITAR RECUPERAÇÃO DE SENHA
# ========================================

@auth_bp.route("/recuperar-senha", methods=["POST"])
def recuperar_senha():

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        raise BadRequest("Dados inválidos.")

    resultado = RecuperacaoSenhaService.solicitar_codigo(
        dados
    )

    return jsonify(resultado), 200


# ========================================
# REDEFINIR SENHA
# ========================================

@auth_bp.route("/redefinir-senha", methods=["POST"])
def redefinir_senha():

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        raise BadRequest("Dados inválidos.")

    resultado = RecuperacaoSenhaService.redefinir_senha(
        dados
    )

    return jsonify(resultado), 200