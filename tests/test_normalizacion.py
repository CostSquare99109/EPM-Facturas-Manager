import pytest

from app.utils.normalizacion import ErrorNormalizacion, normalizar_contrato, normalizar_telefono, texto_celda


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("1234567", "1234567"),
        (" 12 345-67 ", "1234567"),
        (1234567, "1234567"),
        (1234567.0, "1234567"),
        ("001234", "001234"),
    ],
)
def test_normalizar_contrato_valido(entrada, esperado):
    assert normalizar_contrato(entrada) == esperado


@pytest.mark.parametrize("entrada", ["", None, "ABC123", "12345678901", "12/34", "1.2E+09"])
def test_normalizar_contrato_invalido(entrada):
    with pytest.raises(ErrorNormalizacion):
        normalizar_contrato(entrada)


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("3001112233", "573001112233"),
        (3001112233, "573001112233"),
        (573001112233, "573001112233"),
        ("+57 300 111 2233", "573001112233"),
        ("0057 (300) 111-2233", "573001112233"),
        ("300 111 2233", "573001112233"),
    ],
)
def test_normalizar_telefono_valido(entrada, esperado):
    assert normalizar_telefono(entrada) == esperado


@pytest.mark.parametrize(
    "entrada",
    ["", None, "300111223", "30011122334", "57300111223", "6041234567", "300ABC2233", "12345"],
)
def test_normalizar_telefono_invalido(entrada):
    with pytest.raises(ErrorNormalizacion):
        normalizar_telefono(entrada)


def test_texto_celda():
    assert texto_celda(None) == ""
    assert texto_celda(10.0) == "10"
    assert texto_celda(10.5) == "10.5"
    assert texto_celda(" hola ") == "hola"
