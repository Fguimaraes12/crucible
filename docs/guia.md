# Como usar o Observatory no seu chatbot

Passo a passo para avaliar um chatbot com RAG que **não é** o exemplo do repositório. Leva uns 15 minutos para os primeiros casos.

## 1. O que o seu chatbot precisa ter

- Uma rota **HTTP POST que recebe JSON e devolve JSON**, rodando onde o Observatory alcança (ex.: `http://localhost:8000/...`).
- A resposta em texto num campo do JSON.
- **Opcional, mas recomendado:** os trechos recuperados pela busca num campo da resposta, como **lista de textos** (ou um texto só). Sem eles, o Observatory avalia apenas a correção, e a fidelidade aparece como "— não avaliada".

**Ainda não suportado na v0.2** (se te bloquear, registre no feedback):

- GET, streaming e conversas com várias mensagens;
- índices numéricos no caminho dos campos (`data.items.0.text`). Use chaves de objeto (`data.reply`) e, para listas de objetos, `lista[].campo`.

## 2. Mapeie a API no `alvo`

Exemplo: o seu chatbot recebe

```json
{ "query": "Qual o prazo?", "session_id": "teste", "options": { "lang": "pt" } }
```

e devolve

```json
{ "data": { "reply": "O prazo é ...", "chunks": ["trecho 1", "trecho 2"] }, "latency_ms": 900 }
```

O `alvo` fica assim:

```yaml
alvo:
  url: http://localhost:8000/api/ask
  corpo:                          # o JSON enviado; {{pergunta}} é trocado pela pergunta de cada caso
    query: "{{pergunta}}"
    session_id: teste             # campos fixos vão como estão
    options: { lang: pt }
  resposta: data.reply            # caminho até o texto da resposta
  contexto: data.chunks           # caminho até os trechos (apague a linha se não houver)
  timeout: 60                     # segundos por pergunta
```

**Chatbot que guarda histórico de conversa** (ex.: AnythingLLM): sem isolamento, cada pergunta "lembra" das anteriores, e o histórico pode esconder falhas da busca. Use `{{id_execucao}}`, um id novo a cada `observatory run`, no campo de sessão da API. Combinado com a pergunta, cada caso ganha a sua sessão:

```yaml
  corpo: { message: "{{pergunta}}", sessionId: "{{id_execucao}} {{pergunta}}" }
```

**Modelos de raciocínio** (Nemotron, DeepSeek-R1, Qwen etc.): o bloco `<think>...</think>` é tirado da resposta antes de avaliar. A correção, a fidelidade e o `contem`/`nao_contem` olham só a resposta final; o raciocínio fica no relatório, num bloco à parte. Se o seu modelo usa outra marcação, troque a expressão regular; `null` desliga:

```yaml
  pensamento: "<reasoning>.*?</reasoning>"
```

**Trechos como lista de objetos** (ex.: `"sources": [{"text": "...", "score": 0.8}]`): use `lista[].campo` para pegar o campo de cada item:

```yaml
  contexto: sources[].text
```

**API com autenticação:** use `cabecalhos`. Escreva `${NOME}` para ler o valor de uma variável de ambiente, assim a chave não fica no arquivo (se a variável não existir, o Observatory avisa antes de começar):

```yaml
  cabecalhos:
    Authorization: "Bearer ${MINHA_CHAVE}"
```

## 3. Escolha o juiz

O padrão é a API gratuita da NVIDIA (chave em [build.nvidia.com](https://build.nvidia.com)):

```yaml
juiz:
  modelo: nvidia/nemotron-3.5-super-vl-120b-a12b
  url: https://integrate.api.nvidia.com/v1
  chave_env: NVIDIA_API_KEY       # NOME da variável de ambiente, nunca a chave em si
```

Funciona qualquer API compatível com OpenAI (OpenAI, Groq, Ollama local em `http://localhost:11434/v1` etc.). Ressalva: os prompts foram validados só com o modelo acima ([validação](validacao-juiz.md)). Com outro juiz, rode também o `exemplo/validacao.yaml` para conferir.

Se a chave, a URL ou o modelo estiverem errados, a execução para no primeiro caso com uma mensagem de erro, em vez de rodar tudo.

## 4. Escreva os casos

```yaml
casos:
  - id: prazo-inscricao                     # único; é por ele que o compare casa as execuções
    pergunta: Até quando posso me inscrever?
    referencia: Até 15 de março de 2026.    # a resposta certa, curta e completa
    contem: ["15 de março"]                 # opcional: textos que TÊM de aparecer (sem diferenciar maiúsculas)
    nao_contem: ["R$ 58"]                   # opcional: textos que NÃO podem aparecer (ex.: um valor errado conhecido)
    rotulo: correta                         # opcional: sua opinião sobre a resposta atual (ver §6)
```

Dicas:

- **Comece com 10 a 20 perguntas reais**, que usuários fazem ou fariam.
- Inclua perguntas **sem resposta na base**, com a `referencia` dizendo isso (ex.: "A base não informa."). Elas pegam chatbots que inventam.
- A `referencia` define o que é "completo": se ela tem dois itens e a resposta traz um, o caso sai como `incompleta`.
- Use `contem` para valores exatos (datas, preços, códigos) e `nao_contem` para o que nunca deve aparecer: marcações internas, um valor errado conhecido, "como modelo de linguagem". Os dois são determinísticos e não gastam juiz.

## 5. Rode e leia o resultado

```bash
uv run observatory run casos.yaml
```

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

- **aprovado:** correção `correta`, todas as afirmações sustentadas pelos trechos e nada faltando no `contem`.
- **reprovado:** qualquer uma das três falhou. O motivo aparece em "motivos das reprovações".
- **erro_app / erro_juiz:** a chamada falhou (app fora do ar, campo ausente, juiz fora do formato). **Erros não contam como reprovação.** A mensagem diz o que houve.

Cada execução fica salva em `.observatory/execucoes/` (ou na pasta de `--saida`) em dois arquivos de mesmo nome:

- **`<data>.html`:** o relatório para ler. Abra no navegador: reprovados e erros primeiro, com o motivo, a resposta (com o texto proibido destacado), o veredito do juiz por afirmação e os trechos recuperados.
- **`<data>.json`:** os dados completos, usados pelo `observatory compare`.

 Conte com uns 10 s e uns 1.500 tokens do juiz por caso. Ctrl+C interrompe e salva o que já foi avaliado.

## 6. Compare versões

Mudou o prompt, o chunking ou o modelo do seu chatbot? Rode de novo e compare:

```bash
uv run observatory compare .observatory/execucoes/<antes>.json .observatory/execucoes/<depois>.json
```

```
regressões (aprovado → reprovado): prazo-inscricao
melhoras   (reprovado → aprovado): taxa-inscricao
mudanças nos critérios:
  prazo-inscricao: correção correta → incompleta · contem ✅ → ❌
  data-prova: correção errada → correta · nao_contem ✅ → ❌
aprovados 4/6 → 4/6 · tokens do juiz −3%
```

"Mudanças nos critérios" mostra o que mudou em cada verificação, inclusive quando o caso continua reprovado (ex.: a correção melhorou, mas outro critério ainda falha). O juiz também varia um pouco entre execuções. Antes de confiar numa regressão isolada, rode de novo.

**Rótulos:** se você preencher `rotulo` (`correta` ou qualquer outro valor para "errada"), o relatório mostra quanto o juiz concorda com você e quais casos divergem. É o jeito de saber se o juiz merece confiança **no seu domínio**.

## 7. Deu problema ou tem opinião?

Abra uma issue com o modelo **"Feedback de teste"**. Ele pergunta exatamente o que precisamos saber.
