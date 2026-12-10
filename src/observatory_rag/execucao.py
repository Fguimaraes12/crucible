"""Execução dos casos contra o alvo e persistência do resultado."""
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Callable, Literal

from pydantic import BaseModel

from observatory_rag import __version__
from observatory_rag.alvo import ErroAlvo, RespostaAlvo
from observatory_rag.config import Config
from observatory_rag.juiz import ErroJuiz, ErroJuizFatal
from observatory_rag.metricas import (Correcao, Fidelidade, avaliar_correcao, avaliar_fidelidade, verificar_contem,
                               verificar_nao_contem)

Estado = Literal["aprovado", "reprovado", "erro_app", "erro_juiz"]


class ResultadoCaso(BaseModel):
    id: str
    pergunta: str
    referencia: str = ""  # padrão mantém legíveis execuções salvas antes deste campo
    rotulo: str | None
    estado: Estado
    erro: str | None
    resposta: str | None
    pensamento: str | None = None  # raciocínio do modelo tirado da resposta; não é avaliado
    contexto: list[str] | None
    contem_faltando: list[str]
    nao_contem_presentes: list[str] = []  # padrão mantém legíveis execuções salvas antes deste campo
    segundos_app: float | None
    correcao: Correcao | None = None
    fidelidade: Fidelidade | None = None  # None = não avaliada (app não devolve contexto)
    segundos_juiz: float = 0
    tokens_juiz: int = 0


class Execucao(BaseModel):
    versao: str
    data: str
    hash_casos: str
    modelo_juiz: str
    casos: list[ResultadoCaso]
    id_execucao: str = ""  # vai no corpo via {{id_execucao}}: separa o histórico de chat entre execuções
    interrompida: bool = False  # Ctrl+C: casos concluídos até ali foram preservados


def hash_arquivo(caminho: Path) -> str:
    return hashlib.sha256(Path(caminho).read_bytes()).hexdigest()[:12]


def executar(cfg: Config, chamar: Callable[[str], RespostaAlvo], hash_casos: str, juiz=None,
             id_execucao: str = "") -> Execucao:
    resultados, interrompida = [], False
    try:
        for caso in cfg.casos:
            resultados.append(_avaliar_caso(caso, chamar, juiz))
    except KeyboardInterrupt:
        interrompida = True
    return Execucao(versao=__version__, data=datetime.now().isoformat(timespec="seconds"),
                    hash_casos=hash_casos, modelo_juiz=cfg.juiz.modelo, casos=resultados, interrompida=interrompida,
                    id_execucao=id_execucao)


def _avaliar_caso(caso, chamar, juiz) -> ResultadoCaso:
    base = dict(id=caso.id, pergunta=caso.pergunta, referencia=caso.referencia, rotulo=caso.rotulo)
    try:
        r = chamar(caso.pergunta)
    except Exception as e:  # nunca perder a execução inteira por causa de um caso
        erro = str(e) if isinstance(e, ErroAlvo) else f"{type(e).__name__}: {e}"
        return ResultadoCaso(**base, estado="erro_app", erro=erro, resposta=None,
                             contexto=None, contem_faltando=[], segundos_app=None)
    faltando = verificar_contem(r.texto, caso.contem)
    proibidos = verificar_nao_contem(r.texto, caso.nao_contem)
    correcao = fidelidade = erro = None
    tokens0, segundos0 = (juiz.tokens, juiz.segundos) if juiz else (0, 0.0)
    if juiz:
        try:
            correcao = avaliar_correcao(juiz, caso.pergunta, caso.referencia, r.texto)
            if r.contexto is not None:
                fidelidade = avaliar_fidelidade(juiz, caso.pergunta, r.texto, r.contexto)
        except ErroJuizFatal:
            raise
        except Exception as e:  # erro inesperado do juiz também é erro_juiz, nunca reprovação
            erro = str(e) if isinstance(e, ErroJuiz) else f"{type(e).__name__}: {e}"
    aprovado = (not faltando and not proibidos and (correcao is None or correcao.categoria == "correta")
                and (fidelidade is None or fidelidade.aprovada))
    return ResultadoCaso(
        **base, estado="erro_juiz" if erro else "aprovado" if aprovado else "reprovado", erro=erro,
        resposta=r.texto, pensamento=r.pensamento, contexto=r.contexto, contem_faltando=faltando,
        nao_contem_presentes=proibidos, segundos_app=round(r.segundos, 2),
        correcao=correcao, fidelidade=fidelidade,
        tokens_juiz=juiz.tokens - tokens0 if juiz else 0,
        segundos_juiz=round(juiz.segundos - segundos0, 2) if juiz else 0)


def salvar(ex: Execucao, pasta: Path) -> Path:
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    nome = ex.data.replace(":", "-")  # ":" é inválido em nomes de arquivo no Windows
    caminho, n = pasta / f"{nome}.json", 1
    while caminho.exists():  # duas execuções no mesmo segundo não se sobrescrevem
        caminho, n = pasta / f"{nome}-{n}.json", n + 1
    caminho.write_text(ex.model_dump_json(indent=2), encoding="utf-8")
    return caminho


def carregar_execucao(caminho: Path) -> Execucao:
    return Execucao.model_validate_json(Path(caminho).read_text(encoding="utf-8"))
