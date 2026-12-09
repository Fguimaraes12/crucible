from crucible.execucao import Execucao, ResultadoCaso
from crucible.relatorio import concordancia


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
