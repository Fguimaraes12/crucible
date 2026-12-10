# Observatory

[English](README.md) · **Português**

**Ferramenta de avaliação para chatbots com RAG (Retrieval-Augmented Generation).**

Observatory executa um conjunto de casos de teste contra a API de um chatbot, avalia cada resposta e informa — de forma reproduzível — se uma mudança no sistema melhorou ou degradou a qualidade.

![Relatório do Observatory: um caso reprovado com o motivo e um aprovado, cada um com o veredito do juiz por afirmação](docs/img/relatorio.png)

> **Status:** v0.3 ([mudanças](CHANGELOG.md)). **[Visão geral: fluxo, decisões e tecnologias](docs/visao-geral.md)**. Design em [`docs/design.md`](docs/design.md), pesquisa em [`docs/pesquisa.md`](docs/pesquisa.md), validação do juiz em [`docs/validacao-juiz.md`](docs/validacao-juiz.md). O andamento está nas [issues](../../issues) e nos [marcos](../../milestones).

---

## Sumário

- [Motivação](#motivação)
- [Como funciona](#como-funciona)
- [Métricas](#métricas)
- [Instalação](#instalação)
- [Uso](#uso)
- [Arquitetura](#arquitetura)
- [Princípios de design](#princípios-de-design)
- [Escopo da v1](#escopo-da-v1)
- [Roadmap](#roadmap)
- [Trabalhos relacionados](#trabalhos-relacionados)

---

## Motivação

Sistemas baseados em LLM mudam constantemente: troca de modelo, ajuste de prompt, nova estratégia de *chunking*, outro *embedding*. Cada mudança pode melhorar um caso e quebrar outro — e, sem medição, isso só é percebido em produção.

Testes tradicionais não resolvem o problema, por dois motivos:

1. **Saídas não determinísticas.** O mesmo modelo responde de formas diferentes à mesma pergunta; comparar strings exatas gera falsos negativos.
2. **Erros silenciosos.** Uma resposta pode ser fluente, convincente e falsa (*alucinação*), ou correta mas sem base no documento recuperado.

Observatory trata a avaliação como parte do ciclo de desenvolvimento: um conjunto fixo de casos, critérios explícitos e comparação entre versões.

## Como funciona

```
┌────────────────┐      ┌───────────────────┐      ┌─────────────────────┐
│  Dataset       │      │  Runner           │ HTTP │  Sistema avaliado   │
│  (casos de     │─────▶│  envia perguntas  │─────▶│  (chatbot / RAG)    │
│   teste)       │      │  coleta respostas │◀─────│                     │
└────────────────┘      └─────────┬─────────┘      └─────────────────────┘
                                  │ resposta + contexto + custo + latência
                                  ▼
                        ┌───────────────────┐
                        │  Avaliadores      │
                        │  · determinísticos│
                        │  · LLM-as-a-judge │
                        └─────────┬─────────┘
                                  ▼
                        ┌───────────────────┐
                        │  Relatório        │
                        │  · placar         │
                        │  · diff entre     │
                        │    execuções      │
                        └───────────────────┘
```

1. **Dataset** — casos de teste versionados: pergunta, resposta de referência e, opcionalmente, trechos obrigatórios e um rótulo humano.
2. **Runner** — chama o sistema avaliado via HTTP, como qualquer cliente faria, e coleta a resposta e os trechos que ele recuperou. O sistema não precisa de nenhuma modificação.
3. **Avaliadores** — atribuem nota a cada resposta. Regras determinísticas quando possível (mais baratas e estáveis); um LLM como juiz quando a avaliação exige interpretação.
4. **Relatório** — agrega as notas e compara a execução atual com uma anterior, destacando regressões.

## Métricas

| Métrica | O que mede | Resultado |
|---|---|---|
| **Correção** (*correctness*) | A resposta é equivalente à referência? | `correta` · `incompleta` · `errada` (LLM-juiz) |
| **Fidelidade** (*faithfulness*) | Cada afirmação da resposta está no contexto recuperado? | afirmações `sustentadas` · `não sustentadas` · `contraditas` (LLM-juiz) |
| **Contém** | A resposta contém os trechos obrigatórios? | sim/não (determinística, opcional) |
| **Custo e tempo** | Latência do app, tokens e tempo do juiz | Instrumentação |
| **Regressão** | Casos que passavam e passaram a falhar | `observatory compare` |

Cada caso termina em um de quatro estados: **aprovado**, **reprovado**, **erro do app** ou **erro do juiz**. Erros nunca contam como reprovação.

### Confiabilidade do juiz

Um LLM avaliando outro LLM também erra. Quando um caso tem rótulo humano, o relatório mostra a **concordância juiz × humano**.

## Instalação

Requer [uv](https://docs.astral.sh/uv/) e uma chave de API compatível com OpenAI para o juiz (o padrão é a API gratuita da NVIDIA, em [build.nvidia.com](https://build.nvidia.com)).

```bash
git clone https://github.com/Fguimaraes12/observatory && cd observatory
uv sync
export NVIDIA_API_KEY="nvapi-..."     # Windows (PowerShell): $env:NVIDIA_API_KEY = "nvapi-..."
```

A variável vale só para o terminal atual. Defina-a nos dois terminais abaixo, ou de forma permanente (Windows: `setx NVIDIA_API_KEY "nvapi-..."` e abra um terminal novo).

**Só quer avaliar o seu chatbot**, sem o exemplo? Instale apenas a ferramenta e siga o [guia](docs/guia.md):

```bash
uv tool install git+https://github.com/Fguimaraes12/observatory
observatory run casos.yaml
```

**Testar com o chatbot de exemplo** (um RAG mínimo sobre um edital fictício, em [`exemplo/`](exemplo/)):

```bash
uv run --extra exemplo uvicorn exemplo.app:app --port 8000   # terminal 1
uv run observatory run exemplo/casos.yaml                       # terminal 2
uv run observatory run exemplo/validacao.yaml                   # 30 respostas rotuladas: mede o juiz
```

Testes: `uv run --extra exemplo pytest`

## Uso

**Casos** (`casos.yaml`):

```yaml
alvo:
  url: http://localhost:8000/chat
  corpo: { message: "{{pergunta}}" }
  resposta: answer        # campo da resposta no JSON do chatbot
  contexto: sources       # campo com os trechos recuperados (opcional)

juiz:
  modelo: nvidia/nemotron-3.5-super-vl-120b-a12b
  url: https://integrate.api.nvidia.com/v1
  chave_env: NVIDIA_API_KEY

casos:
  - id: salario-cargo
    pergunta: Qual o salário do cargo de analista?
    referencia: R$ 4.500,00
    contem: ["4.500"]     # opcional
    nao_contem: ["R$ 58"]    # opcional: o que não pode aparecer
    rotulo: alucinacao    # opcional: rótulo humano
```

**Execução:**

```bash
observatory run casos.yaml              # salva relatório .html + dados .json em .observatory/execucoes/
observatory compare <anterior> <atual>
```

**Saída** (trecho de uma execução real):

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

**Para usar no seu próprio chatbot**, siga o [guia](docs/guia.md): como mapear a API, escrever casos, ler o relatório e o que ainda não é suportado.

## Arquitetura

| Módulo | Responsabilidade |
|---|---|
| `config` | Ler e validar `casos.yaml` |
| `alvo` | Chamar o chatbot via HTTP e extrair resposta e contexto |
| `juiz` | Chamar o LLM-juiz, validar a saída JSON, contar tokens |
| `metricas` | Correção, fidelidade e contém |
| `execucao` | Rodar os casos e salvar a execução em JSON |
| `relatorio` | Tabela do `run` e diff do `compare` |
| `html` | Relatório HTML a partir de um molde fixo |
| `cli` | Comandos `run` e `compare` |

Stack: **Python 3.12**, dependências `openai`, `httpx`, `pydantic` e `pyyaml`. Detalhes em [`docs/design.md`](docs/design.md#6-arquitetura).

## Princípios de design

- **Caixa-preta.** O sistema avaliado é acessado só pela API; nenhuma alteração ou SDK é exigido dele.
- **Erro não é reprovação.** Falhas do app ou do juiz aparecem como erro, nunca como resposta errada.
- **Invenção reprova.** Uma afirmação que o contexto não sustenta reprova a fidelidade, mesmo sem contradizê-lo.
- **Sem limiar escondido.** Resultados em categorias explícitas, com a justificativa do juiz.
- **Reprodutível.** Toda execução registra casos, configuração, modelo do juiz e resultados.
- **Medir o medidor.** Concordância juiz × humano sempre que houver rótulo.
- **Custo visível.** Tokens e tempo do juiz reportados em toda execução.

## Escopo da v1

**Incluído**
- Chatbots e sistemas de RAG expostos via HTTP
- Correção e fidelidade com LLM-juiz; verificações `contem` e `nao_contem` determinísticas
- Relatório no terminal e em HTML, execuções salvas em JSON e comparação entre duas execuções

**Fora do escopo**
- Repetir casos N vezes para medir variação do juiz
- Integração com CI (falhar o build por nota)
- Agentes com múltiplas etapas, interface web, testes pela interface gráfica

## Roadmap

| Marco | Entregas |
|---|---|
| **Antes do código** | [#1](../../issues/1) Pesquisa de ferramentas existentes · [#2](../../issues/2) Design · [#3](../../issues/3) Plano de implementação |
| **Código** | [#4](../../issues/4) Chatbot RAG de referência · [#5](../../issues/5) MVP do avaliador · [#6](../../issues/6) LLM-juiz · [#7](../../issues/7) Validação do juiz · [#8](../../issues/8) Relatório e comparação |
| **Depois do código** | [#9](../../issues/9) Testes com usuários · [#10](../../issues/10) Documentação e publicação |

## Trabalhos relacionados

| Ferramenta | Foco |
|---|---|
| [promptfoo](https://github.com/promptfoo/promptfoo) | Testes de prompts e apps LLM via configuração declarativa |
| [DeepEval](https://github.com/confident-ai/deepeval) | Testes de LLM no estilo pytest |
| [Ragas](https://github.com/explodinggradients/ragas) | Métricas específicas para pipelines de RAG |

A comparação prática das três, com os mesmos casos e o mesmo juiz, está em [`docs/pesquisa.md`](docs/pesquisa.md). Nenhuma detectou todos os tipos de erro; as lacunas encontradas definiram o design do Observatory.

## Licença

[MIT](LICENSE).
