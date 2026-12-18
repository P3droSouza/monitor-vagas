import httpx
import respx

from monitor_vagas.fontes.remotive import URL, FonteRemotive
from tests.conftest import ANTIGO, cfg, fixture_bytes
from tests.contrato_fonte import verificar_contrato


@respx.mock
def test_remotive_contrato():
    respx.get(URL).mock(return_value=httpx.Response(200, content=fixture_bytes("remotive.json")))
    vagas = verificar_contrato(FonteRemotive(cfg(buscas=["junior python"]), httpx.Client()), fonte_nome="remotive")
    assert all(v.modalidade == "remoto" for v in vagas)


@respx.mock
def test_remotive_uma_consulta_por_categoria_e_restricao_de_pais():
    rota = respx.get(URL).mock(return_value=httpx.Response(200, content=fixture_bytes("remotive.json")))
    vagas = FonteRemotive(cfg(extra={"categorias": ["software-development", "devops"]}), httpx.Client()).coletar(ANTIGO)
    assert rota.call_count == 2
    locais = {v.local for v in vagas}
    assert "USA only" in locais and "Worldwide" in locais
