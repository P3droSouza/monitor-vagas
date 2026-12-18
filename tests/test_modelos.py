from monitor_vagas.modelos import Vaga


def test_chave_usa_id_da_fonte():
    v = Vaga(fonte="gupy", id_fonte="123", titulo="Estágio", links=["u"])
    assert v.chave() == "gupy:123"


def test_chave_sem_id_ignora_acento_e_caixa():
    a = Vaga(fonte="x", titulo="Estágio Backend", empresa="ACME", local="Salvador", links=["u"])
    b = Vaga(fonte="y", titulo="estagio backend", empresa="acme", local="SALVADOR", links=["v"])
    assert a.chave() == b.chave()
