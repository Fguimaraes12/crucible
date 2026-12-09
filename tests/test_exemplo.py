from fastapi.testclient import TestClient

from exemplo.app import app, dividir, top_k


def test_fixo_devolve_resposta_pre_escrita():
    cliente = TestClient(app)  # sem "with": não roda o lifespan (que chama a API de embeddings)
    r = cliente.post("/fixo", json={"message": "Qual é a taxa de inscrição do concurso?"})
    assert r.json() == {"answer": "A taxa de inscrição é de R$ 58,00.",
                        "sources": ["A taxa de inscrição é de R$ 85,00, paga por boleto até o dia 16 de março de 2026."]}


def test_fixo_pergunta_desconhecida_404():
    assert TestClient(app).post("/fixo", json={"message": "?"}).status_code == 404


def test_dividir_por_paragrafo():
    assert dividir("a\n\nb\n\n\nc") == ["a", "b", "c"]


def test_top_k_ordena_por_cosseno():
    assert top_k([1.0, 0.0], [[0.0, 1.0], [1.0, 0.1], [0.7, 0.7]], k=2) == [1, 2]
