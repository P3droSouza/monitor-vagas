import pytest

from monitor_vagas.avaliador import AvaliadorRegras, criar_avaliador
from monitor_vagas.modelos import Grupo, Salario
from tests.conftest import vaga


def test_exemplo_exterior(perfil):
    v = vaga(titulo="Junior Backend Engineer", local="Remote (LATAM)", modalidade="remoto",
             descricao="We use Python, Docker and PostgreSQL.", salario=Salario(minimo=2500, moeda="USD"))
    a = AvaliadorRegras(perfil).avaliar(v)
    assert a.nota == 80
    assert a.grupo == Grupo.EXTERIOR_REMOTO
    assert a.somou == ["backend", "junior", "Python", "PostgreSQL", "Docker", "remoto exterior"]
    assert a.tirou == []


def test_exemplo_brasil(perfil):
    v = vaga(titulo="Estágio em Desenvolvimento Backend", local="Remoto", pais="BR",
             descricao="Stack: Java com Spring Boot e PostgreSQL. Formatura a partir de 12/2027.",
             salario=Salario(minimo=1800))
    a = AvaliadorRegras(perfil).avaliar(v)
    assert a.nota == 66
    assert a.grupo == Grupo.BRASIL_REMOTO
    assert "Java/Spring Boot" in a.somou
    assert a.alertas == ["formatura_apos_2027_06"]


def test_penalidades_e_limite_zero(perfil):
    v = vaga(titulo="Estágio PHP", local="Remoto", pais="BR", descricao="Mínimo de 3 anos de experiência")
    a = AvaliadorRegras(perfil).avaliar(v)
    assert a.nota == max(0, 10 + 20 - 25 - 20)
    assert a.tirou == ["pede 3+ anos", "PHP"]


def test_limite_cem_e_tetos(perfil):
    desc = " ".join(["python docker linux nginx postgresql java"] + ["javascript n8n cloudflare git sql shell"])
    v = vaga(titulo="Junior Backend Developer", local="Worldwide", modalidade="remoto", descricao=desc)
    assert AvaliadorRegras(perfil).avaliar(v).nota == 100


def test_so_titulo_nao_quebra(perfil):
    a = AvaliadorRegras(perfil).avaliar(vaga(titulo="Junior Developer", empresa="", local="", descricao=None))
    assert a.grupo == Grupo.A_CONFERIR and "sem_descricao" in a.alertas


def test_criar_avaliador_so_aceita_regras(perfil):
    assert isinstance(criar_avaliador(perfil), AvaliadorRegras)
    perfil.avaliador = "ia"
    with pytest.raises(ValueError):
        criar_avaliador(perfil)
