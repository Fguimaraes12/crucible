import json
import re

from observatory_rag.execucao import Execucao, ResultadoCaso
from observatory_rag.html import gerar_html


def execucao(resposta="R$ 85,00"):
    caso = ResultadoCaso(id="taxa", pergunta="Quanto custa?", referencia="R$ 85,00.", rotulo=None, estado="aprovado",
                         erro=None, resposta=resposta, contexto=["A taxa é de R$ 85,00."], contem_faltando=[],
                         segundos_app=0.1)
    return Execucao(versao="0.1.0", data="2026-12-09T15:30:00", hash_casos="abc", modelo_juiz="m", casos=[caso])


def dados_embutidos(html):
    return json.loads(re.search(r'<script id="dados" type="application/json">(.*?)</script>', html, re.S)[1])


def test_molde_recebe_os_dados_da_execucao():
    dados = dados_embutidos(gerar_html(execucao()))
    assert dados["execucao"]["casos"][0]["referencia"] == "R$ 85,00."


def test_resposta_com_script_nao_fecha_o_bloco_de_dados():
    html = gerar_html(execucao(resposta="</script><script>alert(1)</script>"))
    assert "<script>alert(1)" not in html
    assert dados_embutidos(html)["execucao"]["casos"][0]["resposta"] == "</script><script>alert(1)</script>"


def test_visual_vem_do_molde_fixo():
    a, b = gerar_html(execucao("um")), gerar_html(execucao("dois"))
    fora_dos_dados = lambda h: re.sub(r'(<script id="dados" type="application/json">).*?(</script>)', r"\1\2", h, flags=re.S)
    assert fora_dos_dados(a) == fora_dos_dados(b)
