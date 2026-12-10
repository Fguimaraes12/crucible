"""Relatório HTML: insere os dados da execução no molde fixo relatorio.html (o visual fica todo no molde)."""
import json
from importlib.resources import files

from observatory_rag.execucao import Execucao
from observatory_rag.relatorio import concordancia

MARCADOR = "__DADOS_DA_EXECUCAO__"


def gerar_html(ex: Execucao) -> str:
    dados = json.dumps({"execucao": ex.model_dump(), "concordancia": concordancia(ex)}, ensure_ascii=False)
    dados = dados.replace("<", "\\u003c")  # texto do chatbot (ex.: "</script>") nunca vira marcação dentro da página
    return files("observatory_rag").joinpath("relatorio.html").read_text(encoding="utf-8").replace(MARCADOR, dados)
