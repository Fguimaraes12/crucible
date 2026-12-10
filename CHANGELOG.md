# Mudanças

## 0.3.0 — 2026-12-10

### Mudou

- **Novo nome: Observatory** (antes Crucible). Comando `observatory`, pacote `observatory-rag`, `import observatory_rag`, execuções em `.observatory/`. O repositório agora é [github.com/Fguimaraes12/observatory](https://github.com/Fguimaraes12/observatory); o endereço antigo redireciona.

### Novo

- **CI:** os testes rodam a cada push no `main` e em todo PR, no Linux e no Windows.
- **Release automática:** ao enviar uma tag `v*`, o GitHub testa, confere a versão, gera o pacote e cria a release com o trecho deste arquivo.

### Compatibilidade

- Execuções salvas pelas versões anteriores abrem normalmente no `observatory compare`. Para mantê-las na pasta padrão, renomeie `.crucible/` para `.observatory/`.

## 0.2.0 — 2026-12-09

Resultado de testar o Crucible contra um RAG real de terceiros (AnythingLLM), além do chatbot de exemplo.

### Novo

- **Relatório HTML** a cada `crucible run`, ao lado do `.json` e com o mesmo nome. Reprovados e erros vêm primeiro, com o motivo, a resposta, o veredito do juiz por afirmação e os trechos recuperados. O visual fica num molde fixo (`src/crucible/relatorio.html`).
- **Raciocínio do modelo separado da resposta:** blocos `<think>...</think>` (Nemotron, DeepSeek-R1, Qwen) são tirados antes de avaliar e guardados à parte. Configurável em `alvo.pensamento` (`null` desliga).
- **APIs com autenticação:** `alvo.cabecalhos`, com `${VAR}` lido do ambiente para a chave não ficar no arquivo.
- **Trechos em lista de objetos:** caminho `lista[].campo` (ex.: `contexto: sources[].text`).
- **`nao_contem`** nos casos: textos que não podem aparecer na resposta (verificação determinística, sem juiz).
- **`{{id_execucao}}`** no corpo da requisição: um id novo por execução, para isolar o histórico de chat entre execuções (ex.: `sessionId: "{{id_execucao}} {{pergunta}}"`).
- **`compare` mostra mudanças por critério** (correção, fidelidade, `contem`, `nao_contem`) mesmo quando o caso continua no mesmo estado.

### Corrigido

- Chave, URL ou modelo do juiz errados param a execução no primeiro caso, em vez de gerar um erro por caso.
- URL malformada do chatbot vira `erro_app` com mensagem, em vez de traceback.
- Contexto em formato inválido: a mensagem diz o tipo recebido (ex.: "lista de dict").
- Rodapé do relatório no terminal: `erros N/total`; coluna `app` com unidade (`s`); `compare` mostra `0%` em vez de `−0%`.
- `pydantic` declarado como dependência direta.

### Compatibilidade

- Execuções salvas pela 0.1.0 continuam abrindo no `crucible compare`. Os campos novos (`referencia`, `pensamento`, `nao_contem_presentes`, `id_execucao`) ficam vazios nelas.
- Mudança de comportamento: com o padrão de `alvo.pensamento`, blocos `<think>` não entram mais na avaliação.

## 0.1.0 — 2026-12-09

Primeira versão: `crucible run` (correção em categorias, fidelidade por afirmação, `contem`), `crucible compare`, juiz validado contra rótulos humanos (30/30 em 2 rodadas, ver [`docs/validacao-juiz.md`](docs/validacao-juiz.md)), chatbot RAG de exemplo e guia de uso.
