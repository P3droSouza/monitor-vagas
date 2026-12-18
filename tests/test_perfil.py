from pathlib import Path

import pytest
from pydantic import ValidationError

from monitor_vagas.perfil import carregar_perfil
from tests.conftest import RAIZ


def test_carrega_perfil_padrao():
    p = carregar_perfil(RAIZ / "perfil.yaml")
    assert p.salario_minimo_brl == 1000
    assert p.formatura == "2027-06"
    assert p.pesos.local["exterior_remoto"] == 26
    assert "Java/Spring Boot" in p.habilidades_principais


def test_perfil_invalido_da_erro_claro(tmp_path):
    (tmp_path / "p.yaml").write_text("salario_minimo_brl: abc")
    with pytest.raises(ValidationError):
        carregar_perfil(tmp_path / "p.yaml")
