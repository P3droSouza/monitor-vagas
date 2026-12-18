"""Montagem e envio do e-mail-resumo diário."""

import smtplib
from collections import Counter
from dataclasses import dataclass
from datetime import date
from email.message import EmailMessage

from jinja2 import Environment, PackageLoader, select_autoescape

from monitor_vagas.modelos import Grupo, Salario, VagaAvaliada
from monitor_vagas.perfil import Perfil

ROTULO_SECAO = {
    Grupo.EXTERIOR_REMOTO: "🌎 EXTERIOR · REMOTO",
    Grupo.BRASIL_REMOTO: "🇧🇷 BRASIL · REMOTO",
    Grupo.SALVADOR_HIBRIDO: "🏢 SALVADOR · HÍBRIDO",
    Grupo.SALVADOR_PRESENCIAL: "📍 SALVADOR · PRESENCIAL",
    Grupo.A_CONFERIR: "📋 LOCALIZAÇÃO A CONFERIR",
}
ORDEM = list(ROTULO_SECAO)
ROTULO_DESCARTE = {"nivel": "nível", "suporte": "suporte", "localizacao": "localização", "salario": "salário", "idioma": "idioma"}
ROTULO_ALERTA = {
    "salario_nao_informado": "Salário não informado",
    "ingles_fluente_exigido": "Pede inglês fluente",
    "contractor_pj": "Contractor/PJ",
    "sem_descricao": "📝 sem descrição",
}
SIMBOLO = {"BRL": "R$", "USD": "US$", "EUR": "€", "GBP": "£"}
SUFIXO = {"mes": "/mês", "ano": "/ano", "hora": "/hora"}
NOTA_ALTA = 70

_ambiente = Environment(
    loader=PackageLoader("monitor_vagas", "templates"),
    autoescape=select_autoescape(enabled_extensions=("html.j2",), default_for_string=False),
    trim_blocks=True,
    lstrip_blocks=True,
)


@dataclass
class Resumo:
    assunto: str
    html: str
    texto: str


def _valor(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def formatar_salario(s: Salario | None) -> str:
    if s is None or (s.minimo is None and s.maximo is None):
        return "salário não informado"
    valores = [v for v in (s.minimo, s.maximo) if v is not None]
    texto = f"{SIMBOLO.get(s.moeda, s.moeda)} " + "–".join(_valor(v) for v in valores)
    if s.moeda == "BRL" and s.periodo == "mes":
        return texto
    return texto + SUFIXO[s.periodo]


def _alerta(codigo: str) -> str:
    if codigo.startswith("formatura_apos_"):
        ano, mes = codigo.removeprefix("formatura_apos_").split("_")
        return f"Exige formatura após {mes}/{ano}"
    return ROTULO_ALERTA.get(codigo, codigo)


def _item(va: VagaAvaliada) -> dict:
    v, a = va.vaga, va.avaliacao
    resto = [p for p in (v.empresa, v.local, formatar_salario(v.salario)) if p]
    return {
        "nota": a.nota,
        "titulo": v.titulo,
        "resto": " · ".join(resto),
        "cabecalho": " · ".join([v.titulo, *resto]),
        "somou": " · ".join(a.somou),
        "tirou": " · ".join(a.tirou),
        "alertas": " · ".join(_alerta(c) for c in a.alertas),
        "links": [{"url": url, "via": v.fonte if i == 0 else None} for i, url in enumerate(v.links)],
    }


def montar_email(avaliadas: list[VagaAvaliada], coletadas: int, descartes: Counter[str], falhas: list[str],
                 perfil: Perfil, hoje: date) -> Resumo | None:
    boas = [va for va in avaliadas if va.avaliacao.nota >= perfil.nota_minima_email and va.avaliacao.grupo in ORDEM]
    if not boas:
        return None
    # o limite escolhe as de maior nota (de qualquer seção); depois agrupa por localização
    boas.sort(key=lambda va: -va.avaliacao.nota)
    fora = max(0, len(boas) - perfil.max_vagas_email)
    boas = sorted(boas[: perfil.max_vagas_email], key=lambda va: (ORDEM.index(va.avaliacao.grupo), -va.avaliacao.nota))

    secoes = []
    for grupo in ORDEM:
        itens = [_item(va) for va in boas if va.avaliacao.grupo == grupo]
        if itens:
            secoes.append({"rotulo": ROTULO_SECAO[grupo], "itens": itens})

    n, altas = len(boas), sum(va.avaliacao.nota >= NOTA_ALTA for va in boas)
    vagas_txt = "1 vaga nova" if n == 1 else f"{n} vagas novas"
    assunto = f"🔎 {vagas_txt} · {altas} com nota {NOTA_ALTA}+ · {hoje:%d/%m}"
    contexto = {
        "assunto": assunto,
        "secoes": secoes,
        "coletadas": coletadas,
        "total": n,
        "descartes": ", ".join(f"{ROTULO_DESCARTE.get(k, k)}: {c}" for k, c in descartes.most_common() if c),
        "falhas": falhas,
        "fora": fora,
        "limite": perfil.max_vagas_email,
    }
    return Resumo(
        assunto=assunto,
        html=_ambiente.get_template("resumo.html.j2").render(contexto),
        texto=_ambiente.get_template("resumo.txt.j2").render(contexto),
    )


def enviar_email(resumo: Resumo, usuario: str, senha_app: str, destino: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = resumo.assunto
    msg["From"] = usuario
    msg["To"] = destino
    msg.set_content(resumo.texto)
    msg.add_alternative(resumo.html, subtype="html")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60) as smtp:
        smtp.login(usuario, senha_app)
        smtp.send_message(msg)
