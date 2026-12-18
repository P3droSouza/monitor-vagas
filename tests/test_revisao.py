"""Casos levantados na revisão final do branch."""

import email
import json
from collections import Counter
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import httpx
import pytest
import respx

from monitor_vagas.email_resumo import montar_email
from monitor_vagas.estado import Estado, inicio_da_janela
from monitor_vagas.fontes._comum import data_rfc2822, dentro_da_janela, interpretar_salario, local_exterior
from monitor_vagas.fontes.ats import FonteGreenhouse
from monitor_vagas.fontes.gmail_alertas import FonteGmailAlertas
from monitor_vagas.fontes.remotive import URL as URL_REMOTIVE, FonteRemotive
from monitor_vagas.localizacao import classificar_grupo
from monitor_vagas.modelos import Grupo
from tests.conftest import AGORA, ANTIGO, FIXTURES, av, cfg, fixture_bytes, vaga


# 1. local sem região não vira "X only"
@pytest.mark.parametrize("local", ["Remote", "Fully Remote", "Remote-friendly", "Distributed", "100% Remote", "Remoto"])
def test_local_sem_regiao_fica_como_esta(local, perfil):
    assert local_exterior(local) == local
    v = vaga(local=local_exterior(local), modalidade="remoto", titulo="Junior Backend Engineer")
    assert classificar_grupo(v, perfil) != Grupo.DESCARTAR


# 2. exceção de restrição olha só o local
def test_us_only_com_brasil_na_descricao_e_descartada(perfil):
    v = vaga(local="Remote (US only)", descricao="We serve customers in Brazil and across the Americas.")
    assert classificar_grupo(v, perfil) == Grupo.DESCARTAR


def test_remotive_usa_com_americas_na_descricao_e_descartada(perfil):
    v = vaga(fonte="remotive", local=local_exterior("USA"), modalidade="remoto", descricao="clients across the Americas")
    assert classificar_grupo(v, perfil) == Grupo.DESCARTAR


# 9 (regraduado para importante): vaga de Salvador não é descartada por frase de restrição
def test_vaga_em_salvador_com_must_be_located_nao_e_descartada(perfil):
    v = vaga(local="Salvador, BA", modalidade="hibrido", descricao="Candidates must be located in Salvador.")
    assert classificar_grupo(v, perfil) == Grupo.SALVADOR_HIBRIDO


# 3. item malformado não derruba a fonte
@respx.mock
def test_item_sem_url_e_pulado():
    dados = json.loads(fixture_bytes("remotive.json"))
    del dados["jobs"][0]["url"]
    dados["jobs"][1]["url"] = None
    respx.get(URL_REMOTIVE).mock(return_value=httpx.Response(200, json=dados))
    vagas = FonteRemotive(cfg(extra={"categorias": ["software-development"]}), httpx.Client()).coletar(ANTIGO)
    assert len(vagas) == len(dados["jobs"]) - 2


def test_salario_estranho_nao_levanta():
    assert interpretar_salario("$100.000.00") is None or interpretar_salario("$100.000.00").moeda == "USD"


@respx.mock
def test_empresa_com_erro_500_nao_derruba_as_outras(perfil):
    respx.get(url__startswith="https://boards-api.greenhouse.io/v1/boards/quebrada/").mock(return_value=httpx.Response(500))
    respx.get(url__startswith="https://boards-api.greenhouse.io/v1/boards/acme/").mock(
        return_value=httpx.Response(200, content=fixture_bytes("greenhouse.json")))
    fonte = FonteGreenhouse(cfg(extra={"empresas": {"greenhouse": ["quebrada", "acme"]},
                                       "termos_titulo": perfil.termos_area + perfil.termos_nivel}), httpx.Client())
    assert fonte.coletar(ANTIGO)


def _imap_com(*mensagens: bytes):
    falso = MagicMock()
    falso.search.return_value = ("OK", [b" ".join(str(i + 1).encode() for i in range(len(mensagens)))])
    falso.fetch.side_effect = [("OK", [(b"x", m)]) for m in mensagens]
    return falso


# 4. data sem fuso (-0000) e data inválida
def test_data_rfc2822_sempre_com_fuso_ou_none():
    assert data_rfc2822("Thu, 17 Dec 2026 09:00:00 -0000").tzinfo is not None
    assert data_rfc2822("isso não é data") is None and data_rfc2822(None) is None


def test_dentro_da_janela_aceita_data_sem_fuso():
    assert dentro_da_janela(vaga(publicada_em=datetime(2026, 12, 17, 9)), AGORA - timedelta(days=3))


def test_gmail_com_data_menos_zero_e_data_quebrada():
    bruto = (FIXTURES / "alerta_linkedin.eml").read_bytes()
    sem_fuso = bruto.replace(b"Date: Thu, 17 Dec 2026 09:00:00 -0300", b"Date: Thu, 17 Dec 2026 09:00:00 -0000")
    quebrada = bruto.replace(b"Date: Thu, 17 Dec 2026 09:00:00 -0300", b"Date: ontem")
    falso = _imap_com(sem_fuso, quebrada)
    vagas = FonteGmailAlertas(cfg(extra={"sites": ["linkedin"]}), "u", "s", conectar=lambda: falso).coletar(AGORA - timedelta(days=3))
    assert len(vagas) == 2  # mesmas 2 vagas nos dois e-mails; nenhum erro


# 5. janela fixa de 3 dias
def test_janela_sempre_3_dias():
    ontem = AGORA - timedelta(days=1)
    assert inicio_da_janela(Estado(ultima_execucao=ontem, vistas={}), AGORA) == AGORA - timedelta(days=3)


# 6. limite de vagas escolhe pela nota e avisa o que ficou de fora
def test_limite_escolhe_pela_nota_e_avisa(perfil):
    vagas = [av(Grupo.EXTERIOR_REMOTO, 50, id_fonte=str(i)) for i in range(45)] + [av(Grupo.SALVADOR_HIBRIDO, 90, id_fonte="ssa")]
    r = montar_email(vagas, 46, Counter(), [], perfil, AGORA.date())
    assert "[90]" in r.texto and r.texto.count("[50]") == 39
    assert "6 vagas com nota suficiente ficaram de fora" in r.texto


# 7. IMAP com timeout e job com limite de tempo
def test_imap_padrao_tem_timeout(monkeypatch):
    chamado = {}
    monkeypatch.setattr("imaplib.IMAP4_SSL", lambda *a, **kw: chamado.update(kw) or MagicMock())
    FonteGmailAlertas(cfg(extra={"sites": []}), "u", "s").coletar(AGORA)
    assert chamado.get("timeout")


def test_workflow_diario_tem_timeout():
    import yaml
    from tests.conftest import RAIZ
    wf = yaml.safe_load((RAIZ / ".github/workflows/diario.yml").read_text(encoding="utf-8"))
    assert wf["jobs"]["monitor"]["timeout-minutes"] <= 30
