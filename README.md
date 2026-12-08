# Crucible

**Ferramenta de avaliação para chatbots com RAG (Retrieval-Augmented Generation).**

Crucible executa um conjunto de casos de teste contra a API de um chatbot, avalia cada resposta e informa — de forma reproduzível — se uma mudança no sistema melhorou ou degradou a qualidade.

> **Status:** em planejamento. Este documento descreve o escopo e a arquitetura pretendidos. O andamento está nas [issues](../../issues) e nos [marcos](../../milestones).

---

## Sumário

- [Motivação](#motivação)
- [Como funciona](#como-funciona)
- [Métricas](#métricas)
- [Uso previsto](#uso-previsto)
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

Crucible trata a avaliação como parte do ciclo de desenvolvimento: um conjunto fixo de casos, critérios explícitos e comparação entre versões.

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

1. **Dataset** — casos de teste versionados: pergunta, resposta de referência e, opcionalmente, o trecho de documento que sustenta a resposta.
2. **Runner** — chama o sistema avaliado via HTTP, como qualquer cliente faria. O sistema não precisa de nenhuma modificação.
3. **Avaliadores** — atribuem nota a cada resposta. Regras determinísticas quando possível (mais baratas e estáveis); um LLM como juiz quando a avaliação exige interpretação.
4. **Relatório** — agrega as notas e compara a execução atual com uma anterior, destacando regressões.

## Métricas

| Métrica | O que mede | Como |
|---|---|---|
| **Correção** (*correctness*) | A resposta é equivalente à referência? | Regra ou LLM-juiz |
| **Fidelidade** (*faithfulness*) | Toda afirmação da resposta está sustentada pelo contexto recuperado? | LLM-juiz |
| **Relevância do contexto** (*context relevance*) | Os trechos recuperados contêm a informação necessária? | LLM-juiz |
| **Custo** | Tokens e valor gasto por caso e por execução | Instrumentação |
| **Latência** | Tempo de resposta (média e p95) | Instrumentação |
| **Regressão** | Casos que passavam e passaram a falhar | Diff entre execuções |

### Confiabilidade do juiz

Um LLM avaliando outro LLM também erra. Crucible trata o próprio juiz como um componente a ser validado: um subconjunto de casos é anotado manualmente e a **taxa de concordância juiz × humano** é reportada junto com os resultados. Uma métrica sem essa validação é apresentada como tal.

## Uso previsto

> A interface abaixo é uma proposta e será definida na fase de design ([#2](../../issues/2)).

**Dataset** (`casos.yaml`):

```yaml
target:
  url: http://localhost:8000/chat
  request:  { message: "{{pergunta}}" }
  response: { answer: "$.answer", context: "$.sources" }

casos:
  - id: prazo-inscricao
    pergunta: "Qual o prazo de inscrição?"
    referencia: "15 de março"

  - id: salario-cargo
    pergunta: "Qual o salário do cargo?"
    referencia: "R$ 4.500"
```

**Execução:**

```bash
crucible run casos.yaml
crucible compare <execução-anterior> <execução-atual>
```

**Saída:**

```
caso              correção  fidelidade  latência
prazo-inscricao   PASS      1.00        1.1s
salario-cargo     FAIL      0.00        1.3s   ← resposta "R$ 5.000" não sustentada pelo contexto

correção 1/2 (50%) · fidelidade média 0.50 · custo $0.004 · p95 1.3s
vs. execução anterior: correção −1 (regressão em salario-cargo)
```

## Arquitetura

| Componente | Responsabilidade |
|---|---|
| `dataset` | Carregar e validar casos de teste |
| `target` | Adaptador HTTP para o sistema avaliado (mapeamento de request/response) |
| `runner` | Executar os casos, coletar resposta, contexto, tokens e latência |
| `evaluators` | Avaliadores determinísticos e LLM-juiz, com interface comum |
| `store` | Persistir cada execução para permitir comparação posterior |
| `report` | Agregar resultados e gerar o diff entre execuções |

Linguagem prevista: **Python**. Demais escolhas de stack serão registradas no documento de design.

## Princípios de design

- **Caixa-preta.** O sistema avaliado é acessado só pela API; nenhuma alteração ou SDK é exigido dele.
- **Determinístico primeiro.** LLM-juiz apenas quando uma regra não consegue decidir.
- **Reprodutível.** Toda execução registra dataset, configuração, modelo do juiz e resultados, permitindo repetir e comparar.
- **Medir o medidor.** Nenhuma nota de LLM-juiz é apresentada sem a respectiva taxa de concordância com humanos.
- **Custo visível.** O gasto de cada execução — do sistema avaliado e do juiz — é sempre reportado.

## Escopo da v1

**Incluído**
- Chatbots e sistemas de RAG expostos via HTTP
- Avaliadores determinísticos e LLM-juiz
- Relatório em terminal e comparação entre duas execuções

**Fora do escopo**
- Agentes com múltiplas etapas e uso de ferramentas
- Interface web / dashboard
- Testes via interface gráfica (automação de navegador)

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

A primeira etapa do projeto ([#1](../../issues/1)) é uma análise comparativa dessas ferramentas, para definir onde o Crucible agrega valor em vez de replicar o que já existe.
