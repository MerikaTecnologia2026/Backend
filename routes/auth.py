from flask import Blueprint, request, jsonify

from services.auth_service import AuthService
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