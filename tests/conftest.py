from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import carregar_perfil

RAIZ = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"

AGORA = datetime(2026, 12, 18, 10, tzinfo=UTC)
HOJE = date(2026, 12, 18)
ANTIGO = datetime(2000, 1, 1, tzinfo=UTC)


@pytest.fixture
def perfil():
    return carregar_perfil(RAIZ / "perfil.yaml")


def vaga(**kw) -> Vaga:
    kw.setdefault("fonte", "t")
    kw.setdefault("titulo", "Dev Jr")
    kw.setdefault("links", ["u"])
    return Vaga(**kw)


def cfg(**kw):
    from monitor_vagas.perfil import ConfigFonte
    return ConfigFonte(**kw)


def fixture_bytes(nome: str) -> bytes:
    return (FIXTURES / nome).read_bytes()
