"""Jooble: agregador com API REST (POST). Precisa de JOOBLE_KEY.

A chave fica no caminho da URL: o main só registra o tipo do erro. A cota pode não renovar,
por isso a fonte vem desligada no perfil.yaml até o Pedro confirmar o limite da chave.
"""

import re
from datetime import datetime

import httpx

from monitor_vagas.fontes._comum import construir, data_utc, dentro_da_janela, html_para_texto, interpretar_salario, unicos
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte


def _data(valor: str | None):
    if not valor:
        return None
    return data_utc(re.sub(r"(\.\d{6})\d+", r"\1", valor))  # a API manda 7 casas decimais


class FonteJooble:
    nome = "jooble"

    def __init__(self, config: ConfigFonte, cliente: httpx.Client, chave: str):
        self.config = config
        self.cliente = cliente
        self.chave = chave

    def _vaga(self, j: dict) -> Vaga:
        salario = j.get("salary") or ""
        if salario and not re.search(r"[R$€£]", salario):
            salario = f"R$ {salario}"
        return Vaga(
            fonte=self.nome,
            id_fonte=str(j["id"]),
            titulo=j["title"],
            empresa=j.get("company") or "",
            local=j.get("location") or "",
            pais="BR",
            salario=interpretar_salario(salario),
            descricao=html_para_texto(j.get("snippet")),
            links=[j["link"]],
            publicada_em=_data(j.get("updated")),
        )

    def coletar(self, desde: datetime) -> list[Vaga]:
        host = self.config.extra.get("host", "br.jooble.org")
        vagas: list[Vaga] = []
        for busca in self.config.buscas or []:
            resposta = self.cliente.post(f"https://{host}/api/{self.chave}",
                                         json={"keywords": busca, "location": self.config.extra.get("local", ""), "page": "1"})
            resposta.raise_for_status()
            vagas += construir(resposta.json().get("jobs"), self._vaga, self.nome)
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]
