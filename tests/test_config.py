import pytest

from observatory_rag.config import ErroConfig, carregar

YAML = """
alvo:
  url: http://localhost:8000/chat
  corpo: {{message: "{{{{pergunta}}}}"}}
  resposta: answer
  contexto: sources
juiz:
  modelo: nvidia/nemotron-3.5-super-vl-120b-a12b
  url: https://integrate.api.nvidia.com/v1
  chave_env: NVIDIA_API_KEY
casos:
  - id: salario-cargo
    pergunta: Qual o salário?
    referencia: R$ 4.500,00
    contem: ["4.500"]
  - id: {segundo_id}
    pergunta: Quando é a prova?
    referencia: 26 de abril
"""


@pytest.fixture
def yaml_valido(tmp_path):
    p = tmp_path / "casos.yaml"
    p.write_text(YAML.format(segundo_id="data-prova"), encoding="utf-8")
    return p


@pytest.fixture
def yaml_ids_duplicados(tmp_path):
    p = tmp_path / "casos.yaml"
    p.write_text(YAML.format(segundo_id="salario-cargo"), encoding="utf-8")
    return p


def test_carrega_yaml_valido(yaml_valido, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "x")
    cfg = carregar(yaml_valido)
    assert cfg.casos[0].id == "salario-cargo" and cfg.casos[0].contem == ["4.500"]
    assert cfg.alvo.corpo == {"message": "{{pergunta}}"} and cfg.juiz.max_tokens == 4000


def test_ids_duplicados(yaml_ids_duplicados, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "x")
    with pytest.raises(ErroConfig, match="duplicado"):
        carregar(yaml_ids_duplicados)


def test_chave_do_juiz_ausente(yaml_valido, monkeypatch):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    with pytest.raises(ErroConfig, match="NVIDIA_API_KEY"):
        carregar(yaml_valido)


def test_campo_faltando(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("casos: []", encoding="utf-8")
    with pytest.raises(ErroConfig, match="alvo"):
        carregar(p)


def yaml_com_cabecalho(tmp_path, valor):
    p = tmp_path / "casos.yaml"
    texto = YAML.format(segundo_id="data-prova").replace(
        "  contexto: sources\n", f'  contexto: sources\n  cabecalhos: {{Authorization: "{valor}"}}\n')
    p.write_text(texto, encoding="utf-8")
    return p


def test_cabecalho_le_variavel_de_ambiente(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "x")
    monkeypatch.setenv("CHAVE_DO_APP", "segredo")
    cfg = carregar(yaml_com_cabecalho(tmp_path, "Bearer ${CHAVE_DO_APP}"))
    assert cfg.alvo.cabecalhos == {"Authorization": "Bearer segredo"}


def test_cabecalho_com_variavel_ausente_da_erro(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "x")
    monkeypatch.delenv("CHAVE_DO_APP", raising=False)
    with pytest.raises(ErroConfig, match="CHAVE_DO_APP"):
        carregar(yaml_com_cabecalho(tmp_path, "Bearer ${CHAVE_DO_APP}"))


def test_pensamento_com_regex_invalida_da_erro(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "x")
    p = tmp_path / "casos.yaml"
    p.write_text(YAML.format(segundo_id="data-prova").replace("  contexto: sources\n", '  contexto: sources\n  pensamento: "<think>(.*"\n'),
                 encoding="utf-8")
    with pytest.raises(ErroConfig, match="pensamento"):
        carregar(p)
