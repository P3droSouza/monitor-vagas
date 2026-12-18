"""Normalização e busca de termos em texto livre."""

import re
import unicodedata
from collections.abc import Iterable
from functools import lru_cache

_ESPACOS = re.compile(r"\s+")


def normalizar(s: str | None) -> str:
    """Minúsculas, sem acentos e com espaços colapsados. Mantém símbolos como # . +"""
    if not s:
        return ""
    decomposto = unicodedata.normalize("NFKD", s)
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    return _ESPACOS.sub(" ", sem_acento.lower()).strip()


@lru_cache(maxsize=4096)
def _padrao(termo: str) -> re.Pattern[str]:
    # Lookarounds em vez de \b: funcionam com termos que começam/terminam em símbolo (c#, .net)
    return re.compile(rf"(?<!\w){re.escape(normalizar(termo))}(?!\w)")


def contem_termo(texto: str | None, termo: str) -> bool:
    """O termo aparece como palavra inteira, ignorando acentos e maiúsculas?"""
    return bool(_padrao(termo).search(normalizar(texto)))


def termos_encontrados(texto: str | None, termos: Iterable[str]) -> list[str]:
    """Termos (na ordem dada, sem repetir) que aparecem como palavra inteira no texto."""
    norm = normalizar(texto)
    vistos: list[str] = []
    for termo in termos:
        if termo not in vistos and _padrao(termo).search(norm):
            vistos.append(termo)
    return vistos
