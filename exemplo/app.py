"""Chatbot RAG de referência: responde perguntas sobre o edital fictício.

Rodar: uv run --extra exemplo uvicorn exemplo.app:app --port 8000
"""
import os
from contextlib import asynccontextmanager
from pathlib import Path

import numpy as np
import yaml
from fastapi import FastAPI, HTTPException
from openai import OpenAI
from pydantic import BaseModel

URL = "https://integrate.api.nvidia.com/v1"
MODELO = "nvidia/nemotron-3.5-super-vl-120b-a12b"
EMBEDDING = "nvidia/nemotron-3.5-embed-1b"
K = 2

estado: dict = {}


def dividir(texto: str) -> list[str]:
    return [p.strip() for p in texto.split("\n\n") if p.strip()]


def top_k(consulta: list[float], vetores: list[list[float]], k: int) -> list[int]:
    v, q = np.array(vetores), np.array(consulta)
    similaridade = v @ q / (np.linalg.norm(v, axis=1) * np.linalg.norm(q))
    return [int(i) for i in np.argsort(-similaridade)[:k]]


def embeddings(textos: list[str], tipo: str) -> list[list[float]]:
    # modelo assimétrico: exige input_type "passage" (documentos) ou "query" (pergunta)
    r = estado["cliente"].embeddings.create(model=EMBEDDING, input=textos, extra_body={"input_type": tipo})
    return [d.embedding for d in r.data]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # embeddings calculados no startup, não no import, para os testes não acessarem a rede
    estado["cliente"] = OpenAI(base_url=URL, api_key=os.environ["NVIDIA_API_KEY"])
    estado["trechos"] = dividir((Path(__file__).parent / "edital.md").read_text(encoding="utf-8"))
    estado["vetores"] = embeddings(estado["trechos"], "passage")
    yield


app = FastAPI(lifespan=lifespan)


class Pergunta(BaseModel):
    message: str


@app.post("/fixo")
def fixo(p: Pergunta) -> dict:
    """Respostas pré-escritas de validacao.yaml, com rótulo conhecido, para medir o juiz (issue #7)."""
    if "fixas" not in estado:
        casos = yaml.safe_load((Path(__file__).parent / "validacao.yaml").read_text(encoding="utf-8"))["casos"]
        estado["fixas"] = {c["pergunta"]: c for c in casos}
    caso = estado["fixas"].get(p.message)
    if caso is None:
        raise HTTPException(404, "pergunta não está em validacao.yaml")
    return {"answer": caso["resposta_fixa"], "sources": caso["contexto_fixo"]}


@app.post("/chat")
def chat(p: Pergunta) -> dict:
    indices = top_k(embeddings([p.message], "query")[0], estado["vetores"], K)
    fontes = [estado["trechos"][i] for i in indices]
    prompt = (
        "Responda à pergunta usando APENAS os trechos do edital abaixo. "
        "Se a informação não estiver nos trechos, diga que não a encontrou no edital.\n\n"
        + "\n\n".join(f"Trecho {n + 1}: {t}" for n, t in enumerate(fontes))
        + f"\n\nPergunta: {p.message}"
    )
    r = estado["cliente"].chat.completions.create(
        model=MODELO, messages=[{"role": "user", "content": prompt}], max_tokens=4000)
    return {"answer": r.choices[0].message.content or "", "sources": fontes}
