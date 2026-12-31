import pytest
from simuladores import ServidorEPM, requerir_playwright

from app.config import Configuracion
from app.services.epm import AutomatizadorEPM
from app.services.errores import ErrorPortal


def _configuracion_epm():
    return Configuracion(
        tiempo_espera_resultado_epm=10,
        tiempo_espera_descarga=15,
        reintentos_epm=1,
    ).validar()


@pytest.mark.integracion
def test_epm_simulado_descarga_y_valida_pdf():
    sync_playwright, _, _ = requerir_playwright()
    servidor = ServidorEPM()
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
        campo = epm.asegurar_acceso_facturas()
        assert campo is not None
        informacion = epm.consultar_y_descargar("1234567")
        assert informacion["datos"].startswith(b"%PDF-")
        assert informacion["paginas"] == 2
        assert "1234567" in informacion["texto"]
    finally:
        contexto.close()
        navegador.close()
        playwright.stop()
        servidor.cerrar()


@pytest.mark.integracion
def test_epm_simulado_informa_contrato_sin_facturas():
    sync_playwright, _, _ = requerir_playwright()
    servidor = ServidorEPM()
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
        epm.asegurar_acceso_facturas()
        with pytest.raises(ErrorPortal):
            epm.consultar_y_descargar("9999999")
    finally:
        contexto.close()
        navegador.close()
        playwright.stop()
        servidor.cerrar()
