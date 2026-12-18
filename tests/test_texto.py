import pytest

from monitor_vagas.texto import contem_termo, termos_encontrados


@pytest.mark.parametrize("texto,termo,esperado", [
    ("Desenvolvedor JavaScript", "java", False),
    ("Dev Java Jr", "java", True),
    ("Analista SRS", "sr", False),
    ("Dev Sr.", "sr", True),
    ("ESTÁGIO em TI", "estagio", True),
    ("Vaga C# pleno", "c#", True),
    ("Experiência com .NET", ".net", True),
    ("planet", ".net", False),
    ("Node.js e Python", "node.js", True),
    ("Spring Boot 3", "spring boot", True),
])
def test_contem_termo(texto, termo, esperado):
    assert contem_termo(texto, termo) is esperado


def test_termos_encontrados_sem_repetir():
    assert termos_encontrados("Python python Docker", ["python", "docker", "nginx"]) == ["python", "docker"]
