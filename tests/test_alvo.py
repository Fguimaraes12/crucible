import json

import httpx
import pytest

from observatory_rag.alvo import ErroAlvo, chamar, preencher
from observatory_rag.config import Alvo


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
    assert preencher({"a": {"b": "Q: {{pergunta}}"}, "n": 1}, {"pergunta": "oi"}) == {"a": {"b": "Q: oi"}, "n": 1}


def test_envia_id_execucao_no_corpo():
    enviado = {}

    def responder(req):
        enviado.update(json.loads(req.content))
        return httpx.Response(200, json={"answer": "ok"})
    a = Alvo(url="http://app/chat", corpo={"message": "{{pergunta}}", "sessionId": "{{id_execucao}} {{pergunta}}"},
             resposta="answer")
    chamar(a, "oi", httpx.Client(transport=httpx.MockTransport(responder)), id_execucao="abc123")
    assert enviado == {"message": "oi", "sessionId": "abc123 oi"}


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


def test_envia_cabecalhos():
    recebidos = {}

    def responder(req):
        recebidos.update(req.headers)
        return httpx.Response(200, json={"answer": "ok"})
    a = Alvo(url="http://app/chat", corpo={}, resposta="answer", cabecalhos={"Authorization": "Bearer k"})
    chamar(a, "x", httpx.Client(transport=httpx.MockTransport(responder)))
    assert recebidos["authorization"] == "Bearer k"


def test_contexto_em_lista_de_objetos(cliente_que_responde):
    dados = {"answer": "ok", "sources": [{"text": "t1", "score": 0.9}, {"text": "t2"}]}
    assert chamar(alvo(contexto="sources[].text"), "x", cliente_que_responde(dados)).contexto == ["t1", "t2"]


def test_item_sem_o_campo_vira_erro_alvo(cliente_que_responde):
    dados = {"answer": "ok", "sources": [{"text": "t1"}, {"titulo": "sem texto"}]}
    with pytest.raises(ErroAlvo, match=r"sources\[\]\.text"):
        chamar(alvo(contexto="sources[].text"), "x", cliente_que_responde(dados))


def test_raciocinio_think_sai_da_resposta_e_fica_guardado(cliente_que_responde):
    dados = {"answer": "<think>The user asks...\nso R$ 85.</think>A taxa é de R$ 85,00."}
    r = chamar(alvo(), "x", cliente_que_responde(dados))
    assert r.texto == "A taxa é de R$ 85,00."
    assert r.pensamento == "<think>The user asks...\nso R$ 85.</think>"


def test_remocao_do_raciocinio_pode_ser_desligada(cliente_que_responde):
    a = Alvo(url="http://app/chat", corpo={}, resposta="answer", pensamento=None)
    r = chamar(a, "x", cliente_que_responde({"answer": "<think>x</think>ok"}))
    assert r.texto == "<think>x</think>ok" and r.pensamento is None
