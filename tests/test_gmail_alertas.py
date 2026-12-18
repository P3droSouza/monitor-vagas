import email
import re
from datetime import timedelta
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest

from monitor_vagas.fontes import ChaveAusente
from monitor_vagas.fontes.gmail_alertas import PARSERS, REMETENTES, FonteGmailAlertas
from monitor_vagas.fontes.registro import FABRICAS
from tests.conftest import AGORA, FIXTURES, cfg


def _msg(site):
    return email.message_from_bytes((FIXTURES / f"alerta_{site}.eml").read_bytes())


@pytest.mark.parametrize("site,padrao_link", [
    ("linkedin", r"https://www\.linkedin\.com/jobs/view/\d+/"),
    ("indeed", r"https://(br\.|www\.)?indeed\.com/.+"),
    ("glassdoor", r"https://www\.glassdoor\.com(\.br)?/.+"),
])
def test_parser_extrai_vagas(site, padrao_link):
    vagas = PARSERS[site](_msg(site))
    assert vagas
    for v in vagas:
        assert v.fonte == f"gmail_{site}" and v.titulo and v.descricao is None and v.id_fonte
        assert re.fullmatch(padrao_link, v.links[0])
        assert "tracking" not in v.links[0] and "utm_" not in v.links[0]


def test_linkedin_titulo_empresa_local():
    vagas = PARSERS["linkedin"](_msg("linkedin"))
    assert [(v.id_fonte, v.titulo, v.empresa, v.local) for v in vagas] == [
        ("4100000001", "Desenvolvedor Backend Júnior", "Acme Tecnologia", "Salvador, Bahia, Brasil (Híbrido)"),
        ("4100000002", "Estágio em DevOps", "Foo Labs", "Brasil (Remoto)"),
    ]
    assert vagas[0].publicada_em is not None


def test_indeed_empresa_e_local_em_linhas_separadas():
    v = PARSERS["indeed"](_msg("indeed"))[0]
    assert (v.id_fonte, v.empresa, v.local) == ("a1b2c3d4e5f60718", "Empresa Exemplo", "Salvador, BA")
    assert v.links == ["https://br.indeed.com/viewjob?jk=a1b2c3d4e5f60718"]


def test_glassdoor_id():
    v = PARSERS["glassdoor"](_msg("glassdoor"))[0]
    assert v.id_fonte == "1009000001" and v.empresa == "Empresa Glass"


def test_imap_somente_leitura():
    falso = MagicMock()
    falso.search.return_value = ("OK", [b"1"])
    falso.fetch.return_value = ("OK", [(b"1", (FIXTURES / "alerta_linkedin.eml").read_bytes())])
    vagas = FonteGmailAlertas(cfg(extra={"sites": ["linkedin"]}), "u", "s", conectar=lambda: falso).coletar(AGORA - timedelta(days=1))
    assert len(vagas) == 2
    falso.select.assert_called_once_with("INBOX", readonly=True)
    assert "PEEK" in falso.fetch.call_args.args[1]
    assert REMETENTES["linkedin"] in falso.search.call_args.args[-1] and "SINCE 17-Dec-2026" in falso.search.call_args.args[-1]
    for proibido in ("store", "expunge", "copy", "move"):
        assert not getattr(falso, proibido).called
    falso.logout.assert_called_once()


def test_imap_fecha_conexao_mesmo_com_erro():
    falso = MagicMock()
    falso.search.side_effect = RuntimeError("caiu")
    with pytest.raises(RuntimeError):
        FonteGmailAlertas(cfg(extra={"sites": ["linkedin"]}), "u", "s", conectar=lambda: falso).coletar(AGORA)
    falso.logout.assert_called_once()


def test_email_que_nao_e_alerta_devolve_vazio():
    msg = email.message_from_string("Subject: oi\n\nolá")
    assert all(p(msg) == [] for p in PARSERS.values())


def test_fabrica_sem_credenciais(perfil):
    with pytest.raises(ChaveAusente, match="GMAIL_SENHA_APP"):
        FABRICAS["gmail_alertas"](perfil.fontes["gmail_alertas"], {}, httpx.Client())
