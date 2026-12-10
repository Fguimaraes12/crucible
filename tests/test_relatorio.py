from observatory_rag.execucao import Execucao, ResultadoCaso
from observatory_rag.relatorio import comparar, concordancia, formatar_execucao


def execucao_com_estados(estados, tokens=0, modelo="m"):
    casos = [ResultadoCaso(id=i, pergunta="p", rotulo=None, estado=e, erro="x" if e.startswith("erro") else None,
                           resposta="r", contexto=None, contem_faltando=[], segundos_app=0.1, tokens_juiz=tokens)
             for i, e in estados.items()]
    return Execucao(versao="0.1.0", data="2026-12-09T15:30:00", hash_casos="abc", modelo_juiz=modelo, casos=casos)


def test_regressao_melhora_e_erro_separados():
    a = execucao_com_estados({"x": "aprovado", "y": "reprovado", "z": "aprovado"})
    b = execucao_com_estados({"x": "reprovado", "y": "aprovado", "z": "erro_juiz"})
    saida = comparar(a, b)
    assert "regressões (aprovado → reprovado): x" in saida
    assert "melhoras   (reprovado → aprovado): y" in saida
    assert "erros novos: z (juiz)" in saida
    assert "aprovados 2/3 → 1/2" in saida


def test_casos_que_so_existem_em_uma_execucao():
    saida = comparar(execucao_com_estados({"x": "aprovado"}), execucao_com_estados({"w": "aprovado"}))
    assert "removidos: x" in saida and "novos: w" in saida


def test_avisa_modelo_do_juiz_diferente():
    saida = comparar(execucao_com_estados({"x": "aprovado"}, modelo="a"), execucao_com_estados({"x": "aprovado"}, modelo="b"))
    assert "atenção: modelo do juiz mudou (a → b)" in saida


def test_variacao_de_tokens():
    saida = comparar(execucao_com_estados({"x": "aprovado"}, tokens=100), execucao_com_estados({"x": "aprovado"}, tokens=88))
    assert "tokens do juiz −12%" in saida


def execucao_com(pares):
    casos = [ResultadoCaso(id=f"c{n}", pergunta="p", rotulo=rotulo, estado=estado, erro=None, resposta="r",
                           contexto=None, contem_faltando=[], segundos_app=0.1)
             for n, (rotulo, estado) in enumerate(pares)]
    return Execucao(versao="0.1.0", data="2026-12-09T15:30:00", hash_casos="abc", modelo_juiz="m", casos=casos)


def test_concordancia_ignora_sem_rotulo_e_erros():
    ex = execucao_com([("correta", "aprovado"), ("alucinacao", "aprovado"),
                       (None, "reprovado"), ("incompleta", "erro_juiz")])
    assert concordancia(ex) == (1, 2)


def test_concordancia_sem_rotulos_e_none():
    assert concordancia(execucao_com([(None, "aprovado")])) is None


def test_rodape_mostra_erros_sobre_o_total():
    ex = execucao_com_estados({"x": "aprovado", "y": "reprovado", "z": "erro_app"})
    assert "aprovados 1/2 · reprovados 1/2 · erros 1/3" in formatar_execucao(ex)


def test_motivo_mostra_trecho_proibido():
    ex = execucao_com_estados({"x": "reprovado"})
    ex.casos[0].nao_contem_presentes = ["<think>"]
    assert "contém o que não devia: <think>" in formatar_execucao(ex)


def test_variacao_de_tokens_menor_que_meio_por_cento_e_zero():
    saida = comparar(execucao_com_estados({"x": "aprovado"}, tokens=1000), execucao_com_estados({"x": "aprovado"}, tokens=998))
    assert "tokens do juiz 0%" in saida


def test_coluna_app_mostra_segundos():
    assert "0.1s" in formatar_execucao(execucao_com_estados({"x": "aprovado"}))


def test_compare_mostra_mudanca_de_criterio_sem_mudar_estado():
    from observatory_rag.metricas import Afirmacao, Correcao, Fidelidade
    a = execucao_com_estados({"x": "reprovado", "y": "aprovado"})
    b = execucao_com_estados({"x": "reprovado", "y": "aprovado"})
    a.casos[0].correcao = Correcao(categoria="incompleta", justificativa="j")
    a.casos[0].contem_faltando = ["15 de março"]
    b.casos[0].correcao = Correcao(categoria="correta", justificativa="j")
    b.casos[0].nao_contem_presentes = ["<think>"]
    b.casos[0].fidelidade = Fidelidade(afirmacoes=[Afirmacao(texto="t", veredito="sustentada")], justificativa="j")
    saida = comparar(a, b)
    assert "x: correção incompleta → correta · fidelidade não avaliada → ✅ · contem ❌ → ✅ · nao_contem ✅ → ❌" in saida
    assert "y:" not in saida  # sem mudança, não aparece
