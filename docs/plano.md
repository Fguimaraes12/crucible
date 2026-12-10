# Crucible v1 — Plano de implementação

> Registro histórico: escrito quando o projeto se chamava **Crucible** (hoje **Observatory**). Comandos e caminhos aqui usam o nome antigo.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** CLI `crucible` que avalia um chatbot RAG via HTTP com LLM-juiz (correção em categorias, fidelidade por afirmação), salva execuções e compara duas execuções; mais um chatbot de referência para testá-lo.

**Architecture:** Pacote Python em `src/crucible/` com módulos pequenos (`config`, `alvo`, `juiz`, `metricas`, `execucao`, `relatorio`, `cli`). O juiz é qualquer API compatível com OpenAI; a saída dele é JSON validado por pydantic. O chatbot de referência fica em `exemplo/`, fora do pacote.

**Tech Stack:** Python 3.12, uv, `openai`, `pyyaml` (pydantic e httpx vêm com `openai`), pytest. Exemplo: FastAPI, uvicorn, numpy.

**Spec:** [`docs/design.md`](design.md)

## Global Constraints

- Dependências de runtime: só `openai` e `pyyaml`. CLI com `argparse`.
- Python `>=3.12`; pacote `crucible`, comando `crucible`, versão `0.1.0`.
- Juiz padrão: modelo `nvidia/nemotron-3.5-super-vl-120b-a12b`, URL `https://integrate.api.nvidia.com/v1`, chave em `NVIDIA_API_KEY`, `max_tokens: 4000`, `temperature: 0`.
- Estados de caso, exatamente: `aprovado`, `reprovado`, `erro_app`, `erro_juiz`. Erros nunca entram no placar de aprovados/reprovados.
- Correção: `correta` · `incompleta` · `errada`. Fidelidade por afirmação: `sustentada` · `nao_sustentada` · `contradita`.
- Juiz: 1 nova tentativa quando a saída está vazia ou fora do formato; depois, `erro_juiz`.
- Execuções salvas em `.crucible/execucoes/<AAAA-MM-DDTHH-MM-SS>.json`, UTF-8, `ensure_ascii=False`.
- Testes nunca chamam rede: juiz e alvo são substituídos por falsos.
- Commits terminam com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Chave do juiz ausente** (`NVIDIA_API_KEY` não definida): erro claro antes de rodar qualquer caso, não N casos com `erro_juiz`. → teste na Task 2.
2. **Juiz devolve JSON cercado de texto ou em bloco ```json** (comum em modelos que raciocinam): extrair o primeiro `{...}` e validar; só falhar se não houver JSON válido. → teste na Task 5.
3. **Resposta sem afirmações verificáveis** ("Não encontrei essa informação no edital"): fidelidade aprovada com 0/0, não erro. → teste na Task 6.
4. **Contexto do app em formato inesperado** (lista de objetos, campo ausente quando `contexto` está configurado): `erro_app` com mensagem dizendo o caminho e o tipo encontrado. → teste na Task 3.
5. **Nome de arquivo com `:` no Windows** (timestamp ISO): o nome salvo usa `-` no lugar de `:`. → teste na Task 4.

---

## Estrutura de arquivos

```
pyproject.toml
src/crucible/__init__.py      __version__
src/crucible/config.py        modelos pydantic + carregar()
src/crucible/alvo.py          chamar o chatbot e extrair resposta/contexto
src/crucible/juiz.py          cliente do LLM-juiz com saída estruturada
src/crucible/metricas.py      prompts e regras: correção, fidelidade, contem
src/crucible/execucao.py      rodar casos, estados, salvar/carregar execução
src/crucible/relatorio.py     tabela do run, concordância, compare
src/crucible/cli.py           argparse: run, compare
tests/test_*.py               um arquivo por módulo
exemplo/edital.md             documento fictício
exemplo/app.py                chatbot FastAPI (POST /chat)
exemplo/casos.yaml            casos rotulados contra o exemplo
docs/validacao-juiz.md        resultado da issue #7
```

---

## Issue #4 — Chatbot de referência

### Task 1: Chatbot RAG mínimo em `exemplo/`

**Files:**
- Create: `pyproject.toml`, `exemplo/edital.md`, `exemplo/app.py`, `tests/test_exemplo.py`

**Interfaces:**
- Produces: `POST /chat` com corpo `{"message": str}` → `{"answer": str, "sources": list[str]}`. Funções puras `dividir(texto: str) -> list[str]` e `top_k(consulta: list[float], vetores: list[list[float]], k: int) -> list[int]`.

- [ ] **Step 1: `pyproject.toml`** com `[project]` (nome `crucible`, versão `0.1.0`, `requires-python = ">=3.12"`, deps `openai`, `pyyaml`), `[project.scripts] crucible = "crucible.cli:main"`, `[project.optional-dependencies] exemplo = ["fastapi", "uvicorn", "numpy"]`, `[dependency-groups] dev = ["pytest"]`, build backend `hatchling` com pacote em `src/crucible`. Criar `src/crucible/__init__.py` com `__version__ = "0.1.0"`.
- [ ] **Step 2: `exemplo/edital.md`**: o edital fictício de Vila Aurora com as informações de `pesquisa/casos.yaml` (inscrições 2–15/03/2026, taxa R$ 85,00 até 16/03, 12 vagas de Analista Administrativo, R$ 4.500,00 por 40h, requisitos nível superior + CNH B, prova em 26/04/2026). Um parágrafo por assunto, sem informação sobre vagas PcD.
- [ ] **Step 3: Teste que falha**

```python
from exemplo.app import dividir, top_k

def test_dividir_por_paragrafo():
    assert dividir("a\n\nb\n\n\nc") == ["a", "b", "c"]

def test_top_k_ordena_por_cosseno():
    assert top_k([1.0, 0.0], [[0.0, 1.0], [1.0, 0.1], [0.7, 0.7]], k=2) == [1, 2]
```

Run: `uv run --extra exemplo pytest tests/test_exemplo.py -v` · Expected: FAIL (ImportError)

- [ ] **Step 4: Implementar `exemplo/app.py`**: `dividir` (parágrafos não vazios), `top_k` (cosseno com numpy), embeddings dos parágrafos calculados na inicialização com `nvidia/nemotron-3.5-embed-1b` via `openai.OpenAI(base_url=URL, api_key=NVIDIA_API_KEY)`; na rota, embedding da pergunta, `k=2`, e geração com o Nemotron instruído a responder **só** pelos trechos e dizer que não encontrou quando faltar informação. Criar `exemplo/__init__.py` vazio. Antes de codar o embedding, confirmar se o modelo exige `extra_body={"input_type": "passage"|"query"}`.
- [ ] **Step 5: Testes passam** — Run: `uv run --extra exemplo pytest tests/test_exemplo.py -v` · Expected: 2 passed
- [ ] **Step 6: Smoke manual** — `uv run --extra exemplo uvicorn exemplo.app:app --port 8000` e `POST /chat {"message":"Qual o salário?"}` → `answer` menciona R$ 4.500,00 e `sources` tem 2 trechos.
- [ ] **Step 7: Commit** `feat(exemplo): chatbot RAG de referência` (Closes #4)

---

## Issue #5 — MVP do avaliador

### Task 2: Configuração

**Files:** Create `src/crucible/config.py`, `tests/test_config.py`

**Interfaces:**
- Produces: `class ErroConfig(Exception)`; modelos pydantic `Alvo(url: str, corpo: dict, resposta: str, contexto: str | None = None, timeout: float = 60)`, `JuizConfig(modelo: str, url: str, chave_env: str, max_tokens: int = 4000, timeout: float = 180)`, `Caso(id: str, pergunta: str, referencia: str, contem: list[str] = [], rotulo: str | None = None)`, `Config(alvo: Alvo, juiz: JuizConfig, casos: list[Caso])`; `carregar(caminho: Path) -> Config` (lê UTF-8, valida, levanta `ErroConfig` com mensagem legível).

- [ ] **Step 1: Testes que falham** (`tmp_path` com YAML mínimo válido como fixture `yaml_valido`)

```python
def test_carrega_yaml_valido(yaml_valido, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "x")
    cfg = carregar(yaml_valido)
    assert cfg.casos[0].id == "salario-cargo" and cfg.casos[0].contem == ["4.500"]

def test_ids_duplicados(yaml_ids_duplicados, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "x")
    with pytest.raises(ErroConfig, match="duplicado"):
        carregar(yaml_ids_duplicados)

def test_chave_do_juiz_ausente(yaml_valido, monkeypatch):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    with pytest.raises(ErroConfig, match="NVIDIA_API_KEY"):
        carregar(yaml_valido)

def test_campo_faltando(tmp_path):
    p = tmp_path / "c.yaml"; p.write_text("casos: []", encoding="utf-8")
    with pytest.raises(ErroConfig, match="alvo"):
        carregar(p)
```

- [ ] **Step 2:** Run `uv run pytest tests/test_config.py -v` · Expected: FAIL
- [ ] **Step 3: Implementar** `carregar`: `yaml.safe_load` → `Config.model_validate`; converter `ValidationError` em `ErroConfig` listando os campos; checar ids únicos, `casos` não vazio e `os.environ[juiz.chave_env]` definida.
- [ ] **Step 4:** Run `uv run pytest tests/test_config.py -v` · Expected: 4 passed
- [ ] **Step 5: Commit** `feat: leitura e validação de casos.yaml`

### Task 3: Chamada ao alvo

**Files:** Create `src/crucible/alvo.py`, `tests/test_alvo.py`

**Interfaces:**
- Consumes: `config.Alvo`
- Produces: `class ErroAlvo(Exception)`; `@dataclass RespostaAlvo(texto: str, contexto: list[str] | None, segundos: float)`; `chamar(alvo: Alvo, pergunta: str, cliente: httpx.Client) -> RespostaAlvo`. Auxiliares `preencher(corpo: dict, pergunta: str) -> dict` (substitui `{{pergunta}}` em qualquer string, recursivo) e `extrair(dados: dict, caminho: str)` (caminho com pontos; levanta `KeyError`).

- [ ] **Step 1: Testes que falham** usando `httpx.MockTransport`

```python
def test_preenche_corpo_aninhado():
    assert preencher({"a": {"b": "Q: {{pergunta}}"}, "n": 1}, "oi") == {"a": {"b": "Q: oi"}, "n": 1}

def test_extrai_resposta_e_contexto(cliente_que_responde):
    r = chamar(alvo(resposta="data.answer", contexto="data.sources"),
               "x", cliente_que_responde({"data": {"answer": "ok", "sources": ["t1"]}}))
    assert (r.texto, r.contexto) == ("ok", ["t1"])

def test_http_500_vira_erro_alvo(cliente_com_status):
    with pytest.raises(ErroAlvo, match="500"):
        chamar(alvo(), "x", cliente_com_status(500))

def test_contexto_em_formato_inesperado(cliente_que_responde):
    with pytest.raises(ErroAlvo, match="sources.*lista de textos"):
        chamar(alvo(contexto="sources"), "x", cliente_que_responde({"answer": "ok", "sources": [{"t": 1}]}))

def test_contexto_configurado_mas_ausente(cliente_que_responde):
    with pytest.raises(ErroAlvo, match="sources"):
        chamar(alvo(contexto="sources"), "x", cliente_que_responde({"answer": "ok"}))
```

- [ ] **Step 2:** Run `uv run pytest tests/test_alvo.py -v` · Expected: FAIL
- [ ] **Step 3: Implementar** `chamar`: `cliente.post(url, json=preencher(...), timeout=alvo.timeout)`; status ≠ 2xx, timeout, JSON inválido, campo ausente ou contexto que não seja `str`/`list[str]` → `ErroAlvo` com a causa. Contexto `str` vira `[str]`. Medir `segundos` com `time.perf_counter`.
- [ ] **Step 4:** Run `uv run pytest tests/test_alvo.py -v` · Expected: 5 passed
- [ ] **Step 5: Commit** `feat: chamada HTTP ao chatbot avaliado`

### Task 4: Execução determinística, salvar e `crucible run`

**Files:** Create `src/crucible/execucao.py`, `src/crucible/relatorio.py`, `src/crucible/cli.py`, `src/crucible/metricas.py`, `tests/test_execucao.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `config.carregar`, `alvo.chamar`, `alvo.RespostaAlvo`, `alvo.ErroAlvo`
- Produces:
  - `metricas.verificar_contem(resposta: str, trechos: list[str]) -> list[str]` (trechos faltando, sem diferenciar maiúsculas)
  - `execucao.ResultadoCaso` (pydantic): `id, pergunta, rotulo, estado: Literal["aprovado","reprovado","erro_app","erro_juiz"], erro: str | None, resposta: str | None, contexto: list[str] | None, contem_faltando: list[str], segundos_app: float | None` (a Task 6 acrescenta os campos do juiz)
  - `execucao.Execucao` (pydantic): `versao: str, data: str, hash_casos: str, modelo_juiz: str, casos: list[ResultadoCaso]`
  - `execucao.hash_arquivo(caminho: Path) -> str` (12 primeiros caracteres do sha256)
  - `execucao.executar(cfg: Config, chamar: Callable[[str], RespostaAlvo], hash_casos: str, juiz=None) -> Execucao` (nesta task, `juiz` ainda não é usado)
  - `execucao.salvar(ex: Execucao, pasta: Path) -> Path` e `execucao.carregar_execucao(caminho: Path) -> Execucao`
  - `relatorio.formatar_execucao(ex: Execucao) -> str`
  - `cli.main(argv: list[str] | None = None) -> int`: `run <casos.yaml>` → 0; `ErroConfig` → mensagem em stderr e 2

- [ ] **Step 1: Testes que falham**

```python
def test_contem_ignora_maiusculas():
    assert verificar_contem("Salário de R$ 4.500", ["4.500", "MENSAL"]) == ["MENSAL"]

def test_estados_sem_juiz(cfg_dois_casos):
    respostas = {"p1": RespostaAlvo("tem 4.500", None, 0.1)}
    def chamar(p):
        if p not in respostas: raise ErroAlvo("HTTP 500")
        return respostas[p]
    ex = executar(cfg_dois_casos, chamar, hash_casos="abc")
    assert [c.estado for c in ex.casos] == ["aprovado", "erro_app"]
    assert ex.casos[1].erro == "HTTP 500"

def test_salvar_e_carregar_sem_dois_pontos(tmp_path, execucao_exemplo):
    caminho = salvar(execucao_exemplo, tmp_path)
    assert ":" not in caminho.name
    assert carregar_execucao(caminho) == execucao_exemplo

def test_cli_config_invalida(tmp_path, capsys):
    p = tmp_path / "c.yaml"; p.write_text("casos: []", encoding="utf-8")
    assert main(["run", str(p)]) == 2
    assert "alvo" in capsys.readouterr().err
```

- [ ] **Step 2:** Run `uv run pytest tests/test_execucao.py tests/test_cli.py -v` · Expected: FAIL
- [ ] **Step 3: Implementar**: `executar` roda os casos em sequência; estado `aprovado` se `contem_faltando` vazio, senão `reprovado`; `ErroAlvo` → `erro_app`. O `cli` calcula `hash_arquivo(caminho)` e passa para `executar`; `data` = `datetime.now().isoformat(timespec="seconds")`; nome do arquivo = `data` com `:` → `-`. `salvar` grava JSON UTF-8 com `ensure_ascii=False, indent=2`. `formatar_execucao` mostra uma linha por caso (id, estado, contem, segundos do app) e o placar `aprovados X/Y · reprovados Z/Y · erros N`, onde Y exclui os erros. O `cli run` usa `httpx.Client()` e `functools.partial(alvo.chamar, cfg.alvo, cliente=...)`, salva em `.crucible/execucoes/` e imprime o relatório.
- [ ] **Step 4:** Run `uv run pytest -v` · Expected: todos passam
- [ ] **Step 5: Smoke** com o exemplo rodando: `uv run crucible run exemplo/casos.yaml` (criar `exemplo/casos.yaml` com os 6 casos da pesquisa e `contem`) mostra o placar e cria o arquivo em `.crucible/execucoes/`. Adicionar `.crucible/` ao `.gitignore`.
- [ ] **Step 6: Commit** `feat: crucible run com verificação contem` (Closes #5)

---

## Issue #6 — Juiz com LLM

### Task 5: Cliente do juiz

**Files:** Create `src/crucible/juiz.py`, `tests/test_juiz.py`

**Interfaces:**
- Consumes: `config.JuizConfig`
- Produces: `class ErroJuiz(Exception)`; `class Juiz` com `__init__(self, cfg: JuizConfig, cliente: openai.OpenAI | None = None)`, `perguntar(self, prompt: str, esquema: type[T]) -> T` (T = `BaseModel`), contadores acumulados `tokens: int` e `segundos: float`; função `extrair_json(texto: str) -> str`.

- [ ] **Step 1: Testes que falham** (cliente falso com `.chat.completions.create` que devolve uma fila de respostas)

```python
class Saida(BaseModel):
    ok: bool

def test_extrai_json_de_bloco_markdown():
    assert extrair_json('Claro!\n```json\n{"ok": true}\n```') == '{"ok": true}'

def test_nova_tentativa_e_sucesso(cliente_falso):
    j = Juiz(cfg_juiz(), cliente_falso(["", '{"ok": true}'], tokens=10))
    assert j.perguntar("p", Saida).ok is True and j.tokens == 20

def test_duas_falhas_viram_erro_juiz(cliente_falso):
    with pytest.raises(ErroJuiz, match="formato"):
        Juiz(cfg_juiz(), cliente_falso(["nada", "ainda nada"])).perguntar("p", Saida)
```

- [ ] **Step 2:** Run `uv run pytest tests/test_juiz.py -v` · Expected: FAIL
- [ ] **Step 3: Implementar**: `create(model, messages=[{"role":"user","content":prompt}], max_tokens, temperature=0, timeout)`; `extrair_json` pega do primeiro `{` ao último `}`; validar com `esquema.model_validate_json`; vazio ou `ValidationError` → 1 nova tentativa → `ErroJuiz("saída fora do formato: ...")`; erro de API (`openai.APIError`) → `ErroJuiz` sem nova tentativa. Somar `usage.total_tokens` e o tempo de cada chamada.
- [ ] **Step 4:** Run `uv run pytest tests/test_juiz.py -v` · Expected: 3 passed
- [ ] **Step 5: Commit** `feat: cliente do LLM-juiz com saída estruturada`

### Task 6: Métricas de correção e fidelidade na execução

**Files:** Modify `src/crucible/metricas.py`, `src/crucible/execucao.py`, `src/crucible/relatorio.py`, `src/crucible/cli.py`; Create `tests/test_metricas.py`; Modify `tests/test_execucao.py`

**Interfaces:**
- Consumes: `juiz.Juiz`, `juiz.ErroJuiz`
- Produces:
  - `Correcao(categoria: Literal["correta","incompleta","errada"], justificativa: str)`
  - `Afirmacao(texto: str, veredito: Literal["sustentada","nao_sustentada","contradita"])`; `Fidelidade(afirmacoes: list[Afirmacao], justificativa: str)` com a propriedade `aprovada: bool` (todas sustentadas; lista vazia = aprovada)
  - `avaliar_correcao(juiz, pergunta: str, referencia: str, resposta: str) -> Correcao`
  - `avaliar_fidelidade(juiz, pergunta: str, resposta: str, contexto: list[str]) -> Fidelidade`
  - `ResultadoCaso` ganha `correcao: Correcao | None = None`, `fidelidade: Fidelidade | None = None`, `segundos_juiz: float = 0`, `tokens_juiz: int = 0`
  - `executar(cfg, chamar, hash_casos, juiz: Juiz)` passa a avaliar as duas métricas

- [ ] **Step 1: Testes que falham** (`JuizFalso.perguntar(prompt, esquema)` devolve o objeto pré-definido para cada `esquema`, ou levanta `ErroJuiz`)

```python
def test_fidelidade_sem_afirmacoes_e_aprovada():
    assert Fidelidade(afirmacoes=[], justificativa="resposta sem fatos").aprovada

def test_nao_sustentada_reprova():
    f = Fidelidade(afirmacoes=[Afirmacao(texto="10% PcD", veredito="nao_sustentada")], justificativa="")
    assert not f.aprovada

def test_incompleta_reprova_caso(cfg_um_caso, chamar_ok):
    juiz = JuizFalso(correcao=Correcao(categoria="incompleta", justificativa="faltou CNH"),
                     fidelidade=Fidelidade(afirmacoes=[], justificativa=""))
    assert executar(cfg_um_caso, chamar_ok, "abc", juiz).casos[0].estado == "reprovado"

def test_erro_juiz_nao_e_reprovado(cfg_um_caso, chamar_ok):
    ex = executar(cfg_um_caso, chamar_ok, "abc", JuizFalso(erro=ErroJuiz("formato")))
    assert ex.casos[0].estado == "erro_juiz" and "formato" in ex.casos[0].erro

def test_sem_contexto_fidelidade_nao_avaliada(cfg_um_caso, chamar_sem_contexto, juiz_tudo_ok):
    c = executar(cfg_um_caso, chamar_sem_contexto, "abc", juiz_tudo_ok).casos[0]
    assert c.fidelidade is None and c.estado == "aprovado"
```

- [ ] **Step 2:** Run `uv run pytest tests/test_metricas.py tests/test_execucao.py -v` · Expected: FAIL
- [ ] **Step 3: Implementar os prompts** em `metricas.py`, em português, com as definições exatas do design (§5) e pedindo **apenas** JSON no formato `{"categoria": ..., "justificativa": ...}` / `{"afirmacoes": [{"texto": ..., "veredito": ...}], "justificativa": ...}`. Na fidelidade, o prompt deve deixar explícito que uma afirmação ausente do contexto é `nao_sustentada`, mesmo que plausível.
- [ ] **Step 4: Integrar em `executar`**: `aprovado` ⇔ `correcao.categoria == "correta"` e (`fidelidade is None` ou `fidelidade.aprovada`) e `contem_faltando == []`; `ErroJuiz` → `erro_juiz` (guardando o que já foi avaliado); `segundos_juiz` e `tokens_juiz` = variação dos contadores do juiz no caso. `relatorio` mostra a categoria e as contagens `n/m sustent. (x contr., y n/sust)`, além dos tokens e do tempo totais do juiz. O `cli run` cria o `Juiz(cfg.juiz)`.
- [ ] **Step 5:** Run `uv run pytest -v` · Expected: todos passam
- [ ] **Step 6: Smoke real**: `uv run crucible run exemplo/casos.yaml` contra o exemplo, com o juiz real. Cada caso termina num dos 4 estados e a tabela mostra as categorias.
- [ ] **Step 7: Commit** `feat: correção e fidelidade com LLM-juiz` (Closes #6)

---

## Issue #7 — Confiabilidade do juiz

### Task 7: Concordância juiz × humano

**Files:** Modify `src/crucible/relatorio.py`, `exemplo/casos.yaml`; Create `tests/test_relatorio.py`, `docs/validacao-juiz.md`

**Interfaces:**
- Produces: `relatorio.concordancia(ex: Execucao) -> tuple[int, int] | None` = (acordos, casos com rótulo e sem erro); `None` se nenhum caso tiver rótulo. Rótulo `correta` → esperado `aprovado`; qualquer outro → `reprovado`.

- [ ] **Step 1: Teste que falha**

```python
def test_concordancia_ignora_sem_rotulo_e_erros():
    ex = execucao_com([("correta", "aprovado"), ("alucinacao", "aprovado"),
                       (None, "reprovado"), ("incompleta", "erro_juiz")])
    assert concordancia(ex) == (1, 2)
```

- [ ] **Step 2:** Run `uv run pytest tests/test_relatorio.py -v` · Expected: FAIL
- [ ] **Step 3: Implementar** e mostrar `concordância com rótulos X/Y (Z%)` no rodapé do `run`.
- [ ] **Step 4:** Run `uv run pytest -v` · Expected: todos passam
- [ ] **Step 5: Ampliar `exemplo/casos.yaml` para 30 casos rotulados**, cobrindo os 5 rótulos da pesquisa (`correta`, `alucinacao`, `incompleta`, `contexto_errado`, além de perguntas sem resposta no edital), com pelo menos 5 de cada.
- [ ] **Step 6: Rodar 2 vezes** contra o exemplo e registrar em `docs/validacao-juiz.md`: concordância de cada rodada, casos em desacordo (com a justificativa do juiz), taxa de `erro_juiz` e tokens/tempo. Se a concordância ficar abaixo de 80%, ajustar os prompts de `metricas.py` e repetir, registrando o antes e o depois.
- [ ] **Step 7: Commit** `feat: concordância juiz × humano e validação do juiz` (Closes #7)

---

## Issue #8 — Relatório e comparação

### Task 8: `crucible compare`

**Files:** Modify `src/crucible/relatorio.py`, `src/crucible/cli.py`, `tests/test_relatorio.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `execucao.carregar_execucao`
- Produces: `relatorio.comparar(anterior: Execucao, atual: Execucao) -> str`; `cli compare <anterior.json> <atual.json>` → 0

- [ ] **Step 1: Testes que falham**

```python
def test_regressao_melhora_e_erro_separados():
    a = execucao_com_estados({"x": "aprovado", "y": "reprovado", "z": "aprovado"})
    b = execucao_com_estados({"x": "reprovado", "y": "aprovado", "z": "erro_juiz"})
    saida = comparar(a, b)
    assert "regressões (aprovado → reprovado): x" in saida
    assert "melhoras   (reprovado → aprovado): y" in saida
    assert "erros novos: z (juiz)" in saida

def test_casos_que_so_existem_em_uma_execucao():
    saida = comparar(execucao_com_estados({"x": "aprovado"}), execucao_com_estados({"w": "aprovado"}))
    assert "removidos: x" in saida and "novos: w" in saida

def test_cli_compare(tmp_path, execucao_exemplo, capsys):
    p = salvar(execucao_exemplo, tmp_path)
    assert main(["compare", str(p), str(p)]) == 0
    assert "regressões" in capsys.readouterr().out
```

- [ ] **Step 2:** Run `uv run pytest tests/test_relatorio.py tests/test_cli.py -v` · Expected: FAIL
- [ ] **Step 3: Implementar** `comparar`: casar os casos por `id`; listar regressões, melhoras, erros novos (com o tipo `app`/`juiz`), casos novos e removidos; rodapé com `aprovados A/B → C/D` e a variação percentual de tokens do juiz. Avisar quando `hash_casos` ou `modelo_juiz` forem diferentes entre as duas execuções.
- [ ] **Step 4:** Run `uv run pytest -v` · Expected: todos passam
- [ ] **Step 5: Smoke**: mudar o prompt do exemplo (por exemplo, tirar "responda só pelos trechos"), rodar `run` de novo e conferir que o `compare` mostra as regressões.
- [ ] **Step 6: Atualizar o README**: status "v0.1 funcional", instruções reais de instalação e uso.
- [ ] **Step 7: Commit** `feat: crucible compare` (Closes #8)
