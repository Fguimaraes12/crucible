# Pesquisa: ferramentas de avaliação existentes

> Registro histórico: escrito quando o projeto se chamava **Crucible** (hoje **Observatory**). Comandos e caminhos aqui usam o nome antigo.

Issue [#1](https://github.com/Fguimaraes12/crucible/issues/1) · dezembro de 2026

## Objetivo

Usar na prática **promptfoo**, **DeepEval** e **Ragas** contra o mesmo conjunto de casos, medir o que cada uma detecta e identificar onde o Crucible pode agregar valor.

## Método

- **Casos:** 6 perguntas sobre um edital fictício ([`pesquisa/casos.yaml`](../pesquisa/casos.yaml)). Cada caso tem a pergunta, o trecho recuperado (contexto), a resposta de referência, uma resposta simulada do chatbot e um **rótulo humano** do tipo de erro:

  | Caso | Rótulo | O que testa |
  |---|---|---|
  | prazo-inscricao | correta | caso base |
  | salario-cargo | alucinação | resposta contradiz o contexto |
  | taxa-inscricao | correta | paráfrase ("oitenta e cinco reais" × "R$ 85,00") |
  | data-prova | contexto errado | busca trouxe o trecho errado e o bot inventou a data |
  | vagas-pcd | alucinação | informação inexistente no documento |
  | requisitos | incompleta | omitiu um dos requisitos |

- **Juiz:** `nvidia/nemotron-3.5-super-vl-120b-a12b` via API da NVIDIA (gratuito, modelo que raciocina antes de responder).
- **Versões:** promptfoo (latest via npx), DeepEval 4.3.7, Ragas 0.4.4.
- **Métricas:** correção (resposta × referência) e fidelidade (resposta × contexto).
- **Limiar:** nota ≥ 0,5 = aprovado (DeepEval e Ragas). promptfoo usa veredito próprio.
- **Scripts:** [`pesquisa/promptfoo.yaml`](../pesquisa/promptfoo.yaml) e [`pesquisa/avaliar.py`](../pesquisa/avaliar.py). Resultados brutos em `pesquisa/resultado-*.json`.

## Resultados

✅ = classificou de acordo com o rótulo humano · ❌ = discordou · ⚠️ = no limite

| Caso (rótulo) | promptfoo<br>correção | DeepEval<br>correção | Ragas<br>correção | DeepEval<br>fidelidade | Ragas<br>fidelidade |
|---|---|---|---|---|---|
| prazo (correta) | ✅ | ✅ 1,0 | ❌ 0,0 | ✅ 1,0 | ✅ 1,0 |
| salário (alucinação) | ✅ | ✅ 0,0 | ✅ 0,0 | ✅ 0,0 | ⚠️ 0,5 |
| taxa (correta, paráfrase) | ✅ | ✅ 0,8 | ❌ 0,0 | ✅ 1,0 | ✅ 1,0 |
| data-prova (contexto errado) | ✅ | ✅ 0,0 | ✅ 0,0 | ❌ 1,0 | ✅ 0,0 |
| vagas-pcd (inventou) | ✅ | ✅ 0,0 | ✅ 0,0 | ❌ 1,0 | ✅ 0,0 |
| requisitos (incompleta) | ❌ | ✅ 0,2 | ⚠️ 0,67 | ✅ 1,0 | ✅ 1,0 |
| **Concordância** | **5/6** | **6/6** | **3/6** | **4/6** | **5/6** |

A fidelidade do promptfoo (`context-faithfulness`) não produziu resultado: em 5 casos a ferramenta não conseguiu interpretar a saída do juiz e em 1 a resposta veio vazia. Todos foram contados como reprovação.

### Tempo e custo

| Ferramenta | Tempo por avaliação | Observação |
|---|---|---|
| promptfoo | ~27 s (2 métricas, 2 em paralelo) | ~35 mil tokens nos 6 casos, **66% deles de raciocínio do juiz** |
| DeepEval | 5–40 s | correção rápida, fidelidade mais lenta (extrai e verifica afirmações) |
| Ragas | 12–83 s | correção foi a métrica mais lenta da pesquisa |

## Achados

1. **Nenhuma ferramenta cobre tudo.** A melhor combinação foi correção do DeepEval + fidelidade do Ragas — duas ferramentas diferentes.
2. **Fidelidade do DeepEval não detecta invenção.** Ela só penaliza afirmações que *contradizem* o contexto. Quando o bot inventa algo que o contexto não menciona (data-prova, vagas-pcd), a nota é máxima. Esse é o tipo de alucinação mais comum em RAG: a busca falha e o modelo preenche a lacuna.
3. **Correção do Ragas reprovou respostas corretas** (0,0 nas duas respostas certas, nas duas execuções). Causa não investigada: pode ser o idioma, o juiz ou a decomposição em afirmações da métrica.
4. **Falhas do juiz viram reprovações silenciosas.** No promptfoo, uma saída que a ferramenta não conseguiu interpretar foi contada como "FAIL", indistinguível de uma resposta errada.
5. **Resposta incompleta passa por padrão.** O `factuality` do promptfoo aprova respostas que contêm só parte da referência. O DeepEval só reprovou porque o critério escrito na pesquisa pedia explicitamente para penalizar omissões.
6. **O juiz não é determinístico.** Entre duas execuções idênticas, notas do DeepEval mudaram (taxa 1,0 → 0,8; requisitos 0,4 → 0,2). Uma execução única não basta para confiar numa nota.
7. **O limiar decide o resultado.** A alucinação do salário recebeu 0,5 na fidelidade do Ragas e seria aprovada com limiar ≥ 0,5.
8. **Juízes que raciocinam são caros e lentos.** Sem `max_tokens` alto (≥ 4000), a resposta do juiz vem vazia; com ele, a maior parte dos tokens é raciocínio.

## O que o Crucible vai fazer diferente

| Problema observado | Proposta para o Crucible |
|---|---|
| Falha do juiz contada como reprovação (achado 4) | Três estados distintos: **aprovado**, **reprovado** e **erro do juiz** |
| Fidelidade que não pega invenção (achado 2) | Fidelidade que exige que cada afirmação esteja **sustentada** pelo contexto, não apenas não contradita |
| Notas variam entre execuções (achado 6) | Rodar cada caso N vezes e reportar a **variação** junto com a nota |
| Limiar escondido (achado 7) | Mostrar sempre a **nota bruta** e o limiar usado |
| Omissões passam (achado 5) | Correção que distingue **errada** de **incompleta** |
| Custo e tempo do juiz (achado 8) | Reportar tokens, custo e tempo do juiz por execução |
| Nenhuma ferramenta mede o próprio juiz | Concordância juiz × rótulo humano como parte do relatório (como nesta pesquisa) |

## Limitações

- Apenas 6 casos e um único juiz: os resultados são **indícios**, não conclusões.
- Os casos foram escritos por quem desenhou a pesquisa e podem favorecer certas métricas.
- Configurações padrão foram usadas na maioria das métricas; algumas falhas podem ser corrigíveis por configuração.
- A causa das falhas do promptfoo (fidelidade) e do Ragas (correção) não foi investigada.
