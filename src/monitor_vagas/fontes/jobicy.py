"""Jobicy: vagas remotas (API pública, sem chave).

Termos (fair use): creditar a Jobicy como fonte e manter o link da vaga na Jobicy.
"""

from datetime import datetime

import httpx

from monitor_vagas.fontes._comum import construir, data_utc, dentro_da_janela, html_para_texto, local_exterior, salario_de_campos, unicos
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte

URL = "https://jobicy.com/api/jobs"
CONSULTAS_PADRAO = [{"level": "entry-level,junior"}, {"type": "internship"}]


class FonteJobicy:
    nome = "jobicy"

    def __init__(self, config: ConfigFonte, cliente: httpx.Client):
        self.config = config
        self.cliente = cliente

    def _vaga(self, j: dict) -> Vaga:
        return Vaga(
            fonte=self.nome,
            id_fonte=str(j["id"]),
            titulo=j["jobTitle"],
            empresa=j.get("companyName") or "",
            local=local_exterior(j.get("jobGeo")),
            modalidade="remoto",
            salario=salario_de_campos(j.get("salaryMin"), j.get("salaryMax"), j.get("salaryCurrency"), j.get("salaryPeriod")),
            descricao=html_para_texto(j.get("jobDescription")),
            links=[j["url"]],
            publicada_em=data_utc(j.get("pubDate")),
        )

    def coletar(self, desde: datetime) -> list[Vaga]:
        vagas: list[Vaga] = []
        for consulta in self.config.extra.get("consultas", CONSULTAS_PADRAO):
            resposta = self.cliente.get(URL, params={"count": 100, **consulta})
            resposta.raise_for_status()
            vagas += construir(resposta.json().get("jobs"), self._vaga, self.nome)
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]
