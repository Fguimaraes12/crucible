"""Chamada HTTP ao chatbot avaliado e extração da resposta e do contexto."""
import re
import time
from dataclasses import dataclass

import httpx

from observatory_rag.config import Alvo


class ErroAlvo(Exception):
    pass


@dataclass
class RespostaAlvo:
    texto: str
    contexto: list[str] | None
    segundos: float
    pensamento: str | None = None  # raciocínio do modelo, separado da resposta


def preencher(corpo, valores: dict[str, str]):
    """Troca {{nome}} por valores[nome] em todos os textos do corpo."""
    if isinstance(corpo, dict):
        return {k: preencher(v, valores) for k, v in corpo.items()}
    if isinstance(corpo, list):
        return [preencher(v, valores) for v in corpo]
    if isinstance(corpo, str):
        for nome, valor in valores.items():
            corpo = corpo.replace(f"{{{{{nome}}}}}", valor)
    return corpo


def extrair(dados, caminho: str):
    """Caminho com pontos (data.reply); `lista[].campo` pega o campo de cada item da lista."""
    if "[]." in caminho:
        antes, depois = caminho.split("[].", 1)
        lista = extrair(dados, antes)
        if not isinstance(lista, list):
            raise KeyError(caminho)
        return [extrair(item, depois) for item in lista]
    for parte in caminho.split("."):
        if not isinstance(dados, dict) or parte not in dados:
            raise KeyError(caminho)
        dados = dados[parte]
    return dados


def chamar(alvo: Alvo, pergunta: str, cliente: httpx.Client, id_execucao: str = "") -> RespostaAlvo:
    inicio = time.perf_counter()
    try:
        r = cliente.post(alvo.url, json=preencher(alvo.corpo, {"pergunta": pergunta, "id_execucao": id_execucao}), headers=alvo.cabecalhos,
                         timeout=alvo.timeout)
    except (httpx.HTTPError, httpx.InvalidURL) as e:  # InvalidURL não herda de HTTPError
        raise ErroAlvo(f"falha na requisição: {type(e).__name__}: {e}") from e
    segundos = time.perf_counter() - inicio
    if not r.is_success:
        raise ErroAlvo(f"HTTP {r.status_code}: {r.text[:200]}")
    try:
        dados = r.json()
    except ValueError as e:
        raise ErroAlvo(f"resposta não é JSON: {r.text[:200]}") from e

    try:
        texto = extrair(dados, alvo.resposta)
    except KeyError:
        raise ErroAlvo(f"campo '{alvo.resposta}' ausente na resposta do app") from None
    if not isinstance(texto, str):
        raise ErroAlvo(f"campo '{alvo.resposta}' deveria ser texto, veio {type(texto).__name__}")

    contexto = None
    if alvo.contexto:
        try:
            contexto = extrair(dados, alvo.contexto)
        except KeyError:
            raise ErroAlvo(f"campo '{alvo.contexto}' (contexto) ausente na resposta do app") from None
        if isinstance(contexto, str):
            contexto = [contexto]
        if not (isinstance(contexto, list) and all(isinstance(t, str) for t in contexto)):
            tipo = type(contexto).__name__
            if isinstance(contexto, list):
                tipo = f"lista de {', '.join(sorted({type(t).__name__ for t in contexto}))}"
            raise ErroAlvo(f"campo '{alvo.contexto}' deveria ser uma lista de textos, veio {tipo}: {contexto!r:.100}")
    pensamento = None
    if alvo.pensamento and (blocos := [m.group(0) for m in re.finditer(alvo.pensamento, texto, re.S)]):
        pensamento = "\n".join(blocos)
        texto = re.sub(alvo.pensamento, "", texto, flags=re.S).strip()
    return RespostaAlvo(texto=texto, contexto=contexto, segundos=segundos, pensamento=pensamento)
