"""Nota de 0 a 100 por regras. A interface Avaliador permite um avaliador com IA no futuro."""

import re
from typing import Protocol

from monitor_vagas.alertas import detectar_alertas
from monitor_vagas.localizacao import classificar_grupo
from monitor_vagas.modelos import Avaliacao, Grupo, Vaga
from monitor_vagas.perfil import Perfil
from monitor_vagas.texto import contem_termo, normalizar

ROTULO_GRUPO = {
    Grupo.EXTERIOR_REMOTO: "remoto exterior",
    Grupo.BRASIL_REMOTO: "remoto Brasil",
    Grupo.SALVADOR_HIBRIDO: "híbrido Salvador",
    Grupo.SALVADOR_PRESENCIAL: "presencial Salvador",
}


class Avaliador(Protocol):
    def avaliar(self, vaga: Vaga) -> Avaliacao: ...


def _primeiro_termo(titulo: str, termos: list[str]) -> str | None:
    """Primeiro termo da lista presente no título, na grafia (com ou sem acento) usada no título."""
    for termo in termos:
        if contem_termo(titulo, termo):
            grafias = [t for t in termos if normalizar(t) == normalizar(termo)]
            return next((g for g in grafias if g.lower() in titulo.lower()), termo)
    return None


def _como_no_titulo(titulo: str, termo: str) -> str:
    m = re.search(re.escape(termo), titulo, re.IGNORECASE)
    return m.group(0) if m else termo


class AvaliadorRegras:
    def __init__(self, perfil: Perfil):
        self.perfil = perfil

    def avaliar(self, vaga: Vaga) -> Avaliacao:
        p, pesos = self.perfil, self.perfil.pesos
        titulo = vaga.titulo
        texto = f"{titulo} {vaga.descricao or ''}"
        nota = 0
        somou: list[str] = []
        tirou: list[str] = []

        if area := _primeiro_termo(titulo, p.termos_area):
            nota += pesos.area
            somou.append(area)
        if nivel := _primeiro_termo(titulo, p.termos_nivel):
            nota += pesos.nivel
            somou.append(nivel)

        principais = [r for r, sins in p.habilidades_principais.items() if any(contem_termo(texto, s) for s in sins)]
        nota += min(len(principais) * pesos.principal, pesos.principal_max)
        somou += principais
        bonus = [r for r, sins in p.habilidades_bonus.items() if any(contem_termo(texto, s) for s in sins)]
        nota += min(len(bonus) * pesos.bonus, pesos.bonus_max)
        somou += bonus

        grupo = classificar_grupo(vaga, p)
        nota += pesos.local.get(grupo.value, 0)
        if grupo in ROTULO_GRUPO:
            somou.append(ROTULO_GRUPO[grupo])

        texto_norm = normalizar(texto)
        if any(re.search(padrao, texto_norm) for padrao in p.termos_experiencia):
            nota += pesos.experiencia
            tirou.append("pede 3+ anos")
        fora = next((t for t in p.tecnologias_fora if contem_termo(titulo, t)), None)
        if fora:
            nota += pesos.tecnologia_fora
            tirou.append(_como_no_titulo(titulo, fora))

        return Avaliacao(
            nota=max(0, min(100, nota)),
            grupo=grupo,
            somou=somou,
            tirou=tirou,
            alertas=detectar_alertas(vaga, p),
        )


def criar_avaliador(perfil: Perfil) -> Avaliador:
    if perfil.avaliador != "regras":
        raise ValueError(f"avaliador '{perfil.avaliador}' não existe; a v1 só tem 'regras'")
    return AvaliadorRegras(perfil)
