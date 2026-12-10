# Observatory: visão geral

O que é o projeto, como funciona, por que foi feito assim e com o quê.

## O que é

O Observatory é uma ferramenta de linha de comando que **testa chatbots com RAG**. Você escreve perguntas com a resposta certa de cada uma; o Observatory faz as perguntas ao chatbot pela API dele, um LLM juiz avalia cada resposta, e o resultado diz quais casos passaram, quais falharam e por quê.

Ele responde a duas perguntas:

1. **O chatbot responde certo?** A resposta bate com a referência?
2. **O chatbot inventa?** Cada afirmação da resposta está nos trechos que ele mesmo recuperou?

E uma terceira, ao longo do tempo: **a minha última mudança melhorou ou piorou?** (`observatory compare`).

## Fluxo

```
casos.yaml ──▶ observatory run ──HTTP──▶ chatbot
                    │                       │
                    │◀── resposta + trechos ┘
                    ▼
          1. tira o raciocínio <think>
          2. contem / nao_contem      (regra fixa, sem juiz)
          3. correção                 (juiz)
          4. fidelidade               (juiz, só se houver trechos)
          5. estado do caso
                    ▼
     .observatory/execucoes/<data>.json  ──▶ observatory compare
     .observatory/execucoes/<data>.html  ──▶ abrir no navegador
```

| Passo | O que acontece | Módulo |
|---|---|---|
| 1. Ler os casos | Lê e valida o `casos.yaml`: o chatbot (`alvo`), o juiz e os casos. Erros de configuração param antes de qualquer chamada | `config` |
| 2. Chamar o chatbot | Monta o corpo com `{{pergunta}}` (e `{{id_execucao}}`), faz o POST e extrai a resposta e os trechos pelos caminhos configurados (ex.: `sources[].text`) | `alvo` |
| 3. Separar o raciocínio | Tira blocos `<think>...</think>` da resposta e guarda à parte | `alvo` |
| 4. Verificações fixas | `contem`: textos que precisam aparecer. `nao_contem`: textos que não podem aparecer | `metricas` |
| 5. Correção | O juiz compara a resposta com a referência: `correta`, `incompleta` ou `errada`, com justificativa | `metricas` + `juiz` |
| 6. Fidelidade | O juiz quebra a resposta em afirmações e classifica cada uma contra os trechos: `sustentada`, `nao_sustentada` ou `contradita` | `metricas` + `juiz` |
| 7. Estado | Decide o estado do caso (regra abaixo) e soma tokens e tempo | `execucao` |
| 8. Salvar | Grava a execução em JSON e gera o relatório HTML com o mesmo nome | `execucao` + `html` |
| 9. Mostrar | Tabela no terminal, motivos das reprovações e concordância com rótulos humanos | `relatorio` |

### Quando um caso é aprovado

Um caso é **aprovado** quando tudo isto vale ao mesmo tempo:

- todos os textos de `contem` aparecem e nenhum de `nao_contem` aparece;
- a correção é `correta`;
- todas as afirmações são `sustentada` (ou o chatbot não devolve trechos, e a fidelidade não é avaliada).

Senão, é **reprovado**. Se o chatbot falhou (fora do ar, resposta em formato inesperado), o caso é **erro do app**; se o juiz falhou, **erro do juiz**. Erros não contam como reprovação.

### Comparar execuções

`observatory compare anterior.json atual.json` lista as regressões (passava, agora falha), as melhoras, os erros novos e, por caso, qual critério mudou (ex.: `fidelidade ✅ → ❌`). Avisa se o arquivo de casos ou o modelo do juiz mudaram entre as duas, porque aí a comparação não é justa.

## Decisões e por quê

### Como avaliar

| Decisão | Por quê |
|---|---|
| **Categorias em vez de nota de 0 a 1** | Na pesquisa, uma alucinação recebeu 0,5 no Ragas e passaria com limiar ≥ 0,5. Com nota, quem decide é um limiar escondido. Categorias com justificativa dizem o que está errado |
| **Correção separa `incompleta` de `errada`** | São problemas diferentes: faltar informação pede outro ajuste do que dar informação errada. Na pesquisa, o promptfoo aprovava respostas incompletas |
| **Fidelidade por afirmação, e "não sustentada" reprova** | A alucinação mais comum em RAG é a busca falhar e o modelo preencher a lacuna. A fidelidade do DeepEval só pegava contradições e dava nota máxima a uma informação inventada. Aqui, o que o trecho não diz reprova |
| **Correção e fidelidade são métricas separadas** | Cada uma pega um erro que a outra não pega: uma resposta incompleta é fiel aos trechos (só a correção pega); uma resposta pode estar certa por sorte sem base no trecho (só a fidelidade pega) |
| **`contem` e `nao_contem` sem juiz** | Para valores exatos (datas, preços) e textos proibidos, uma regra fixa é grátis, instantânea e nunca muda de opinião. O juiz fica para o que exige interpretação |
| **Raciocínio `<think>` sai antes de avaliar** | Modelos que raciocinam (Nemotron, DeepSeek-R1, Qwen) mandam o raciocínio junto na API. Avaliar esse texto julgava algo que o usuário não deveria ler e gerava afirmações falsas na fidelidade. Ele fica guardado no relatório como "não avaliado" |

### Confiar no juiz

| Decisão | Por quê |
|---|---|
| **Validar o juiz contra rótulos humanos antes de usar** | Um LLM avaliando outro também erra. 30 respostas com rótulo conhecido, 6 de cada tipo de erro: 30/30 de concordância em 2 rodadas ([validação](validacao-juiz.md)) |
| **Concordância juiz × humano no relatório** | Todo caso com `rotulo` vira uma checagem do juiz a cada execução, não só uma vez |
| **`temperature` 0, saída em JSON validada e 1 nova tentativa** | Reduz variação. A saída é validada com Pydantic; se vier fora do formato, tenta de novo uma vez. Se falhar de novo, é erro do juiz, não um veredito inventado |
| **Juiz por API compatível com OpenAI, padrão NVIDIA gratuita** | Qualquer provedor serve (OpenAI, NVIDIA, um modelo local). O padrão gratuito deixa qualquer pessoa testar sem custo |
| **`max_tokens` 4000** | O juiz padrão raciocina antes de responder; com limite baixo, o raciocínio consumia tudo e a resposta vinha vazia |

### Erros e confiabilidade

| Decisão | Por quê |
|---|---|
| **Quatro estados: aprovado, reprovado, erro do app, erro do juiz** | Na pesquisa, o promptfoo contava uma falha do juiz como "FAIL", igual a uma resposta errada. Misturar os dois faz o placar mentir |
| **Chave, URL ou modelo do juiz errados param tudo no 1º caso** | Sem isso, 30 casos geravam 30 erros iguais. Parar cedo, com a mensagem certa, economiza tempo |
| **Um caso que falha não derruba a execução** | Qualquer exceção num caso vira erro daquele caso, e os outros seguem |
| **Ctrl+C preserva o que já rodou** | Uma execução longa interrompida salva os casos concluídos e marca a execução como interrompida |

### Integração com o chatbot

| Decisão | Por quê |
|---|---|
| **Caixa-preta: só a API HTTP** | Funciona com qualquer chatbot, em qualquer linguagem, sem SDK nem mudança no código dele. Testa o que o usuário de fato recebe |
| **Configuração em YAML, com caminhos para os campos** | Cada API devolve um JSON diferente. `resposta: textResponse` e `contexto: sources[].text` adaptam sem escrever código |
| **Chaves só em variáveis de ambiente (`${VAR}`)** | O `casos.yaml` vai para o git; a chave não pode ir junto |
| **`{{id_execucao}}` no corpo** | Chatbots que guardam histórico "lembravam" de execuções anteriores, e isso escondeu falhas de busca no teste com o AnythingLLM. Um id novo por execução isola cada uma |

### Resultado e reprodutibilidade

| Decisão | Por quê |
|---|---|
| **Cada execução salva em JSON, com hash dos casos e modelo do juiz** | Permite comparar versões e saber se a comparação é justa |
| **Relatório HTML de molde fixo** | O visual fica num arquivo só (`relatorio.html`); cada execução só insere os dados. Um arquivo, abre offline, dá para mandar para alguém |
| **Texto do chatbot nunca vira HTML** | A resposta do chatbot é dado externo. A página monta tudo com `textContent` e escapa `<` nos dados, então uma resposta com `<script>` não executa nada |

### Projeto e entrega

| Decisão | Por quê |
|---|---|
| **Pesquisar as ferramentas existentes antes de construir** | promptfoo, DeepEval e Ragas foram testados com os mesmos casos e o mesmo juiz. As falhas delas viraram os requisitos deste projeto ([pesquisa](pesquisa.md)) |
| **Testar contra um RAG real de terceiros (AnythingLLM)** | O chatbot de exemplo foi feito sob medida. O AnythingLLM revelou o que faltava: autenticação, trechos como objetos, histórico de chat e o vazamento do `<think>` |
| **Testes antes do código (TDD)** | Cada comportamento tem um teste que falhou antes de existir. São 69 testes, que rodam sem internet e sem chave (juiz e chatbot falsos) |
| **CI no Linux e no Windows** | O desenvolvimento é no Windows; a maioria dos usuários está em Linux ou Mac. Diferenças de caminho e codificação aparecem cedo |
| **Release automática por tag, distribuição só pelo GitHub** | Uma tag `v*` testa, confere a versão, gera o pacote e cria a release. Instalação: `uv tool install git+https://github.com/Fguimaraes12/observatory` |
| **Casos rodam um por vez** | Mais simples e respeita o limite de requisições da API gratuita do juiz. O custo: muitos casos demoram (ver limites) |

## O que foi usado

| Parte | Tecnologia | Para quê |
|---|---|---|
| Linguagem | **Python 3.12** | |
| Pacotes e ambiente | **uv** + **hatchling** | Instalar, rodar, gerar o pacote |
| Validação de dados | **Pydantic** | `casos.yaml`, saída do juiz e execuções salvas |
| Chamadas HTTP ao chatbot | **httpx** | |
| Chamadas ao juiz | **SDK `openai`** | Funciona com qualquer API compatível com OpenAI |
| Configuração | **PyYAML** | |
| Juiz padrão | **NVIDIA API** · `nemotron-3.5-super-vl-120b-a12b` | Gratuito |
| Relatório | **HTML + CSS + JavaScript puro**, sem biblioteca | Um arquivo, offline, tema claro e escuro |
| Testes | **pytest** | 69 testes |
| CI/CD | **GitHub Actions** | Testes em todo push/PR; release por tag |
| Chatbot de exemplo | **FastAPI** + **uvicorn** + **NumPy** | RAG mínimo: embeddings da NVIDIA, busca por similaridade de cosseno, sobre um edital fictício |
| Teste com RAG real | **AnythingLLM** + **Qdrant**, em **Docker** | Validar a ferramenta num chatbot que não foi feito para ela |

## Limites conhecidos

- **Casos rodam em sequência:** centenas de casos levam muito tempo.
- **O juiz foi validado em 30 casos sintéticos** de um único domínio, com erros claros. Casos ambíguos ainda não foram medidos, e o juiz já classificou de jeitos diferentes duas recusas idênticas.
- **A variação do juiz não é medida:** cada caso roda uma vez.
- **As chaves do `casos.yaml`, a saída e a documentação detalhada estão em português.**
- **Ainda não foi usado por ninguém de fora** ([#9](https://github.com/Fguimaraes12/observatory/issues/9)).
