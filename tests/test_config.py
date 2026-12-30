import pytest

from app.config import (
    Configuracion,
    ErrorConfiguracion,
    cargar_configuracion,
    enmascarar_contrato,
    enmascarar_telefono,
    formatear_mensaje,
    guardar_configuracion,
    sanitizar_error,
    validar_mensaje,
)


def test_configuracion_por_defecto_valida():
    configuracion = Configuracion().validar()
    assert configuracion.url_epm_facturas.startswith("https://aplicaciones.epm.com.co/facturaweb/")
    assert configuracion.canal_navegador == "chromium"


def test_guardar_y_cargar_configuracion(tmp_path):
    ruta = tmp_path / "config.json"
    configuracion = Configuracion(mensaje="Factura {contrato} para {telefono}", dpi_imagen=200)
    guardar_configuracion(ruta, configuracion)
    recuperada = cargar_configuracion(ruta)
    assert recuperada.mensaje == "Factura {contrato} para {telefono}"
    assert recuperada.dpi_imagen == 200


def test_configuracion_corrupta_se_respalda(tmp_path):
    ruta = tmp_path / "config.json"
    ruta.write_text("{no es json", encoding="utf-8")
    recuperada = cargar_configuracion(ruta)
    assert recuperada.dpi_imagen == 150
    respaldos = list(tmp_path.glob("config.json.corrupta-*"))
    assert len(respaldos) == 1


def test_configuracion_rechaza_valores_invalidos():
    with pytest.raises(ErrorConfiguracion):
        Configuracion(dpi_imagen=20).validar()
    with pytest.raises(ErrorConfiguracion):
        Configuracion(url_epm_inicio="http://ejemplo.com").validar()
    with pytest.raises(ErrorConfiguracion):
        Configuracion(canal_navegador="internet-explorer").validar()


def test_mensaje_rechaza_campos_desconocidos():
    with pytest.raises(ErrorConfiguracion):
        validar_mensaje("Hola {nombre}")
    with pytest.raises(ErrorConfiguracion):
        validar_mensaje("Hola {contrato")
    with pytest.raises(ErrorConfiguracion):
        validar_mensaje("{contrato:>10}")
    with pytest.raises(ErrorConfiguracion):
        validar_mensaje("   ")


def test_formatear_mensaje():
    assert formatear_mensaje("Contrato {contrato}", "123", "573001112233") == "Contrato 123"


def test_enmascarar_y_sanitizar():
    assert enmascarar_contrato("1234567") == "***67"
    assert enmascarar_telefono("573001112233") == "***233"
    texto = sanitizar_error(
        "Error con contrato 1234567 y telefono 573001112233",
        contratos=["1234567"],
        telefonos=["573001112233"],
    )
    assert "1234567" not in texto
    assert "573001112233" not in texto
    assert "3001112233" not in texto
