import smtplib
from collections import Counter
from datetime import date

from monitor_vagas.email_resumo import Resumo, enviar_email, montar_email
from monitor_vagas.modelos import Avaliacao, Grupo, Salario, VagaAvaliada
from tests.conftest import HOJE, av, vaga


def test_assunto_e_ordem_das_secoes(perfil):
    r = montar_email([av(Grupo.BRASIL_REMOTO, 66), av(Grupo.EXTERIOR_REMOTO, 80), av(Grupo.EXTERIOR_REMOTO, 72)],
                     coletadas=50, descartes=Counter(nivel=30), falhas=[], perfil=perfil, hoje=date(2026, 12, 18))
    assert r.assunto == "🔎 3 vagas novas · 2 com nota 70+ · 18/12"
    assert r.texto.index("EXTERIOR") < r.texto.index("BRASIL")
    assert r.texto.index("[80]") < r.texto.index("[72]")


def test_corte_nota_minima_e_maximo_40(perfil):
    r = montar_email([av(Grupo.BRASIL_REMOTO, 34)] + [av(Grupo.BRASIL_REMOTO, 50)] * 45, 46, Counter(), [], perfil, HOJE)
    assert r.texto.count("[50]") == 40 and "[34]" not in r.texto


def test_sem_vagas_nao_gera_email(perfil):
    assert montar_email([av(Grupo.BRASIL_REMOTO, 10)], 1, Counter(), [], perfil, HOJE) is None


def test_rodape_mostra_falhas_e_descartes(perfil):
    r = montar_email([av(Grupo.BRASIL_REMOTO, 60)], 9, Counter(nivel=5, suporte=3), ["Gupy: timeout"], perfil, HOJE)
    assert "Gupy: timeout" in r.texto and "nível: 5" in r.texto


def test_html_escapa_conteudo_das_vagas(perfil):
    r = montar_email([av(Grupo.BRASIL_REMOTO, 60, titulo="<script>x</script>")], 1, Counter(), [], perfil, HOJE)
    assert "<script>" not in r.html


def test_vaga_mostra_detalhes_e_atribuicao(perfil):
    va = VagaAvaliada(
        vaga=vaga(fonte="remotive", titulo="Junior Backend Engineer", empresa="Acme", local="Remote (LATAM)",
                  salario=Salario(minimo=2500, moeda="USD"), links=["https://remotive.com/x"]),
        avaliacao=Avaliacao(nota=80, grupo=Grupo.EXTERIOR_REMOTO, somou=["backend", "Python"], tirou=["pede 3+ anos"],
                            alertas=["contractor_pj", "formatura_apos_2027_06"]),
    )
    r = montar_email([va], 1, Counter(), [], perfil, HOJE)
    for trecho in ["[80] Junior Backend Engineer · Acme · Remote (LATAM) · US$ 2.500/mês", "✅ backend · Python",
                   "➖ pede 3+ anos", "Contractor/PJ", "formatura após 06/2027", "https://remotive.com/x (via remotive)"]:
        assert trecho in r.texto, trecho
    assert "https://remotive.com/x" in r.html


def test_enviar_email_usa_ssl_e_duas_partes(monkeypatch):
    enviados = {}

    class SMTPFalso:
        def __init__(self, host, porta, **kw):
            enviados["host"] = (host, porta)
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def login(self, u, s): enviados["login"] = (u, s)
        def send_message(self, msg): enviados["msg"] = msg

    monkeypatch.setattr(smtplib, "SMTP_SSL", SMTPFalso)
    enviar_email(Resumo(assunto="A", html="<p>h</p>", texto="t"), "eu@example.com", "senha", "eu@example.com")
    assert enviados["host"] == ("smtp.gmail.com", 465) and enviados["login"] == ("eu@example.com", "senha")
    tipos = [p.get_content_type() for p in enviados["msg"].iter_parts()]
    assert tipos == ["text/plain", "text/html"]
