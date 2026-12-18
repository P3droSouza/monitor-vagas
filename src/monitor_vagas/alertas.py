"""Avisos exibidos junto da vaga (não tiram pontos)."""

import re

from monitor_vagas.localizacao import eh_brasileira
from monitor_vagas.modelos import Vaga
from monitor_vagas.perfil import Perfil
from monitor_vagas.texto import contem_termo, normalizar

MESES = {
    "janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7,
    "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
_CHAVE_FORMATURA = re.compile(r"formatura|formad|conclus|graduat")
_DATAS = [
    (re.compile(r"(?<!\d)(\d{1,2})\s*/\s*(20\d\d)(?!\d)"), lambda m: (int(m[2]), int(m[1]))),
    (re.compile(r"([12])\s*o?\s*semestre\s*(?:de|/)?\s*(20\d\d)"), lambda m: (int(m[2]), 6 if m[1] == "1" else 12)),
    (re.compile(r"(20\d\d)\s*[./-]\s*([12])(?!\d)"), lambda m: (int(m[1]), 6 if m[2] == "1" else 12)),
    (re.compile(rf"({'|'.join(MESES)})\s*(?:de\s*)?(20\d\d)"), lambda m: (int(m[2]), MESES[m[1]])),
    (re.compile(r"(?<!\d)(20\d\d)(?!\d)"), lambda m: (int(m[1]), 1)),
]
INGLES_FLUENTE = ["ingles fluente", "ingles avancado", "fluencia em ingles", "fluent english", "english fluency", "fluent in english"]
CONTRACTOR = ["contractor", "pj", "freelance", "freelancer", "b2b"]


def _data_formatura(descricao: str) -> tuple[int, int] | None:
    """Primeira data (ano, mês) até 60 caracteres depois de uma menção a formatura/conclusão."""
    texto = normalizar(descricao)
    for chave in _CHAVE_FORMATURA.finditer(texto):
        janela = texto[chave.end(): chave.end() + 60]
        melhor = None
        for padrao, conv in _DATAS:
            m = padrao.search(janela)
            if m and (melhor is None or m.start() < melhor[0]):
                melhor = (m.start(), conv(m))
        if melhor:
            return melhor[1]
    return None


def detectar_alertas(vaga: Vaga, perfil: Perfil) -> list[str]:
    alertas: list[str] = []
    descricao = vaga.descricao or ""
    ano_f, mes_f = (int(x) for x in perfil.formatura.split("-"))

    data = _data_formatura(descricao) if descricao else None
    if data and data > (ano_f, mes_f):
        alertas.append(f"formatura_apos_{ano_f}_{mes_f:02d}")
    if vaga.salario is None or (vaga.salario.minimo is None and vaga.salario.maximo is None):
        alertas.append("salario_nao_informado")
    if eh_brasileira(vaga, perfil) and any(contem_termo(descricao, t) for t in INGLES_FLUENTE):
        alertas.append("ingles_fluente_exigido")
    if any(contem_termo(f"{vaga.titulo} {descricao}", t) for t in CONTRACTOR):
        alertas.append("contractor_pj")
    if not descricao.strip():
        alertas.append("sem_descricao")
    return alertas
