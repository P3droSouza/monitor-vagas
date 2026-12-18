from datetime import date

import httpx

from monitor_vagas.fontes import ChaveAusente
from monitor_vagas.fontes.registro import FABRICAS, montar_fontes
from monitor_vagas.perfil import ConfigFonte
from tests.conftest import HOJE


def test_registro_monta_ativas(perfil):
    fontes, avisos = montar_fontes(perfil, {}, httpx.Client(), HOJE)
    assert "remotive" in {f.nome for f in fontes}


def test_registro_pula_inativa_e_fora_do_dia(perfil):
    perfil.fontes["remotive"].ativa = False
    fontes, avisos = montar_fontes(perfil, {}, httpx.Client(), HOJE)
    assert "remotive" not in {f.nome for f in fontes} and not any("Remotive" in a for a in avisos)


def test_registro_avisa_chave_ausente(perfil, monkeypatch):
    def fabrica(cfg, env, cli):
        raise ChaveAusente("XYZ_KEY")
    monkeypatch.setitem(FABRICAS, "falsa", fabrica)
    perfil.fontes["falsa"] = ConfigFonte(ativa=True)
    _, avisos = montar_fontes(perfil, {}, httpx.Client(), HOJE)
    assert "Falsa: chave não configurada (XYZ_KEY)" in avisos


def test_registro_respeita_dias_semana(perfil):
    perfil.fontes["remotive"].dias_semana = [0]  # só segunda
    fontes, _ = montar_fontes(perfil, {}, httpx.Client(), date(2026, 12, 18))  # sexta
    assert "remotive" not in {f.nome for f in fontes}


def test_registro_preenche_buscas_padrao(perfil):
    fontes, _ = montar_fontes(perfil, {}, httpx.Client(), HOJE)
    remotive = next(f for f in fontes if f.nome == "remotive")
    assert remotive.config.buscas == perfil.buscas_pt + perfil.buscas_en


def test_registro_ats_recebe_termos_e_empresas(perfil):
    fontes, _ = montar_fontes(perfil, {}, httpx.Client(), HOJE)
    gh = next(f for f in fontes if f.nome == "greenhouse")
    assert gh.termos == perfil.termos_area + perfil.termos_nivel
    assert "nubank" in gh.config.extra["empresas"]["greenhouse"]
    assert {"lever", "ashby"} <= {f.nome for f in fontes}
