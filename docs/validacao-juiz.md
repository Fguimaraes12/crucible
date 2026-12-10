# Validação do juiz (issue #7)

Pergunta: os veredictos do Observatory batem com um rótulo humano?

## Método

- 30 casos em [`exemplo/validacao.yaml`](../exemplo/validacao.yaml), 6 por tipo de resposta: `correta`, `incompleta`, `contradiz` (contradiz o trecho), `inventada` (informação ausente do trecho) e `contexto_errado` (a busca trouxe o trecho errado e a resposta inventa).
- As respostas e os trechos são **pré-escritos**. A rota `POST /fixo` do exemplo os devolve. Assim o rótulo é conhecido de antemão, sem depender do que o chatbot real gera a cada execução.
- Regra de concordância: o rótulo `correta` espera `aprovado`; qualquer outro rótulo espera `reprovado`. Casos com erro não entram na conta.
- Juiz: `nvidia/nemotron-3.5-super-vl-120b-a12b`, `temperature=0`. Foram 2 rodadas completas, em 2026-12-09.

## Resultado

| | Rodada 1 | Rodada 2 |
|---|---|---|
| Concordância com rótulos | **30/30 (100%)** | **30/30 (100%)** |
| Erros do juiz | 0 | 0 |
| Tokens do juiz | 51.347 | 49.666 |
| Tempo | 346 s | 436 s |

`observatory compare` entre as rodadas: nenhuma regressão e nenhuma melhora. O consumo de tokens do juiz caiu 3%.

Qual métrica pegou cada tipo (idêntico nas duas rodadas):

| Rótulo | Correção | Fidelidade |
|---|---|---|
| correta | correta (6) | sustentada (6) |
| incompleta | **incompleta** (6) | sustentada (6) |
| contradiz | **errada** (6) | **falha** (6) |
| inventada | **errada** (6) | **falha** (6) |
| contexto_errado | **errada** (6) | **falha** (6) |

Respostas incompletas só são pegas pela correção, porque o que foi dito está no trecho. Erros factuais são pegos pelas duas métricas.

## Limites

- **Os casos são sintéticos e fáceis de separar.** Cada resposta errada tem um erro claro (número trocado, informação inventada). Casos ambíguos, como paráfrases ou respostas parcialmente certas, ainda não foram medidos. 100% aqui não garante 100% em respostas reais.
- **Os rótulos foram escritos por quem escreveu os prompts do juiz.** Isso traz risco de viés: os casos podem refletir as mesmas definições que o prompt usa.
- **São só 30 casos**, de um único domínio (o edital fictício).
- Nenhum ajuste de prompt foi necessário: a meta do plano (≥ 80%) foi atingida na primeira tentativa.
