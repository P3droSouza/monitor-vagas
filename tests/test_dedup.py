from monitor_vagas.dedup import deduplicar
from tests.conftest import vaga


def test_remove_ja_vistas():
    v = vaga(fonte="gupy", id_fonte="1")
    assert deduplicar([v], {"gupy:1"}) == []


def test_funde_entre_fontes_e_fica_com_a_mais_completa():
    a = vaga(fonte="gmail_linkedin", titulo="Estágio Backend", empresa="ACME", descricao=None, links=["l1"])
    b = vaga(fonte="jsearch", titulo="Estagio  backend", empresa="Acme", descricao="Python...", links=["l2"])
    [r] = deduplicar([a, b], set())
    assert r.descricao == "Python..." and r.links == ["l2", "l1"]


def test_empresas_diferentes_nao_fundem():
    assert len(deduplicar([vaga(titulo="Dev Jr", empresa="A"), vaga(titulo="Dev Jr", empresa="B")], set())) == 2


def test_empresa_vazia_nao_funde_titulos_iguais():
    # vagas sem empresa (ex.: alguns repositórios do GitHub) não podem ser fundidas só pelo título
    a = vaga(fonte="github", id_fonte="1", titulo="Desenvolvedor Backend Júnior", empresa="")
    b = vaga(fonte="github", id_fonte="2", titulo="Desenvolvedor Backend Júnior", empresa="")
    assert len(deduplicar([a, b], set())) == 2


def test_fundida_ja_vista_por_outra_fonte_some():
    a = vaga(fonte="gmail_linkedin", id_fonte="9", titulo="Estágio Backend", empresa="ACME")
    b = vaga(fonte="jsearch", id_fonte="x", titulo="Estágio Backend", empresa="ACME", descricao="d")
    assert deduplicar([a, b], {"gmail_linkedin:9"}) == []
