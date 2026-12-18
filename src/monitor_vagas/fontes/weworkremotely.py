"""We Work Remotely: feeds RSS oficiais por categoria."""

import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime

import httpx

from monitor_vagas.fontes._comum import dentro_da_janela, html_para_texto, local_exterior, unicos
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte

CATEGORIAS_PADRAO = [
    "https://weworkremotely.com/categories/remote-back-end-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-devops-sysadmin-jobs.rss",
    "https://weworkremotely.com/categories/remote-full-stack-programming-jobs.rss",
]


def _texto(item: ET.Element, tag: str) -> str:
    return (item.findtext(tag) or "").strip()


class FonteWeWorkRemotely:
    nome = "weworkremotely"

    def __init__(self, config: ConfigFonte, cliente: httpx.Client):
        self.config = config
        self.cliente = cliente

    def _vaga(self, item: ET.Element) -> Vaga:
        empresa, _, cargo = _texto(item, "title").partition(":")
        if not cargo:
            empresa, cargo = "", empresa
        data = _texto(item, "pubDate")
        link = _texto(item, "link") or _texto(item, "guid")
        return Vaga(
            fonte=self.nome,
            id_fonte=link,
            titulo=cargo.strip(),
            empresa=empresa.strip(),
            local=local_exterior(_texto(item, "region")),
            modalidade="remoto",
            descricao=html_para_texto(_texto(item, "description")),
            links=[link],
            publicada_em=parsedate_to_datetime(data) if data else None,
        )

    def coletar(self, desde: datetime) -> list[Vaga]:
        vagas: list[Vaga] = []
        for url in self.config.extra.get("categorias", CATEGORIAS_PADRAO):
            resposta = self.cliente.get(url)
            resposta.raise_for_status()
            raiz = ET.fromstring(resposta.content)
            vagas += [self._vaga(item) for item in raiz.iter("item")]
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]
