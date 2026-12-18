"""Hacker News "Ask HN: Who is hiring?": comentários de nível 1 da thread do mês (API pública da Algolia)."""

import html
import re
from datetime import datetime

import httpx

from monitor_vagas.fontes._comum import construir, data_utc, dentro_da_janela, html_para_texto, unicos
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte
from monitor_vagas.texto import contem_termo

URL = "https://hn.algolia.com/api/v1/search_by_date"
TITULO_THREAD = "Ask HN: Who is hiring?"
_CARGO = ["engineer", "developer", "programmer", "dev", "intern", "internship", "junior", "new grad", "backend",
          "back-end", "frontend", "full stack", "fullstack", "devops", "sre", "software", "platform", "infrastructure",
          "estágio", "desenvolvedor"]
_REGIAO_OK = ["worldwide", "anywhere", "global", "latam", "latin america", "south america", "americas", "brazil", "brasil"]


def _local_remoto(campo: str) -> str:
    """'REMOTE (US)' -> 'US only'; 'Remote (Worldwide)' fica como está."""
    trecho = re.search(r"remote\s*\(([^)]*)\)", campo, flags=re.I)
    if trecho is None:
        return "Remote"
    regiao = trecho.group(1).strip()
    if any(contem_termo(regiao, t) for t in _REGIAO_OK):
        return trecho.group(0)
    return f"{regiao} only"


def interpretar_comentario_hn(texto_html: str, id_comentario: int, criado_em: datetime | None) -> Vaga | None:
    texto = html.unescape(texto_html or "")
    partes = [p for p in re.split(r"<p>", texto, flags=re.I) if p.strip()]
    if not partes:
        return None
    primeira = html_para_texto(partes[0]) or ""
    campos = [c.strip() for c in primeira.split("|") if c.strip()]
    if len(campos) < 3:
        return None
    empresa, resto = campos[0], campos[1:]
    titulo = next((c for c in resto if any(contem_termo(c, t) for t in _CARGO)), resto[0])
    remoto = next((c for c in resto if contem_termo(c, "remote")), None)
    if remoto:
        modalidade, local = "remoto", _local_remoto(remoto)
    else:
        juntos = " ".join(resto)
        modalidade = "hibrido" if contem_termo(juntos, "hybrid") else "presencial" if contem_termo(juntos, "onsite") else None
        local = next((c for c in resto if c != titulo), "")
    return Vaga(
        fonte="hackernews",
        id_fonte=str(id_comentario),
        titulo=titulo,
        empresa=empresa,
        local=local,
        modalidade=modalidade,
        descricao=html_para_texto(texto.replace("<p>", "\n<p>")),
        links=[f"https://news.ycombinator.com/item?id={id_comentario}"],
        publicada_em=criado_em,
    )


class FonteHackerNews:
    nome = "hackernews"

    def __init__(self, config: ConfigFonte, cliente: httpx.Client):
        self.config = config
        self.cliente = cliente

    def _thread_atual(self) -> int | None:
        resposta = self.cliente.get(URL, params={"tags": "story,author_whoishiring", "hitsPerPage": 5})
        resposta.raise_for_status()
        for h in resposta.json().get("hits", []):
            if (h.get("title") or "").startswith(TITULO_THREAD):
                return int(h["objectID"])
        return None

    def coletar(self, desde: datetime) -> list[Vaga]:
        thread = self._thread_atual()
        if thread is None:
            return []
        params = {"tags": f"comment,story_{thread}", "hitsPerPage": 1000,
                  "numericFilters": f"created_at_i>{int(desde.timestamp())}"}
        resposta = self.cliente.get(URL, params=params)
        resposta.raise_for_status()
        nivel_1 = [h for h in resposta.json().get("hits", []) if h.get("parent_id") == thread]  # sem respostas
        vagas = construir(nivel_1, lambda h: interpretar_comentario_hn(
            h.get("comment_text") or "", int(h["objectID"]), data_utc(h.get("created_at"))), self.nome)
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]
