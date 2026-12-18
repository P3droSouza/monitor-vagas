import pytest

from monitor_vagas.modelos import Salario
from monitor_vagas.salario import salario_mensal


@pytest.mark.parametrize("sal,esperado", [
    (Salario(minimo=1800, maximo=2200), 1800),
    (Salario(minimo=None, maximo=1500), 1500),
    (Salario(minimo=10, periodo="hora"), 1760),
    (Salario(minimo=24000, periodo="ano"), 2000),
    (Salario(minimo=3000, moeda="USD"), None),
    (None, None),
])
def test_salario_mensal(sal, esperado):
    assert salario_mensal(sal) == esperado
