import importlib
import importlib.metadata
import sys
import tempfile
from pathlib import Path

DEPENDENCIAS = [
    ("playwright", "playwright"),
    ("pymupdf", "pymupdf"),
    ("customtkinter", "customtkinter"),
    ("Pillow", "PIL"),
]


class ReporteDiagnostico:
    def __init__(self):
        self.lineas = []

    def ok(self, nombre, detalle=""):
        self.lineas.append(f"[OK] {nombre}" + (f": {detalle}" if detalle else ""))

    def fallo(self, nombre, detalle=""):
        self.lineas.append(f"[FALLO] {nombre}" + (f": {detalle}" if detalle else ""))

    def agregar(self, nombre, funcion):
        try:
            detalle = funcion()
        except Exception as exc:
            self.fallo(nombre, _resumen_error(exc))
            return False
        self.ok(nombre, str(detalle or ""))
        return True

    @property
    def exitoso(self):
        return all(not linea.startswith("[FALLO]") for linea in self.lineas)


def _resumen_error(exc):
    texto = str(exc).strip().splitlines()
    return texto[0][:400] if texto else exc.__class__.__name__


def _verificar_python():
    return f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"


def _verificar_dependencia(modulo, paquete):
    importlib.import_module(modulo)
    try:
        version = importlib.metadata.version(paquete)
    except importlib.metadata.PackageNotFoundError:
        version = "instalada sin metadatos"
    return version


def _crear_pdf_sintetico(contrato):
    import pymupdf

    documento = pymupdf.open()
    portada = documento.new_page()
    portada.insert_text((72, 72), "EPM Factura de servicios publicos", fontsize=16)
    portada.insert_text((72, 110), f"Contrato: {contrato}", fontsize=12)
    detalle = documento.new_page()
    detalle.insert_text((60, 60), "Detalle de facturacion EPM", fontsize=16)
    for linea in range(1, 38):
        texto = (
            f"Linea {linea:02d}  Concepto de consumo energia   "
            f"valor unitario 1234,56   subtotal 98765,43   contrato {contrato}"
        )
        detalle.insert_text((50, 60 + linea * 20), texto, fontsize=10)
    datos = documento.tobytes()
    documento.close()
    return datos


def _verificar_pdf_y_jpg(carpeta):
    from app.services.pdf_service import (
        calcular_hash,
        generar_jpg_segunda_pagina,
        guardar_bytes,
        validar_pdf,
        verificar_imagen_jpg,
    )

    contrato = "1234567"
    datos = _crear_pdf_sintetico(contrato)
    validacion = validar_pdf(datos, contrato)
    ruta_pdf = guardar_bytes(datos, Path(carpeta) / "diagnostico.pdf")
    ruta_jpg = Path(carpeta) / "diagnostico_pagina2.jpg"
    metricas = generar_jpg_segunda_pagina(ruta_pdf, ruta_jpg, dpi=150)
    verificacion = verificar_imagen_jpg(ruta_jpg)
    huella = calcular_hash(datos)
    if validacion["paginas"] < 2 or len(huella) != 64:
        raise ValueError("La validación del PDF no devolvió los datos esperados")
    return (
        f"{metricas['ancho']}x{metricas['alto']} px, {verificacion['bytes']} bytes, "
        f"tinta {verificacion['tinta']}"
    )


def _verificar_repositorio(carpeta):
    from app.services.repositorio import Repositorio

    repositorio = Repositorio(Path(carpeta) / "diagnostico.db")
    filas = [
        {
            "numero_fila": 2,
            "contrato": "1234567",
            "telefono": "573001112233",
            "propietario": "Ana Pérez",
            "inquilino": "Luis Gómez",
        },
        {
            "numero_fila": 3,
            "contrato": "7654321",
            "telefono": "573001112244",
            "propietario": "Marta Ruiz",
            "inquilino": "Pedro Díaz",
        },
    ]
    ejecucion = repositorio.crear_ejecucion("Hola", filas)
    clientes = repositorio.listar_clientes(ejecucion.id)
    if len(clientes) != 2:
        raise ValueError("No se recuperaron los clientes creados en SQLite")
    repositorio.actualizar_cliente(clientes[0].id, estado="confirmado_manualmente", confirmado_manualmente=True)
    estadisticas = repositorio.estadisticas(ejecucion.id)
    if estadisticas["confirmados"] != 1 or estadisticas["total"] != 2:
        raise ValueError("Las estadísticas de SQLite no coinciden con lo registrado")
    return "creación, consulta y actualización verificadas"


def _verificar_navegador():
    from app.services.navegador import cargar_playwright

    sync_playwright, _, _ = cargar_playwright()
    with sync_playwright() as playwright:
        navegador = playwright.chromium.launch(headless=True)
        try:
            pagina = navegador.new_page()
            pagina.set_content(
                "<html><head><title>Diagnostico EPM</title></head><body><h1>OK</h1></body></html>"
            )
            titulo = pagina.title()
        finally:
            navegador.close()
    if titulo != "Diagnostico EPM":
        raise ValueError("Chromium no mostró la página de prueba")
    return "Chromium headless iniciado y página de prueba cargada"


def realizar_autodiagnostico(verificar_navegador=False, verificar_playwright=True):
    reporte = ReporteDiagnostico()
    reporte.agregar("Python", _verificar_python)
    for paquete, modulo in DEPENDENCIAS:
        if paquete == "playwright" and not verificar_playwright and not verificar_navegador:
            continue
        reporte.agregar(
            f"Dependencia {paquete}", lambda modulo=modulo, paquete=paquete: _verificar_dependencia(modulo, paquete)
        )
    with tempfile.TemporaryDirectory(prefix="epm_diagnostico_") as carpeta:
        reporte.agregar("SQLite y repositorio", lambda: _verificar_repositorio(carpeta))
        reporte.agregar("PDF y JPG", lambda: _verificar_pdf_y_jpg(carpeta))
    if verificar_navegador:
        reporte.agregar("Navegador Chromium", _verificar_navegador)
    return reporte
