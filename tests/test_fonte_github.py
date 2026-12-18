import httpx
import pytest
import respx

from monitor_vagas.fontes.github_issues import FonteGitHubIssues, interpretar_titulo
from tests.conftest import ANTIGO, cfg, fixture_bytes
from tests.contrato_fonte import verificar_contrato

URL = "https://api.github.com/repos/backend-br/vagas/issues"
CFG = dict(extra={"repositorios": ["backend-br/vagas"]})


@pytest.fixture
def api():
    with respx.mock as mock:
        mock.get(url__startswith=URL).mock(return_value=httpx.Response(200, content=fixture_bytes("github_issues.json")))
        yield mock


def _coletar(token=None):
    return FonteGitHubIssues(cfg(**CFG), httpx.Client(), token).coletar(ANTIGO)


def test_github_contrato(api):
    verificar_contrato(FonteGitHubIssues(cfg(**CFG), httpx.Client(), None), fonte_nome="github")


def test_github_ignora_pull_requests(api):
    vagas = _coletar()
    assert len(vagas) == 3 and all("/pull/" not in v.links[0] for v in vagas)


def test_github_etiquetas_viram_modalidade_e_pais(api):
    vagas = {v.id_fonte: v for v in _coletar()}
    estagio, recife = vagas["backend-br/vagas#12508"], vagas["backend-br/vagas#12507"]
    assert (estagio.modalidade, estagio.pais, estagio.local) == ("remoto", "BR", "Remoto")
    assert (recife.modalidade, recife.local) == ("hibrido", "Recife - Híbrido")
    assert estagio.empresa == "hsnlabs" and estagio.titulo == "Estágio em Engenharia de IA · Python"
    assert "Estagiário" in estagio.descricao  # etiquetas entram na descrição


def test_github_token_no_cabecalho(api):
    _coletar("tok")
    assert api.calls[0].request.headers["Authorization"] == "Bearer tok"
    assert "since" in str(api.calls[0].request.url)


def test_github_sem_token_sem_cabecalho(api):
    _coletar(None)
    assert "Authorization" not in api.calls[0].request.headers


@pytest.mark.parametrize("bruto,titulo,empresa,local", [
    ("[Remoto] Estágio Backend na Acme", "Estágio Backend", "Acme", "Remoto"),
    ("[Salvador - Híbrido] Dev Júnior Python @ Foo Tech", "Dev Júnior Python", "Foo Tech", "Salvador - Híbrido"),
    ("CTO / Head de Tecnologia (Equity) na Belluarah", "CTO / Head de Tecnologia (Equity)", "Belluarah", ""),
    ("[Remoto] Co-founder Técnico Backend (Concurso)", "Co-founder Técnico Backend (Concurso)", "", "Remoto"),
])
def test_interpretar_titulo(bruto, titulo, empresa, local):
    assert interpretar_titulo(bruto) == (titulo, empresa, local)
