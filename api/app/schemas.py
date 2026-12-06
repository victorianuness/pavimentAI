import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field, field_validator, model_validator

Gravidade = Literal["leve", "moderado", "grave"]
StatusOcorrencia = Literal["aberta", "resolvida", "descartada", "duplicada"]
MotivoSinalizacao = Literal[
    "duplicidade", "localizacao_incorreta", "informacao_incorreta", "nao_e_um_problema", "outro"
]

# Garante que todo e-mail recebido em qualquer rota seja validado e normalizado para minúsculas
EmailNormalizado = Annotated[EmailStr, AfterValidator(lambda v: str(v).strip().lower())]


# ---------------------------------------------------------------- usuários
def _cep_so_digitos(v: str) -> str:
    digitos = re.sub(r"\D", "", v)
    if len(digitos) != 8:
        raise ValueError("CEP inválido (são 8 números)")
    return digitos


class CadastroIn(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    email: EmailNormalizado
    telefone: str
    senha: str = Field(min_length=8, max_length=128)

    @field_validator("nome")
    @classmethod
    def limpar_nome(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("nome muito curto")
        return v

    @field_validator("telefone")
    @classmethod
    def so_digitos(cls, v: str) -> str:
        digitos = re.sub(r"\D", "", v)
        if not 10 <= len(digitos) <= 13:
            raise ValueError("telefone inválido (use DDD + número)")
        return digitos


class ResidenciaIn(BaseModel):
    cep: str

    @field_validator("cep")
    @classmethod
    def validar_cep(cls, v: str) -> str:
        return _cep_so_digitos(v)


class AtualizarPerfilIn(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=120)
    telefone: str | None = None

    @field_validator("nome")
    @classmethod
    def limpar_nome(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("nome muito curto")
        return v

    @field_validator("telefone")
    @classmethod
    def so_digitos(cls, v: str | None) -> str | None:
        if v is None:
            return None
        digitos = re.sub(r"\D", "", v)
        if not 10 <= len(digitos) <= 13:
            raise ValueError("telefone inválido (use DDD + número)")
        return digitos

    @model_validator(mode="after")
    def pelo_menos_um(self):
        if self.nome is None and self.telefone is None:
            raise ValueError("informe o nome ou o telefone")
        return self


class TrocarSenhaIn(BaseModel):
    senha_atual: str = Field(min_length=1, max_length=128)
    senha_nova: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def diferente(self):
        if self.senha_nova == self.senha_atual:
            raise ValueError("a senha nova precisa ser diferente da atual")
        return self


class ConfirmarSenhaIn(BaseModel):
    senha: str = Field(min_length=1, max_length=128)


class VerificarEmailIn(BaseModel):
    email: EmailNormalizado
    codigo: str = Field(pattern=r"^\d{6}$")


class ReenviarIn(BaseModel):
    email: EmailNormalizado


class EsqueciSenhaIn(BaseModel):
    email: EmailNormalizado


class RedefinirSenhaIn(BaseModel):
    email: EmailNormalizado
    codigo: str = Field(pattern=r"^\d{6}$", description="Código de 6 dígitos recebido por e-mail")
    senha_nova: str = Field(min_length=8, max_length=128)


class UsuarioOut(BaseModel):
    id_usuario: int
    nome: str
    email: str
    telefone: str
    papel: str
    status_conta: str
    email_verificado: bool
    telefone_verificado: bool
    residencia_informada: bool = False
    municipio_residencia: str | None = None
    uf_residencia: str | None = None
    id_area_residencia: int | None = None  # cidade de residência, se ela já for atendida
    id_area_gestao: int | None = None      # só para gestor: cidade que ele administra


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenIn(BaseModel):
    refresh_token: str = Field(min_length=1)


# -------------------------------------------------------------- ocorrências
class OcorrenciaIn(BaseModel):
    tipo: str = Field(pattern=r"^[a-z][a-z0-9_]{1,19}$")
    categoria: str | None = Field(default=None, max_length=40)
    descricao: str | None = Field(default=None, max_length=1000)
    gravidade: Gravidade | None = None  # só para tipos que usam gravidade
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    # Se já existe uma ocorrência por perto, a API avisa (409).
    # Mande true para registrar mesmo assim.
    criar_mesmo_assim: bool = False

    @field_validator("descricao")
    @classmethod
    def limpar_descricao(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return v.strip() or None

    @model_validator(mode="after")
    def local_valido(self):
        if self.latitude == 0 and self.longitude == 0:
            raise ValueError("localização inválida (0, 0)")
        return self


class OcorrenciaOut(BaseModel):
    id_ocorrencia: int
    tipo: str
    categoria: str | None
    descricao: str | None
    gravidade: str | None
    latitude: float
    longitude: float
    status: str
    canal_registro: str
    criado_em: datetime
    verificada_em: datetime | None
    id_ocorrencia_principal: int | None
    id_area: int | None = None          # cidade/área de atendimento onde foi registrada
    situacao_ia: str | None = None      # confirmada, triagem ou None
    # Situação de verificação (a mesma do mapa): confirmada_ia, aprovada_gestor, em_triagem,
    # sem_foto, sem_ia (tipos sem IA) ou recusada_gestor
    verificacao: str | None = None


class PaginaOcorrencias(BaseModel):
    total: int
    limite: int
    deslocamento: int
    itens: list[OcorrenciaOut]


class ClusterTipoOut(BaseModel):
    tipo: str
    total: int
    categorias: dict[str, int]


class ClusterPropriedadesOut(BaseModel):
    referencia_espacial: str
    total_ocorrencias: int
    nivel_concentracao: Literal["normal", "moderada", "alta"]
    por_tipo: list[ClusterTipoOut]
    por_gravidade: dict[str, int]
    por_status: dict[str, int]


class ClusterGeometriaOut(BaseModel):
    type: Literal["Point"] = "Point"
    coordinates: tuple[float, float]


class ClusterFeatureOut(BaseModel):
    type: Literal["Feature"] = "Feature"
    geometry: ClusterGeometriaOut
    properties: ClusterPropriedadesOut


class ClustersOut(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    tamanho_celula_m: int
    minimo_ocorrencias: int
    periodo_dias: int
    srid_metrico: int
    limite_clusters: int
    truncado: bool
    features: list[ClusterFeatureOut]


# -------------------------------------------------------------------- fotos
class FotoOut(BaseModel):
    id_midia: int
    url: str  # caminho para baixar a imagem (ex.: /midias/7/arquivo)
    origem: str
    finalidade: str
    largura_pixels: int | None
    altura_pixels: int | None
    enviada_em: datetime


# ------------------------------------------------------------------ gestão
class MudarStatusIn(BaseModel):
    status: StatusOcorrencia
    justificativa: str | None = Field(default=None, max_length=1000)
    id_ocorrencia_principal: int | None = Field(default=None, ge=1)  # só para "duplicada"
    gravidade_verificada: Gravidade | None = None  # gravidade confirmada pelo gestor

    @field_validator("justificativa")
    @classmethod
    def limpar_justificativa(cls, v: str | None) -> str | None:
        return (v.strip() or None) if v is not None else None

    @model_validator(mode="after")
    def regras(self):
        if self.status == "descartada" and (not self.justificativa or len(self.justificativa) < 5):
            raise ValueError("explique o motivo do descarte (mínimo de 5 letras)")
        if self.status == "duplicada" and self.id_ocorrencia_principal is None:
            raise ValueError("informe qual é a ocorrência principal (id_ocorrencia_principal)")
        if self.status != "duplicada" and self.id_ocorrencia_principal is not None:
            raise ValueError("id_ocorrencia_principal só vale para o status duplicada")
        return self


class AtualizarOcorrenciaGestaoIn(BaseModel):
    descricao: str | None = Field(max_length=1000)

    @field_validator("descricao")
    @classmethod
    def limpar_descricao(cls, v: str | None) -> str | None:
        return (v.strip() or None) if v is not None else None


class SinalizacaoIn(BaseModel):
    motivo: MotivoSinalizacao
    descricao: str | None = Field(default=None, max_length=500)
    id_ocorrencia_original: int | None = Field(default=None, ge=1)  # só para duplicidade

    @field_validator("descricao")
    @classmethod
    def limpar_descricao(cls, v: str | None) -> str | None:
        return (v.strip() or None) if v is not None else None

    @model_validator(mode="after")
    def regras(self):
        if self.motivo == "duplicidade" and self.id_ocorrencia_original is None:
            raise ValueError("informe qual é a ocorrência original (id_ocorrencia_original)")
        if self.motivo != "duplicidade" and self.id_ocorrencia_original is not None:
            raise ValueError("id_ocorrencia_original só vale para o motivo duplicidade")
        return self


class AnaliseIn(BaseModel):
    resultado: Literal["aceita", "rejeitada"]


class TriagemIn(BaseModel):
    decisao: Literal["aprovada", "recusada"]
    motivo: str | None = Field(default=None, max_length=1000)
    gravidade_verificada: Gravidade | None = None  # só ao aprovar

    @field_validator("motivo")
    @classmethod
    def limpar_motivo(cls, v: str | None) -> str | None:
        return (v.strip() or None) if v is not None else None

    @model_validator(mode="after")
    def regras(self):
        if self.decisao == "recusada":
            if not self.motivo or len(self.motivo) < 5:
                raise ValueError("explique o motivo da recusa (mínimo de 5 letras)")
            if self.gravidade_verificada is not None:
                raise ValueError("gravidade só vale ao aprovar")
        return self


# -------------------------------------------------------------------- admin
class AreaNovaIn(BaseModel):
    codigo_ibge: str = Field(pattern=r"^\d{7}$", description="Código IBGE do município (7 números)")
    exige_residencia: bool = False  # true = só moradores registram ocorrências nesta cidade


class AreaAlterarIn(BaseModel):
    ativa: bool | None = None
    exige_residencia: bool | None = None
    nome: str | None = Field(default=None, min_length=2, max_length=120)

    @model_validator(mode="after")
    def pelo_menos_um(self):
        if self.ativa is None and self.exige_residencia is None and self.nome is None:
            raise ValueError("informe pelo menos um campo para alterar")
        return self


class PapelIn(BaseModel):
    papel: Literal["cidadao", "gestor", "admin"]
    id_area_gestao: int | None = Field(default=None, ge=1)  # obrigatório só para gestor

    @model_validator(mode="after")
    def regras(self):
        if self.papel == "gestor" and self.id_area_gestao is None:
            raise ValueError("para gestor, informe o id_area_gestao (a cidade que ele administra)")
        if self.papel != "gestor" and self.id_area_gestao is not None:
            raise ValueError("id_area_gestao só vale para gestor")
        return self


# ------------------------------------------------------------ catálogo de tipos
_CAT = re.compile(r"^[a-z][a-z0-9_]{1,39}$")


def _checar_categorias(v: list[str] | None) -> list[str] | None:
    if v is None:
        return v
    if len(set(v)) != len(v):
        raise ValueError("categorias repetidas")
    for c in v:
        if not _CAT.match(c):
            raise ValueError(f"categoria inválida: {c} (use minúsculas, números e _)")
    return v


class TipoNovoIn(BaseModel):
    codigo: str = Field(pattern=r"^[a-z][a-z0-9_]{1,19}$", description="Ex.: bueiro (minúsculas, até 20)")
    nome: str = Field(min_length=2, max_length=60)
    usa_gravidade: bool = False
    categorias: list[str] = Field(default_factory=list, max_length=30)
    ordem: int = Field(default=100, ge=0, le=10000)

    @field_validator("categorias")
    @classmethod
    def validar_categorias(cls, v):
        return _checar_categorias(v)


class TipoAlterarIn(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=60)
    ativo: bool | None = None
    ordem: int | None = Field(default=None, ge=0, le=10000)
    categorias: list[str] | None = Field(default=None, max_length=30)

    @field_validator("categorias")
    @classmethod
    def validar_categorias(cls, v):
        return _checar_categorias(v)

    @model_validator(mode="after")
    def pelo_menos_um(self):
        if all(x is None for x in (self.nome, self.ativo, self.ordem, self.categorias)):
            raise ValueError("informe pelo menos um campo para alterar")
        return self

# ------------------------------------------------------- alertas de cluster
class ContatoAlertaIn(BaseModel):
    canal: Literal["email"] = "email"  # WhatsApp ainda não é enviado pela API
    destino: EmailNormalizado
    rotulo: str | None = Field(default=None, max_length=80, description="Ex.: Secretaria de Obras")
    id_area: int | None = Field(default=None, ge=1, description="Só o admin informa; o gestor usa a própria cidade")

    @field_validator("rotulo")
    @classmethod
    def limpar_rotulo(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = " ".join(v.split())
        return v or None


class ContatoAlertaOut(BaseModel):
    id_contato: int
    id_area: int
    canal: str
    destino: str
    rotulo: str | None
    criado_em: datetime


class AlertaClusterOut(BaseModel):
    id_alerta: int
    id_area: int
    referencia_espacial: str
    latitude: float
    longitude: float
    total_ocorrencias: int
    nivel: Literal["normal", "moderada", "alta"]
    motivo: Literal["novo", "escalada", "crescimento"]
    status: Literal["pendente", "enviado", "parcial", "falhou", "simulado"]
    destinatarios_total: int
    destinatarios_enviados: int
    resumo: dict
    criado_em: datetime
    enviado_em: datetime | None


class PaginaAlertas(BaseModel):
    total: int
    limite: int
    deslocamento: int
    itens: list[AlertaClusterOut]


class AlertaDetectadoOut(BaseModel):
    id_alerta: int | None  # None quando é só simulação
    id_area: int
    area: str
    referencia_espacial: str
    latitude: float
    longitude: float
    total_ocorrencias: int
    nivel: Literal["normal", "moderada", "alta"]
    motivo: Literal["novo", "escalada", "crescimento"]
    destinatarios_total: int
    status: str  # nao_enviado (simulação), enviado, parcial, falhou ou simulado (SMTP não configurado)


class VerificacaoOut(BaseModel):
    executado: bool
    simulado: bool
    motivo: str | None
    areas_verificadas: int
    areas_sem_contato: list[int]
    alertas: list[AlertaDetectadoOut]


# ---------------------------------------------------------------- avisos ao cidadão (item 6)
class NotificacaoOut(BaseModel):
    id_notificacao: int
    id_ocorrencia: int
    status_anterior: str
    status_novo: str
    mensagem: str
    lida_em: datetime | None
    criado_em: datetime


class PaginaNotificacoes(BaseModel):
    total: int
    limite: int
    deslocamento: int
    nao_lidas: int  # quantos avisos ainda não lidos a pessoa tem no total (não só nesta página)
    itens: list[NotificacaoOut]


class MarcadasOut(BaseModel):
    marcadas: int
