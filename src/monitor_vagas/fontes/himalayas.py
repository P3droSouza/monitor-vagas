"""Himalayas: vagas remotas (API pública, sem chave).

Termos: usar o applicationLink sem alterar e mostrar a Himalayas como fonte.
"""

from datetime import datetime

import httpx

from monitor_vagas.fontes._comum import construir, data_utc, dentro_da_janela, html_para_texto, local_exterior, salario_de_campos, unicos
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte

URL = "https://himalayas.app/jobs/api/search"


class FonteHimalayas:
    nome = "himalayas"

    def __init__(self, config: ConfigFonte, cliente: httpx.Client):
        self.config = config
        self.cliente = cliente

    def _vaga(self, j: dict) -> Vaga:
        paises = j.get("locationRestrictions") or []
        return Vaga(
            fonte=self.nome,
            id_fonte=j["guid"],
            titulo=j["title"],
            empresa=j.get("companyName") or "",
            local=local_exterior(", ".join(paises) or "Worldwide"),
            pais="BR" if paises == ["Brazil"] else None,
            modalidade="remoto",
            salario=salario_de_campos(j.get("minSalary"), j.get("maxSalary"), j.get("currency"), j.get("salaryPeriod")),
            descricao=html_para_texto(j.get("description")),
            links=[j["applicationLink"]],
            publicada_em=data_utc(j.get("pubDate")),
        )

    def coletar(self, desde: datetime) -> list[Vaga]:
        vagas: list[Vaga] = []
        for busca in self.config.buscas or []:
            params = {"q": busca, "sort": "recent", **self.config.extra.get("parametros", {})}
            resposta = self.cliente.get(URL, params=params)
            resposta.raise_for_status()
            vagas += construir(resposta.json().get("jobs"), self._vaga, self.nome)
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]
