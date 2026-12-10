from observatory_rag import cli
from observatory_rag.cli import main
from observatory_rag.juiz import ErroJuizFatal
from observatory_rag.execucao import Execucao, salvar


def test_cli_compare(tmp_path, capsys):
    ex = Execucao(versao="0.1.0", data="2026-12-09T15:30:00", hash_casos="abc", modelo_juiz="m", casos=[])
    p = salvar(ex, tmp_path)
    assert main(["compare", str(p), str(p)]) == 0
    assert "regressões" in capsys.readouterr().out


def test_cli_compare_arquivo_inexistente(tmp_path, capsys):
    assert main(["compare", str(tmp_path / "a.json"), str(tmp_path / "b.json")]) == 2
    assert "a.json" in capsys.readouterr().err


def test_cli_config_invalida(tmp_path, capsys):
    p = tmp_path / "c.yaml"
    p.write_text("casos: []", encoding="utf-8")
    assert main(["run", str(p)]) == 2
    assert "alvo" in capsys.readouterr().err


def test_cli_erro_fatal_do_juiz_sai_com_2(tmp_path, capsys, monkeypatch):
    p = tmp_path / "c.yaml"
    p.write_text("""
alvo: {url: "http://app", corpo: {}, resposta: answer}
juiz: {modelo: m, url: "http://juiz", chave_env: PATH}
casos: [{id: a, pergunta: p, referencia: r}]
""", encoding="utf-8")
    def explode(*a, **kw):
        raise ErroJuizFatal("HTTP 401: chave inválida")
    monkeypatch.setattr(cli, "executar", explode)
    assert main(["run", str(p)]) == 2
    assert "401" in capsys.readouterr().err
