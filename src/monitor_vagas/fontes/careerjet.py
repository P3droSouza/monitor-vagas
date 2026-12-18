"""Careerjet: agregador com API de parceiros (v4). Precisa de CAREERJET_KEY.

A chave vai por autenticação básica (usuário = chave, senha vazia), nunca na URL.
A API pede o IP e o navegador do usuário final; como o e-mail é pessoal, mandamos valores fixos.
"""

from datetime import datetime
from email.utils import parsedate_to_datetime

import httpx

from monitor_vagas.fontes._comum import USER_AGENT, dentro_da_janela, html_para_texto, salario_de_campos, unicos
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte

URL = "https://search.api.careerjet.net/v4/query"
PERIODO = {"Y": "annual", "M": "monthly", "H": "hourly"}


def _data(valor: str | None):
    try:
        return parsedate_to_datetime(valor) if valor else None
    except (TypeError, ValueError):
        return None


class FonteCareerjet:
    nome = "careerjet"

    def __init__(self, config: ConfigFonte, cliente: httpx.Client, chave: str):
        self.config = config
        self.cliente = cliente
        self.chave = chave

    def _vaga(self, j: dict) -> Vaga:
        return Vaga(
            fonte=self.nome,
            id_fonte=j["url"],
            titulo=j["title"],
            empresa=j.get("company") or "",
            local=j.get("locations") or "",
            pais="BR" if self.config.extra.get("locale", "pt_BR") == "pt_BR" else None,
            salario=salario_de_campos(j.get("salary_min"), j.get("salary_max"), j.get("salary_currency_code"),
                                      PERIODO.get(j.get("salary_type") or "", "")),
            descricao=html_para_texto(j.get("description")),
            links=[j["url"]],
            publicada_em=_data(j.get("date")),
        )

    def coletar(self, desde: datetime) -> list[Vaga]:
        vagas: list[Vaga] = []
        for busca in self.config.buscas or []:
            params = {"keywords": busca, "location": self.config.extra.get("local", ""),
                      "locale_code": self.config.extra.get("locale", "pt_BR"), "sort": "date", "page": 1,
                      "pagesize": 50, "user_ip": "127.0.0.1", "user_agent": USER_AGENT}
            resposta = self.cliente.get(URL, params=params, auth=(self.chave, ""))
            resposta.raise_for_status()
            vagas += [self._vaga(j) for j in resposta.json().get("jobs") or []]
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]
