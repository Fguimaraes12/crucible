from crucible.cli import main


def test_cli_config_invalida(tmp_path, capsys):
    p = tmp_path / "c.yaml"
    p.write_text("casos: []", encoding="utf-8")
    assert main(["run", str(p)]) == 2
    assert "alvo" in capsys.readouterr().err
