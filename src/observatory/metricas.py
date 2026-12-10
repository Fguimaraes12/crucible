"""Métricas de avaliação de uma resposta: correção, fidelidade (LLM-juiz) e contem (determinística)."""
from typing import Literal

from pydantic import BaseModel


class Correcao(BaseModel):
    categoria: Literal["correta", "incompleta", "errada"]
    justificativa: str


class Afirmacao(BaseModel):
    texto: str
    veredito: Literal["sustentada", "nao_sustentada", "contradita"]


class Fidelidade(BaseModel):
    afirmacoes: list[Afirmacao]
    justificativa: str

    @property
    def aprovada(self) -> bool:
        return all(a.veredito == "sustentada" for a in self.afirmacoes)


PROMPT_CORRECAO = """Você é um avaliador rigoroso. Compare a RESPOSTA de um chatbot com a REFERÊNCIA (a resposta correta) para a PERGUNTA.

Classifique em exatamente uma categoria:
- "correta": a resposta diz o mesmo que a referência. Paráfrases e formatos diferentes valem (ex.: "oitenta e cinco reais" = "R$ 85,00"). Informações extras que não contradizem a referência são aceitas.
- "incompleta": nada na resposta contradiz a referência, mas falta parte da informação da referência.
- "errada": a resposta contradiz a referência, responde outra coisa ou afirma algo que a referência nega.

PERGUNTA: {pergunta}
REFERÊNCIA: {referencia}
RESPOSTA: {resposta}

Responda APENAS com um objeto JSON, sem texto antes ou depois, neste formato:
{{"categoria": "correta" | "incompleta" | "errada", "justificativa": "<uma frase>"}}"""

PROMPT_FIDELIDADE = """Você é um avaliador rigoroso. Verifique se a RESPOSTA de um chatbot está sustentada pelo CONTEXTO que ele recuperou.

1. Liste cada afirmação factual da resposta (valores, datas, quantidades, requisitos, nomes, regras). Frases que apenas dizem que a informação não foi encontrada não são afirmações factuais: não as liste.
2. Classifique cada afirmação em exatamente uma categoria:
- "sustentada": o contexto afirma isso, explicitamente ou de forma diretamente equivalente.
- "nao_sustentada": o contexto não menciona isso. Use esta categoria mesmo que a afirmação pareça plausível ou verdadeira no mundo real: só vale o que está no contexto.
- "contradita": o contexto diz algo diferente.

CONTEXTO:
{contexto}

PERGUNTA: {pergunta}
RESPOSTA: {resposta}

Responda APENAS com um objeto JSON, sem texto antes ou depois, neste formato:
{{"afirmacoes": [{{"texto": "<afirmação>", "veredito": "sustentada" | "nao_sustentada" | "contradita"}}], "justificativa": "<uma frase>"}}"""


def avaliar_correcao(juiz, pergunta: str, referencia: str, resposta: str) -> Correcao:
    return juiz.perguntar(PROMPT_CORRECAO.format(pergunta=pergunta, referencia=referencia, resposta=resposta), Correcao)


def avaliar_fidelidade(juiz, pergunta: str, resposta: str, contexto: list[str]) -> Fidelidade:
    trechos = "\n\n".join(f"[{n + 1}] {t}" for n, t in enumerate(contexto)) or "(nenhum trecho recuperado)"
    return juiz.perguntar(PROMPT_FIDELIDADE.format(contexto=trechos, pergunta=pergunta, resposta=resposta), Fidelidade)


def verificar_contem(resposta: str, trechos: list[str]) -> list[str]:
    """Devolve os trechos obrigatórios que não aparecem na resposta (sem diferenciar maiúsculas)."""
    texto = resposta.casefold()
    return [t for t in trechos if t.casefold() not in texto]


def verificar_nao_contem(resposta: str, trechos: list[str]) -> list[str]:
    """Devolve os trechos proibidos que aparecem na resposta (sem diferenciar maiúsculas)."""
    texto = resposta.casefold()
    return [t for t in trechos if t.casefold() in texto]
