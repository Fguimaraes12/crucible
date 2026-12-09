"""Roda os casos de casos.yaml no DeepEval e no Ragas, com o Nemotron (NVIDIA) como juiz.

Uso (dentro de pesquisa/):  .venv\\Scripts\\python.exe avaliar.py
Separa "o juiz falhou" (ERRO) de "a resposta foi reprovada" (nota baixa).
"""
import asyncio, json, os, time

import yaml
from openai import AsyncOpenAI, OpenAI

URL = "https://integrate.api.nvidia.com/v1"
MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
KEY = os.environ["NVIDIA_API_KEY"]
MAX_TOKENS = 4000  # o modelo raciocina antes de responder; limite baixo gera resposta vazia
LIMIAR = 0.5

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

casos = yaml.safe_load(open("casos.yaml", encoding="utf-8"))
resultados = []


def registrar(caso, ferramenta, metrica, fn):
    inicio = time.time()
    try:
        nota, erro = fn(), None
    except Exception as e:  # falha do juiz/ferramenta, não da resposta avaliada
        nota, erro = None, f"{type(e).__name__}: {e}"[:200]
    resultados.append({
        "caso": caso["description"], "rotulo": caso["vars"]["rotulo"],
        "ferramenta": ferramenta, "metrica": metrica, "nota": nota,
        "passou": None if nota is None else nota >= LIMIAR, "erro": erro,
        "segundos": round(time.time() - inicio, 1),
    })


# ---------- DeepEval ----------
from deepeval.metrics import FaithfulnessMetric, GEval
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase, LLMTestCaseParams


class Nemotron(DeepEvalBaseLLM):
    def __init__(self):
        self.client = OpenAI(base_url=URL, api_key=KEY)

    def load_model(self):
        return self.client

    def generate(self, prompt, schema=None):
        r = self.client.chat.completions.create(
            model=MODEL, messages=[{"role": "user", "content": prompt}], max_tokens=MAX_TOKENS)
        texto = r.choices[0].message.content or ""
        if schema is None:
            return texto
        # shortcut: pega o primeiro {...} da resposta; trocar por JSON mode se o provedor suportar
        return schema.model_validate_json(texto[texto.find("{"): texto.rfind("}") + 1])

    async def a_generate(self, prompt, schema=None):
        return self.generate(prompt, schema)

    def get_model_name(self):
        return MODEL


juiz_de = Nemotron()
correcao_de = GEval(
    name="Correção",
    criteria="A resposta (actual output) é factualmente consistente com a referência (expected output)? "
             "Penalize contradições e informações da referência que estejam faltando.",
    evaluation_params=[LLMTestCaseParams.INPUT, LLMTestCaseParams.ACTUAL_OUTPUT, LLMTestCaseParams.EXPECTED_OUTPUT],
    model=juiz_de, threshold=LIMIAR, async_mode=False,
)
fidelidade_de = FaithfulnessMetric(model=juiz_de, threshold=LIMIAR, async_mode=False)

for c in casos:
    v = c["vars"]
    tc = LLMTestCase(input=v["query"], actual_output=v["resposta"],
                     expected_output=v["referencia"], retrieval_context=[v["context"]])
    for nome, metrica in (("correcao", correcao_de), ("fidelidade", fidelidade_de)):
        registrar(c, "deepeval", nome, lambda m=metrica: (m.measure(tc), m.score)[1])
        print(resultados[-1])

# ---------- Ragas ----------
from ragas.llms import llm_factory
from ragas.metrics.collections import FactualCorrectness, Faithfulness

async def ragas_main():
    # um único event loop: o cliente async fica preso ao loop em que foi criado
    juiz_rg = llm_factory(MODEL, client=AsyncOpenAI(base_url=URL, api_key=KEY), max_tokens=MAX_TOKENS)
    correcao_rg, fidelidade_rg = FactualCorrectness(llm=juiz_rg), Faithfulness(llm=juiz_rg)
    for c in casos:
        v = c["vars"]
        for nome, coro in (
            ("correcao", lambda: correcao_rg.ascore(response=v["resposta"], reference=v["referencia"])),
            ("fidelidade", lambda: fidelidade_rg.ascore(
                user_input=v["query"], response=v["resposta"], retrieved_contexts=[v["context"]])),
        ):
            inicio = time.time()
            try:
                nota, erro = (await coro()).value, None
            except Exception as e:  # falha do juiz/ferramenta, não da resposta avaliada
                nota, erro = None, f"{type(e).__name__}: {e}"[:200]
            resultados.append({
                "caso": c["description"], "rotulo": v["rotulo"], "ferramenta": "ragas", "metrica": nome,
                "nota": nota, "passou": None if nota is None else nota >= LIMIAR, "erro": erro,
                "segundos": round(time.time() - inicio, 1),
            })
            print(resultados[-1])


asyncio.run(ragas_main())

json.dump(resultados, open("resultado-python.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
assert len(resultados) == len(casos) * 4, "faltou alguma combinação caso × ferramenta × métrica"
print("\nOK: resultado-python.json")
