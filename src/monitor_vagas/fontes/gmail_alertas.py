"""Alertas de vaga que chegam no Gmail (LinkedIn, Indeed, Glassdoor), lidos por IMAP em modo somente leitura.

Nunca faz requisição aos sites: só lê os links que estão no e-mail e tira os parâmetros de rastreio.
IMAP: select(readonly=True) e BODY.PEEK[] (não marca como lido); nada de store/expunge/copy/move.
"""

import email
import imaplib
import re
from collections.abc import Callable
from datetime import datetime
from email.message import Message
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup, Tag

from monitor_vagas.fontes._comum import construir, data_rfc2822, dentro_da_janela, unicos
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte

REMETENTES = {
    "linkedin": "jobalerts-noreply@linkedin.com",
    "indeed": "indeed.com",
    "glassdoor": "glassdoor.com",
}
_MESES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _linkedin(url: str) -> tuple[str, str] | None:
    m = re.match(r"https://(?:www\.)?linkedin\.com/(?:comm/)?jobs/view/(\d+)", url)
    return (m.group(1), f"https://www.linkedin.com/jobs/view/{m.group(1)}/") if m else None


def _indeed(url: str) -> tuple[str, str] | None:
    partes = urlsplit(url)
    if not re.fullmatch(r"(?:[a-z]{2}\.|www\.)?indeed\.com", partes.netloc):
        return None
    jk = parse_qs(partes.query).get("jk")
    return (jk[0], f"https://{partes.netloc}/viewjob?jk={jk[0]}") if jk else None


def _glassdoor(url: str) -> tuple[str, str] | None:
    partes = urlsplit(url)
    if not re.fullmatch(r"www\.glassdoor\.com(?:\.br)?", partes.netloc):
        return None
    jl = parse_qs(partes.query).get("jobListingId") or parse_qs(partes.query).get("jl")
    return (jl[0], f"https://{partes.netloc}/partner/jobListing.htm?jobListingId={jl[0]}") if jl else None


def _html(msg: Message) -> str | None:
    for parte in msg.walk():
        if parte.get_content_type() == "text/html":
            carga = parte.get_payload(decode=True) or b""
            return carga.decode(parte.get_content_charset() or "utf-8", errors="replace")
    return None


def _linhas(no: Tag) -> list[str]:
    return [l.strip() for l in no.get_text("\n").splitlines() if l.strip()]


def _cartao(link: Tag, ids_do_link: Callable[[Tag], str | None]) -> list[str]:
    """Linhas de texto do menor bloco em volta do link que não tenha links de outras vagas."""
    meu_id, atual, melhor = ids_do_link(link), link, [link.get_text(" ", strip=True)]
    while atual.parent is not None and atual.parent.name not in ("body", "html", "[document]"):
        atual = atual.parent
        outros = {ids_do_link(a) for a in atual.find_all("a", href=True)} - {None, meu_id}
        if outros:
            break
        melhor = _linhas(atual)
        if len(melhor) > 1:
            break
    return melhor


def _fazer_parser(site: str, interpretar: Callable[[str], tuple[str, str] | None]):
    def parser(msg: Message) -> list[Vaga]:
        corpo = _html(msg)
        if not corpo:
            return []
        data = data_rfc2822(msg["Date"])
        sopa = BeautifulSoup(corpo, "html.parser")
        id_de = lambda a: (interpretar(a["href"]) or (None,))[0]  # noqa: E731
        vistos: dict[str, Vaga] = {}
        for a in sopa.find_all("a", href=True):
            achado = interpretar(a["href"])
            titulo = a.get_text(" ", strip=True)
            if achado is None or not titulo or achado[0] in vistos:
                continue
            linhas = _cartao(a, id_de)
            resto = linhas[linhas.index(titulo) + 1:] if titulo in linhas else linhas[1:]
            if resto and " · " in resto[0]:
                empresa, _, local = resto[0].partition(" · ")
            else:
                empresa, local = (resto + ["", ""])[:2]
            vistos[achado[0]] = Vaga(fonte=f"gmail_{site}", id_fonte=achado[0], titulo=titulo, empresa=empresa.strip(),
                                     local=local.strip(), descricao=None, links=[achado[1]], publicada_em=data)
        return list(vistos.values())
    return parser


PARSERS: dict[str, Callable[[Message], list[Vaga]]] = {
    "linkedin": _fazer_parser("linkedin", _linkedin),
    "indeed": _fazer_parser("indeed", _indeed),
    "glassdoor": _fazer_parser("glassdoor", _glassdoor),
}


class FonteGmailAlertas:
    nome = "gmail_alertas"

    def __init__(self, config: ConfigFonte, usuario: str, senha_app: str,
                 conectar: Callable[[], imaplib.IMAP4_SSL] | None = None):
        self.config = config
        self.usuario = usuario
        self.senha_app = senha_app
        self.conectar = conectar or (lambda: imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=60))

    def coletar(self, desde: datetime) -> list[Vaga]:
        conexao = self.conectar()
        vagas: list[Vaga] = []
        try:
            conexao.login(self.usuario, self.senha_app)
            conexao.select("INBOX", readonly=True)
            dia = f"{desde.day:02d}-{_MESES[desde.month - 1]}-{desde.year}"
            for site in self.config.extra.get("sites", list(PARSERS)):
                _, dados = conexao.search(None, f'(FROM "{REMETENTES[site]}" SINCE {dia})')
                for numero in (dados[0] or b"").split():
                    _, partes = conexao.fetch(numero, "(BODY.PEEK[])")
                    mensagens = [email.message_from_bytes(p[1]) for p in partes if isinstance(p, tuple)]
                    for lote in construir(mensagens, lambda m, s=site: PARSERS[s](m), f"gmail_{site}"):
                        vagas += lote
        finally:
            try:
                conexao.logout()
            except Exception:  # noqa: BLE001 - fechar a conexão nunca deve mascarar o erro original
                pass
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]
