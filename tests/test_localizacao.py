import pytest

from monitor_vagas.localizacao import classificar_grupo
from monitor_vagas.modelos import Grupo
from tests.conftest import vaga


@pytest.mark.parametrize("kw,grupo", [
    (dict(local="Remote – LATAM", modalidade="remoto"), Grupo.EXTERIOR_REMOTO),
    (dict(local="Worldwide"), Grupo.EXTERIOR_REMOTO),
    (dict(local="Lisbon, Portugal", pais="PT", modalidade="remoto"), Grupo.EXTERIOR_REMOTO),
    (dict(local="Remote (US only)", modalidade="remoto"), Grupo.DESCARTAR),
    (dict(local="Remote", descricao="Must be based in the US"), Grupo.DESCARTAR),
    (dict(local="EU only"), Grupo.DESCARTAR),
    (dict(local="Brasil (Remoto)"), Grupo.BRASIL_REMOTO),
    (dict(local="São Paulo, SP", pais="BR", modalidade="remoto"), Grupo.BRASIL_REMOTO),
    (dict(local="Salvador, BA – Híbrido"), Grupo.SALVADOR_HIBRIDO),
    (dict(local="Salvador, BA", modalidade="presencial"), Grupo.SALVADOR_PRESENCIAL),
    (dict(local="São Paulo, SP", modalidade="hibrido"), Grupo.DESCARTAR),
    (dict(local="Recife, PE", modalidade="presencial"), Grupo.DESCARTAR),
    (dict(local=""), Grupo.A_CONFERIR),
    (dict(local="Salvador, BA"), Grupo.A_CONFERIR),
    (dict(local="USA, Canada only", modalidade="remoto"), Grupo.DESCARTAR),
    (dict(local="Americas only", modalidade="remoto"), Grupo.EXTERIOR_REMOTO),
    (dict(local="South America only", modalidade="remoto"), Grupo.EXTERIOR_REMOTO),
])
def test_classificar_grupo(kw, grupo, perfil):
    assert classificar_grupo(vaga(**kw), perfil) == grupo
