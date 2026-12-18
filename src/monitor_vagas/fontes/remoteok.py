"""Remote OK: quadro de vagas remotas (API pública, sem chave).

Termos: link de volta para a vaga no Remote OK e menção ao Remote OK como fonte.
A API devolve o quadro inteiro (o 1º item é o aviso legal); a busca é feita aqui.
"""

from datetime import datetime

import httpx

from monitor_vagas.fontes._comum import construir, busca_casa, data_utc, dentro_da_janela, html_para_texto, local_exterior, salario_de_campos, unicos
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte

URL = "https://remoteok.com/api"


class FonteRemoteOK:
    nome = "remoteok"

    def __init__(self, config: ConfigFonte, cliente: httpx.Client):
        self.config = config
        self.cliente = cliente

    def _vaga(self, j: dict) -> Vaga:
        tags = [t for t in j.get("tags") or [] if t]
        descricao = html_para_texto(j.get("description")) or ""
        if tags:
            descricao = f"{descricao}\nTags: {', '.join(tags)}".strip()
        return Vaga(
            fonte=self.nome,
            id_fonte=str(j["id"]),
            titulo=j["position"],
            empresa=j.get("company") or "",
            local=local_exterior(j.get("location")),
            modalidade="remoto",
            salario=salario_de_campos(j.get("salary_min"), j.get("salary_max"), "USD", "annual"),
            descricao=descricao or None,
            links=[j["url"]],
            publicada_em=data_utc(j.get("date")),
        )

    def coletar(self, desde: datetime) -> list[Vaga]:
        resposta = self.cliente.get(URL)
        resposta.raise_for_status()
        buscas = self.config.buscas or []
        itens = [j for j in resposta.json() if isinstance(j, dict) and "position" in j]  # 1º item: aviso legal
        casam = [j for j in itens if busca_casa(f"{j['position']} {' '.join(map(str, j.get('tags') or []))}", buscas)]
        vagas = construir(casam, self._vaga, self.nome)
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]
