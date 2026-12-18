"""Remotive: vagas remotas internacionais (API pública).

Termos da API: no máximo 4 consultas por dia, link de volta para a vaga no Remotive
e menção ao Remotive como fonte (o e-mail mostra "via remotive").
"""

from datetime import datetime

import httpx

from monitor_vagas.fontes._comum import construir, data_utc, dentro_da_janela, html_para_texto, interpretar_salario, local_exterior, unicos
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte

URL = "https://remotive.com/api/remote-jobs"
CATEGORIAS_PADRAO = ["software-development", "devops"]


class FonteRemotive:
    nome = "remotive"

    def __init__(self, config: ConfigFonte, cliente: httpx.Client):
        self.config = config
        self.cliente = cliente

    def _vaga(self, j: dict) -> Vaga:
        return Vaga(
            fonte=self.nome,
            id_fonte=str(j["id"]),
            titulo=j["title"],
            empresa=j.get("company_name") or "",
            local=local_exterior(j.get("candidate_required_location")),
            modalidade="remoto",
            salario=interpretar_salario(j.get("salary")),
            descricao=html_para_texto(j.get("description")),
            links=[j["url"]],
            publicada_em=data_utc(j.get("publication_date")),
        )

    def coletar(self, desde: datetime) -> list[Vaga]:
        vagas: list[Vaga] = []
        for categoria in self.config.extra.get("categorias", CATEGORIAS_PADRAO):
            resposta = self.cliente.get(URL, params={"category": categoria})
            resposta.raise_for_status()
            vagas += construir(resposta.json().get("jobs"), self._vaga, self.nome)
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]
