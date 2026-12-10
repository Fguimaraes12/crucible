# Design do Observatory (v1)

Issue [#2](https://github.com/Fguimaraes12/observatory/issues/2) · base: [`docs/pesquisa.md`](pesquisa.md)

## 1. Objetivo

Dizer, de forma confiável, se as respostas de um chatbot com RAG estão **corretas** e **sustentadas pelos documentos**, e **o que mudou** entre duas versões do chatbot.

O usuário é o desenvolvedor do chatbot. Ele escreve casos de teste uma vez e roda o Observatory a cada mudança (modelo, prompt, chunking).

## 2. Escopo

**Metas da v1**
- Avaliar qualquer chatbot exposto por HTTP, sem modificá-lo.
- Duas métricas com LLM-juiz (correção e fidelidade) e uma verificação determinística opcional.
- Nunca confundir falha do juiz ou do app com resposta reprovada.
- Salvar cada execução e comparar duas execuções.
- Medir a concordância do juiz com rótulos humanos quando o caso tiver rótulo.

**Fora da v1**
- Repetir cada caso N vezes para medir variação (multiplica custo; v2).
- Integração com CI (exit code por nota, `--fail-under`). O JSON salvo já permite acrescentar depois.
- Agentes multi-etapa, interface web, testes pela tela, avaliadores customizados em Python.

**Anti-metas** (falhas mesmo que "funcione")
- Erro do juiz contado como reprovação (achado 4 da pesquisa).
- Fidelidade que aprova informação inventada (achado 2).
- Nota sem o critério ou limiar que a produziu (achado 7).

## 3. Abordagens consideradas

| Abordagem | Prós | Contras |
|---|---|---|
| **A. Orquestrar DeepEval/Ragas** e só melhorar o relatório | Menos código | Herda a semântica das métricas que a pesquisa mostrou falhar (fidelidade do DeepEval, correção do Ragas); dependências pesadas |
| **B. Juiz próprio com prompts e saída estruturada** ✅ | Controle total da semântica (sustentada × contradita, errada × incompleta); só `openai` + `pyyaml` | Prompts precisam ser validados (issue #7) |

**Escolhida: B.** O problema encontrado na pesquisa está justamente na definição das métricas; envolvê-las não o resolveria.

## 4. Uso

### 4.1 Arquivo de casos (`casos.yaml`)

```yaml
alvo:
  url: http://localhost:8000/chat
  corpo: { message: "{{pergunta}}" }   # {{pergunta}} é substituído em qualquer string do corpo
  resposta: answer                     # caminho no JSON de resposta (pontos para aninhar: data.answer)
  contexto: sources                    # opcional: lista de trechos recuperados; sem ele, fidelidade = "não avaliada"

juiz:
  modelo: nvidia/nemotron-3.5-super-vl-120b-a12b
  url: https://integrate.api.nvidia.com/v1
  chave_env: NVIDIA_API_KEY
  max_tokens: 4000

casos:
  - id: salario-cargo
    pergunta: Qual o salário do cargo de analista?
    referencia: R$ 4.500,00
    contem: ["4.500"]        # opcional: verificação determinística (sem juiz)
    rotulo: alucinacao       # opcional: rótulo humano para medir o juiz
```

### 4.2 Comandos

```bash
observatory run casos.yaml              # executa e salva em .observatory/execucoes/<data-hora>.json
observatory compare <anterior> <atual>  # compara duas execuções salvas
```

### 4.3 Saída de `run`

```
caso             correção     fidelidade        contem   app    juiz
prazo-inscricao  ✅ correta   ✅ 2/2 sustent.   ✅       1.1s   9s
salario-cargo    ❌ errada    ❌ 1/2 (1 contr.) ❌       1.3s   12s
data-prova       ❌ errada    ❌ 0/1 (1 n/sust) —        1.0s   8s
requisitos       ⚠️ incompleta ✅ 1/1 sustent.  —        1.2s   7s
vagas-pcd        ⛔ erro do juiz: resposta não é JSON válido (após 1 nova tentativa)

aprovados 1/5 · reprovados 3/5 · erros 1/5
juiz: 18.400 tokens · 44s · concordância com rótulos 4/4 (100%)
```

### 4.4 Saída de `compare`

```
regressões (aprovado → reprovado): taxa-inscricao
melhoras   (reprovado → aprovado): requisitos
erros novos: vagas-pcd (juiz)        ← listados à parte, não contam como regressão
aprovados 3/6 → 3/6 · tokens do juiz −12%
```

## 5. Métricas

Todas as notas guardam a **justificativa do juiz**.

### Correção (resposta × referência)
O juiz classifica em uma de três categorias, em vez de nota 0–1:
- **correta**: equivalente à referência (paráfrases valem: "oitenta e cinco reais" = "R$ 85,00").
- **incompleta**: nada contradiz a referência, mas falta parte dela.
- **errada**: contradiz a referência ou responde outra coisa.

Aprovado = `correta`. Categorias eliminam o limiar arbitrário (achado 7) e separam omissão de erro (achado 5).

### Fidelidade (resposta × contexto recuperado)
O juiz extrai as afirmações da resposta e classifica cada uma:
- **sustentada**: o contexto afirma isso.
- **não sustentada**: o contexto não menciona (invenção).
- **contradita**: o contexto diz o contrário.

Aprovado = todas sustentadas. O relatório mostra as contagens. "Não sustentada" reprova — diferença central em relação ao DeepEval (achado 2).

### Contém (determinística, opcional)
Cada string de `contem` deve aparecer na resposta (sem diferenciar maiúsculas). Não usa juiz.

### Estados de cada caso
| Estado | Quando |
|---|---|
| **aprovado** | todas as métricas executadas aprovaram |
| **reprovado** | alguma métrica reprovou |
| **erro do app** | HTTP ≠ 2xx, timeout ou campo `resposta` ausente |
| **erro do juiz** | saída do juiz vazia ou fora do formato após 1 nova tentativa |

Erros nunca entram no placar de aprovados/reprovados.

### Concordância com humanos
Se o caso tem `rotulo`, o rótulo é mapeado para o veredito esperado (`correta` → aprovado; demais → reprovado) e o relatório mostra a concordância do juiz. Base da issue #7.

## 6. Arquitetura

```
casos.yaml ─▶ config ─▶ run ──▶ alvo (HTTP) ──▶ chatbot
                         │
                         ├──▶ juiz (OpenAI-compatível) ──▶ correção, fidelidade
                         ├──▶ contem
                         ▼
               .observatory/execucoes/*.json ─▶ relatorio / compare
```

| Módulo | Responsabilidade |
|---|---|
| `config.py` | Ler e validar `casos.yaml` (pydantic); erro claro se faltar campo |
| `alvo.py` | Montar a requisição, chamar o chatbot, extrair resposta e contexto pelo caminho configurado |
| `juiz.py` | Chamar o LLM com prompt + saída JSON, validar com pydantic, 1 nova tentativa, contar tokens |
| `metricas.py` | Prompts e regras de correção, fidelidade e contem |
| `execucao.py` | Rodar os casos (sequencial), montar o resultado, salvar o JSON |
| `relatorio.py` | Tabela do `run` e diff do `compare` |
| `cli.py` | `argparse` com `run` e `compare` |

**Execução salva** (`.observatory/execucoes/2026-12-09T15-30-00.json`): versão do Observatory, hash do `casos.yaml`, modelo do juiz, e por caso: resposta, contexto, estado, resultado de cada métrica (categoria/contagens + justificativa), latência do app, tokens e tempo do juiz.

## 7. Stack

- Python 3.12, gerenciado com `uv`; pacote em `src/observatory_rag/`, comando `observatory`.
- Dependências: `openai` (juiz e, via `httpx` que ele já inclui, as chamadas ao alvo), `pyyaml`. `pydantic` vem com o `openai`.
- CLI com `argparse` (2 comandos não justificam dependência).
- Testes com `pytest`; o juiz é substituído por um falso nos testes (sem rede).
- Juiz com `temperature: 0` para reduzir variação.

## 8. Chatbot de referência (issue #4)

Pasta `exemplo/`, separada do pacote: FastAPI com `POST /chat` que devolve `{answer, sources}`.
- Documento: o edital fictício da pesquisa.
- Embeddings: `nvidia/nemotron-3.5-embed-1b` (mesma chave); busca por similaridade de cosseno em memória, sem banco vetorial.
- Geração: Nemotron com instrução de responder só pelo contexto.
- Deliberadamente simples: erros reais dele são material de teste.

## 9. Decisões deixadas para a implementação

- Texto exato dos prompts do juiz (validados na #7).
- Timeout do alvo e do juiz (sugestão: 60 s e 180 s).
- Formato visual exato da tabela.
- Nomes finais dos campos do JSON salvo.

## 10. Riscos

| Risco | Mitigação |
|---|---|
| Juiz não segue o formato JSON | 1 nova tentativa + estado "erro do juiz"; medir a taxa de erro |
| Limite do plano gratuito da NVIDIA | Execução sequencial; versão paga do mesmo modelo custa centavos |
| Variação do juiz entre execuções | `temperature: 0` agora; repetições N× na v2 |
| Juiz lento (raciocínio) | Mostrar tempo e tokens; trocar de modelo é só mudar `juiz.modelo` |
