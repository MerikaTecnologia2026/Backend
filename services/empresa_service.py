import re
from datetime import datetime

from exceptions.api_exception import BadRequest, NotFound
from models.empresa import Empresa
from extensions import db
from models.usuario import Usuario
from services.categoria_service import CategoriaService


# ========================================
# FUNÇÕES AUXILIARES (CPF / CNPJ)
# ========================================

def _so_digitos(valor):
    return re.sub(r"\D", "", str(valor or ""))


def _cpf_valido(cpf):
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False

    for tamanho in (9, 10):
        soma = sum(int(cpf[i]) * (tamanho + 1 - i) for i in range(tamanho))

        if ((soma * 10) % 11) % 10 != int(cpf[tamanho]):
            return False

    return True


def _normalizar_tipo(valor):
    return "PF" if str(valor or "").upper() == "PF" else "PJ"


def _ler_documento(dados, tipo):
    """Aceita 'documento' (novo) ou 'cpf'/'cnpj' (como o app envia hoje)."""
    bruto = dados.get("documento")

    if not bruto:
        bruto = dados.get("cpf") if tipo == "PF" else dados.get("cnpj")

    return _so_digitos(bruto)


def _validar_documento(tipo, documento):
    if tipo == "PF":
        if not _cpf_valido(documento):
            raise BadRequest("CPF inválido.")
    elif len(documento) != 14:
        raise BadRequest("CNPJ inválido. Informe os 14 números.")


def _verificar_duplicidade(tipo, documento, email, ignorar_id=None):
    consulta = Empresa.query.filter_by(documento=documento)

    if ignorar_id is not None:
        consulta = consulta.filter(Empresa.id != ignorar_id)

    if consulta.first():
        raise BadRequest(
            "CPF já cadastrado." if tipo == "PF" else "CNPJ já cadastrado."
        )

    consulta = Empresa.query.filter_by(email=email)

    if ignorar_id is not None:
        consulta = consulta.filter(Empresa.id != ignorar_id)

    if consulta.first():
        raise BadRequest("E-mail já cadastrado.")


class EmpresaService:

    @staticmethod
    def registrar(dados, usuario_id):
        usuario = Usuario.query.get(usuario_id)

        if not usuario:
            raise NotFound("Usuário não encontrado.")

        if usuario.empresa_id is not None:
            raise BadRequest("Usuário já possui uma empresa.")

        tipo = _normalizar_tipo(dados.get("tipo_pessoa"))
        nome = (dados.get("nome") or "").strip()
        email = (dados.get("email") or "").strip().lower()
        documento = _ler_documento(dados, tipo)

        if not nome:
            raise BadRequest("Nome é obrigatório.")

        if not documento:
            raise BadRequest(
                "CPF é obrigatório." if tipo == "PF" else "CNPJ é obrigatório."
            )

        if not email:
            raise BadRequest("E-mail é obrigatório.")

        _validar_documento(tipo, documento)
        _verificar_duplicidade(tipo, documento, email)

        # A logo é enviada só pela rota POST /empresa/logo
        empresa = Empresa(
            nome=nome,
            tipo_pessoa=tipo,
            documento=documento,
            email=email,
            telefone=dados.get("telefone"),
            cidade=dados.get("cidade"),
            estado=dados.get("estado"),
            endereco=dados.get("endereco"),
            cep=dados.get("cep"),
            site=dados.get("site"),
            instagram=dados.get("instagram"),
            slogan=dados.get("slogan"),
        )

        try:
            db.session.add(empresa)

            db.session.flush()

            usuario.empresa_id = empresa.id

            CategoriaService.criar_categorias_padrao(
                empresa.id
            )

            db.session.commit()

            return empresa

        except Exception:
            db.session.rollback()
            raise

    @staticmethod
    def listar(empresa_id):

        empresa = Empresa.query.get(empresa_id)

        if not empresa:
            raise NotFound("Empresa não encontrada.")

        return empresa

    @staticmethod
    def listar_todas():
        return Empresa.query.all()

    @staticmethod
    def atualizar(empresa_id, dados):

        empresa = Empresa.query.get(empresa_id)

        if not empresa:
            raise NotFound("Empresa não encontrada.")

        # Tipo: o enviado, ou o que a empresa já tem
        if "tipo_pessoa" in dados:
            tipo = _normalizar_tipo(dados.get("tipo_pessoa"))
        else:
            tipo = empresa.tipo_pessoa

        # Documento: o enviado, ou o que já está salvo
        documento = _ler_documento(dados, tipo)

        if documento:
            _validar_documento(tipo, documento)
        elif tipo != empresa.tipo_pessoa:
            raise BadRequest(
                "Informe o CPF." if tipo == "PF" else "Informe o CNPJ."
            )
        else:
            documento = empresa.documento

        nome = (dados.get("nome", empresa.nome) or "").strip()
        email = (dados.get("email", empresa.email) or "").strip().lower()

        if not nome:
            raise BadRequest("Nome é obrigatório.")

        if not email:
            raise BadRequest("E-mail é obrigatório.")

        _verificar_duplicidade(tipo, documento, email, ignorar_id=empresa.id)

        empresa.nome = nome
        empresa.tipo_pessoa = tipo
        empresa.documento = documento
        empresa.email = email
        empresa.telefone = dados.get("telefone", empresa.telefone)
        empresa.cidade = dados.get("cidade", empresa.cidade)
        empresa.estado = dados.get("estado", empresa.estado)
        empresa.endereco = dados.get("endereco", empresa.endereco)
        empresa.cep = dados.get("cep", empresa.cep)
        empresa.site = dados.get("site", empresa.site)
        empresa.instagram = dados.get("instagram", empresa.instagram)
        empresa.slogan = dados.get("slogan", empresa.slogan)

        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        return empresa

    @staticmethod
    def deletar(empresa_id):

        empresa = Empresa.query.get(empresa_id)

        if not empresa:
            raise NotFound("Empresa não encontrada.")

        empresa.deletado_em = datetime.utcnow()

        db.session.commit()