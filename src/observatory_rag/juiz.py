"""Cliente do LLM-juiz: pede saída JSON e valida contra um esquema pydantic."""
import json
import os
import re
import time
from typing import TypeVar

import openai
from pydantic import BaseModel, ValidationError

from observatory_rag.config import JuizConfig

T = TypeVar("T", bound=BaseModel)
TENTATIVAS = 2  # 1 tentativa + 1 nova tentativa quando a saída vem vazia ou fora do formato


class ErroJuiz(Exception):
    pass


class ErroJuizFatal(ErroJuiz):
    """Chave, modelo ou URL do juiz errados: todos os casos falhariam igual, então a execução para."""


FATAIS = (openai.AuthenticationError, openai.PermissionDeniedError, openai.NotFoundError)


def extrair_json(texto: str) -> str:
    """Isola o primeiro objeto JSON válido da resposta (modelos costumam cercá-lo de texto ou de ```json)."""
    decodificador = json.JSONDecoder()
    for inicio in (m.start() for m in re.finditer(r"\{", texto)):
        try:
            _, fim = decodificador.raw_decode(texto, inicio)
            return texto[inicio:fim]
        except ValueError:
            continue
    return texto


class Juiz:
    def __init__(self, cfg: JuizConfig, cliente=None):
        self.cfg = cfg
        self.cliente = cliente or openai.OpenAI(base_url=cfg.url, api_key=os.environ[cfg.chave_env])
        self.tokens = 0
        self.segundos = 0.0

    def perguntar(self, prompt: str, esquema: type[T]) -> T:
        ultimo_erro = ""
        for _ in range(TENTATIVAS):
            inicio = time.perf_counter()
            try:
                r = self.cliente.chat.completions.create(
                    model=self.cfg.modelo, messages=[{"role": "user", "content": prompt}],
                    max_tokens=self.cfg.max_tokens, temperature=0, timeout=self.cfg.timeout)
            except FATAIS as e:
                raise ErroJuizFatal(f"juiz recusou a chamada (HTTP {e.status_code}): {e} — confira chave_env, url e modelo do juiz") from e
            except openai.APIError as e:
                raise ErroJuiz(f"falha na API do juiz: {type(e).__name__}: {e}") from e
            finally:
                self.segundos += time.perf_counter() - inicio
            self.tokens += getattr(r.usage, "total_tokens", 0) or 0
            texto = (r.choices[0].message.content or "") if r.choices else ""  # filtro de conteúdo pode vir sem choices
            try:
                return esquema.model_validate_json(extrair_json(texto))
            except ValidationError as e:
                ultimo_erro = f"{texto[:120]!r} ({e.error_count()} erro(s) de validação)" if texto else "saída vazia"
        raise ErroJuiz(f"saída fora do formato após {TENTATIVAS} tentativas: {ultimo_erro}")
