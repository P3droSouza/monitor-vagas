"""Estado persistido entre execuções: quando rodou por último e quais vagas já foram vistas."""

import json
from datetime import date, datetime, timedelta
from pathlib import Path

from pydantic import BaseModel

from monitor_vagas.modelos import Vaga

JANELA_MAXIMA = timedelta(days=3)
RETENCAO = timedelta(days=90)


class Estado(BaseModel):
    ultima_execucao: datetime | None = None
    vistas: dict[str, date] = {}


def carregar_estado(caminho: Path) -> Estado:
    if not Path(caminho).exists():
        return Estado(ultima_execucao=None, vistas={})
    return Estado.model_validate_json(Path(caminho).read_text(encoding="utf-8"))


def salvar_estado(estado: Estado, caminho: Path) -> None:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    dados = json.loads(estado.model_dump_json())
    caminho.write_text(json.dumps(dados, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def inicio_da_janela(estado: Estado, agora: datetime) -> datetime:
    """Sempre olha 3 dias para trás. As vagas já vistas evitam repetição; assim uma fonte que falhou
    num dia, ou uma vaga indexada com atraso pelo agregador, ainda é coletada nos dias seguintes."""
    return agora - JANELA_MAXIMA


def registrar(estado: Estado, vagas: list[Vaga], hoje: date) -> Estado:
    vistas = {k: d for k, d in estado.vistas.items() if hoje - d <= RETENCAO}
    for v in vagas:
        for chave in [v.chave(), *v.chaves_fundidas]:
            vistas.setdefault(chave, hoje)
    return estado.model_copy(update={"vistas": vistas})
