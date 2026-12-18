"""Monta as fontes ativas a partir do perfil e das variáveis de ambiente."""

from collections.abc import Callable, Mapping
from datetime import date

import httpx

from monitor_vagas.fontes import ChaveAusente, Fonte
from monitor_vagas.fontes.adzuna import FonteAdzuna
from monitor_vagas.fontes.arbeitnow import FonteArbeitnow
from monitor_vagas.fontes.ats import FonteAshby, FonteGreenhouse, FonteLever
from monitor_vagas.fontes.careerjet import FonteCareerjet
from monitor_vagas.fontes.gmail_alertas import FonteGmailAlertas
from monitor_vagas.fontes.github_issues import FonteGitHubIssues
from monitor_vagas.fontes.hackernews import FonteHackerNews
from monitor_vagas.fontes.himalayas import FonteHimalayas
from monitor_vagas.fontes.jobicy import FonteJobicy
from monitor_vagas.fontes.jooble import FonteJooble
from monitor_vagas.fontes.jsearch import FonteJSearch
from monitor_vagas.fontes.remoteok import FonteRemoteOK
from monitor_vagas.fontes.remotive import FonteRemotive
from monitor_vagas.fontes.weworkremotely import FonteWeWorkRemotely
from monitor_vagas.perfil import ConfigFonte, Perfil

Fabrica = Callable[[ConfigFonte, Mapping[str, str], httpx.Client], Fonte]

FABRICAS: dict[str, Fabrica] = {
    "gmail_alertas": lambda cfg, env, cli: _gmail(cfg, env),
    "jsearch": lambda cfg, env, cli: FonteJSearch(cfg, cli, exigir(env, "RAPIDAPI_KEY")),
    "adzuna": lambda cfg, env, cli: FonteAdzuna(cfg, cli, exigir(env, "ADZUNA_APP_ID"), exigir(env, "ADZUNA_APP_KEY")),
    "jooble": lambda cfg, env, cli: FonteJooble(cfg, cli, exigir(env, "JOOBLE_KEY")),
    "careerjet": lambda cfg, env, cli: FonteCareerjet(cfg, cli, exigir(env, "CAREERJET_KEY")),
    "remotive": lambda cfg, env, cli: FonteRemotive(cfg, cli),
    "himalayas": lambda cfg, env, cli: FonteHimalayas(cfg, cli),
    "jobicy": lambda cfg, env, cli: FonteJobicy(cfg, cli),
    "remoteok": lambda cfg, env, cli: FonteRemoteOK(cfg, cli),
    "arbeitnow": lambda cfg, env, cli: FonteArbeitnow(cfg, cli),
    "weworkremotely": lambda cfg, env, cli: FonteWeWorkRemotely(cfg, cli),
    "hackernews": lambda cfg, env, cli: FonteHackerNews(cfg, cli),
    "greenhouse": lambda cfg, env, cli: FonteGreenhouse(cfg, cli),
    "lever": lambda cfg, env, cli: FonteLever(cfg, cli),
    "ashby": lambda cfg, env, cli: FonteAshby(cfg, cli),
    "github": lambda cfg, env, cli: FonteGitHubIssues(cfg, cli, (env.get("GITHUB_TOKEN") or "").strip() or None),
}


ATS = {"greenhouse", "lever", "ashby"}


def exigir(env: Mapping[str, str], variavel: str) -> str:
    valor = (env.get(variavel) or "").strip()
    if not valor:
        raise ChaveAusente(variavel)
    return valor


def _gmail(cfg: ConfigFonte, env: Mapping[str, str]) -> Fonte:
    senha = exigir(env, "GMAIL_SENHA_APP")
    return FonteGmailAlertas(cfg, exigir(env, "GMAIL_USUARIO"), senha)


def montar_fontes(perfil: Perfil, env: Mapping[str, str], cliente: httpx.Client, hoje: date) -> tuple[list[Fonte], list[str]]:
    fontes: list[Fonte] = []
    avisos: list[str] = []
    for nome, config in perfil.fontes.items():
        if not config.ativa or (config.dias_semana and hoje.weekday() not in config.dias_semana):
            continue
        if nome == "ats":
            continue  # só guarda a lista de empresas usada por greenhouse/lever/ashby
        fabrica = FABRICAS.get(nome)
        if fabrica is None:
            avisos.append(f"{nome.capitalize()}: fonte desconhecida")
            continue
        extra = {**config.extra}
        if nome in ATS:  # fontes que trazem todas as vagas da empresa: filtrar pelo título
            extra.setdefault("termos_titulo", perfil.termos_area + perfil.termos_nivel)
            extra.setdefault("empresas", perfil.fontes.get("ats", ConfigFonte()).extra.get("empresas", {}))
        config = config.model_copy(update={"buscas": config.buscas or perfil.buscas_pt + perfil.buscas_en, "extra": extra})
        try:
            fontes.append(fabrica(config, env, cliente))
        except ChaveAusente as erro:
            avisos.append(f"{nome.capitalize()}: chave não configurada ({erro.variavel})")
    return fontes, avisos
