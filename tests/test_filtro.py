import pytest

from monitor_vagas.filtro import filtrar
from monitor_vagas.modelos import Salario
from tests.conftest import vaga


@pytest.mark.parametrize("kw,motivo", [
    (dict(titulo="Desenvolvedor Backend Pleno"), "nivel"),
    (dict(titulo="Senior Python Engineer"), "nivel"),
    (dict(titulo="Dev Java Sr."), "nivel"),
    (dict(titulo="Software Engineer III"), "nivel"),
    (dict(titulo="Estágio em Suporte Técnico"), "suporte"),
    (dict(titulo="Help Desk Jr"), "suporte"),
    (dict(titulo="Dev Jr", local="Recife, PE", modalidade="presencial"), "localizacao"),
    (dict(titulo="Estágio Dev", salario=Salario(minimo=800)), "salario"),
    (dict(titulo="Desarrollador Junior", descricao="Buscamos desarrollador con experiencia en sistemas y trabajo en equipo para nuestra empresa"), "idioma"),
])
def test_descarta(kw, motivo, perfil):
    aprovadas, descartes = filtrar([vaga(**kw)], perfil)
    assert aprovadas == [] and descartes[motivo] == 1


@pytest.mark.parametrize("kw", [
    dict(titulo="Estágio Backend"),
    dict(titulo="Junior Developer", empresa="", local="", descricao=None),
    dict(titulo="Estágio Dev", salario=Salario(minimo=1000)),
    dict(titulo="Junior Dev", salario=Salario(minimo=900, moeda="USD")),
    dict(titulo="Dev Jr", local="Salvador, BA", modalidade="hibrido"),
    dict(titulo="Junior Backend Developer", descricao="We are looking for a junior developer to join our team and work with Python and Docker every day."),
    dict(titulo="Estágio em Desenvolvimento", descricao="Buscamos estudante de tecnologia para atuar com desenvolvimento de sistemas web em nossa equipe."),
])
def test_passa(kw, perfil):
    aprovadas, _ = filtrar([vaga(**kw)], perfil)
    assert len(aprovadas) == 1


def test_cargo_de_chefia_e_descartado(perfil):
    from monitor_vagas.filtro import filtrar
    aprovadas, motivos = filtrar([vaga(titulo="Chief Java Software Engineer"), vaga(titulo="Director of Engineering")], perfil)
    assert aprovadas == [] and motivos["nivel"] == 2
