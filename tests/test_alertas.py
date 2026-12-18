from monitor_vagas.alertas import detectar_alertas
from monitor_vagas.modelos import Salario
from tests.conftest import vaga


def test_alertas_formatura(perfil):
    v = vaga(descricao="Formatura prevista a partir de 12/2027", salario=Salario(minimo=1500))
    assert detectar_alertas(v, perfil) == ["formatura_apos_2027_06"]


def test_alertas_formatura_dentro_do_prazo(perfil):
    v = vaga(descricao="Conclusão do curso até 12/2026", salario=Salario(minimo=1500))
    assert detectar_alertas(v, perfil) == []


def test_alertas_formatura_por_ano_e_mes_por_extenso(perfil):
    v1 = vaga(descricao="Previsão de conclusão em 2028.", salario=Salario(minimo=1500))
    v2 = vaga(descricao="Graduation expected in December 2027", salario=Salario(minimo=1500))
    assert detectar_alertas(v1, perfil) == ["formatura_apos_2027_06"]
    assert detectar_alertas(v2, perfil) == ["formatura_apos_2027_06"]


def test_alertas_linkedin_sem_descricao(perfil):
    assert detectar_alertas(vaga(descricao=None), perfil) == ["salario_nao_informado", "sem_descricao"]


def test_alertas_contractor_e_ingles(perfil):
    v = vaga(local="Remoto", pais="BR", descricao="Contrato PJ. Inglês fluente obrigatório.", salario=Salario(minimo=2000))
    assert detectar_alertas(v, perfil) == ["ingles_fluente_exigido", "contractor_pj"]


def test_ingles_fluente_nao_alerta_no_exterior(perfil):
    v = vaga(local="Remote", pais="US", descricao="Fluent English required.", salario=Salario(minimo=2000, moeda="USD"))
    assert detectar_alertas(v, perfil) == []
