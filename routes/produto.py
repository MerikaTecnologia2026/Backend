
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt

from services.produto_service import ProdutoService


produto = Blueprint("produto", __name__)


# ==========================================================
# SERIALIZAÇÃO
# ==========================================================

def produto_to_dict(produto):

    return {
        "id": produto.id,
        "nome": produto.nome,
        "valor_unitario": float(produto.valor_unitario),
        "ativo": produto.ativo
    }


# ==========================================================
# CADASTRAR PRODUTO OU SERVIÇO
# ==========================================================

@produto.route("/register", methods=["POST"])
@jwt_required()
def register():

    dados = request.get_json(silent=True)

    empresa_id = get_jwt().get("empresa_id")

    novo_produto = ProdutoService.registrar(
        dados,
        empresa_id
    )

    return jsonify({
        "mensagem": "Cadastro realizado com sucesso.",
        "id": novo_produto.id,
        "produto": produto_to_dict(novo_produto)
    }), 201


# ==========================================================
# LISTAR PRODUTOS E SERVIÇOS
# ==========================================================

@produto.route("/", methods=["GET"])
@jwt_required()
def listar():

    empresa_id = get_jwt().get("empresa_id")

    produtos = ProdutoService.listar(
        empresa_id
    )

    lista = [
        produto_to_dict(item)
        for item in produtos
    ]

    return jsonify(lista), 200


# ==========================================================
# BUSCAR PRODUTO POR ID
# ==========================================================

@produto.route("/<int:id>", methods=["GET"])
@jwt_required()
def buscar_produto(id):

    empresa_id = get_jwt().get("empresa_id")

    produto = ProdutoService.buscar_por_id(
        id,
        empresa_id
    )

    return jsonify(
        produto_to_dict(produto)
    ), 200


# ==========================================================
# ATUALIZAR PRODUTO OU SERVIÇO
# ==========================================================

@produto.route("/<int:id>", methods=["PUT"])
@jwt_required()
def atualizar(id):

    dados = request.get_json(silent=True)

    empresa_id = get_jwt().get("empresa_id")

    produto_atualizado = ProdutoService.atualizar(
        id,
        dados,
        empresa_id
    )

    return jsonify({
        "mensagem": "Cadastro atualizado com sucesso.",
        "id": produto_atualizado.id,
        "produto": produto_to_dict(produto_atualizado)
    }), 200


# ==========================================================
# DELETAR PRODUTO OU SERVIÇO
# ==========================================================

@produto.route("/<int:id>", methods=["DELETE"])
@jwt_required()
def deletar(id):

    empresa_id = get_jwt().get("empresa_id")

    ProdutoService.deletar(
        id,
        empresa_id
    )

    return jsonify({
        "mensagem": "Cadastro removido com sucesso."
    }), 200
