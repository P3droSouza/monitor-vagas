"""Remove vagas já enviadas e funde a mesma vaga vinda de fontes diferentes."""

from difflib import SequenceMatcher

from monitor_vagas.modelos import Vaga
from monitor_vagas.texto import normalizar

SIMILARIDADE_MINIMA = 0.9


def _mesma(a: Vaga, b: Vaga) -> bool:
    if a.chave() == b.chave():
        return True
    empresa = normalizar(a.empresa)
    if not empresa or empresa != normalizar(b.empresa):
        return False
    return SequenceMatcher(None, normalizar(a.titulo), normalizar(b.titulo)).ratio() >= SIMILARIDADE_MINIMA


def _fundir(grupo: list[Vaga]) -> Vaga:
    vencedora = next((v for v in grupo if v.descricao), grupo[0])
    links = list(vencedora.links)
    chaves: list[str] = []
    for v in grupo:
        links += [l for l in v.links if l not in links]
        if v.chave() != vencedora.chave() and v.chave() not in chaves:
            chaves.append(v.chave())
    return vencedora.model_copy(update={"links": links, "chaves_fundidas": chaves})


def deduplicar(vagas: list[Vaga], vistas: set[str]) -> list[Vaga]:
    grupos: list[list[Vaga]] = []
    for v in vagas:
        grupo = next((g for g in grupos if any(_mesma(v, w) for w in g)), None)
        if grupo is None:
            grupos.append([v])
        else:
            grupo.append(v)
    return [_fundir(g) for g in grupos if not any(v.chave() in vistas for v in g)]
