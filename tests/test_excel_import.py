import hashlib

from openpyxl import Workbook

from app.services.excel_import import (
    ErrorExcel,
    analizar_excel,
    leer_encabezados,
    listar_hojas,
    validar_archivo_excel,
    validar_filas,
)


def crear_excel(ruta, filas, hoja="Clientes"):
    libro = Workbook()
    activa = libro.active
    activa.title = hoja
    activa.append(["Contrato EPM", "WhatsApp", "Observaciones"])
    for fila in filas:
        activa.append(fila)
    libro.save(ruta)
    return ruta


def test_listar_hojas_y_encabezados(tmp_path):
    ruta = crear_excel(tmp_path / "clientes.xlsx", [["1234567", "3001112233", "ok"]])
    assert listar_hojas(ruta) == ["Clientes"]
    encabezados = leer_encabezados(ruta, "Clientes")
    assert [item["titulo"] for item in encabezados] == ["Contrato EPM", "WhatsApp", "Observaciones"]
    assert encabezados[0]["letra"] == "A"


def test_analizar_excel_valido(tmp_path):
    ruta = crear_excel(
        tmp_path / "clientes.xlsx",
        [["1234567", "3001112233", "ok"], [7654321, 573001112244, "ok"]],
    )
    resultado = analizar_excel(ruta, "Clientes", 1, 2)
    assert resultado.errores_generales == []
    assert resultado.total == 2
    assert len(resultado.validas) == 2
    assert resultado.validas[0].telefono == "573001112233"
    assert resultado.validas[1].contrato == "7654321"
    assert resultado.puede_importar


def test_analizar_excel_reporta_invalidos_y_duplicados(tmp_path):
    ruta = crear_excel(
        tmp_path / "clientes.xlsx",
        [
            ["1234567", "3001112233", ""],
            ["1234567", "3001112244", "contrato duplicado"],
            ["", "3001112255", "contrato vacío"],
            ["9999999", "", "teléfono vacío"],
            ["8888888", "3001112233", "teléfono duplicado"],
            ["7777777", "12345", "formato incorrecto"],
            ["ABC", "3001112266", "contrato incorrecto"],
            [None, None, "fila vacía se ignora"],
        ],
    )
    resultado = analizar_excel(ruta, "Clientes", 1, 2)
    assert resultado.total == 7
    assert len(resultado.validas) == 0
    assert len(resultado.invalidas) == 7
    detalles = "\n".join(fila.detalle for fila in resultado.filas)
    assert "Contrato duplicado" in detalles
    assert "Teléfono duplicado" in detalles
    assert "Contrato vacío" in detalles
    assert "Teléfono vacío" in detalles
    assert "Fila incompleta" in detalles
    assert "formato" not in detalles or "inválido" in detalles
    assert not resultado.puede_importar


def test_analizar_excel_columnas_iguales(tmp_path):
    ruta = crear_excel(tmp_path / "clientes.xlsx", [["1234567", "3001112233", ""]])
    resultado = analizar_excel(ruta, "Clientes", 1, 1)
    assert resultado.errores_generales
    assert "diferentes" in resultado.errores_generales[0]


def test_no_modifica_archivo_original(tmp_path):
    ruta = crear_excel(tmp_path / "clientes.xlsx", [["1234567", "3001112233", "ok"]])
    antes = hashlib.sha256(ruta.read_bytes()).hexdigest()
    analizar_excel(ruta, "Clientes", 1, 2)
    despues = hashlib.sha256(ruta.read_bytes()).hexdigest()
    assert antes == despues


def test_rechaza_xls_y_archivo_inexistente(tmp_path):
    ruta_vieja = tmp_path / "clientes.xls"
    ruta_vieja.write_bytes(b"no importa")
    try:
        validar_archivo_excel(ruta_vieja)
    except ErrorExcel as exc:
        assert "Formato" in str(exc)
    else:
        raise AssertionError("Debió rechazar .xls")
    try:
        validar_archivo_excel(tmp_path / "no-existe.xlsx")
    except ErrorExcel as exc:
        assert "no existe" in str(exc)
    else:
        raise AssertionError("Debió rechazar archivo inexistente")


def test_hoja_inexistente(tmp_path):
    ruta = crear_excel(tmp_path / "clientes.xlsx", [["1234567", "3001112233", "ok"]])
    resultado = analizar_excel(ruta, "Otra", 1, 2)
    assert resultado.errores_generales
    assert "no existe" in resultado.errores_generales[0]


def test_validar_filas_lista_vacia():
    resultado = validar_filas([])
    assert resultado.errores_generales
    assert not resultado.puede_importar
