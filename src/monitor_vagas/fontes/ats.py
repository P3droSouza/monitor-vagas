"""Páginas de carreira em ATS com API pública de vagas: Greenhouse, Lever e Ashby.

Cada fonte percorre config.extra["empresas"][<ats>]. Essas APIs devolvem todas as vagas da
empresa, então só entram títulos que casem com config.extra["termos_titulo"] (área ou nível,
preenchido pelo registro a partir do perfil). Empresa que dá 404 é pulada com um aviso no log.
"""

import html
import logging
from datetime import datetime

import httpx

from monitor_vagas.fontes._comum import (construir, data_utc, dentro_da_janela, html_para_texto, interpretar_salario,
                                         local_exterior, salario_de_campos, unicos)
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte
from monitor_vagas.texto import contem_termo

log = logging.getLogger(__name__)
MODALIDADE = {"remote": "remoto", "hybrid": "hibrido", "onsite": "presencial", "on-site": "presencial"}
PAISES = {"brazil": "BR", "brasil": "BR", "br": "BR"}
PERIODO_LEVER = {"per-year-salary": "annual", "per-month-salary": "monthly", "per-hour-wage": "hourly"}


def _nome_empresa(slug: str) -> str:
    return slug.replace("-", " ").replace("_", " ").title()


def _pais(texto: str | None) -> str | None:
    return PAISES.get((texto or "").strip().lower())


class _FonteATS:
    nome = ""

    def __init__(self, config: ConfigFonte, cliente: httpx.Client):
        self.config = config
        self.cliente = cliente
        self.termos = config.extra.get("termos_titulo") or []

    def _interessa(self, titulo: str) -> bool:
        return not self.termos or any(contem_termo(titulo, t) for t in self.termos)

    def _baixar(self, empresa: str):
        raise NotImplementedError

    def _itens(self, dados) -> list[dict]:
        raise NotImplementedError

    def _vaga(self, empresa: str, j: dict) -> Vaga | None:
        raise NotImplementedError

    def coletar(self, desde: datetime) -> list[Vaga]:
        vagas: list[Vaga] = []
        for empresa in self.config.extra.get("empresas", {}).get(self.nome, []):
            try:
                dados = self._baixar(empresa)
            except (httpx.HTTPError, ValueError) as erro:
                log.warning("%s: empresa '%s' com erro (%s), pulada", self.nome, empresa, type(erro).__name__)
                continue
            if dados is None:
                log.warning("%s: empresa '%s' não encontrada (404), pulada", self.nome, empresa)
                continue
            montadas = construir(self._itens(dados), lambda j, e=empresa: self._vaga(e, j), f"{self.nome}/{empresa}")
            vagas += [v for v in montadas if self._interessa(v.titulo)]
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]

    def _get(self, url: str, **params):
        resposta = self.cliente.get(url, params=params)
        if resposta.status_code == 404:
            return None
        resposta.raise_for_status()
        return resposta.json()


class FonteGreenhouse(_FonteATS):
    nome = "greenhouse"

    def _baixar(self, empresa):
        return self._get(f"https://boards-api.greenhouse.io/v1/boards/{empresa}/jobs", content="true")

    def _itens(self, dados):
        return dados.get("jobs", [])

    def _vaga(self, empresa, j):
        local = (j.get("location") or {}).get("name") or ""
        return Vaga(
            fonte=self.nome,
            id_fonte=f"{empresa}:{j['id']}",
            titulo=j["title"].strip(),
            empresa=j.get("company_name") or _nome_empresa(empresa),
            local=local,
            modalidade="remoto" if contem_termo(local, "remote") or contem_termo(local, "remoto") else None,
            descricao=html_para_texto(html.unescape(j.get("content") or "")) or None,
            links=[j["absolute_url"]],
            publicada_em=data_utc(j.get("first_published") or j.get("updated_at")),
        )


class FonteLever(_FonteATS):
    nome = "lever"

    def _baixar(self, empresa):
        for base in ("https://api.lever.co", "https://api.eu.lever.co"):
            dados = self._get(f"{base}/v0/postings/{empresa}", mode="json")
            if dados is not None:
                return dados
        return None

    def _itens(self, dados):
        return dados

    def _vaga(self, empresa, j):
        cat = j.get("categories") or {}
        modalidade = MODALIDADE.get((j.get("workplaceType") or "").lower())
        pais = _pais(j.get("country"))
        local = cat.get("location") or ""
        if modalidade == "remoto" and pais != "BR":
            local = local_exterior(local)
        faixa = j.get("salaryRange") or {}
        return Vaga(
            fonte=self.nome,
            id_fonte=j["id"],
            titulo=j["text"].strip(),
            empresa=_nome_empresa(empresa),
            local=local,
            pais=pais,
            modalidade=modalidade,
            salario=salario_de_campos(faixa.get("min"), faixa.get("max"), faixa.get("currency"),
                                      PERIODO_LEVER.get(faixa.get("interval") or "", "")),
            descricao=j.get("descriptionPlain") or None,
            links=[j["hostedUrl"]],
            publicada_em=data_utc(j["createdAt"] / 1000) if j.get("createdAt") else None,
        )


class FonteAshby(_FonteATS):
    nome = "ashby"

    def _baixar(self, empresa):
        return self._get(f"https://api.ashbyhq.com/posting-api/job-board/{empresa}", includeCompensation="true")

    def _itens(self, dados):
        return dados.get("jobs", [])

    def _vaga(self, empresa, j):
        if j.get("isListed") is False:
            return None
        local = j.get("location") or ""
        remoto = j.get("isRemote") or contem_termo(local, "remote")
        modalidade = "remoto" if remoto else MODALIDADE.get((j.get("workplaceType") or "").lower())
        pais = _pais(((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry"))
        if modalidade == "remoto" and pais != "BR":
            local = local_exterior(local)
        resumo = (j.get("compensation") or {}).get("compensationTierSummary")
        return Vaga(
            fonte=self.nome,
            id_fonte=j["id"],
            titulo=j["title"].strip(),
            empresa=_nome_empresa(empresa),
            local=local,
            pais=pais,
            modalidade=modalidade,
            salario=interpretar_salario(resumo),
            descricao=j.get("descriptionPlain") or html_para_texto(j.get("descriptionHtml")),
            links=[j["jobUrl"]],
            publicada_em=data_utc(j.get("publishedAt")),
        )
