import httpx
import pytest
import respx

from monitor_vagas.fontes import hackernews
from monitor_vagas.fontes.hackernews import FonteHackerNews, interpretar_comentario_hn
from monitor_vagas.fontes.weworkremotely import FonteWeWorkRemotely
from tests.conftest import AGORA, ANTIGO, cfg, fixture_bytes
from tests.contrato_fonte import verificar_contrato

URL_FIXTURE = "https://weworkremotely.com/categories/remote-back-end-programming-jobs.rss"


@respx.mock
def test_wwr_contrato():
    respx.get(URL_FIXTURE).mock(return_value=httpx.Response(200, content=fixture_bytes("wwr.xml")))
    fonte = FonteWeWorkRemotely(cfg(extra={"categorias": [URL_FIXTURE]}), httpx.Client())
    vagas = verificar_contrato(fonte, fonte_nome="weworkremotely")
    assert all(v.modalidade == "remoto" for v in vagas)
    assert vagas[0].empresa == "Collaboration.Ai" and vagas[0].titulo == "Senior Software Engineer"
    assert vagas[0].local == "Anywhere in the World"


@pytest.mark.parametrize("primeira_linha,titulo,empresa,remoto", [
    ("Acme | Junior Backend Engineer | Remote (Worldwide) | Full-time", "Junior Backend Engineer", "Acme", True),
    ("Foo Inc. | Software Engineer, New Grad | NYC, ONSITE", "Software Engineer, New Grad", "Foo Inc.", False),
    ("Bar | San Francisco | Backend Developer | Full-time", "Backend Developer", "Bar", False),
])
def test_hn_interpreta_primeira_linha(primeira_linha, titulo, empresa, remoto):
    v = interpretar_comentario_hn(f"<p>{primeira_linha}<p>Descrição...", 123, AGORA)
    assert (v.titulo, v.empresa, v.modalidade == "remoto") == (titulo, empresa, remoto)
    assert v.links == ["https://news.ycombinator.com/item?id=123"]


@pytest.mark.parametrize("linha,local", [
    ("Ojin | Staff Platform Engineer | HYBRID (Berlin) or REMOTE (CET ±2h) | Full-time", "CET ±2h only"),
    ("Osean Labs K.K. | Software Engineer | REMOTE (US) | Contract", "US only"),
    ("Acme | Junior Backend Engineer | Remote (Worldwide) | Full-time", "Remote (Worldwide)"),
    ("Acme | Junior Backend Engineer | Remote | Full-time", "Remote"),
])
def test_hn_remoto_com_regiao_vira_restricao(linha, local):
    assert interpretar_comentario_hn(linha, 1, AGORA).local == local


def test_hn_comentario_sem_pipes_e_ignorado():
    assert interpretar_comentario_hn("<p>Great thread, thanks!", 1, AGORA) is None
    assert interpretar_comentario_hn("Acme | hiring", 1, AGORA) is None


def test_hn_desescapa_html():
    v = interpretar_comentario_hn("New Lantern | Infrastructure &#x2F; Platform Engineer | SF | ONSITE<p>We&#x27;re hiring", 9, AGORA)
    assert v.titulo == "Infrastructure / Platform Engineer" and "We're hiring" in v.descricao


@respx.mock
def test_hn_contrato_so_comentarios_de_nivel_1():
    respx.get(hackernews.URL, params__contains={"tags": "story,author_whoishiring"}).mock(
        return_value=httpx.Response(200, content=fixture_bytes("hn_stories.json")))
    rota = respx.get(hackernews.URL, params__contains={"tags": "comment,story_50716606"}).mock(
        return_value=httpx.Response(200, content=fixture_bytes("hn_thread.json")))
    vagas = verificar_contrato(FonteHackerNews(cfg(), httpx.Client()), fonte_nome="hackernews")
    assert len(vagas) == 5 and rota.called
    assert {v.empresa for v in vagas} >= {"Exponent", "Ojin"}
