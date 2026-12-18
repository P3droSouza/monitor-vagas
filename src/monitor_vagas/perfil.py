"""Leitura e validação do perfil.yaml."""

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel


class Pesos(BaseModel):
    area: int
    nivel: int
    principal: int
    principal_max: int
    bonus: int
    bonus_max: int
    local: dict[str, int]
    experiencia: int
    tecnologia_fora: int


class ConfigFonte(BaseModel):
    ativa: bool = True
    buscas: list[str] | None = None        # sem valor: usa buscas_pt + buscas_en
    dias_semana: list[int] | None = None   # 0 = segunda; sem valor: todo dia
    extra: dict[str, Any] = {}


class Perfil(BaseModel):
    avaliador: str
    cidade: str
    formatura: str
    salario_minimo_brl: float
    nota_minima_email: int
    max_vagas_email: int
    niveis_proibidos: list[str]
    termos_suporte: list[str]
    termos_area: list[str]
    termos_nivel: list[str]
    habilidades_principais: dict[str, list[str]]
    habilidades_bonus: dict[str, list[str]]
    tecnologias_fora: list[str]
    termos_experiencia: list[str]
    pesos: Pesos
    buscas_pt: list[str]
    buscas_en: list[str]
    fontes: dict[str, ConfigFonte] = {}


def carregar_perfil(caminho: Path = Path("perfil.yaml")) -> Perfil:
    dados = yaml.safe_load(Path(caminho).read_text(encoding="utf-8")) or {}
    return Perfil.model_validate(dados)
