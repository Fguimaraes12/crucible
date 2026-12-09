"""Métricas de avaliação de uma resposta."""


def verificar_contem(resposta: str, trechos: list[str]) -> list[str]:
    """Devolve os trechos obrigatórios que não aparecem na resposta (sem diferenciar maiúsculas)."""
    texto = resposta.casefold()
    return [t for t in trechos if t.casefold() not in texto]
