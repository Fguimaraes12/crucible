from observatory_rag.metricas import Afirmacao, Fidelidade


def test_fidelidade_sem_afirmacoes_e_aprovada():
    assert Fidelidade(afirmacoes=[], justificativa="resposta sem fatos").aprovada


def test_nao_sustentada_reprova():
    f = Fidelidade(afirmacoes=[Afirmacao(texto="10% PcD", veredito="nao_sustentada")], justificativa="")
    assert not f.aprovada


def test_todas_sustentadas_aprova():
    f = Fidelidade(afirmacoes=[Afirmacao(texto="R$ 4.500", veredito="sustentada")], justificativa="")
    assert f.aprovada
