from crucible.cli import main
from crucible.execucao import Execucao, salvar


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
