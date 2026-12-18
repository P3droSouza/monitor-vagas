"""Modelos de dados compartilhados por todo o pipeline."""

import hashlib
from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel

from monitor_vagas.texto import normalizar


class Grupo(StrEnum):
    """Grupo de localização. A ordem de declaração é a ordem das seções do e-mail."""

    EXTERIOR_REMOTO = "exterior_remoto"
    BRASIL_REMOTO = "brasil_remoto"
    SALVADOR_HIBRIDO = "salvador_hibrido"
    SALVADOR_PRESENCIAL = "salvador_presencial"
    A_CONFERIR = "a_conferir"
    DESCARTAR = "descartar"


class Salario(BaseModel):
    minimo: float | None = None
    maximo: float | None = None
    moeda: str = "BRL"
    periodo: Literal["hora", "mes", "ano"] = "mes"


class Vaga(BaseModel):
    fonte: str
    id_fonte: str | None = None
    titulo: str
    empresa: str = ""
    local: str = ""
    pais: str | None = None
    modalidade: Literal["remoto", "hibrido", "presencial"] | None = None
    salario: Salario | None = None
    descricao: str | None = None
    links: list[str]
    publicada_em: datetime | None = None
    chaves_fundidas: list[str] = []  # chaves de outras fontes fundidas nesta pela deduplicação

    def chave(self) -> str:
        if self.id_fonte:
            return f"{self.fonte}:{self.id_fonte}"
        base = "|".join(normalizar(x) for x in (self.empresa, self.titulo, self.local))
        return "h:" + hashlib.sha1(base.encode("utf-8")).hexdigest()


class Avaliacao(BaseModel):
    nota: int
    grupo: Grupo
    somou: list[str]
    tirou: list[str]
    alertas: list[str]


class VagaAvaliada(BaseModel):
    vaga: Vaga
    avaliacao: Avaliacao
