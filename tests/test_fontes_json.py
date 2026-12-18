import json

import httpx
import pytest
import respx

from monitor_vagas.fontes import arbeitnow, himalayas, jobicy, remoteok
from monitor_vagas.fontes.arbeitnow import FonteArbeitnow
from monitor_vagas.fontes.himalayas import FonteHimalayas
from monitor_vagas.fontes.jobicy import FonteJobicy
from monitor_vagas.fontes.remoteok import FonteRemoteOK
from monitor_vagas.modelos import Salario
from monitor_vagas.texto import contem_termo
from tests.conftest import ANTIGO, cfg, fixture_bytes
from tests.contrato_fonte import verificar_contrato

CASOS = [
    (FonteHimalayas, himalayas.URL, "himalayas.json", "himalayas"),
    (FonteJobicy, jobicy.URL, "jobicy.json", "jobicy"),
    (FonteRemoteOK, remoteok.URL, "remoteok.json", "remoteok"),
    (FonteArbeitnow, arbeitnow.URL, "arbeitnow.json", "arbeitnow"),
]


def _mock(url, arquivo):
    return respx.get(url__startswith=url).mock(return_value=httpx.Response(200, content=fixture_bytes(arquivo)))


@pytest.mark.parametrize("classe,url,arquivo,nome", CASOS)
@respx.mock
def test_contrato(classe, url, arquivo, nome):
    _mock(url, arquivo)
    verificar_contrato(classe(cfg(buscas=["python", "support", "engineer", "manager", "devops"]), httpx.Client()), fonte_nome=nome)


@respx.mock
def test_remoteok_ignora_item_de_aviso_legal():
    _mock(remoteok.URL, "remoteok.json")
    vagas = FonteRemoteOK(cfg(buscas=["python", "marketing", "product"]), httpx.Client()).coletar(ANTIGO)
    assert len(vagas) == 3 and all(v.titulo for v in vagas)


@respx.mock
def test_remoteok_filtra_por_busca_localmente():
    _mock(remoteok.URL, "remoteok.json")
    vagas = FonteRemoteOK(cfg(buscas=["python"]), httpx.Client()).coletar(ANTIGO)
    assert vagas and all(contem_termo(v.titulo + " " + (v.descricao or ""), "python") for v in vagas)


@respx.mock
def test_remoteok_local_us_only_vira_restricao():
    _mock(remoteok.URL, "remoteok.json")
    locais = {v.local for v in FonteRemoteOK(cfg(buscas=["product", "marketing"]), httpx.Client()).coletar(ANTIGO)}
    assert locais == {"US Only", "Remote"}


@respx.mock
def test_arbeitnow_so_remotas_e_sem_html_escapado():
    _mock(arbeitnow.URL, "arbeitnow.json")
    vagas = FonteArbeitnow(cfg(), httpx.Client()).coletar(ANTIGO)
    assert len(vagas) == 2 and all(v.modalidade == "remoto" for v in vagas)
    assert all("&lt;" not in v.descricao and "<div" not in v.descricao for v in vagas)


@respx.mock
def test_himalayas_restrita_ao_brasil_e_brasileira():
    _mock(himalayas.URL, "himalayas.json")
    vagas = FonteHimalayas(cfg(buscas=["junior"]), httpx.Client()).coletar(ANTIGO)
    assert [v.pais for v in vagas] == ["BR", "BR", None]
    assert vagas[2].local == "Spain only"


@respx.mock
def test_himalayas_salario_e_uma_consulta_por_busca():
    dados = json.loads(fixture_bytes("himalayas.json"))
    dados["jobs"][0].update(minSalary=2500, maxSalary=3000, currency="BRL", salaryPeriod="monthly")
    rota = respx.get(url__startswith=himalayas.URL).mock(return_value=httpx.Response(200, json=dados))
    vagas = FonteHimalayas(cfg(buscas=["python", "java"]), httpx.Client()).coletar(ANTIGO)
    assert rota.call_count == 2
    assert vagas[0].salario == Salario(minimo=2500, maximo=3000, moeda="BRL", periodo="mes")


@respx.mock
def test_jobicy_salario_mensal_e_niveis():
    rota = _mock(jobicy.URL, "jobicy.json")
    vagas = FonteJobicy(cfg(), httpx.Client()).coletar(ANTIGO)
    assert "level=entry-level%2Cjunior" in str(rota.calls[0].request.url)
    coach = next(v for v in vagas if v.id_fonte == "155499")
    assert coach.salario == Salario(minimo=50, maximo=1000, moeda="USD", periodo="mes")
    assert coach.local == "USA only"
