"""Execução diária: coleta, filtra, pontua, envia o resumo e salva o estado.

Uso: python -m monitor_vagas.main [--simular]
"""

import argparse
import os
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from monitor_vagas.avaliador import criar_avaliador
from monitor_vagas.dedup import deduplicar
from monitor_vagas.email_resumo import Resumo, enviar_email, montar_email
from monitor_vagas.estado import carregar_estado, inicio_da_janela, registrar, salvar_estado
from monitor_vagas.filtro import filtrar
from monitor_vagas.fontes import Fonte
from monitor_vagas.fontes._comum import cliente_http
from monitor_vagas.fontes.registro import exigir, montar_fontes
from monitor_vagas.modelos import Grupo, VagaAvaliada
from monitor_vagas.perfil import Perfil, carregar_perfil

CAMINHO_ESTADO = Path("data/estado.json")
PASTA_SIMULACAO = Path("saida")


def executar(fontes: list[Fonte], perfil: Perfil, caminho_estado: Path, agora: datetime,
             enviar: Callable[[Resumo], None] | None, avisos: list[str] | None = None) -> Resumo | None:
    estado = carregar_estado(caminho_estado)
    desde = inicio_da_janela(estado, agora)

    coletadas = []
    falhas = list(avisos or [])
    for fonte in fontes:
        try:
            coletadas += fonte.coletar(desde)
        except Exception as erro:  # uma fonte com problema não derruba as outras
            # só o tipo do erro: a mensagem pode conter URL com chave de API
            falhas.append(f"{fonte.nome.capitalize()}: {type(erro).__name__}")

    novas = deduplicar(coletadas, set(estado.vistas))
    aprovadas, descartes = filtrar(novas, perfil)
    avaliador = criar_avaliador(perfil)
    avaliadas = []
    for v in aprovadas:
        va = VagaAvaliada(vaga=v, avaliacao=avaliador.avaliar(v))
        if va.avaliacao.grupo == Grupo.DESCARTAR:
            descartes["localizacao"] += 1
        else:
            avaliadas.append(va)

    resumo = montar_email(avaliadas, len(coletadas), descartes, falhas, perfil, agora.date())
    print(f"coletadas={len(coletadas)} novas={len(novas)} aprovadas={len(avaliadas)} "
          f"no_email={0 if resumo is None else resumo.assunto} falhas={len(falhas)}")
    for f in falhas:
        print(f"  aviso: {f}")

    if enviar is None:
        if resumo:
            PASTA_SIMULACAO.mkdir(exist_ok=True)
            (PASTA_SIMULACAO / "resumo.html").write_text(resumo.html, encoding="utf-8")
            (PASTA_SIMULACAO / "resumo.txt").write_text(resumo.texto, encoding="utf-8")
        return resumo

    if resumo:
        enviar(resumo)  # se falhar, o estado não é salvo e as vagas voltam amanhã
    novo = registrar(estado, novas, agora.date())
    salvar_estado(novo.model_copy(update={"ultima_execucao": agora}), caminho_estado)
    return resumo


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Monitor diário de vagas")
    parser.add_argument("--simular", action="store_true", help="grava saida/resumo.html em vez de enviar e não salva o estado")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # console do Windows não imprime emoji em cp1252

    env = os.environ
    perfil = carregar_perfil(Path("perfil.yaml"))
    agora = datetime.now(UTC)
    with cliente_http() as cliente:
        fontes, avisos = montar_fontes(perfil, env, cliente, agora.date())
        enviar = None
        if not args.simular:
            usuario, senha = exigir(env, "GMAIL_USUARIO"), exigir(env, "GMAIL_SENHA_APP")
            destino = (env.get("EMAIL_DESTINO") or "").strip() or usuario
            enviar = lambda r: enviar_email(r, usuario, senha, destino)  # noqa: E731
        executar(fontes, perfil, CAMINHO_ESTADO, agora, enviar, avisos)
    return 0


if __name__ == "__main__":
    sys.exit(main())
