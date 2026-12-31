import pytest
from simuladores import ServidorEPM, requerir_playwright

from app.config import Configuracion
from app.services.epm import AutomatizadorEPM
from app.services.errores import ErrorPortal
from app.services.pdf_service import leer_precio_pagina2


def _configuracion_epm():
    return Configuracion(
        tiempo_espera_resultado_epm=10,
        tiempo_espera_descarga=15,
        reintentos_epm=1,
    ).validar()


def _seleccionar_tipo_consulta(pagina):
    select_tipo = pagina.locator('epm-select[formControlName="tipoFactura"] select').first
    select_tipo.wait_for(state="visible", timeout=5000)
    select_tipo.select_option("1")


@pytest.mark.integracion
def test_epm_simulado_descarga_y_valida_pdf():
    sync_playwright, _, _ = requerir_playwright()
    servidor = ServidorEPM(
        configuracion={"contratos": ["1234567", "7654321"], "retrasos": {"1234567": 2}}
    )
    servidor.iniciar()
    playwright = sync_playwright().start()
    navegador = playwright.chromium.launch(headless=True)
    contexto = navegador.new_context(accept_downloads=True)
    pagina = contexto.new_page()
    try:
        epm = AutomatizadorEPM(
            pagina,
            _configuracion_epm(),
            url_inicio=f"{servidor.url}/inicio",
            url_facturas=f"{servidor.url}/facturas",
        )
        pagina.goto(f"{servidor.url}/facturas", wait_until="domcontentloaded", timeout=30000)
        _seleccionar_tipo_consulta(pagina)
        informacion = epm.consultar_y_descargar("1234567")
        assert informacion["pagada"] is False
        assert informacion["retrasos"] == 2
        assert informacion["datos"].lstrip().startswith(b"%PDF-")
        assert "1234567" in informacion["texto"]
        assert informacion["paginas"] >= 2
        precio = leer_precio_pagina2(informacion["datos"])
        assert precio["precio"] == "$ 156.789,00"
        assert precio["precio_en_rojo"] is False
    finally:
        contexto.close()
        navegador.close()
        playwright.stop()
        servidor.cerrar()


@pytest.mark.integracion
def test_epm_simulado_factura_pagada_sin_descarga():
    sync_playwright, _, _ = requerir_playwright()
    servidor = ServidorEPM(
        configuracion={"contratos": ["1234567", "7654321"], "pagados": ["1234567"]}
    )
    servidor.iniciar()
    playwright = sync_playwright().start()
    navegador = playwright.chromium.launch(headless=True)
    contexto = navegador.new_context(accept_downloads=True)
    pagina = contexto.new_page()
    try:
        epm = AutomatizadorEPM(
            pagina,
            _configuracion_epm(),
            url_inicio=f"{servidor.url}/inicio",
            url_facturas=f"{servidor.url}/facturas",
        )
        pagina.goto(f"{servidor.url}/facturas", wait_until="domcontentloaded", timeout=30000)
        _seleccionar_tipo_consulta(pagina)
        informacion = epm.consultar_y_descargar("1234567")
        assert informacion["pagada"] is True
        assert informacion["datos"] is None
        assert informacion["retrasos"] == 0
    finally:
        contexto.close()
        navegador.close()
        playwright.stop()
        servidor.cerrar()


@pytest.mark.integracion
def test_epm_simulado_retrasos_varios():
    sync_playwright, _, _ = requerir_playwright()
    servidor = ServidorEPM(
        configuracion={"contratos": ["1234567", "7654321"], "retrasos": {"7654321": 4}}
    )
    servidor.iniciar()
    playwright = sync_playwright().start()
    navegador = playwright.chromium.launch(headless=True)
    contexto = navegador.new_context(accept_downloads=True)
    pagina = contexto.new_page()
    try:
        epm = AutomatizadorEPM(
            pagina,
            _configuracion_epm(),
            url_inicio=f"{servidor.url}/inicio",
            url_facturas=f"{servidor.url}/facturas",
        )
        pagina.goto(f"{servidor.url}/facturas", wait_until="domcontentloaded", timeout=30000)
        _seleccionar_tipo_consulta(pagina)
        informacion = epm.consultar_y_descargar("7654321")
        assert informacion["pagada"] is False
        assert informacion["retrasos"] == 4
        assert informacion["datos"].lstrip().startswith(b"%PDF-")
    finally:
        contexto.close()
        navegador.close()
        playwright.stop()
        servidor.cerrar()


@pytest.mark.integracion
def test_epm_simulado_contrato_sin_seleccion_falla():
    sync_playwright, _, _ = requerir_playwright()
    servidor = ServidorEPM(configuracion={"contratos": ["1234567"]})
    servidor.iniciar()
    playwright = sync_playwright().start()
    navegador = playwright.chromium.launch(headless=True)
    contexto = navegador.new_context(accept_downloads=True)
    pagina = contexto.new_page()
    try:
        epm = AutomatizadorEPM(
            pagina,
            _configuracion_epm(),
            url_inicio=f"{servidor.url}/inicio",
            url_facturas=f"{servidor.url}/facturas",
        )
        pagina.goto(f"{servidor.url}/facturas", wait_until="domcontentloaded", timeout=30000)
        _seleccionar_tipo_consulta(pagina)
        with pytest.raises(ErrorPortal):
            epm.consultar_y_descargar("8888888")
    finally:
        contexto.close()
        navegador.close()
        playwright.stop()
        servidor.cerrar()