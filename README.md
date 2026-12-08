# 🔥 Crucible

**Avaliação de chatbots com RAG: descubra se o seu bot acerta, alucina ou piorou, antes que o usuário descubra.**

> ⚠️ **Status: em planejamento.** Nada abaixo está implementado ainda. Este README descreve o que o Crucible vai ser; o progresso está nas [issues](../../issues) e nos [marcos](../../milestones).

---

## O problema

Você construiu um chatbot com RAG (ele responde perguntas buscando em documentos). Funciona bem nas três perguntas que você testou. Aí você:

- troca o modelo por um mais barato,
- muda o prompt,
- ajusta como os documentos são quebrados em trechos...

**...e não sabe se ficou melhor ou pior.** O bot pode estar inventando respostas (alucinando), citando o trecho errado ou errando perguntas que antes acertava, e ninguém percebe até um usuário reclamar.

Testar "no olho" não escala. Testes tradicionais não funcionam, porque o LLM nunca responde exatamente igual duas vezes.

## A ideia

O nome vem do **cadinho** (*crucible*): o recipiente onde o metal é testado no fogo. Aqui, quem vai para o fogo é o seu chatbot.

O Crucible funciona como um **gabarito automático**:

1. Você escreve uma lista de perguntas com as respostas esperadas.
2. O Crucible chama a API do seu chatbot com cada pergunta.
3. Compara cada resposta com o esperado, usando regras simples ou **outro LLM como juiz**.
4. Mostra o placar e, principalmente, **o que mudou desde a última versão**.

```
                ┌──────────────┐   pergunta    ┌──────────────────┐
perguntas.yaml ─▶│   Crucible   │──────────────▶│ seu chatbot (API)│
                │              │◀──────────────│                  │
                └──────┬───────┘   resposta    └──────────────────┘
                       │
                       ▼
              juiz (regra ou LLM)
                       │
                       ▼
          relatório: acertos, alucinações,
          custo, tempo, comparação com a versão anterior
```

## Como deve ficar o uso (planejado)

Um arquivo de perguntas:

```yaml
app: http://localhost:8000/chat

perguntas:
  - pergunta: "Qual o prazo de inscrição?"
    esperado: "15 de março"
  - pergunta: "Qual o salário do cargo?"
    esperado: "R$ 4.500"
```

Um comando:

```bash
crucible run perguntas.yaml
```

E o resultado:

```
✅ Qual o prazo de inscrição?   "Até 15 de março"      correto
❌ Qual o salário do cargo?     "R$ 5.000"             alucinou (o documento diz R$ 4.500)

Placar: 1/2 (50%)  ·  custo: $0.004  ·  tempo médio: 1.2s
Comparado à versão anterior: −1 acerto ⚠️
```

> A sintaxe exata será definida na fase de design e pode mudar.

## O que o Crucible vai medir

| Métrica | Pergunta que ela responde |
|---|---|
| **Correção** | A resposta bate com a esperada? |
| **Fidelidade** | A resposta está sustentada pelo documento, ou foi inventada? |
| **Custo** | Quanto cada execução gastou em tokens? |
| **Tempo** | Quanto o bot demorou para responder? |
| **Regressão** | Alguma pergunta que antes acertava agora erra? |

Diferencial planejado: **medir o próprio juiz**. Um LLM julgando outro LLM também erra; o Crucible vai documentar o quanto o juiz concorda com avaliações humanas, em vez de confiar nele cegamente.

## Escopo da primeira versão

**Entra:**
- Chatbots e apps de RAG acessíveis por uma rota HTTP
- Comparação exata e LLM como juiz
- Relatório e comparação entre duas execuções

**Fica de fora (por enquanto):**
- Agentes com várias etapas
- Interface web / dashboard
- Testes pela tela (automação de navegador)

## Roteiro

| Marco | Fases |
|---|---|
| **Antes do código** | Pesquisar ferramentas existentes · Design · Plano |
| **Código** | Chatbot RAG de teste · MVP do avaliador · Juiz com LLM · Medir o juiz · Relatório e comparação |
| **Depois do código** | Testar com usuários reais · Documentar e publicar |

Cada fase é uma issue com critério de "pronto". Acompanhe em [Issues](../../issues).

## Ferramentas parecidas

O Crucible não nasce do zero: a primeira fase é estudar [promptfoo](https://github.com/promptfoo/promptfoo), [DeepEval](https://github.com/confident-ai/deepeval) e [Ragas](https://github.com/explodinggradients/ragas), aprender com elas e focar no que deixam a desejar.
