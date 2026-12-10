"""Leitura e validação do arquivo de casos (casos.yaml)."""
import os
import re
from pathlib import Path

import yaml
from pydantic import BaseModel, ValidationError


class ErroConfig(Exception):
    pass


class Alvo(BaseModel):
    url: str
    corpo: dict
    resposta: str
    contexto: str | None = None
    timeout: float = 60
    pensamento: str | None = r"<think>.*?</think>"  # regex do raciocínio do modelo, tirado da resposta antes de avaliar
    cabecalhos: dict[str, str] = {}  # ${VAR} é lido do ambiente, para chaves não ficarem no arquivo


class JuizConfig(BaseModel):
    modelo: str
    url: str
    chave_env: str
    max_tokens: int = 4000
    timeout: float = 180


class Caso(BaseModel):
    id: str
    pergunta: str
    referencia: str
    contem: list[str] = []
    nao_contem: list[str] = []  # textos proibidos na resposta (ex.: "<think>")
    rotulo: str | None = None


class Config(BaseModel):
    alvo: Alvo
    juiz: JuizConfig
    casos: list[Caso]


def carregar(caminho: Path) -> Config:
    try:
        dados = yaml.safe_load(Path(caminho).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise ErroConfig(f"não foi possível ler {caminho}: {e}") from e
    if not isinstance(dados, dict):
        raise ErroConfig(f"{caminho}: o arquivo deve conter alvo, juiz e casos")
    try:
        cfg = Config.model_validate(dados)
    except ValidationError as e:
        campos = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        raise ErroConfig(f"{caminho}: configuração inválida — {campos}") from e
    if not cfg.casos:
        raise ErroConfig(f"{caminho}: nenhum caso definido")
    ids = [c.id for c in cfg.casos]
    if repetidos := sorted({i for i in ids if ids.count(i) > 1}):
        raise ErroConfig(f"{caminho}: id duplicado: {', '.join(repetidos)}")
    if not os.environ.get(cfg.juiz.chave_env):
        raise ErroConfig(f"variável de ambiente {cfg.juiz.chave_env} (chave do juiz) não está definida")
    if cfg.alvo.pensamento:
        try:
            re.compile(cfg.alvo.pensamento)
        except re.error as e:
            raise ErroConfig(f"{caminho}: alvo.pensamento não é uma expressão regular válida: {e}") from e
    for nome, valor in cfg.alvo.cabecalhos.items():
        for var in re.findall(r"\$\{(\w+)\}", valor):
            if var not in os.environ:
                raise ErroConfig(f"variável de ambiente {var} (cabeçalho {nome} do alvo) não está definida")
        cfg.alvo.cabecalhos[nome] = re.sub(r"\$\{(\w+)\}", lambda m: os.environ[m[1]], valor)
    return cfg
