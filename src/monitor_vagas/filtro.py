"""Filtro duro: descarta, antes de pontuar, o que claramente não serve. Na dúvida, passa."""

import re
from collections import Counter

from monitor_vagas.localizacao import classificar_grupo
from monitor_vagas.modelos import Grupo, Vaga
from monitor_vagas.perfil import Perfil
from monitor_vagas.salario import salario_mensal
from monitor_vagas.texto import contem_termo, normalizar

# Palavras-função características de cada idioma (já sem acento)
_PALAVRAS = {
    "pt": {"voce", "nao", "sao", "nossa", "nosso", "nossos", "com", "uma", "do", "da", "dos", "das", "ao", "em", "pelo", "pela", "equipe", "vaga"},
    "en": {"the", "and", "to", "of", "with", "you", "we", "our", "for", "is", "are", "will", "team"},
    "es": {"el", "los", "las", "del", "y", "con", "una", "nuestra", "nuestro", "usted", "equipo", "trabajo", "puesto"},
    "de": {"und", "die", "der", "das", "wir", "mit", "fur", "sie", "ist", "eine", "ein", "bei"},
    "fr": {"le", "les", "des", "et", "nous", "vous", "avec", "pour", "est", "une", "dans"},
}
_TAMANHO_MINIMO = 80


def _idioma_estrangeiro(descricao: str | None) -> bool:
    """True só quando a descrição é claramente de outro idioma (não pt nem en)."""
    if not descricao or len(descricao) < _TAMANHO_MINIMO:
        return False
    palavras = re.findall(r"[a-z]+", normalizar(descricao))
    contagem = {lingua: sum(p in conjunto for p in palavras) for lingua, conjunto in _PALAVRAS.items()}
    aceitos = max(contagem["pt"], contagem["en"])
    outros = max(contagem["es"], contagem["de"], contagem["fr"])
    return outros >= 3 and outros > 2 * aceitos


def _motivo(vaga: Vaga, perfil: Perfil) -> str | None:
    if any(contem_termo(vaga.titulo, t) for t in perfil.niveis_proibidos):
        return "nivel"
    if any(contem_termo(vaga.titulo, t) for t in perfil.termos_suporte):
        return "suporte"
    if classificar_grupo(vaga, perfil) == Grupo.DESCARTAR:
        return "localizacao"
    mensal = salario_mensal(vaga.salario)
    if mensal is not None and mensal < perfil.salario_minimo_brl:
        return "salario"
    if _idioma_estrangeiro(vaga.descricao):
        return "idioma"
    return None


def filtrar(vagas: list[Vaga], perfil: Perfil) -> tuple[list[Vaga], Counter[str]]:
    aprovadas: list[Vaga] = []
    descartes: Counter[str] = Counter()
    for vaga in vagas:
        motivo = _motivo(vaga, perfil)
        if motivo:
            descartes[motivo] += 1
        else:
            aprovadas.append(vaga)
    return aprovadas, descartes
