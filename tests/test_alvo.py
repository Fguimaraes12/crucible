import httpx
import pytest

from crucible.alvo import ErroAlvo, chamar, preencher
from crucible.config import Alvo


def alvo(resposta="answer", contexto=None):
    return Alvo(url="http://app/chat", corpo={"message": "{{pergunta}}"}, resposta=resposta, contexto=contexto)


@pytest.fixture
def cliente_que_responde():
    def fabrica(dados):
        return httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=dados)))
    return fabrica


@pytest.fixture
def cliente_com_status():
    def fabrica(status):
        return httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(status, text="falhou")))
    return fabrica


def test_preenche_corpo_aninhado():
    assert preencher({"a": {"b": "Q: {{pergunta}}"}, "n": 1}, "oi") == {"a": {"b": "Q: oi"}, "n": 1}


def test_extrai_resposta_e_contexto(cliente_que_responde):
    r = chamar(alvo(resposta="data.answer", contexto="data.sources"),
               "x", cliente_que_responde({"data": {"answer": "ok", "sources": ["t1"]}}))
    assert (r.texto, r.contexto) == ("ok", ["t1"])


def test_http_500_vira_erro_alvo(cliente_com_status):
    with pytest.raises(ErroAlvo, match="500"):
        chamar(alvo(), "x", cliente_com_status(500))


def test_contexto_em_formato_inesperado(cliente_que_responde):
    with pytest.raises(ErroAlvo, match=r"sources.*lista de textos.*lista de dict"):
        chamar(alvo(contexto="sources"), "x", cliente_que_responde({"answer": "ok", "sources": [{"t": 1}]}))


def test_contexto_configurado_mas_ausente(cliente_que_responde):
    with pytest.raises(ErroAlvo, match="sources"):
        chamar(alvo(contexto="sources"), "x", cliente_que_responde({"answer": "ok"}))


def test_url_malformada_vira_erro_alvo(cliente_que_responde):
    a = Alvo(url="http://[::1", corpo={}, resposta="answer")
    with pytest.raises(ErroAlvo, match="requisição"):
        chamar(a, "p", cliente_que_responde({}))
