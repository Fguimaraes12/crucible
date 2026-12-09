"""Formatação dos resultados para o terminal."""
from crucible.execucao import Execucao, ResultadoCaso

ICONE = {"aprovado": "✅ aprovado", "reprovado": "❌ reprovado", "erro_app": "⛔ erro do app", "erro_juiz": "⛔ erro do juiz"}
ICONE_CORRECAO = {"correta": "✅ correta", "incompleta": "⚠️ incompleta", "errada": "❌ errada"}


def _fidelidade(c: ResultadoCaso) -> str:
    if c.fidelidade is None:
        return "— não avaliada"
    vereditos = [a.veredito for a in c.fidelidade.afirmacoes]
    texto = f"{vereditos.count('sustentada')}/{len(vereditos)} sustent."
    extras = [f"{vereditos.count(v)} {nome}" for v, nome in (("contradita", "contr."), ("nao_sustentada", "n/sust"))
              if v in vereditos]
    return ("✅ " if c.fidelidade.aprovada else "❌ ") + texto + (f" ({', '.join(extras)})" if extras else "")


def _motivos(c: ResultadoCaso) -> list[str]:
    linhas = []
    if c.correcao and c.correcao.categoria != "correta":
        linhas.append(f"  correção {c.correcao.categoria}: {c.correcao.justificativa}")
    if c.fidelidade:
        linhas += [f"  {a.veredito}: {a.texto}" for a in c.fidelidade.afirmacoes if a.veredito != "sustentada"]
    if c.contem_faltando:
        linhas.append(f"  faltou: {', '.join(c.contem_faltando)}")
    return linhas


def concordancia(ex: Execucao) -> tuple[int, int] | None:
    """(acordos, total) entre o veredito do Crucible e o rótulo humano; rótulo `correta` espera aprovado."""
    rotulados = [c for c in ex.casos if c.rotulo and not c.estado.startswith("erro")]
    if not rotulados:
        return None
    acordos = sum((c.rotulo == "correta") == (c.estado == "aprovado") for c in rotulados)
    return acordos, len(rotulados)


def formatar_execucao(ex: Execucao) -> str:
    largura = max(len(c.id) for c in ex.casos) + 2
    linhas = [f"{'caso':<{largura}}{'correção':<16}{'fidelidade':<26}{'contem':<10}{'app':<8}juiz"]
    for c in ex.casos:
        if c.estado.startswith("erro"):
            linhas.append(f"{c.id:<{largura}}{ICONE[c.estado]}: {c.erro}")
            continue
        correcao = ICONE_CORRECAO[c.correcao.categoria] if c.correcao else "—"
        contem = "❌" if c.contem_faltando else "✅"
        linhas.append(f"{c.id:<{largura}}{correcao:<16}{_fidelidade(c):<26}{contem:<10}"
                      f"{c.segundos_app:<8.1f}{c.segundos_juiz:.0f}s")

    reprovados = [c for c in ex.casos if c.estado == "reprovado"]
    if reprovados:
        linhas.append("\nmotivos das reprovações:")
        for c in reprovados:
            linhas.append(f"{c.id}")
            linhas += _motivos(c)

    aprovados = sum(c.estado == "aprovado" for c in ex.casos)
    avaliados = aprovados + len(reprovados)
    erros = len(ex.casos) - avaliados
    linhas.append(f"\naprovados {aprovados}/{avaliados} · reprovados {len(reprovados)}/{avaliados} · erros {erros}")
    if conc := concordancia(ex):
        divergentes = [c.id for c in ex.casos if c.rotulo and not c.estado.startswith("erro")
                       and (c.rotulo == "correta") != (c.estado == "aprovado")]
        linhas.append(f"concordância com rótulos {conc[0]}/{conc[1]} ({conc[0] / conc[1]:.0%})"
                      + (f" · divergentes: {', '.join(divergentes)}" if divergentes else ""))
    tokens = sum(c.tokens_juiz for c in ex.casos)
    if tokens:
        linhas.append(f"juiz ({ex.modelo_juiz}): {tokens:,} tokens · {sum(c.segundos_juiz for c in ex.casos):.0f}s"
                      .replace(",", "."))
    return "\n".join(linhas)
