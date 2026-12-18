import json

import httpx
import pytest
import respx

from monitor_vagas.fontes import ChaveAusente, adzuna, careerjet, jooble, jsearch
from monitor_vagas.fontes.adzuna import FonteAdzuna
from monitor_vagas.fontes.careerjet import FonteCareerjet
from monitor_vagas.fontes.jooble import FonteJooble
from monitor_vagas.fontes.jsearch import FonteJSearch
from monitor_vagas.fontes.registro import FABRICAS
from monitor_vagas.modelos import Salario
from tests.conftest import ANTIGO, cfg, fixture_bytes
from tests.contrato_fonte import verificar_contrato


def _ok(metodo, url, arquivo):
    return respx.route(method=metodo, url__startswith=url).mock(return_value=httpx.Response(200, content=fixture_bytes(arquivo)))


CASOS = [
    (lambda: FonteJSearch(cfg(buscas=["x"]), httpx.Client(), "k"), "GET", jsearch.URL, "jsearch.json", "jsearch"),
    (lambda: FonteAdzuna(cfg(buscas=["x"]), httpx.Client(), "id", "k"), "GET", adzuna.URL, "adzuna.json", "adzuna"),
    (lambda: FonteJooble(cfg(buscas=["x"]), httpx.Client(), "k"), "POST", "https://br.jooble.org/api/", "jooble.json", "jooble"),
    (lambda: FonteCareerjet(cfg(buscas=["x"]), httpx.Client(), "k"), "GET", careerjet.URL, "careerjet.json", "careerjet"),
]


@pytest.mark.parametrize("fabrica,metodo,url,arquivo,nome", CASOS)
@respx.mock
def test_contrato(fabrica, metodo, url, arquivo, nome):
    _ok(metodo, url, arquivo)
    verificar_contrato(fabrica(), fonte_nome=nome)


@pytest.mark.parametrize("nome,variavel", [("jsearch", "RAPIDAPI_KEY"), ("adzuna", "ADZUNA_APP_ID"),
                                           ("jooble", "JOOBLE_KEY"), ("careerjet", "CAREERJET_KEY")])
def test_fabrica_sem_chave_levanta(perfil, nome, variavel):
    with pytest.raises(ChaveAusente, match=variavel):
        FABRICAS[nome](perfil.fontes[nome], {}, httpx.Client())


def test_adzuna_pede_as_duas_chaves(perfil):
    with pytest.raises(ChaveAusente, match="ADZUNA_APP_KEY"):
        FABRICAS["adzuna"](perfil.fontes["adzuna"], {"ADZUNA_APP_ID": "x"}, httpx.Client())


@respx.mock
def test_jsearch_salario_e_periodo():
    _ok("GET", jsearch.URL, "jsearch.json")
    v = next(v for v in FonteJSearch(cfg(buscas=["x"]), httpx.Client(), "k").coletar(ANTIGO) if v.salario)
    assert v.salario == Salario(minimo=3000, maximo=4000, moeda="BRL", periodo="mes")


@respx.mock
def test_jsearch_chave_no_cabecalho_e_consultas_do_perfil():
    rota = _ok("GET", jsearch.URL, "jsearch.json")
    consultas = [{"query": "desenvolvedor junior", "country": "br"}, {"query": "junior developer", "country": "us", "work_from_home": "true"}]
    vagas = FonteJSearch(cfg(extra={"consultas": consultas}), httpx.Client(), "segredo").coletar(ANTIGO)
    req = rota.calls[0].request
    assert "segredo" not in str(req.url) and req.headers["X-RapidAPI-Key"] == "segredo"
    assert rota.call_count == 2 and "work_from_home=true" in str(rota.calls[1].request.url)
    assert {v.modalidade for v in vagas} == {"remoto"}


@respx.mock
def test_adzuna_ignora_salario_estimado_e_converte_anual():
    _ok("GET", adzuna.URL, "adzuna.json")
    vagas = {v.id_fonte: v for v in FonteAdzuna(cfg(buscas=["x"]), httpx.Client(), "id", "k").coletar(ANTIGO)}
    assert vagas["4100000001"].salario == Salario(minimo=18000, maximo=18000, moeda="BRL", periodo="ano")
    assert vagas["4100000002"].salario is None
    assert vagas["4100000001"].titulo == "Estágio em Desenvolvimento Backend" and vagas["4100000001"].pais == "BR"


@respx.mock
def test_jooble_envia_json_e_le_salario_texto():
    rota = _ok("POST", "https://br.jooble.org/api/", "jooble.json")
    vagas = FonteJooble(cfg(buscas=["estagio ti"]), httpx.Client(), "k").coletar(ANTIGO)
    assert json.loads(rota.calls[0].request.content)["keywords"] == "estagio ti"
    assert vagas[0].salario == Salario(minimo=1200, moeda="BRL", periodo="mes") and vagas[0].pais == "BR"


@respx.mock
def test_careerjet_basic_auth_e_salario():
    rota = _ok("GET", careerjet.URL, "careerjet.json")
    vagas = FonteCareerjet(cfg(buscas=["x"]), httpx.Client(), "chave").coletar(ANTIGO)
    req = rota.calls[0].request
    assert req.headers["Authorization"].startswith("Basic ") and "chave" not in str(req.url)
    assert "locale_code=pt_BR" in str(req.url)
    assert vagas[0].salario == Salario(minimo=2500, maximo=2500, moeda="BRL", periodo="mes")
