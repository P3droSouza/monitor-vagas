"""Normalização e busca de termos em texto livre."""

import re
import unicodedata

_ESPACOS = re.compile(r"\s+")


def normalizar(s: str | None) -> str:
    """Minúsculas, sem acentos e com espaços colapsados. Mantém símbolos como # . +"""
    if not s:
        return ""
    decomposto = unicodedata.normalize("NFKD", s)
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    return _ESPACOS.sub(" ", sem_acento.lower()).strip()
