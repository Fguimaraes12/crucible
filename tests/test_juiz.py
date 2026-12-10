from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from observatory_rag.config import JuizConfig
import httpx
import openai

from observatory_rag.juiz import ErroJuiz, ErroJuizFatal, Juiz, extrair_json


class Saida(BaseModel):
    ok: bool


def cfg_juiz():
    return JuizConfig(modelo="m", url="http://juiz", chave_env="K")


@pytest.fixture
def cliente_falso():
    def fabrica(conteudos, tokens=10):
        fila = list(conteudos)

        def create(**kwargs):
            assert kwargs["temperature"] == 0
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=fila.pop(0)))],
                                   usage=SimpleNamespace(total_tokens=tokens))
        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return fabrica


def test_extrai_json_de_bloco_markdown():
    assert extrair_json('Claro!\n```json\n{"ok": true}\n```') == '{"ok": true}'


def test_extrai_json_com_chave_no_texto_depois():
    assert extrair_json('{"ok": true}\nObs: usei o formato {categoria}.') == '{"ok": true}'


def test_choices_vazio_vira_erro_juiz():
    vazio = SimpleNamespace(choices=[], usage=None)
    cliente = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: vazio)))
    with pytest.raises(ErroJuiz, match="vazia"):
        Juiz(cfg_juiz(), cliente).perguntar("p", Saida)


def test_nova_tentativa_e_sucesso(cliente_falso):
    j = Juiz(cfg_juiz(), cliente_falso(["", '{"ok": true}'], tokens=10))
    assert j.perguntar("p", Saida).ok is True and j.tokens == 20


def test_duas_falhas_viram_erro_juiz(cliente_falso):
    with pytest.raises(ErroJuiz, match="formato"):
        Juiz(cfg_juiz(), cliente_falso(["nada", "ainda nada"])).perguntar("p", Saida)


@pytest.mark.parametrize("classe,status", [(openai.AuthenticationError, 401), (openai.NotFoundError, 404)])
def test_chave_ou_modelo_errado_e_fatal(classe, status):
    def create(**kw):
        raise classe("recusado", response=httpx.Response(status, request=httpx.Request("POST", "http://juiz")), body=None)
    cliente = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    with pytest.raises(ErroJuizFatal, match=str(status)):
        Juiz(cfg_juiz(), cliente).perguntar("p", Saida)
