"""Adzuna: agregador com API oficial. Precisa de ADZUNA_APP_ID e ADZUNA_APP_KEY.

A API exige as chaves na URL: por isso o main só registra o tipo do erro, nunca a mensagem.
Salários marcados como estimados (salary_is_predicted=1) são ignorados.
"""

from datetime import datetime

import httpx

from monitor_vagas.fontes._comum import construir, data_utc, dentro_da_janela, html_para_texto, salario_de_campos, unicos
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte

URL = "https://api.adzuna.com/v1/api/jobs/"
MOEDA = {"br": "BRL", "us": "USD", "gb": "GBP", "ca": "CAD"}


class FonteAdzuna:
    nome = "adzuna"

    def __init__(self, config: ConfigFonte, cliente: httpx.Client, app_id: str, app_key: str):
        self.config = config
        self.cliente = cliente
        self.app_id = app_id
        self.app_key = app_key

    def _vaga(self, pais: str, j: dict) -> Vaga:
        estimado = str(j.get("salary_is_predicted") or "0") == "1"
        return Vaga(
            fonte=self.nome,
            id_fonte=str(j["id"]),
            titulo=html_para_texto(j["title"]) or j["title"],
            empresa=(j.get("company") or {}).get("display_name") or "",
            local=(j.get("location") or {}).get("display_name") or "",
            pais=pais.upper(),
            salario=None if estimado else salario_de_campos(j.get("salary_min"), j.get("salary_max"),
                                                            MOEDA.get(pais, "USD"), "annual"),
            descricao=html_para_texto(j.get("description")),
            links=[j["redirect_url"]],
            publicada_em=data_utc(j.get("created")),
        )

    def coletar(self, desde: datetime) -> list[Vaga]:
        vagas: list[Vaga] = []
        for pais in self.config.extra.get("paises", ["br"]):
            for busca in self.config.buscas or []:
                params = {"app_id": self.app_id, "app_key": self.app_key, "what": busca, "max_days_old": 3,
                          "results_per_page": 50, "sort_by": "date", "content-type": "application/json"}
                resposta = self.cliente.get(f"{URL}{pais}/search/1", params=params)
                resposta.raise_for_status()
                vagas += construir(resposta.json().get("results"), lambda j, p=pais: self._vaga(p, j), self.nome)
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]
