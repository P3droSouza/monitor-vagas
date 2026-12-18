"""Repositórios de vagas no GitHub (backend-br/vagas, frontendbr/vagas, devfsa/vagas): issues abertas via API REST."""

import re
from datetime import datetime

import httpx

from monitor_vagas.fontes._comum import construir, data_utc, dentro_da_janela, unicos
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import ConfigFonte
from monitor_vagas.texto import contem_termo, normalizar

API = "https://api.github.com/repos/{repo}/issues"
REPOSITORIOS_PADRAO = ["backend-br/vagas", "frontendbr/vagas", "devfsa/vagas"]
MODALIDADES = {"remoto": "remoto", "remote": "remoto", "100% remoto": "remoto",
               "hibrido": "hibrido", "hybrid": "hibrido", "presencial": "presencial", "alocado": "presencial"}
OUTROS_PAISES = ["portugal", "lisboa", "usa", "eua", "estados unidos", "europa", "europe", "canada", "alemanha",
                 "germany", "reino unido", "uk", "espanha", "spain", "irlanda", "holanda", "argentina", "mexico", "chile"]
_COLCHETE = re.compile(r"^\s*\[([^\]]*)\]\s*")
_EMPRESA = re.compile(r"\s(?:na|no|at|@)\s+([^\s][^·|]*?)\s*$", re.I)


def interpretar_titulo(bruto: str) -> tuple[str, str, str]:
    """'[Cidade - Modalidade] Cargo na Empresa' -> (cargo, empresa, local)."""
    local = ""
    m = _COLCHETE.match(bruto)
    if m:
        local, bruto = m.group(1).strip(), bruto[m.end():]
    empresa = ""
    m = _EMPRESA.search(bruto)
    if m and len(m.group(1).split()) <= 5:
        empresa, bruto = m.group(1).strip(), bruto[: m.start()]
    return bruto.strip(), empresa, local


class FonteGitHubIssues:
    nome = "github"

    def __init__(self, config: ConfigFonte, cliente: httpx.Client, token: str | None):
        self.config = config
        self.cliente = cliente
        self.token = token

    def _vaga(self, repo: str, issue: dict) -> Vaga:
        titulo, empresa, local = interpretar_titulo(issue["title"])
        etiquetas = [l["name"] for l in issue.get("labels") or []]
        modalidade = next((MODALIDADES[normalizar(e)] for e in etiquetas if normalizar(e) in MODALIDADES), None)
        estrangeira = any(contem_termo(f"{local} {titulo}", p) for p in OUTROS_PAISES)
        corpo = re.sub(r"<!--.*?-->", "", issue.get("body") or "", flags=re.S).strip()
        if etiquetas:
            corpo = f"{corpo}\n\nEtiquetas: {', '.join(etiquetas)}".strip()
        return Vaga(
            fonte=self.nome,
            id_fonte=f"{repo}#{issue['number']}",
            titulo=titulo,
            empresa=empresa,
            local=local,
            pais=None if estrangeira else "BR",
            modalidade=modalidade,
            descricao=corpo or None,
            links=[issue["html_url"]],
            publicada_em=data_utc(issue.get("created_at")),
        )

    def coletar(self, desde: datetime) -> list[Vaga]:
        cabecalhos = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if self.token:
            cabecalhos["Authorization"] = f"Bearer {self.token}"
        vagas: list[Vaga] = []
        for repo in self.config.extra.get("repositorios", REPOSITORIOS_PADRAO):
            params = {"state": "open", "since": desde.isoformat(), "per_page": 100, "sort": "created", "direction": "desc"}
            resposta = self.cliente.get(API.format(repo=repo), params=params, headers=cabecalhos)
            resposta.raise_for_status()
            vagas += construir([i for i in resposta.json() if "pull_request" not in i], lambda i, r=repo: self._vaga(r, i), self.nome)
        return [v for v in unicos(vagas) if dentro_da_janela(v, desde)]
