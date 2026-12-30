import pymupdf
import pytest
from PIL import Image

from app.services.pdf_service import (
    ErrorPdf,
    ImagenIlegible,
    PdfIncompleto,
    calcular_hash,
    generar_jpg_segunda_pagina,
    guardar_bytes,
    validar_pdf,
    verificar_imagen_jpg,
)


def crear_pdf_bytes(contrato="1234567", paginas=3, segunda_vacia=False):
    documento = pymupdf.open()
    portada = documento.new_page()
    portada.insert_text((72, 72), "EPM Factura de servicios publicos", fontsize=16)
    portada.insert_text((72, 110), f"Contrato: {contrato}", fontsize=12)
    portada.insert_text((72, 140), "Periodo de facturacion: diciembre", fontsize=11)
    for indice in range(1, paginas):
        pagina = documento.new_page()
        if indice == 1 and segunda_vacia:
            continue
        pagina.insert_text((60, 60), "Detalle de facturacion EPM", fontsize=16)
        for linea in range(1, 38):
            texto = (
                f"Linea {linea:02d}  Concepto de consumo energia   "
                f"valor unitario 1234,56   subtotal 98765,43   contrato {contrato}"
            )
            pagina.insert_text((50, 60 + linea * 20), texto, fontsize=10)
    datos = documento.tobytes()
    documento.close()
    return datos


def test_validar_pdf_correcto():
    datos = crear_pdf_bytes()
    resultado = validar_pdf(datos, "1234567")
    assert resultado["paginas"] == 3
    assert "1234567" in resultado["texto"]
    assert len(calcular_hash(datos)) == 64


def test_validar_pdf_contrato_incorrecto():
    datos = crear_pdf_bytes()
    with pytest.raises(ErrorPdf):
        validar_pdf(datos, "7654321")


def test_validar_pdf_una_pagina():
    datos = crear_pdf_bytes(paginas=1)
    with pytest.raises(PdfIncompleto):
        validar_pdf(datos, "1234567")


def test_validar_pdf_bytes_invalidos():
    with pytest.raises(ErrorPdf):
        validar_pdf(b"no es un pdf", "1234567")
    with pytest.raises(ErrorPdf):
        validar_pdf(b"%PDF-1.4 incompleto", "1234567")


def test_generar_jpg_segunda_pagina_legible(tmp_path):
    datos = crear_pdf_bytes()
    ruta = tmp_path / "factura.jpg"
    metricas = generar_jpg_segunda_pagina(datos, ruta, dpi=150)
    assert ruta.exists()
    assert metricas["ancho"] > 500
    assert metricas["alto"] > 700
    assert metricas["tinta"] > 0.0003
    with Image.open(ruta) as imagen:
        assert imagen.format == "JPEG"


def test_segunda_pagina_vacia_es_ilegible(tmp_path):
    datos = crear_pdf_bytes(segunda_vacia=True)
    ruta = tmp_path / "vacia.jpg"
    with pytest.raises(ImagenIlegible):
        generar_jpg_segunda_pagina(datos, ruta, dpi=150)


def test_guardar_bytes(tmp_path):
    destino = guardar_bytes(b"contenido", tmp_path / "sub" / "archivo.bin")
    assert destino.read_bytes() == b"contenido"


def test_verificar_jpg_inexistente(tmp_path):
    with pytest.raises(ImagenIlegible):
        verificar_imagen_jpg(tmp_path / "no.jpg")
