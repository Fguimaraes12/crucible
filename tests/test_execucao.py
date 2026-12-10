import pytest

from observatory_rag.alvo import ErroAlvo, RespostaAlvo
from observatory_rag.config import Alvo, Caso, Config, JuizConfig
from observatory_rag.execucao import Execucao, ResultadoCaso, carregar_execucao, executar, salvar
from observatory_rag.juiz import ErroJuiz, ErroJuizFatal
from observatory_rag.metricas import Afirmacao, Correcao, Fidelidade, verificar_contem, verificar_nao_contem


def config(*casos):
    return Config(
        alvo=Alvo(url="http://app/chat", corpo={"message": "{{pergunta}}"}, resposta="answer"),
        juiz=JuizConfig(modelo="m", url="http://juiz", chave_env="K"),
        casos=list(casos),
    )


@pytest.fixture
def cfg_dois_casos():
    return config(Caso(id="c1", pergunta="p1", referencia="R$ 4.500", contem=["4.500"]),
                  Caso(id="c2", pergunta="p2", referencia="x"))


@pytest.fixture
def execucao_exemplo():
    return Execucao(versao="0.1.0", data="2026-12-09T15:30:00", hash_casos="abc", modelo_juiz="m", casos=[
        ResultadoCaso(id="c1", pergunta="Qual o salário?", rotulo="correta", estado="aprovado", erro=None,
                      resposta="R$ 4.500,00", contexto=["remuneração de R$ 4.500,00"], contem_faltando=[],
                      segundos_app=1.2)])


def test_contem_ignora_maiusculas():
    assert verificar_contem("Salário de R$ 4.500", ["4.500", "MENSAL"]) == ["MENSAL"]


def test_estados_sem_juiz(cfg_dois_casos):
    respostas = {"p1": RespostaAlvo("tem 4.500", None, 0.1)}

    def chamar(p):
        if p not in respostas:
            raise ErroAlvo("HTTP 500")
        return respostas[p]

    ex = executar(cfg_dois_casos, chamar, hash_casos="abc")
    assert [c.estado for c in ex.casos] == ["aprovado", "erro_app"]
    assert ex.casos[1].erro == "HTTP 500"


def test_contem_faltando_reprova(cfg_dois_casos):
    ex = executar(config(cfg_dois_casos.casos[0]), lambda p: RespostaAlvo("não sei", None, 0.1), hash_casos="abc")
    assert ex.casos[0].estado == "reprovado" and ex.casos[0].contem_faltando == ["4.500"]


class JuizFalso:
    def __init__(self, correcao=None, fidelidade=None, erro=None):
        self.respostas = {Correcao: correcao, Fidelidade: fidelidade}
        self.erro, self.tokens, self.segundos = erro, 0, 0.0

    def perguntar(self, prompt, esquema):
        self.tokens += 7
        if self.erro:
            raise self.erro
        return self.respostas[esquema]


@pytest.fixture
def cfg_um_caso():
    return config(Caso(id="c1", pergunta="p", referencia="R$ 4.500"))


@pytest.fixture
def chamar_ok():
    return lambda p: RespostaAlvo("R$ 4.500", ["remuneração de R$ 4.500"], 0.1)


@pytest.fixture
def chamar_sem_contexto():
    return lambda p: RespostaAlvo("R$ 4.500", None, 0.1)


@pytest.fixture
def juiz_tudo_ok():
    return JuizFalso(correcao=Correcao(categoria="correta", justificativa=""),
                     fidelidade=Fidelidade(afirmacoes=[], justificativa=""))


def test_incompleta_reprova_caso(cfg_um_caso, chamar_ok):
    juiz = JuizFalso(correcao=Correcao(categoria="incompleta", justificativa="faltou CNH"),
                     fidelidade=Fidelidade(afirmacoes=[], justificativa=""))
    assert executar(cfg_um_caso, chamar_ok, "abc", juiz).casos[0].estado == "reprovado"


def test_nao_sustentada_reprova_caso(cfg_um_caso, chamar_ok):
    juiz = JuizFalso(correcao=Correcao(categoria="correta", justificativa=""),
                     fidelidade=Fidelidade(afirmacoes=[Afirmacao(texto="x", veredito="nao_sustentada")],
                                           justificativa=""))
    assert executar(cfg_um_caso, chamar_ok, "abc", juiz).casos[0].estado == "reprovado"


def test_erro_juiz_nao_e_reprovado(cfg_um_caso, chamar_ok):
    ex = executar(cfg_um_caso, chamar_ok, "abc", JuizFalso(erro=ErroJuiz("formato")))
    assert ex.casos[0].estado == "erro_juiz" and "formato" in ex.casos[0].erro


def test_sem_contexto_fidelidade_nao_avaliada(cfg_um_caso, chamar_sem_contexto, juiz_tudo_ok):
    c = executar(cfg_um_caso, chamar_sem_contexto, "abc", juiz_tudo_ok).casos[0]
    assert c.fidelidade is None and c.estado == "aprovado"


def test_tokens_do_juiz_por_caso(cfg_um_caso, chamar_ok, juiz_tudo_ok):
    assert executar(cfg_um_caso, chamar_ok, "abc", juiz_tudo_ok).casos[0].tokens_juiz == 14


def test_excecao_inesperada_do_juiz_vira_erro_juiz(cfg_dois_casos, chamar_ok):
    ex = executar(cfg_dois_casos, chamar_ok, "abc", JuizFalso(erro=TypeError("choices é None")))
    assert [c.estado for c in ex.casos] == ["erro_juiz", "erro_juiz"]
    assert "TypeError" in ex.casos[0].erro


def test_excecao_inesperada_do_app_vira_erro_app(cfg_dois_casos):
    def chamar(p):
        raise ValueError("resposta estranha")
    assert executar(cfg_dois_casos, chamar, "abc").casos[0].erro == "ValueError: resposta estranha"


def test_ctrl_c_preserva_casos_concluidos(cfg_dois_casos):
    def chamar(p):
        if p == "p2":
            raise KeyboardInterrupt
        return RespostaAlvo("tem 4.500", None, 0.1)
    ex = executar(cfg_dois_casos, chamar, "abc")
    assert ex.interrompida and [c.id for c in ex.casos] == ["c1"]


def test_salvar_e_carregar_sem_dois_pontos(tmp_path, execucao_exemplo):
    caminho = salvar(execucao_exemplo, tmp_path)
    assert ":" not in caminho.name
    assert "salário" in caminho.read_text(encoding="utf-8")  # UTF-8 legível, sem \u escapes
    assert carregar_execucao(caminho) == execucao_exemplo


def test_erro_fatal_do_juiz_interrompe_a_execucao(cfg_dois_casos, chamar_ok):
    with pytest.raises(ErroJuizFatal):
        executar(cfg_dois_casos, chamar_ok, "abc", JuizFalso(erro=ErroJuizFatal("chave inválida")))


def test_nao_contem_ignora_maiusculas():
    assert verificar_nao_contem("<THINK>pensando</think>Resposta", ["<think>", "lorem"]) == ["<think>"]


def test_nao_contem_presente_reprova():
    cfg = config(Caso(id="c1", pergunta="p1", referencia="r", nao_contem=["<think>"]))
    ex = executar(cfg, lambda p: RespostaAlvo("<think>x</think>R$ 4.500", None, 0.1), "abc")
    assert ex.casos[0].estado == "reprovado" and ex.casos[0].nao_contem_presentes == ["<think>"]


def test_execucao_guarda_id(cfg_dois_casos, chamar_ok):
    assert executar(cfg_dois_casos, chamar_ok, "abc", id_execucao="x1").id_execucao == "x1"


def test_resultado_guarda_a_referencia(cfg_dois_casos, chamar_ok):
    assert executar(cfg_dois_casos, chamar_ok, "abc").casos[0].referencia == "R$ 4.500"


def test_resultado_guarda_o_raciocinio_separado(cfg_dois_casos):
    ex = executar(cfg_dois_casos, lambda p: RespostaAlvo("R$ 4.500", None, 0.1, pensamento="<think>x</think>"), "abc")
    assert ex.casos[0].resposta == "R$ 4.500" and ex.casos[0].pensamento == "<think>x</think>"
