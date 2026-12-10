# Observatory

**English** · [Português](README.pt-BR.md)

**An evaluation tool for RAG (Retrieval-Augmented Generation) chatbots.**

Observatory runs a set of test cases against a chatbot's API, grades every answer and tells you — reproducibly — whether a change to your system made quality better or worse.

![Observatory report: a failed case with the reason it failed and a passed case, each with the judge's verdict on every claim](docs/img/relatorio.png)

> **Status:** v0.3 ([changelog](CHANGELOG.md)). The tool's config keys, terminal output and report are in Portuguese, as are the detailed docs ([overview: flow, decisions and stack](docs/visao-geral.md), [usage guide](docs/guia.md), [design](docs/design.md), [research](docs/pesquisa.md), [judge validation](docs/validacao-juiz.md)). Progress is tracked in [issues](../../issues) and [milestones](../../milestones).

---

## Contents

- [Why](#why)
- [How it works](#how-it-works)
- [Metrics](#metrics)
- [Installation](#installation)
- [Usage](#usage)
- [Architecture](#architecture)
- [Design principles](#design-principles)
- [v1 scope](#v1-scope)
- [Roadmap](#roadmap)
- [Related work](#related-work)

---

## Why

LLM-based systems change all the time: a new model, a prompt tweak, a different chunking strategy, another embedding. Each change can fix one case and break another — and without measurement, you only find out in production.

Traditional tests don't solve this, for two reasons:

1. **Non-deterministic output.** The same model answers the same question in different ways; exact string comparison produces false negatives.
2. **Silent errors.** An answer can be fluent, convincing and false (*hallucination*), or correct but not grounded in the retrieved document.

Observatory treats evaluation as part of the development cycle: a fixed set of cases, explicit criteria and comparison between versions.

## How it works

```
┌────────────────┐      ┌───────────────────┐      ┌─────────────────────┐
│  Dataset       │      │  Runner           │ HTTP │  System under test  │
│  (test cases)  │─────▶│  sends questions  │─────▶│  (chatbot / RAG)    │
│                │      │  collects answers │◀─────│                     │
└────────────────┘      └─────────┬─────────┘      └─────────────────────┘
                                  │ answer + context + cost + latency
                                  ▼
                        ┌───────────────────┐
                        │  Evaluators       │
                        │  · deterministic  │
                        │  · LLM-as-a-judge │
                        └─────────┬─────────┘
                                  ▼
                        ┌───────────────────┐
                        │  Report           │
                        │  · scoreboard     │
                        │  · diff between   │
                        │    runs           │
                        └───────────────────┘
```

1. **Dataset** — versioned test cases: a question, a reference answer and, optionally, required snippets and a human label.
2. **Runner** — calls the system under test over HTTP, like any client would, and collects the answer and the passages it retrieved. The system needs no changes.
3. **Evaluators** — grade each answer. Deterministic rules where possible (cheaper and stable); an LLM judge when grading requires interpretation.
4. **Report** — aggregates the grades and compares the current run with a previous one, highlighting regressions.

## Metrics

| Metric | What it measures | Result |
|---|---|---|
| **Correctness** | Is the answer equivalent to the reference? | `correta` (correct) · `incompleta` (incomplete) · `errada` (wrong) — LLM judge |
| **Faithfulness** | Is every claim in the answer supported by the retrieved context? | claims `sustentadas` (supported) · `não sustentadas` (unsupported) · `contraditas` (contradicted) — LLM judge |
| **Contains** | Does the answer contain the required snippets, and none of the forbidden ones? | yes/no (deterministic, optional) |
| **Cost and time** | App latency, judge tokens and time | Instrumentation |
| **Regression** | Cases that used to pass and now fail | `observatory compare` |

Every case ends in one of four states: **passed**, **failed**, **app error** or **judge error**. Errors never count as failures.

Reasoning models' `<think>...</think>` blocks are stripped from the answer before grading and kept separately in the report.

### Judge reliability

An LLM grading another LLM makes mistakes too. When a case has a human label, the report shows the **judge × human agreement**.

## Installation

Requires [uv](https://docs.astral.sh/uv/) and an OpenAI-compatible API key for the judge (the default is NVIDIA's free API, at [build.nvidia.com](https://build.nvidia.com)).

```bash
git clone https://github.com/Fguimaraes12/observatory && cd observatory
uv sync
export NVIDIA_API_KEY="nvapi-..."     # Windows (PowerShell): $env:NVIDIA_API_KEY = "nvapi-..."
```

The variable only lasts for the current terminal. Set it in both terminals below, or permanently (Windows: `setx NVIDIA_API_KEY "nvapi-..."` and open a new terminal).

**Just want to evaluate your own chatbot**, without the example? Install only the tool and follow the [guide](docs/guia.md):

```bash
uv tool install git+https://github.com/Fguimaraes12/observatory
observatory run casos.yaml
```

**Try it with the example chatbot** (a minimal RAG over a fictional Brazilian public-exam notice, in [`exemplo/`](exemplo/)):

```bash
uv run --extra exemplo uvicorn exemplo.app:app --port 8000   # terminal 1
uv run observatory run exemplo/casos.yaml                       # terminal 2
uv run observatory run exemplo/validacao.yaml                   # 30 labeled answers: measures the judge
```

Tests: `uv run --extra exemplo pytest`

## Usage

**Cases** (`casos.yaml` — the keys are in Portuguese):

```yaml
alvo:                     # target: your chatbot's API
  url: http://localhost:8000/chat
  corpo: { message: "{{pergunta}}" }   # request body; {{pergunta}} = the question
  resposta: answer        # field holding the answer in the chatbot's JSON
  contexto: sources       # field holding the retrieved passages (optional)

juiz:                     # judge: any OpenAI-compatible API
  modelo: nvidia/nemotron-3.5-super-vl-120b-a12b
  url: https://integrate.api.nvidia.com/v1
  chave_env: NVIDIA_API_KEY   # name of the env var holding the key

casos:                    # cases
  - id: salario-cargo
    pergunta: Qual o salário do cargo de analista?   # question
    referencia: R$ 4.500,00                          # reference answer
    contem: ["4.500"]       # optional: must appear in the answer
    nao_contem: ["R$ 58"]   # optional: must not appear
    rotulo: alucinacao      # optional: human label
```

The [guide](docs/guia.md) also covers authenticated APIs (`cabecalhos` with `${ENV_VAR}`), passages returned as lists of objects (`sources[].text`), chat history isolation (`{{id_execucao}}`) and custom reasoning tags (`pensamento`).

**Running:**

```bash
observatory run casos.yaml              # saves an .html report + .json data in .observatory/execucoes/
observatory compare <previous> <current>
```

**Output** (excerpt from a real run):

```
caso            correção        fidelidade                contem    app     juiz
c01-vagas       ✅ correta       ✅ 1/1 sustent.            ✅         0.0     10s
i01-requisitos  ⚠️ incompleta   ✅ 1/1 sustent.            ✅         0.0     10s
x01-taxa        ❌ errada        ❌ 0/1 sustent. (1 contr.) ✅         0.0     7s

motivos das reprovações:
i01-requisitos
  correção incompleta: A resposta cita apenas a CNH categoria B e omite o requisito de nível superior em qualquer área.
x01-taxa
  correção errada: A resposta informa R$ 58,00, enquanto a referência indica R$ 85,00, sendo valores contraditórios.
  contradita: A taxa de inscrição é de R$ 58,00.

aprovados 1/3 · reprovados 2/3 · erros 0/3
juiz (nvidia/nemotron-3.5-super-vl-120b-a12b): 4.800 tokens · 27s
```

Here `x01-taxa` fails twice over: the answer says R$ 58.00 when the reference says R$ 85.00 (correctness), and that claim is contradicted by the retrieved passage (faithfulness).

## Architecture

| Module | Responsibility |
|---|---|
| `config` | Read and validate `casos.yaml` |
| `alvo` | Call the chatbot over HTTP and extract the answer and context |
| `juiz` | Call the LLM judge, validate its JSON output, count tokens |
| `metricas` | Correctness, faithfulness and contains |
| `execucao` | Run the cases and save the run as JSON |
| `relatorio` | `run` table and `compare` diff |
| `html` | HTML report from a fixed template |
| `cli` | `run` and `compare` commands |

Stack: **Python 3.12**, dependencies `openai`, `httpx`, `pydantic` and `pyyaml`. Details in [`docs/design.md`](docs/design.md#6-arquitetura) (Portuguese).

## Design principles

- **Black box.** The system under test is reached only through its API; it needs no changes or SDK.
- **An error is not a failure.** App or judge failures show up as errors, never as wrong answers.
- **Invention fails.** A claim the context doesn't support fails faithfulness, even if it doesn't contradict it.
- **No hidden threshold.** Results come in explicit categories, with the judge's justification.
- **Reproducible.** Every run records the cases, configuration, judge model and results.
- **Measure the measurer.** Judge × human agreement whenever there is a label.
- **Visible cost.** Judge tokens and time reported on every run.

## v1 scope

**Included**
- Chatbots and RAG systems exposed over HTTP
- Correctness and faithfulness with an LLM judge; deterministic `contem` / `nao_contem` checks
- Terminal and HTML reports, runs saved as JSON, and comparison between two runs

**Out of scope**
- Repeating cases N times to measure judge variance
- Failing a CI build based on the score
- Multi-step agents, web UI, GUI testing

## Roadmap

| Milestone | Deliverables |
|---|---|
| **Before code** | [#1](../../issues/1) Survey of existing tools · [#2](../../issues/2) Design · [#3](../../issues/3) Implementation plan |
| **Code** | [#4](../../issues/4) Reference RAG chatbot · [#5](../../issues/5) Evaluator MVP · [#6](../../issues/6) LLM judge · [#7](../../issues/7) Judge validation · [#8](../../issues/8) Report and comparison |
| **After code** | [#9](../../issues/9) User testing · [#10](../../issues/10) Documentation and release |

## Related work

| Tool | Focus |
|---|---|
| [promptfoo](https://github.com/promptfoo/promptfoo) | Testing prompts and LLM apps through declarative config |
| [DeepEval](https://github.com/confident-ai/deepeval) | pytest-style LLM testing |
| [Ragas](https://github.com/explodinggradients/ragas) | Metrics specific to RAG pipelines |

A hands-on comparison of all three, with the same cases and the same judge, is in [`docs/pesquisa.md`](docs/pesquisa.md) (Portuguese). None of them caught every type of error; the gaps found shaped Observatory's design.

## License

[MIT](LICENSE).
