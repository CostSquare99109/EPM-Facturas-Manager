from app.core.estados import EstadoProcesamiento
from app.models.importacion import FilaValidada
from app.services.repositorio import Repositorio


def fila(numero, contrato, telefono):
    return FilaValidada(
        numero_fila=numero,
        contrato_original=contrato,
        telefono_original=telefono,
        contrato=contrato,
        telefono=telefono,
    )


def crear_repo_con_ejecucion(rutas_app):
    repo = Repositorio(rutas_app.base_datos)
    ejecucion = repo.crear_ejecucion(
        "clientes.xlsx",
        "Clientes",
        "A",
        "B",
        "Hola {contrato}",
        [fila(2, "1234567", "573001112233"), fila(3, "7654321", "573001112244")],
    )
    return repo, ejecucion


def test_crear_y_listar(rutas_app):
    repo, ejecucion = crear_repo_con_ejecucion(rutas_app)
    assert ejecucion.id == 1
    clientes = repo.listar_clientes(ejecucion.id)
    assert len(clientes) == 2
    assert clientes[0].estado == EstadoProcesamiento.PENDIENTE
    assert repo.ultima_ejecucion().id == ejecucion.id
    estadisticas = repo.estadisticas(ejecucion.id)
    assert estadisticas["total"] == 2
    assert estadisticas["pendientes"] == 2
    assert estadisticas["progreso"] == 0


def test_flujo_confirmacion_y_estadisticas(rutas_app):
    repo, ejecucion = crear_repo_con_ejecucion(rutas_app)
    cliente = repo.listar_clientes(ejecucion.id)[0]
    repo.actualizar_cliente(cliente.id, estado=EstadoProcesamiento.CONSULTANDO_EPM)
    repo.actualizar_cliente(cliente.id, estado=EstadoProcesamiento.DESCARGANDO)
    repo.actualizar_cliente(
        cliente.id,
        estado=EstadoProcesamiento.PROCESANDO_PDF,
        ruta_pdf="/datos/factura.pdf",
        ruta_imagen="/datos/factura.jpg",
        hash_pdf="abc",
    )
    repo.actualizar_cliente(cliente.id, estado=EstadoProcesamiento.PREPARANDO_WHATSAPP)
    repo.actualizar_cliente(cliente.id, estado=EstadoProcesamiento.ESPERANDO_CONFIRMACION)
    repo.actualizar_cliente(
        cliente.id,
        estado=EstadoProcesamiento.CONFIRMADO_MANUALMENTE,
        confirmado_manualmente=True,
        fecha_confirmacion="2026-12-30T12:00:00-05:00",
    )
    segundo = repo.listar_clientes(ejecucion.id)[1]
    repo.actualizar_cliente(segundo.id, estado=EstadoProcesamiento.FALLIDO, error="Fallo de prueba")
    estadisticas = repo.estadisticas(ejecucion.id)
    assert estadisticas["confirmados"] == 1
    assert estadisticas["procesados"] == 1
    assert estadisticas["descargadas"] == 1
    assert estadisticas["errores"] == 1
    assert estadisticas["pendientes"] == 0
    assert estadisticas["progreso"] == 1.0
    confirmado = repo.obtener_cliente(cliente.id)
    assert confirmado.confirmado_manualmente is True
    assert confirmado.estado == EstadoProcesamiento.CONFIRMADO_MANUALMENTE


def test_reiniciar_fallidos(rutas_app):
    repo, ejecucion = crear_repo_con_ejecucion(rutas_app)
    cliente = repo.listar_clientes(ejecucion.id)[0]
    repo.actualizar_cliente(cliente.id, estado=EstadoProcesamiento.FALLIDO, error="x")
    assert repo.reiniciar_fallidos(ejecucion.id) == 1
    recuperado = repo.obtener_cliente(cliente.id)
    assert recuperado.estado == EstadoProcesamiento.PENDIENTE
    assert recuperado.error is None


def test_recuperar_interrumpidas_no_toca_confirmados(rutas_app):
    repo, ejecucion = crear_repo_con_ejecucion(rutas_app)
    clientes = repo.listar_clientes(ejecucion.id)
    repo.actualizar_cliente(
        clientes[0].id,
        estado=EstadoProcesamiento.CONFIRMADO_MANUALMENTE,
        confirmado_manualmente=True,
    )
    repo.actualizar_cliente(clientes[1].id, estado=EstadoProcesamiento.ESPERANDO_CONFIRMACION)
    cantidad, ejecucion_id = repo.recuperar_interrumpidas()
    assert cantidad == 1
    assert ejecucion_id == ejecucion.id
    assert repo.obtener_cliente(clientes[0].id).estado == EstadoProcesamiento.CONFIRMADO_MANUALMENTE
    recuperado = repo.obtener_cliente(clientes[1].id)
    assert recuperado.estado == EstadoProcesamiento.PENDIENTE
    assert "Recuperado" in recuperado.error
    assert repo.obtener_ejecucion(ejecucion.id).estado == "recuperada"
    assert repo.recuperar_interrumpidas() == (0, None)


def test_eventos_y_limpieza_de_rutas(rutas_app):
    repo, ejecucion = crear_repo_con_ejecucion(rutas_app)
    cliente = repo.listar_clientes(ejecucion.id)[0]
    repo.actualizar_cliente(cliente.id, ruta_pdf="/a.pdf", ruta_imagen="/a.jpg", hash_pdf="x")
    repo.registrar_evento(ejecucion.id, "prueba", "Evento de prueba", cliente.id)
    eventos = repo.listar_eventos(ejecucion.id)
    assert len(eventos) >= 2
    assert eventos[-1]["mensaje"] == "Evento de prueba"
    assert repo.limpiar_rutas_archivos() == 1
    limpio = repo.obtener_cliente(cliente.id)
    assert limpio.ruta_pdf is None
    assert limpio.ruta_imagen is None


def test_campo_no_permitido(rutas_app):
    repo, ejecucion = crear_repo_con_ejecucion(rutas_app)
    cliente = repo.listar_clientes(ejecucion.id)[0]
    try:
        repo.actualizar_cliente(cliente.id, contrato="000")
    except ValueError:
        pass
    else:
        raise AssertionError("No debió permitir actualizar contrato")
