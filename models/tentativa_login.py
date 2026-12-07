from datetime import datetime
from extensions import db


class TentativaLogin(db.Model):
    __tablename__ = "tentativas_login"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    email = db.Column(
        db.String(150),
        nullable=False,
        unique=True,
        index=True
    )

    tentativas = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    ultima_tentativa = db.Column(
        db.DateTime,
        nullable=True
    )

    bloqueado_ate = db.Column(
        db.DateTime,
        nullable=True
    )

    criado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    atualizado_em = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )