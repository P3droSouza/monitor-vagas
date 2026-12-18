import smtplib
from datetime import timedelta

import httpx
import pytest

from monitor_vagas.main import executar
from tests.conftest import AGORA, VAGA_BOA, FonteFalsa, vaga


def test_fonte_que_falha_nao_derruba(tmp_path, perfil):
    ruim = FonteFalsa(erro=httpx.ConnectTimeout("t"), nome="Gupy")
    boa = FonteFalsa(vagas=[vaga(titulo="Junior Backend Developer", local="Worldwide", descricao="python docker")])
    enviados = []
    r = executar([ruim, boa], perfil, tmp_path / "e.json", AGORA, enviar=enviados.append)
    assert len(enviados) == 1 and "Gupy" in r.texto


def test_falha_nao_mostra_mensagem_do_erro(tmp_path, perfil):
    ruim = FonteFalsa(erro=httpx.HTTPError("https://api.x/?app_key=SEGREDO"), nome="Adzuna")
    r = executar([ruim, FonteFalsa(vagas=[VAGA_BOA])], perfil, tmp_path / "e.json", AGORA, enviar=lambda r: None)
    assert "SEGREDO" not in r.texto and "Adzuna: HTTPError" in r.texto


def test_avisos_entram_no_rodape(tmp_path, perfil):
    r = executar([FonteFalsa(vagas=[VAGA_BOA])], perfil, tmp_path / "e.json", AGORA, enviar=lambda r: None,
                 avisos=["Jsearch: chave não configurada (RAPIDAPI_KEY)"])
    assert "RAPIDAPI_KEY" in r.texto


def test_envio_falhou_estado_nao_salvo(tmp_path, perfil):
    def falha(_):
        raise smtplib.SMTPException("x")
    with pytest.raises(smtplib.SMTPException):
        executar([FonteFalsa(vagas=[VAGA_BOA])], perfil, tmp_path / "e.json", AGORA, enviar=falha)
    assert not (tmp_path / "e.json").exists()


def test_segunda_execucao_nao_reenvia(tmp_path, perfil):
    fontes = [FonteFalsa(vagas=[VAGA_BOA])]
    executar(fontes, perfil, tmp_path / "e.json", AGORA, enviar=lambda r: None)
    assert executar(fontes, perfil, tmp_path / "e.json", AGORA + timedelta(days=1), enviar=lambda r: None) is None


def test_simular_grava_arquivo_e_nao_salva_estado(tmp_path, perfil, monkeypatch):
    monkeypatch.chdir(tmp_path)
    executar([FonteFalsa(vagas=[VAGA_BOA])], perfil, tmp_path / "e.json", AGORA, enviar=None)
    assert (tmp_path / "saida/resumo.html").exists() and not (tmp_path / "e.json").exists()
