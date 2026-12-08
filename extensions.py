from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask import jsonify


db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()




@jwt.token_in_blocklist_loader
def verificar_token_revogado(jwt_header, jwt_payload):

    from models.usuario import Usuario

    try:
        usuario_id = int(jwt_payload.get("sub"))
    except (TypeError, ValueError):
        return True

    versao_token = jwt_payload.get("token_version", 0)

    usuario = db.session.get(Usuario, usuario_id)

    if not usuario:
        return True

    if not usuario.ativo or usuario.deletado_em is not None:
        return True

    return usuario.token_version != versao_token



@jwt.revoked_token_loader
def token_revogado(jwt_header, jwt_payload):

    return jsonify({
        "erro": "Sua sessão foi encerrada. Faça login novamente."
    }), 401