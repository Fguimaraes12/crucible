"""Linha de comando: crucible run | compare."""
import argparse
import sys
from functools import partial
from pathlib import Path

import httpx

from crucible import alvo
from crucible.config import ErroConfig, carregar
from crucible.execucao import executar, hash_arquivo, salvar
from crucible.juiz import Juiz
from crucible.relatorio import formatar_execucao

PASTA_EXECUCOES = Path(".crucible/execucoes")


def _run(args) -> int:
    try:
        cfg = carregar(args.casos)
    except ErroConfig as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    with httpx.Client() as cliente:
        ex = executar(cfg, partial(alvo.chamar, cfg.alvo, cliente=cliente), hash_arquivo(args.casos), Juiz(cfg.juiz))
    caminho = salvar(ex, args.saida)
    print(formatar_execucao(ex))
    print(f"execução salva em {caminho}")
    return 0


def main(argv: list[str] | None = None) -> int:
    for fluxo in (sys.stdout, sys.stderr):  # console do Windows pode não ser UTF-8
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="crucible", description="Avaliação de chatbots com RAG")
    sub = parser.add_subparsers(dest="comando", required=True)
    run = sub.add_parser("run", help="executa os casos contra o chatbot")
    run.add_argument("casos", type=Path)
    run.add_argument("--saida", type=Path, default=PASTA_EXECUCOES)
    run.set_defaults(func=_run)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
