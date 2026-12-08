from datetime import datetime

from extensions import db


class RecuperacaoSenha(db.Model):

    __tablename__ = "recuperacoes_senha"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False,
        index=True
    )

    codigo_hash = db.Column(
        db.String(255),
        nullable=False
    )

    tentativas = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    expira_em = db.Column(
        db.DateTime,
        nullable=False
    )

    utilizado = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    criado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )