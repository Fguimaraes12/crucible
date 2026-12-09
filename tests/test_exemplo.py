from exemplo.app import dividir, top_k


def test_dividir_por_paragrafo():
    assert dividir("a\n\nb\n\n\nc") == ["a", "b", "c"]


def test_top_k_ordena_por_cosseno():
    assert top_k([1.0, 0.0], [[0.0, 1.0], [1.0, 0.1], [0.7, 0.7]], k=2) == [1, 2]
