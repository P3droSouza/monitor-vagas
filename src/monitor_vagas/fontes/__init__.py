"""Fontes de vagas. Cada fonte devolve vagas publicadas desde uma data."""

from datetime import datetime
from typing import Protocol

from monitor_vagas.modelos import Vaga


class Fonte(Protocol):
    nome: str

    def coletar(self, desde: datetime) -> list[Vaga]: ...


class ChaveAusente(Exception):
    """A fonte precisa de uma variável de ambiente (chave/senha) que não foi configurada."""

    def __init__(self, variavel: str):
        super().__init__(variavel)
        self.variavel = variavel
