"""Linha de comando: observatory run | compare."""
import argparse
import sys
import uuid
from functools import partial
from pathlib import Path

import httpx

from observatory_rag import alvo
from observatory_rag.config import ErroConfig, carregar
from observatory_rag.html import gerar_html
from observatory_rag.execucao import carregar_execucao, executar, hash_arquivo, salvar
from observatory_rag.juiz import ErroJuizFatal, Juiz
from observatory_rag.relatorio import comparar, formatar_execucao

PASTA_EXECUCOES = Path(".observatory/execucoes")


def _run(args) -> int:
    try:
        cfg = carregar(args.casos)
    except ErroConfig as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    try:
        with httpx.Client() as cliente:
            id_execucao = uuid.uuid4().hex[:12]
            ex = executar(cfg, partial(alvo.chamar, cfg.alvo, cliente=cliente, id_execucao=id_execucao),
                          hash_arquivo(args.casos), Juiz(cfg.juiz), id_execucao=id_execucao)
    except ErroJuizFatal as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    caminho = salvar(ex, args.saida)
    html = caminho.with_suffix(".html")
    html.write_text(gerar_html(ex), encoding="utf-8")
    print(formatar_execucao(ex))
    print(f"execução salva em {caminho}")
    print(f"relatório: {html.resolve()}")
    if ex.interrompida:
        print(f"interrompida (Ctrl+C): {len(ex.casos)} de {len(cfg.casos)} casos avaliados", file=sys.stderr)
        return 130
    return 0


def _compare(args) -> int:
    try:
        anterior, atual = carregar_execucao(args.anterior), carregar_execucao(args.atual)
    except (OSError, ValueError) as e:  # arquivo ausente ou JSON inválido (ValidationError é ValueError)
        print(f"erro: não foi possível ler a execução: {e}", file=sys.stderr)
        return 2
    print(comparar(anterior, atual))
    return 0


def main(argv: list[str] | None = None) -> int:
    for fluxo in (sys.stdout, sys.stderr):  # console do Windows pode não ser UTF-8
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="observatory", description="Avaliação de chatbots com RAG")
    sub = parser.add_subparsers(dest="comando", required=True)
    run = sub.add_parser("run", help="executa os casos contra o chatbot")
    run.add_argument("casos", type=Path)
    run.add_argument("--saida", type=Path, default=PASTA_EXECUCOES)
    run.set_defaults(func=_run)
    compare = sub.add_parser("compare", help="compara duas execuções salvas")
    compare.add_argument("anterior", type=Path)
    compare.add_argument("atual", type=Path)
    compare.set_defaults(func=_compare)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
