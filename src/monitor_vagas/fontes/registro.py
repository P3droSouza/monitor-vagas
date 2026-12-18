"""Monta as fontes ativas a partir do perfil e das variáveis de ambiente."""

from collections.abc import Callable, Mapping
from datetime import date

import httpx

from monitor_vagas.fontes import ChaveAusente, Fonte
from monitor_vagas.fontes.arbeitnow import FonteArbeitnow
from monitor_vagas.fontes.github_issues import FonteGitHubIssues
from monitor_vagas.fontes.hackernews import FonteHackerNews
from monitor_vagas.fontes.himalayas import FonteHimalayas
from monitor_vagas.fontes.jobicy import FonteJobicy
from monitor_vagas.fontes.remoteok import FonteRemoteOK
from monitor_vagas.fontes.remotive import FonteRemotive
from monitor_vagas.fontes.weworkremotely import FonteWeWorkRemotely
from monitor_vagas.perfil import ConfigFonte, Perfil

Fabrica = Callable[[ConfigFonte, Mapping[str, str], httpx.Client], Fonte]

FABRICAS: dict[str, Fabrica] = {
    "remotive": lambda cfg, env, cli: FonteRemotive(cfg, cli),
    "himalayas": lambda cfg, env, cli: FonteHimalayas(cfg, cli),
    "jobicy": lambda cfg, env, cli: FonteJobicy(cfg, cli),
    "remoteok": lambda cfg, env, cli: FonteRemoteOK(cfg, cli),
    "arbeitnow": lambda cfg, env, cli: FonteArbeitnow(cfg, cli),
    "weworkremotely": lambda cfg, env, cli: FonteWeWorkRemotely(cfg, cli),
    "hackernews": lambda cfg, env, cli: FonteHackerNews(cfg, cli),
    "github": lambda cfg, env, cli: FonteGitHubIssues(cfg, cli, (env.get("GITHUB_TOKEN") or "").strip() or None),
}


def exigir(env: Mapping[str, str], variavel: str) -> str:
    valor = (env.get(variavel) or "").strip()
    if not valor:
        raise ChaveAusente(variavel)
    return valor


def montar_fontes(perfil: Perfil, env: Mapping[str, str], cliente: httpx.Client, hoje: date) -> tuple[list[Fonte], list[str]]:
    fontes: list[Fonte] = []
    avisos: list[str] = []
    for nome, config in perfil.fontes.items():
        if not config.ativa or (config.dias_semana and hoje.weekday() not in config.dias_semana):
            continue
        fabrica = FABRICAS.get(nome)
        if fabrica is None:
            avisos.append(f"{nome.capitalize()}: fonte desconhecida")
            continue
        config = config.model_copy(update={"buscas": config.buscas or perfil.buscas_pt + perfil.buscas_en})
        try:
            fontes.append(fabrica(config, env, cliente))
        except ChaveAusente as erro:
            avisos.append(f"{nome.capitalize()}: chave não configurada ({erro.variavel})")
    return fontes, avisos
