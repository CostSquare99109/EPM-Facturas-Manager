import logging

import pytest

from app.arranque import (
    configurar_registro_archivo,
    elegir_ejecucion_inicial,
    preparar_aplicacion,
)
from app.models.importacion import FilaValidada


@pytest.fixture(autouse=True)
def limpiar_logger_arranque():
    logger = logging.getLogger("epm_facturas")
    yield
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()


def test_preparar_aplicacion_crea_estructura_y_configuracion(tmp_path):
    base = tmp_path / "datos"
    aplicacion = preparar_aplicacion(base)
    assert aplicacion.rutas.base == base.resolve()
    assert (base / "datos.db").exists()
    assert (base / "facturas").is_dir()
    assert (base / "perfiles" / "epm").is_dir()
    assert (base / "perfiles" / "whatsapp").is_dir()
    assert (base / "logs").is_dir()
    assert (base / "temporales" / "descargas_epm").is_dir()
    assert aplicacion.recuperados == 0
    assert aplicacion.ejecucion_recuperada is None
    assert aplicacion.configuracion.url_epm_inicio == "https://aplicaciones.epm.com.co/facturaweb/"


def test_preparar_aplicacion_carga_configuracion_existente(tmp_path):
    base = tmp_path / "datos"
    primera = preparar_aplicacion(base)
    primera.configuracion.mensaje = "Hola contrato {contrato}"
    from app.config import guardar_configuracion

    guardar_configuracion(primera.rutas.configuracion, primera.configuracion)
    segunda = preparar_aplicacion(base)
    assert segunda.configuracion.mensaje == "Hola contrato {contrato}"


def test_recuperar_ejecucion_interrumpida(tmp_path):
    base = tmp_path / "datos"
    primera = preparar_aplicacion(base)
    filas = [
        FilaValidada(2, "1234567", "3001112233", "1234567", "573001112233"),
        FilaValidada(3, "7654321", "3001112244", "7654321", "573001112244"),
    ]
    ejecucion = primera.repositorio.crear_ejecucion(
        str(tmp_path / "clientes.xlsx"), "Clientes", "A", "B", "Hola", filas
    )
    clientes = primera.repositorio.listar_clientes(ejecucion.id)
    primera.repositorio.actualizar_cliente(clientes[0].id, estado="esperando_confirmacion")
    segunda = preparar_aplicacion(base)
    assert segunda.recuperados == 1
    assert segunda.ejecucion_recuperada == ejecucion.id
    assert elegir_ejecucion_inicial(segunda) == ejecucion.id
    recuperado = segunda.repositorio.obtener_cliente(clientes[0].id)
    assert recuperado.estado.value == "pendiente"
    assert "Recuperado" in recuperado.error
    assert segunda.repositorio.obtener_ejecucion(ejecucion.id).estado == "recuperada"


def test_elegir_ultima_ejecucion_sin_recuperacion(tmp_path):
    aplicacion = preparar_aplicacion(tmp_path / "datos")
    assert elegir_ejecucion_inicial(aplicacion) is None
    fila = FilaValidada(2, "1234567", "3001112233", "1234567", "573001112233")
    ejecucion = aplicacion.repositorio.crear_ejecucion(
        "clientes.xlsx", "Clientes", "A", "B", "Hola", [fila]
    )
    assert elegir_ejecucion_inicial(aplicacion) == ejecucion.id


def test_registro_archivo_es_idempotente_y_cambia_de_ruta(tmp_path):
    primera = preparar_aplicacion(tmp_path / "uno")
    logger = configurar_registro_archivo(primera.rutas)
    assert len(logger.handlers) == 1
    configurar_registro_archivo(primera.rutas)
    assert len(logger.handlers) == 1
    segunda = preparar_aplicacion(tmp_path / "dos")
    configurar_registro_archivo(segunda.rutas)
    assert len(logger.handlers) == 1
    logger.info("mensaje de prueba")
    for handler in logger.handlers:
        handler.flush()
    assert (segunda.rutas.logs / "aplicacion.log").exists()
