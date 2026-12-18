"""Contrato que toda fonte de vagas cumpre (usado pelos testes de cada fonte)."""

from datetime import UTC, datetime

from monitor_vagas.modelos import Vaga
from tests.conftest import ANTIGO


def verificar_contrato(fonte, *, fonte_nome: str) -> list[Vaga]:
    vagas = fonte.coletar(ANTIGO)
    assert vagas, "a fonte não devolveu nenhuma vaga"
    ids = [v.id_fonte for v in vagas]
    assert len(ids) == len(set(ids)), "id_fonte repetido"
    for v in vagas:
        assert v.fonte == fonte_nome
        assert v.titulo.strip()
        assert v.links and v.links[0].startswith("https://")
        assert v.id_fonte
        assert "<p" not in (v.descricao or "") and "<div" not in (v.descricao or ""), "descrição com HTML"
    futuro = fonte.coletar(datetime(2100, 1, 1, tzinfo=UTC))
    assert all(v.publicada_em is None for v in futuro)
    return vagas
