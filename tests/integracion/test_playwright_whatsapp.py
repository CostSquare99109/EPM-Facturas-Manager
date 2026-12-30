import pytest
from simuladores import crear_pdf_factura, instalar_rutas_whatsapp, requerir_playwright

from app.config import Configuracion
from app.core.control import ControlEjecucion
from app.services.pdf_service import generar_jpg_segunda_pagina
from app.services.whatsapp import AutomatizadorWhatsApp, ResultadoConfirmacion

TELEFONO = "573001112233"
MENSAJE = "Hola, te compartimos la factura de EPM del contrato 1234567."


def _configuracion_whatsapp():
    return Configuracion(tiempo_espera_chat=10).validar()


def _imagen_factura(tmp_path):
    ruta = tmp_path / "factura_pagina2.jpg"
    generar_jpg_segunda_pagina(crear_pdf_factura(), ruta, dpi=100)
    return ruta


def _preparar(pagina, tmp_path):
    instalar_rutas_whatsapp(pagina)
    whatsapp = AutomatizadorWhatsApp(
        pagina, _configuracion_whatsapp(), url_base="https://whatsapp.test"
    )
    whatsapp.abrir_y_esperar_sesion()
    control = ControlEjecucion()
    whatsapp.preparar_mensaje(TELEFONO, _imagen_factura(tmp_path), MENSAJE, control=control)
    return whatsapp, control


@pytest.mark.integracion
def test_whatsapp_simulado_prepara_y_confirma_con_enter(tmp_path):
    sync_playwright, _, _ = requerir_playwright()
    playwright = sync_playwright().start()
    navegador = playwright.chromium.launch(headless=True)
    contexto = navegador.new_context()
    pagina = contexto.new_page()
    try:
        whatsapp, control = _preparar(pagina, tmp_path)
        assert pagina.locator("#vista-previa").is_visible()
        assert pagina.locator("#campo").inner_text() == MENSAJE
        pagina.keyboard.press("Enter")
        resultado = whatsapp.esperar_confirmacion(control, permitir_enter=True)
        assert resultado == ResultadoConfirmacion.CONFIRMADO_ENTER
    finally:
        contexto.close()
        navegador.close()
        playwright.stop()


@pytest.mark.integracion
def test_whatsapp_simulado_prepara_y_confirma_con_boton(tmp_path):
    sync_playwright, _, _ = requerir_playwright()
    playwright = sync_playwright().start()
    navegador = playwright.chromium.launch(headless=True)
    contexto = navegador.new_context()
    pagina = contexto.new_page()
    try:
        whatsapp, control = _preparar(pagina, tmp_path)
        assert pagina.locator("#campo").inner_text() == MENSAJE
        control.iniciar_espera_confirmacion()
        control.confirmar()
        resultado = whatsapp.esperar_confirmacion(control, permitir_enter=True)
        assert resultado == ResultadoConfirmacion.CONFIRMADO_BOTON
    finally:
        contexto.close()
        navegador.close()
        playwright.stop()


@pytest.mark.integracion
def test_whatsapp_simulado_omision_descarta_vista_previa(tmp_path):
    sync_playwright, _, _ = requerir_playwright()
    playwright = sync_playwright().start()
    navegador = playwright.chromium.launch(headless=True)
    contexto = navegador.new_context()
    pagina = contexto.new_page()
    try:
        whatsapp, control = _preparar(pagina, tmp_path)
        control.saltar()
        resultado = whatsapp.esperar_confirmacion(control, permitir_enter=True)
        assert resultado == ResultadoConfirmacion.OMITIDO
        assert control.omision_solicitada() is False
        assert pagina.locator("#vista-previa").is_visible() is False
    finally:
        contexto.close()
        navegador.close()
        playwright.stop()


@pytest.mark.integracion
def test_whatsapp_simulado_detencion_descarta_vista_previa(tmp_path):
    sync_playwright, _, _ = requerir_playwright()
    playwright = sync_playwright().start()
    navegador = playwright.chromium.launch(headless=True)
    contexto = navegador.new_context()
    pagina = contexto.new_page()
    try:
        whatsapp, control = _preparar(pagina, tmp_path)
        control.detener()
        resultado = whatsapp.esperar_confirmacion(control, permitir_enter=True)
        assert resultado == ResultadoConfirmacion.DETENIDO
        assert pagina.locator("#vista-previa").is_visible() is False
    finally:
        contexto.close()
        navegador.close()
        playwright.stop()
