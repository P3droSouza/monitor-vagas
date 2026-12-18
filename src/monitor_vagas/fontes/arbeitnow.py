"""Arbeitnow: vagas da Europa, sobretudo Alemanha (API pública, sem chave).

Só as vagas marcadas como remotas interessam. A descrição vem com o HTML escapado.
Termos: pedem link de volta para o Arbeitnow (o e-mail mostra "via arbeitnow").
"""

import html
from datetime import datetime

import httpx

from monitor_vagas.fontes._comum import construir, data_utc, dentro_da_janela, html_para_texto, local_exterior, unicos
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte

URL = "https://www.arbeitnow.com/api/job-board-api"
PAGINAS = 3


class FonteArbeitnow:
    nome = "arbeitnow"

    def __init__(self, config: ConfigFonte, cliente: httpx.Client):
        self.config = config
        self.cliente = cliente

    def _vaga(self, j: dict) -> Vaga:
        return Vaga(
            fonte=self.nome,
            id_fonte=j["slug"],
            titulo=j["title"],
            empresa=j.get("company_name") or "",
            local=local_exterior(j.get("location")),
            modalidade="remoto",
            descricao=html_para_texto(html.unescape(j.get("description") or "")) or None,
            links=[j["url"]],
            publicada_em=data_utc(j.get("created_at")),
        )

    def coletar(self, desde: datetime) -> list[Vaga]:
        vagas: list[Vaga] = []
        for pagina in range(1, PAGINAS + 1):
            resposta = self.cliente.get(URL, params={"page": pagina})
            resposta.raise_for_status()
            corpo = resposta.json()
            lote = construir([j for j in corpo.get("data") or [] if j.get("remote")], self._vaga, self.nome)
            vagas += lote
            datas = [data_utc(j.get("created_at")) for j in corpo.get("data", [])]
            # a lista vem da mais nova para a mais antiga: para quando sair da janela
            if not (corpo.get("links") or {}).get("next") or any(d and d < desde for d in datas):
                break
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]
