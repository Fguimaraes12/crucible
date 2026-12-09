import pytest

from crucible.alvo import ErroAlvo, RespostaAlvo
from crucible.config import Alvo, Caso, Config, JuizConfig
from crucible.execucao import Execucao, ResultadoCaso, carregar_execucao, executar, salvar
from crucible.metricas import verificar_contem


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


def test_salvar_e_carregar_sem_dois_pontos(tmp_path, execucao_exemplo):
    caminho = salvar(execucao_exemplo, tmp_path)
    assert ":" not in caminho.name
    assert "salário" in caminho.read_text(encoding="utf-8")  # UTF-8 legível, sem \u escapes
    assert carregar_execucao(caminho) == execucao_exemplo
