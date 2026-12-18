"""Conversão de salário para um valor mensal de referência em BRL."""

from monitor_vagas.modelos import Salario

HORAS_POR_MES = 176  # 22 dias x 8 h


def salario_mensal(s: Salario | None) -> float | None:
    """Valor mensal em BRL (usa o mínimo, ou o máximo se faltar). None se não houver ou não for BRL."""
    if s is None or s.moeda.upper() != "BRL":
        return None
    valor = s.minimo if s.minimo is not None else s.maximo
    if valor is None:
        return None
    if s.periodo == "hora":
        return valor * HORAS_POR_MES
    if s.periodo == "ano":
        return valor / 12
    return valor
