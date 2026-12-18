"""Classificação da vaga em um grupo de localização (define a seção do e-mail)."""

import re

from monitor_vagas.modelos import Grupo, Vaga
from monitor_vagas.perfil import Perfil
from monitor_vagas.texto import contem_termo, normalizar

RESTRICOES = [
    "us only", "usa only", "u.s. only", "eu only", "uk only", "europe only", "canada only",
    "must be based in", "must reside in", "must be located in", "only candidates in", "us-based only",
]
EXCECOES_RESTRICAO = ["brazil", "brasil", "latam", "latin america", "south america", "americas", "amer"]
REMOTO = ["remote", "remoto", "remota", "home office", "100% remoto", "anywhere", "worldwide", "teletrabalho"]
INTERNACIONAL = ["latam", "latin america", "south america", "americas", "amer", "worldwide", "anywhere", "global"]
BRASIL = ["brasil", "brazil"]
HIBRIDO = ["hibrido", "hibrida", "hybrid"]
PRESENCIAL = ["presencial", "on-site", "onsite", "on site", "in-office", "in office"]
FONTES_SO_EXTERIOR = {"remotive"}

_UF = re.compile(
    r",\s*(ac|al|ap|am|ba|ce|df|es|go|ma|mt|ms|mg|pa|pb|pr|pe|pi|rj|rn|rs|ro|rr|sc|sp|se|to)(?!\w)"
)


def _algum(texto: str, termos: list[str]) -> bool:
    return any(contem_termo(texto, t) for t in termos)


def eh_brasileira(vaga: Vaga, perfil: Perfil) -> bool:
    """A vaga está no Brasil (pelo país informado ou pelo texto do local)?"""
    if vaga.pais:
        return vaga.pais.upper() == "BR"
    local = vaga.local
    return _algum(local, BRASIL) or bool(_UF.search(normalizar(local))) or contem_termo(local, perfil.cidade)


def classificar_grupo(vaga: Vaga, perfil: Perfil) -> Grupo:
    local_titulo = f"{vaga.local} {vaga.titulo}"
    tudo = f"{vaga.local} {vaga.descricao or ''}"

    # "X only" / "must be based in X" é restrição de país, salvo quando o local inclui o Brasil.
    # Vaga no Brasil nunca é descartada por essas frases ("must be located in Salvador").
    restrito = _algum(tudo, RESTRICOES) or contem_termo(vaga.local, "only")
    if restrito and not eh_brasileira(vaga, perfil) and not _algum(vaga.local, EXCECOES_RESTRICAO):
        return Grupo.DESCARTAR

    remoto = vaga.modalidade == "remoto" or _algum(local_titulo, REMOTO)
    if remoto:
        pais_exterior = vaga.pais is not None and vaga.pais.upper() != "BR"
        if pais_exterior or _algum(vaga.local, INTERNACIONAL) or vaga.fonte in FONTES_SO_EXTERIOR:
            return Grupo.EXTERIOR_REMOTO
        if eh_brasileira(vaga, perfil):
            return Grupo.BRASIL_REMOTO
        return Grupo.A_CONFERIR

    hibrido = vaga.modalidade == "hibrido" or _algum(local_titulo, HIBRIDO)
    presencial = vaga.modalidade == "presencial" or _algum(local_titulo, PRESENCIAL)
    if hibrido or presencial:
        if not contem_termo(vaga.local, perfil.cidade):
            return Grupo.DESCARTAR
        return Grupo.SALVADOR_HIBRIDO if hibrido else Grupo.SALVADOR_PRESENCIAL

    return Grupo.A_CONFERIR
