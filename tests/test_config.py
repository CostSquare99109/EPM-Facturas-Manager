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
    assert configuracion.url_epm_facturas.endswith("historico-factura")
    assert configuracion.canal_navegador == "chromium"
    assert "Karelis Roa" in configuracion.mensaje
    assert "{inquilino}" in configuracion.mensaje
    assert "{mes_actual}" in configuracion.mensaje
    assert "{mes_pasado}" in configuracion.mensaje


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


def test_formatear_mensaje_campos_nuevos():
    texto = formatear_mensaje(
        "{inquilino} del contrato {contrato} de {propietario} en {mes_actual} "
        "(consumo {mes_pasado})",
        "123",
        "573001112233",
        "Ana Pérez",
        "Luis Gómez",
    )
    assert "Luis Gómez" in texto
    assert "Ana Pérez" in texto
    assert "123" in texto
    assert "enero" in texto or "febrero" in texto or "marzo" in texto or "abril" in texto \
        or "mayo" in texto or "junio" in texto or "julio" in texto or "agosto" in texto \
        or "septiembre" in texto or "octubre" in texto or "noviembre" in texto or "diciembre" in texto


def test_formatear_mensaje_meses_en_espanol():
    from app.config import MESES_ES, _mes_actual, _mes_pasado

    assert _mes_actual() in MESES_ES
    assert _mes_pasado() in MESES_ES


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
