"""JSearch (RapidAPI): agrega vagas do Google for Jobs. Precisa de RAPIDAPI_KEY.

A chave vai no cabeçalho X-RapidAPI-Key, nunca na URL. Cota gratuita pequena: ver perfil.yaml.
"""

from datetime import datetime

import httpx

from monitor_vagas.fontes._comum import construir, data_utc, dentro_da_janela, local_exterior, salario_de_campos, unicos
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte

URL = "https://jsearch.p.rapidapi.com/search"
HOST = "jsearch.p.rapidapi.com"
PERIODO = {"YEAR": "annual", "MONTH": "monthly", "HOUR": "hourly"}


class FonteJSearch:
    nome = "jsearch"

    def __init__(self, config: ConfigFonte, cliente: httpx.Client, chave: str):
        self.config = config
        self.cliente = cliente
        self.chave = chave

    def _vaga(self, j: dict) -> Vaga:
        pais = (j.get("job_country") or "").upper() or None
        remoto = bool(j.get("job_is_remote"))
        local = ", ".join(p for p in (j.get("job_city"), j.get("job_state"), j.get("job_country")) if p)
        if remoto and pais != "BR":
            local = local_exterior(local)
        moeda = j.get("job_salary_currency") or ("BRL" if pais == "BR" else "USD")
        return Vaga(
            fonte=self.nome,
            id_fonte=j["job_id"],
            titulo=j["job_title"],
            empresa=j.get("employer_name") or "",
            local=local,
            pais=pais,
            modalidade="remoto" if remoto else None,
            salario=salario_de_campos(j.get("job_min_salary"), j.get("job_max_salary"), moeda,
                                      PERIODO.get(j.get("job_salary_period") or "", "")),
            descricao=j.get("job_description") or None,
            links=[j["job_apply_link"]],
            publicada_em=data_utc(j.get("job_posted_at_datetime_utc")),
        )

    def coletar(self, desde: datetime) -> list[Vaga]:
        consultas = self.config.extra.get("consultas") or [{"query": b, "country": "br"} for b in self.config.buscas or []]
        cabecalhos = {"X-RapidAPI-Key": self.chave, "X-RapidAPI-Host": HOST}
        vagas: list[Vaga] = []
        for consulta in consultas:
            params = {"page": 1, "num_pages": 1, "date_posted": "3days", **consulta}
            resposta = self.cliente.get(URL, params=params, headers=cabecalhos)
            resposta.raise_for_status()
            vagas += construir(resposta.json().get("data"), self._vaga, self.nome)
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]
