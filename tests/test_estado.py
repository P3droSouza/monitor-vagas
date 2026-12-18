from datetime import UTC, date, datetime, timedelta

from monitor_vagas.estado import Estado, carregar_estado, inicio_da_janela, registrar, salvar_estado
from tests.conftest import vaga


def test_janela_primeira_execucao_3_dias():
    agora = datetime(2026, 12, 18, 10, tzinfo=UTC)
    assert inicio_da_janela(Estado(ultima_execucao=None, vistas={}), agora) == agora - timedelta(days=3)


def test_janela_limitada_a_3_dias():
    agora = datetime(2026, 12, 18, 10, tzinfo=UTC)
    e = Estado(ultima_execucao=agora - timedelta(days=10), vistas={})
    assert inicio_da_janela(e, agora) == agora - timedelta(days=3)


def test_janela_desde_ultima_execucao():
    agora = datetime(2026, 12, 18, 10, tzinfo=UTC)
    e = Estado(ultima_execucao=agora - timedelta(days=1), vistas={})
    assert inicio_da_janela(e, agora) == agora - timedelta(days=1)


def test_registrar_poda_90_dias():
    e = Estado(ultima_execucao=None, vistas={"velha": date(2026, 9, 1), "nova": date(2026, 12, 1)})
    e2 = registrar(e, [vaga(fonte="gupy", id_fonte="9")], date(2026, 12, 18))
    assert set(e2.vistas) == {"nova", "gupy:9"}


def test_estado_inexistente(tmp_path):
    assert carregar_estado(tmp_path / "nao.json") == Estado(ultima_execucao=None, vistas={})


def test_salvar_e_carregar(tmp_path):
    e = Estado(ultima_execucao=datetime(2026, 12, 18, 10, tzinfo=UTC), vistas={"b": date(2026, 12, 1), "a": date(2026, 12, 2)})
    salvar_estado(e, tmp_path / "d" / "e.json")
    assert carregar_estado(tmp_path / "d" / "e.json") == e
    texto = (tmp_path / "d" / "e.json").read_text(encoding="utf-8")
    assert texto.index('"a"') < texto.index('"b"')  # ordenado: diffs limpos no Git
