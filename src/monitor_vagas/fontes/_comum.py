"""Utilidades compartilhadas pelas fontes."""

import logging
import re
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx
from bs4 import BeautifulSoup

from monitor_vagas.modelos import Salario, Vaga
from monitor_vagas.texto import contem_termo

log = logging.getLogger(__name__)
USER_AGENT = "monitor-vagas/1.0"
_BLOCOS = ["p", "div", "li", "br", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "ul", "ol"]
_INCLUSIVOS = ["worldwide", "anywhere", "latam", "latin america", "south america", "americas", "amer", "brazil", "brasil", "global"]


def cliente_http() -> httpx.Client:
    return httpx.Client(timeout=30, headers={"User-Agent": USER_AGENT}, follow_redirects=True)


def html_para_texto(html: str | None) -> str | None:
    if html is None:
        return None
    sopa = BeautifulSoup(html, "html.parser")
    for tag in sopa.find_all(_BLOCOS):
        tag.insert_after("\n")
    linhas = (linha.strip() for linha in sopa.get_text().splitlines())
    return "\n".join(l for l in linhas if l)


def construir(itens: Iterable, montar: Callable[[object], Vaga | None], fonte: str) -> list[Vaga]:
    """Monta as vagas uma a uma; um item malformado é pulado (e contado no log) sem derrubar a fonte."""
    vagas, pulados = [], 0
    for item in itens or []:
        try:
            vaga = montar(item)
        except Exception:  # noqa: BLE001 - formato inesperado num item não pode derrubar os outros
            pulados += 1
            continue
        if vaga is not None:
            vagas.append(vaga)
    if pulados:
        log.warning("%s: %d item(ns) com formato inesperado foram pulados", fonte, pulados)
    return vagas


def unicos(vagas: Iterable[Vaga]) -> list[Vaga]:
    vistos: set[str] = set()
    saida: list[Vaga] = []
    for v in vagas:
        if v.chave() not in vistos:
            vistos.add(v.chave())
            saida.append(v)
    return saida


def data_utc(valor: str | int | float | None) -> datetime | None:
    """ISO 8601 (com ou sem fuso) ou timestamp Unix -> datetime com fuso UTC."""
    if valor in (None, ""):
        return None
    if isinstance(valor, (int, float)):
        return datetime.fromtimestamp(valor, tz=UTC)
    d = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def data_rfc2822(valor: str | None) -> datetime | None:
    """Data de e-mail/RSS ('Thu, 17 Dec 2026 09:00:00 -0300') sempre com fuso; inválida vira None."""
    if not valor:
        return None
    try:
        d = parsedate_to_datetime(valor)
    except (TypeError, ValueError, IndexError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=UTC)  # '-0000' volta sem fuso


def dentro_da_janela(vaga: Vaga, desde: datetime) -> bool:
    if vaga.publicada_em is None:
        return True
    publicada = vaga.publicada_em if vaga.publicada_em.tzinfo else vaga.publicada_em.replace(tzinfo=UTC)
    return publicada >= desde


_SEM_REGIAO = re.compile(r"(?i)fully|100\s*%|remote|remoto|remota|distributed|friendly|first|work from home|home based|wfh|[-–/,()]")


def local_exterior(local: str | None) -> str:
    """Local de vaga remota internacional; marca 'only' quando a região não inclui o Brasil.

    Um local sem região nenhuma ('Remote', 'Fully Remote') fica como está: na dúvida, a vaga passa.
    """
    local = (local or "").strip()
    if not local:
        return "Remote"
    if not _SEM_REGIAO.sub("", local).strip():
        return local
    if any(contem_termo(local, t) for t in _INCLUSIVOS) or contem_termo(local, "only"):
        return local
    return f"{local} only"


_MOEDAS = [("R$", "BRL"), ("€", "EUR"), ("£", "GBP"), ("$", "USD")]
_NUMERO = re.compile(r"(\d+(?:[.,]\d+)*)\s*([kK])?")


def _numero(bruto: str, mil: bool) -> float:
    if mil:
        return float(bruto.replace(",", ".")) * 1000
    if "." in bruto and "," in bruto:
        decimal = "," if bruto.rfind(",") > bruto.rfind(".") else "."
        milhar = "." if decimal == "," else ","
        return float(bruto.replace(milhar, "").replace(decimal, "."))
    for sep in (",", "."):
        if sep in bruto:
            depois = bruto.split(sep)[-1]
            return float(bruto.replace(sep, "")) if len(depois) == 3 else float(bruto.replace(sep, "."))
    return float(bruto)


def interpretar_salario(texto: str | None) -> Salario | None:
    """Converte textos como '$75k - $95k', '$14/hour' ou 'R$ 1.800,00' em Salario (None se não entender)."""
    try:
        return _interpretar_salario(texto)
    except ValueError:
        return None


def _interpretar_salario(texto: str | None) -> Salario | None:
    if not texto:
        return None
    moeda = next((codigo for simbolo, codigo in _MOEDAS if simbolo in texto), None)
    numeros = [(m.group(1), bool(m.group(2))) for m in _NUMERO.finditer(texto)]
    if moeda is None or not numeros:
        return None
    valores = [_numero(b, k) for b, k in numeros[:2]]
    baixo = texto.lower()
    if re.search(r"hour|/hr\b|hora", baixo):
        periodo = "hora"
    elif re.search(r"month|m[eê]s|mensal", baixo):
        periodo = "mes"
    elif re.search(r"year|annual|ano|anual", baixo) or (moeda != "BRL" and (any(k for _, k in numeros) or valores[0] >= 15000)):
        periodo = "ano"
    else:
        periodo = "mes"
    return Salario(minimo=valores[0], maximo=valores[1] if len(valores) > 1 else None, moeda=moeda, periodo=periodo)


_PERIODOS = {"hour": "hora", "hourly": "hora", "month": "mes", "monthly": "mes",
             "year": "ano", "yearly": "ano", "annual": "ano", "annually": "ano"}


def salario_de_campos(minimo, maximo, moeda: str | None, periodo: str | None) -> Salario | None:
    """Salário vindo de campos separados (APIs que já estruturam min/max/moeda/período)."""
    valores = [float(v) if v not in (None, "", 0, "0") else None for v in (minimo, maximo)]
    per = _PERIODOS.get((periodo or "annual").strip().lower())
    if not any(valores) or not moeda or per is None:
        return None
    return Salario(minimo=valores[0], maximo=valores[1], moeda=moeda.upper(), periodo=per)


def busca_casa(texto: str, buscas: list[str]) -> bool:
    """Alguma busca tem todas as palavras presentes no texto (para fontes sem busca no servidor)."""
    return any(all(contem_termo(texto, palavra) for palavra in b.split()) for b in buscas)
