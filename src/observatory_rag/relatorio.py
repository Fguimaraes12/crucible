"""Formatação dos resultados para o terminal."""
from observatory_rag.execucao import Execucao, ResultadoCaso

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
    if c.nao_contem_presentes:
        linhas.append(f"  contém o que não devia: {', '.join(c.nao_contem_presentes)}")
    return linhas


def _placar(ex: Execucao) -> str:
    aprovados = sum(c.estado == "aprovado" for c in ex.casos)
    avaliados = sum(c.estado in ("aprovado", "reprovado") for c in ex.casos)
    return f"{aprovados}/{avaliados}"


def _criterios(c: ResultadoCaso) -> dict[str, str]:
    def ok(falhou: bool) -> str:
        return "❌" if falhou else "✅"
    return {"correção": c.correcao.categoria if c.correcao else "não avaliada",
            "fidelidade": ok(not c.fidelidade.aprovada) if c.fidelidade else "não avaliada",
            "contem": ok(bool(c.contem_faltando)), "nao_contem": ok(bool(c.nao_contem_presentes))}


def comparar(anterior: Execucao, atual: Execucao) -> str:
    antes = {c.id: c for c in anterior.casos}
    depois = {c.id: c for c in atual.casos}
    comuns = [i for i in depois if i in antes]
    linhas = []
    if anterior.modelo_juiz != atual.modelo_juiz:
        linhas.append(f"atenção: modelo do juiz mudou ({anterior.modelo_juiz} → {atual.modelo_juiz})")
    if anterior.hash_casos != atual.hash_casos:
        linhas.append(f"atenção: o arquivo de casos mudou (hash {anterior.hash_casos} → {atual.hash_casos})")

    def transicao(de, para):
        return [i for i in comuns if antes[i].estado == de and depois[i].estado == para]

    erros_novos = [f"{i} ({depois[i].estado.removeprefix('erro_')})" for i in depois
                   if depois[i].estado.startswith("erro") and not (i in antes and antes[i].estado == depois[i].estado)]
    linhas.append(f"regressões (aprovado → reprovado): {', '.join(transicao('aprovado', 'reprovado')) or 'nenhuma'}")
    linhas.append(f"melhoras   (reprovado → aprovado): {', '.join(transicao('reprovado', 'aprovado')) or 'nenhuma'}")
    if erros_novos:
        linhas.append(f"erros novos: {', '.join(erros_novos)}")
    mudancas = []
    for i in comuns:
        if antes[i].estado.startswith("erro") or depois[i].estado.startswith("erro"):
            continue  # caso com erro não tem critérios para comparar
        de, para = _criterios(antes[i]), _criterios(depois[i])
        if diff := [f"{k} {de[k]} → {para[k]}" for k in de if de[k] != para[k]]:
            mudancas.append(f"  {i}: {' · '.join(diff)}")
    if mudancas:  # mostra o que mudou mesmo quando o estado final do caso não mudou
        linhas += ["mudanças nos critérios:", *mudancas]
    if novos := [i for i in depois if i not in antes]:
        linhas.append(f"novos: {', '.join(novos)}")
    if removidos := [i for i in antes if i not in depois]:
        linhas.append(f"removidos: {', '.join(removidos)}")

    rodape = f"aprovados {_placar(anterior)} → {_placar(atual)}"
    tokens_antes = sum(c.tokens_juiz for c in anterior.casos)
    if tokens_antes:
        variacao = (sum(c.tokens_juiz for c in atual.casos) - tokens_antes) / tokens_antes
        pct = round(variacao * 100)
        rodape += f" · tokens do juiz {f'{pct:+d}%'.replace('-', '−') if pct else '0%'}"
    linhas.append(rodape)
    return "\n".join(linhas)


def concordancia(ex: Execucao) -> tuple[int, int] | None:
    """(acordos, total) entre o veredito do Observatory e o rótulo humano; rótulo `correta` espera aprovado."""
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
        contem = "❌" if c.contem_faltando or c.nao_contem_presentes else "✅"
        linhas.append(f"{c.id:<{largura}}{correcao:<16}{_fidelidade(c):<26}{contem:<10}"
                      f"{f'{c.segundos_app:.1f}s':<8}{c.segundos_juiz:.0f}s")

    reprovados = [c for c in ex.casos if c.estado == "reprovado"]
    if reprovados:
        linhas.append("\nmotivos das reprovações:")
        for c in reprovados:
            linhas.append(f"{c.id}")
            linhas += _motivos(c)

    aprovados = sum(c.estado == "aprovado" for c in ex.casos)
    avaliados = aprovados + len(reprovados)
    erros = len(ex.casos) - avaliados
    linhas.append(f"\naprovados {aprovados}/{avaliados} · reprovados {len(reprovados)}/{avaliados} · erros {erros}/{len(ex.casos)}")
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
