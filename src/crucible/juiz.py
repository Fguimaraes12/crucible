"""Cliente do LLM-juiz: pede saída JSON e valida contra um esquema pydantic."""
import os
import time
from typing import TypeVar

import openai
from pydantic import BaseModel, ValidationError

from crucible.config import JuizConfig

T = TypeVar("T", bound=BaseModel)
TENTATIVAS = 2  # 1 tentativa + 1 nova tentativa quando a saída vem vazia ou fora do formato


class ErroJuiz(Exception):
    pass


def extrair_json(texto: str) -> str:
    """Isola o objeto JSON da resposta (modelos costumam cercá-lo de texto ou de ```json)."""
    inicio, fim = texto.find("{"), texto.rfind("}")
    return texto[inicio:fim + 1] if 0 <= inicio < fim else texto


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
            except openai.APIError as e:
                raise ErroJuiz(f"falha na API do juiz: {type(e).__name__}: {e}") from e
            finally:
                self.segundos += time.perf_counter() - inicio
            self.tokens += getattr(r.usage, "total_tokens", 0) or 0
            texto = r.choices[0].message.content or ""
            try:
                return esquema.model_validate_json(extrair_json(texto))
            except ValidationError as e:
                ultimo_erro = f"{texto[:120]!r} ({e.error_count()} erro(s) de validação)" if texto else "saída vazia"
        raise ErroJuiz(f"saída fora do formato após {TENTATIVAS} tentativas: {ultimo_erro}")
