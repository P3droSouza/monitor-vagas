import httpx
import pytest
import respx

from monitor_vagas.fontes.ats import FonteAshby, FonteGreenhouse, FonteLever
from monitor_vagas.localizacao import classificar_grupo
from monitor_vagas.modelos import Grupo
from tests.conftest import ANTIGO, cfg, fixture_bytes
from tests.contrato_fonte import verificar_contrato

GH = "https://boards-api.greenhouse.io/v1/boards/{}/jobs"
LV = "https://api.lever.co/v0/postings/{}"
LV_EU = "https://api.eu.lever.co/v0/postings/{}"
AB = "https://api.ashbyhq.com/posting-api/job-board/{}"


def _cfg(perfil, ats, empresas):
    return cfg(extra={"empresas": {ats: empresas}, "termos_titulo": perfil.termos_area + perfil.termos_nivel})


def _ok(url, arquivo):
    respx.get(url__startswith=url).mock(return_value=httpx.Response(200, content=fixture_bytes(arquivo)))


@pytest.mark.parametrize("classe,ats,url,arquivo", [
    (FonteGreenhouse, "greenhouse", GH, "greenhouse.json"),
    (FonteLever, "lever", LV, "lever.json"),
    (FonteAshby, "ashby", AB, "ashby.json"),
])
@respx.mock
def test_ats_contrato(perfil, classe, ats, url, arquivo):
    _ok(url.format("acme"), arquivo)
    verificar_contrato(classe(_cfg(perfil, ats, ["acme"]), httpx.Client()), fonte_nome=ats)


@respx.mock
def test_ats_empresa_inexistente_nao_derruba(perfil):
    respx.get(url__startswith=GH.format("nao-existe")).mock(return_value=httpx.Response(404))
    _ok(GH.format("acme"), "greenhouse.json")
    vagas = FonteGreenhouse(_cfg(perfil, "greenhouse", ["nao-existe", "acme"]), httpx.Client()).coletar(ANTIGO)
    assert vagas


@respx.mock
def test_ats_filtra_por_area_e_nivel(perfil):
    _ok(GH.format("acme"), "greenhouse.json")
    titulos = {v.titulo for v in FonteGreenhouse(_cfg(perfil, "greenhouse", ["acme"]), httpx.Client()).coletar(ANTIGO)}
    assert titulos == {"Creative Strategy Intern"}  # "Associate Data Engineer" e "Accounting..." não casam


@respx.mock
def test_greenhouse_desescapa_conteudo(perfil):
    _ok(GH.format("acme"), "greenhouse.json")
    v = FonteGreenhouse(_cfg(perfil, "greenhouse", ["acme"]), httpx.Client()).coletar(ANTIGO)[0]
    assert "&lt;" not in v.descricao and v.empresa and v.local == "São Paulo"


@respx.mock
def test_lever_tenta_url_da_ue(perfil):
    respx.get(url__startswith=LV.format("acme")).mock(return_value=httpx.Response(404))
    _ok(LV_EU.format("acme"), "lever.json")
    vagas = FonteLever(_cfg(perfil, "lever", ["acme"]), httpx.Client()).coletar(ANTIGO)
    assert {v.titulo for v in vagas} == {"(Senior) Product Manager - Platform & Risk (f/m/x)", "[Contractor] Senior QA Engineer (Desktop and Web)"}


@respx.mock
def test_lever_remoto_pais_e_restricao(perfil):
    _ok(LV.format("acme"), "lever.json")
    vagas = {v.local: v for v in FonteLever(_cfg(perfil, "lever", ["acme"]), httpx.Client()).coletar(ANTIGO)}
    assert vagas["Brazil"].pais == "BR" and vagas["Brazil"].modalidade == "remoto"
    assert classificar_grupo(vagas["Turkey only"], perfil) == Grupo.DESCARTAR


@respx.mock
def test_ashby_remoto_global(perfil):
    _ok(AB.format("acme"), "ashby.json")
    vagas = FonteAshby(_cfg(perfil, "ashby", ["acme"]), httpx.Client()).coletar(ANTIGO)
    assert {v.local for v in vagas} == {"Remote, Global"} and all(v.modalidade == "remoto" for v in vagas)
    assert all(v.empresa == "Acme" for v in vagas)
