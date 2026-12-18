import pytest

from monitor_vagas.fontes._comum import html_para_texto, interpretar_salario, local_exterior, unicos
from monitor_vagas.modelos import Salario
from tests.conftest import vaga


@pytest.mark.parametrize("texto,esperado", [
    ("$75k - $95k", Salario(minimo=75000, maximo=95000, moeda="USD", periodo="ano")),
    ("$14 - $20/hour", Salario(minimo=14, maximo=20, moeda="USD", periodo="hora")),
    ("$3.5k–$5k/month", Salario(minimo=3500, maximo=5000, moeda="USD", periodo="mes")),
    ("€40,000 - €50,000", Salario(minimo=40000, maximo=50000, moeda="EUR", periodo="ano")),
    ("R$ 1.800,00", Salario(minimo=1800, maximo=None, moeda="BRL", periodo="mes")),
    ("Competitive", None),
    ("", None),
])
def test_interpretar_salario(texto, esperado):
    assert interpretar_salario(texto) == esperado


@pytest.mark.parametrize("loc,esperado", [
    ("Worldwide", "Worldwide"),
    ("USA", "USA only"),
    ("Americas, LATAM, Canada, USA timezones", "Americas, LATAM, Canada, USA timezones"),
    ("Brazil", "Brazil"),
    ("", "Remote"),
])
def test_local_exterior(loc, esperado):
    assert local_exterior(loc) == esperado


def test_html_para_texto():
    assert html_para_texto("<div><p>Olá <b>mundo</b></p><p>linha</p></div>") == "Olá mundo\nlinha"
    assert html_para_texto(None) is None


def test_unicos_mantem_ordem():
    a, b, c = vaga(id_fonte="1"), vaga(id_fonte="2"), vaga(id_fonte="1", titulo="outra")
    assert unicos([a, b, c]) == [a, b]


def test_local_exterior_amer_inclui_brasil():
    assert local_exterior("Remote, AMER") == "Remote, AMER"
