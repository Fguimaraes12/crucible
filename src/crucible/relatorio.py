"""Formatação dos resultados para o terminal."""
from crucible.execucao import Execucao

ICONE = {"aprovado": "✅ aprovado", "reprovado": "❌ reprovado", "erro_app": "⛔ erro do app", "erro_juiz": "⛔ erro do juiz"}


def formatar_execucao(ex: Execucao) -> str:
    largura = max(len(c.id) for c in ex.casos) + 2
    linhas = [f"{'caso':<{largura}}{'estado':<18}{'contem':<20}app"]
    for c in ex.casos:
        if c.estado.startswith("erro"):
            linhas.append(f"{c.id:<{largura}}{ICONE[c.estado]}: {c.erro}")
            continue
        contem = "✅" if not c.contem_faltando else "❌ falta " + ", ".join(c.contem_faltando)
        linhas.append(f"{c.id:<{largura}}{ICONE[c.estado]:<18}{contem:<20}{c.segundos_app:.1f}s")
    aprovados = sum(c.estado == "aprovado" for c in ex.casos)
    reprovados = sum(c.estado == "reprovado" for c in ex.casos)
    erros = len(ex.casos) - aprovados - reprovados
    avaliados = aprovados + reprovados
    linhas.append(f"\naprovados {aprovados}/{avaliados} · reprovados {reprovados}/{avaliados} · erros {erros}")
    return "\n".join(linhas)
