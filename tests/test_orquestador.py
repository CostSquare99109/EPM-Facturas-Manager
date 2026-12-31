import pymupdf

from app.config import Configuracion
from app.core.control import ControlEjecucion
from app.core.estados import EstadoProcesamiento
from app.core.eventos import BusEventos
from app.services.errores import ErrorAutenticacion, ErrorNavegador, ErrorPortal
from app.services.orquestador import Orquestador, ResultadoJornada
from app.services.repositorio import Repositorio


def crear_pdf(contrato="1234567"):
    documento = pymupdf.open()
    portada = documento.new_page()
    portada.insert_text((72, 72), "EPM Factura de servicios publicos", fontsize=16)
    portada.insert_text((72, 110), f"Contrato: {contrato}", fontsize=12)
    detalle = documento.new_page()
    detalle.insert_text((60, 60), "Detalle de facturacion EPM", fontsize=16)
    for linea in range(1, 38):
        detalle.insert_text(
            (50, 60 + linea * 20),
            f"Linea {linea:02d}  Concepto de consumo energia  valor 1234,56  contrato {contrato}",
            fontsize=10,
        )
    datos = documento.tobytes()
    documento.close()
    return datos


class SesionFalsa:
    def __init__(self):
        self.pagina_epm = object()
        self.pagina_whatsapp = object()
        self.iniciada = False
        self.cerrada = False
        self.fallos_inicio = None

    def iniciar(self):
        if self.fallos_inicio is not None:
            raise self.fallos_inicio
        self.iniciada = True
        return self

    def cerrar(self):
        self.cerrada = True


class FakeEPM:
    def __init__(self, pdf, fallos=None, abierta=True, cerrar_al_fallar=False, pagados=()):
        self.pdf = pdf
        self.fallos = fallos or {}
        self.abierta = abierta
        self.cerrar_al_fallar = cerrar_al_fallar
        self.pagados = set(pagados)
        self.consultas = []
        self.asegurar_llamado = False
        self.control_visto = None

    def asegurar_acceso_facturas(self, control=None, al_esperar=None):
        self.asegurar_llamado = True
        self.control_visto = control
        if "asegurar" in self.fallos:
            raise self.fallos["asegurar"]
        return True

    def consultar_y_descargar(self, contrato, control=None):
        self.consultas.append(contrato)
        if contrato in self.fallos:
            if self.cerrar_al_fallar:
                self.abierta = False
            raise self.fallos[contrato]
        if contrato in self.pagados:
            return {
                "datos": None,
                "pagada": True,
                "retrasos": 2,
                "precio": None,
                "precio_en_rojo": False,
            }
        return {
            "paginas": 2,
            "texto": "texto de prueba",
            "datos": self.pdf,
            "pagada": False,
            "retrasos": 0,
            "precio": None,
            "precio_en_rojo": False,
        }

    def pagina_abierta(self):
        return self.abierta


class FakeWhatsApp:
    def __init__(self, resultado="confirmado_enter", al_esperar=None, error_sesion=None):
        self.resultado = resultado
        self.al_esperar = al_esperar
        self.error_sesion = error_sesion
        self.mensajes = []
        self.vistas_previas_limpiadas = 0
        self.sesion_abierta = False
        self.confirmacion_esperada = False
        self.permitir_enter = None

    def abrir_y_esperar_sesion(self, control=None, al_esperar=None):
        if self.error_sesion is not None:
            raise self.error_sesion
        self.sesion_abierta = True
        return True

    def preparar_mensaje(self, telefono, ruta_imagen, mensaje, control=None):
        self.mensajes.append({"telefono": telefono, "ruta_imagen": str(ruta_imagen), "mensaje": mensaje})

    def esperar_confirmacion(self, control, permitir_enter=True):
        self.confirmacion_esperada = True
        self.permitir_enter = permitir_enter
        if self.al_esperar is not None:
            return self.al_esperar(control)
        return self.resultado

    def limpiar_vista_previa(self):
        self.vistas_previas_limpiadas += 1

    def pagina_abierta(self):
        return True


def preparar_ejecucion(
    rutas_app,
    contratos=("1234567", "7654321"),
    mensaje="Factura del contrato {contrato}",
):
    repo = Repositorio(rutas_app.base_datos)
    filas = [
        {
            "numero_fila": indice + 1,
            "contrato": contrato,
            "telefono": f"5730011122{indice:02d}",
            "propietario": f"Propietario {indice}",
            "inquilino": f"Inquilino {indice}",
        }
        for indice, contrato in enumerate(contratos)
    ]
    ejecucion = repo.crear_ejecucion(mensaje, filas)
    configuracion = Configuracion(
        mensaje=mensaje,
        tiempo_espera_login_epm=30,
        tiempo_espera_login_whatsapp=30,
        tiempo_espera_descarga=10,
        tiempo_espera_chat=10,
        tiempo_espera_resultado_epm=10,
        reintentos_epm=1,
    ).validar()
    return repo, ejecucion, configuracion


def preparar_orquestador(
    rutas_app,
    repo=None,
    ejecucion=None,
    configuracion=None,
    bus=None,
    control=None,
    sesion=None,
    epm=None,
    whatsapp=None,
):
    if repo is None:
        repo, ejecucion, configuracion = preparar_ejecucion(rutas_app)
    bus = bus if bus is not None else BusEventos()
    control = control if control is not None else ControlEjecucion()
    sesion = sesion if sesion is not None else SesionFalsa()
    epm = epm if epm is not None else FakeEPM(crear_pdf())
    whatsapp = whatsapp if whatsapp is not None else FakeWhatsApp()
    orquestador = Orquestador(
        rutas_app,
        repo,
        configuracion,
        ejecucion.id,
        bus,
        control,
        fabrica_sesion=lambda: sesion,
        fabrica_epm=lambda pagina, config, registrar: epm,
        fabrica_whatsapp=lambda pagina, config, registrar: whatsapp,
    )
    return orquestador, bus, control, sesion, epm, whatsapp


def test_flujo_completo_confirma_por_enter(rutas_app):
    repo, ejecucion, configuracion = preparar_ejecucion(rutas_app)
    bus = BusEventos()
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, repo=repo, ejecucion=ejecucion, configuracion=configuracion, bus=bus
    )
    resultado = orquestador.ejecutar()
    assert resultado == ResultadoJornada.COMPLETADA
    assert sesion.iniciada and sesion.cerrada
    assert epm.asegurar_llamado and whatsapp.sesion_abierta
    assert epm.consultas == ["1234567", "7654321"]
    clientes = repo.listar_clientes(ejecucion.id)
    assert all(cliente.estado == EstadoProcesamiento.CONFIRMADO_MANUALMENTE for cliente in clientes)
    assert all(cliente.confirmado_manualmente for cliente in clientes)
    assert all(cliente.fecha_confirmacion for cliente in clientes)
    assert all(cliente.ruta_pdf and cliente.ruta_imagen and cliente.hash_pdf for cliente in clientes)
    for cliente in clientes:
        assert cliente.ruta_pdf.endswith(".pdf")
        assert cliente.ruta_imagen.endswith(".jpg")
        from pathlib import Path

        assert Path(cliente.ruta_pdf).read_bytes().startswith(b"%PDF-")
        assert Path(cliente.ruta_imagen).stat().st_size > 3000
        assert len(cliente.hash_pdf) == 64
    assert whatsapp.mensajes[0]["mensaje"] == "Factura del contrato 1234567"
    assert whatsapp.mensajes[1]["telefono"] == "573001112201"
    assert whatsapp.permitir_enter is True
    estadisticas = repo.estadisticas(ejecucion.id)
    assert estadisticas["confirmados"] == 2
    assert estadisticas["descargadas"] == 2
    assert estadisticas["imagenes"] == 2
    assert estadisticas["progreso"] == 1.0
    assert repo.obtener_ejecucion(ejecucion.id).estado == "finalizada"
    eventos = bus.vaciar()
    tipos = [evento.tipo for evento in eventos]
    assert "confirmacion_pendiente" in tipos
    assert "confirmacion_resuelta" in tipos
    assert "jornada_finalizada" in tipos
    final = [evento for evento in eventos if evento.tipo == "jornada_finalizada"][-1]
    assert final.datos["resultado"] == "completada"
    assert final.datos["estado"] == "finalizada"


def test_factura_pagada_se_omite_sin_descargar(rutas_app):
    repo, ejecucion, configuracion = preparar_ejecucion(rutas_app, contratos=("1234567",))
    epm = FakeEPM(crear_pdf(), pagados={"1234567"})
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, repo=repo, ejecucion=ejecucion, configuracion=configuracion, epm=epm
    )
    resultado = orquestador.ejecutar()
    assert resultado == ResultadoJornada.COMPLETADA
    cliente = repo.listar_clientes(ejecucion.id)[0]
    assert cliente.estado == EstadoProcesamiento.FACTURA_PAGADA
    assert cliente.retrasos == 2
    assert cliente.ruta_pdf is None
    assert cliente.ruta_imagen is None
    assert whatsapp.mensajes == []
    estadisticas = repo.estadisticas(ejecucion.id)
    assert estadisticas["pagadas"] == 1
    assert estadisticas["progreso"] == 1.0
    tipos = [evento.tipo for evento in bus.vaciar()]
    assert "confirmacion_pendiente" not in tipos
    assert repo.obtener_ejecucion(ejecucion.id).estado == "finalizada"


def test_confirma_por_boton_sin_enter(rutas_app):
    def confirmar_con_boton(control):
        control.confirmar()
        return "confirmado_boton"

    whatsapp = FakeWhatsApp(al_esperar=confirmar_con_boton)
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, whatsapp=whatsapp
    )
    resultado = orquestador.ejecutar()
    assert resultado == ResultadoJornada.COMPLETADA
    eventos = bus.vaciar()
    confirmaciones = [e for e in eventos if e.tipo == "confirmacion_pendiente"]
    assert len(confirmaciones) == 2
    assert confirmaciones[0].datos["cliente"]["estado"] == "esperando_confirmacion"
    registros = " ".join(e.datos.get("mensaje", "") for e in eventos if e.tipo == "registro")
    assert "botón Confirmar" in registros
    assert "no verifica la entrega" in registros
    clientes = orquestador.repositorio.listar_clientes(orquestador.ejecucion_id)
    assert all(cliente.confirmado_manualmente for cliente in clientes)


def test_evento_confirmacion_pendiente_antes_de_esperar(rutas_app):
    instantaneas = []

    def observar(control):
        eventos = bus.vaciar()
        instantaneas.append([evento for evento in eventos if evento.tipo == "confirmacion_pendiente"])
        return "confirmado_enter"

    bus = BusEventos()
    whatsapp = FakeWhatsApp(al_esperar=observar)
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, bus=bus, whatsapp=whatsapp
    )
    orquestador.ejecutar()
    assert len(instantaneas) == 2
    assert all(len(grupo) == 1 for grupo in instantaneas)


def test_omitir_cliente(rutas_app):
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, whatsapp=FakeWhatsApp(resultado="omitido")
    )
    resultado = orquestador.ejecutar()
    assert resultado == ResultadoJornada.COMPLETADA
    clientes = orquestador.repositorio.listar_clientes(orquestador.ejecucion_id)
    assert all(cliente.estado == EstadoProcesamiento.OMITIDO for cliente in clientes)
    assert all(not cliente.confirmado_manualmente for cliente in clientes)
    assert orquestador.repositorio.obtener_ejecucion(orquestador.ejecucion_id).estado == "finalizada"
    estadisticas = orquestador.repositorio.estadisticas(orquestador.ejecucion_id)
    assert estadisticas["omitidos"] == 2
    assert estadisticas["progreso"] == 1.0


def test_fallo_epm_sanitiza_y_continua(rutas_app):
    repo, ejecucion, configuracion = preparar_ejecucion(rutas_app)
    fallo = ErrorPortal("Fallo con contrato 1234567 y telefono 573001112200 en el portal")
    epm = FakeEPM(crear_pdf(), fallos={"1234567": fallo})
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, repo=repo, ejecucion=ejecucion, configuracion=configuracion, epm=epm
    )
    resultado = orquestador.ejecutar()
    assert resultado == ResultadoJornada.COMPLETADA
    clientes = repo.listar_clientes(ejecucion.id)
    assert clientes[0].estado == EstadoProcesamiento.FALLIDO
    assert clientes[0].error
    assert "1234567" not in clientes[0].error
    assert "573001112200" not in clientes[0].error
    assert "3001112200" not in clientes[0].error
    assert clientes[1].estado == EstadoProcesamiento.CONFIRMADO_MANUALMENTE
    assert repo.obtener_ejecucion(ejecucion.id).estado == "finalizada_con_errores"
    assert epm.consultas == ["1234567", "7654321"]
    assert len(whatsapp.mensajes) == 1
    eventos = [evento for evento in bus.vaciar() if evento.tipo == "jornada_finalizada"]
    assert eventos[-1].datos["estado"] == "finalizada_con_errores"


def test_error_autenticacion_epm_no_marca_fallidos(rutas_app):
    repo, ejecucion, configuracion = preparar_ejecucion(rutas_app)
    epm = FakeEPM(crear_pdf(), fallos={"asegurar": ErrorAutenticacion("Tiempo agotado esperando inicio de sesión")})
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, repo=repo, ejecucion=ejecucion, configuracion=configuracion, epm=epm
    )
    resultado = orquestador.ejecutar()
    assert resultado == ResultadoJornada.ERROR_SESION
    assert sesion.cerrada
    clientes = repo.listar_clientes(ejecucion.id)
    assert all(cliente.estado == EstadoProcesamiento.PENDIENTE for cliente in clientes)
    assert all(cliente.error is None for cliente in clientes)
    assert repo.obtener_ejecucion(ejecucion.id).estado == "error_sesion"
    assert epm.consultas == []
    tipos = [evento.tipo for evento in bus.vaciar()]
    assert "error_global" in tipos
    assert "jornada_finalizada" in tipos


def test_error_al_iniciar_navegador(rutas_app):
    sesion = SesionFalsa()
    sesion.fallos_inicio = ErrorNavegador("No se pudo iniciar Chromium incluido")
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, sesion=sesion
    )
    resultado = orquestador.ejecutar()
    assert resultado == ResultadoJornada.ERROR_SESION
    assert epm.asegurar_llamado is False
    assert orquestador.repositorio.obtener_ejecucion(orquestador.ejecucion_id).estado == "error_sesion"


def test_error_sesion_whatsapp_deja_pendientes(rutas_app):
    repo, ejecucion, configuracion = preparar_ejecucion(rutas_app)
    whatsapp = FakeWhatsApp(error_sesion=ErrorAutenticacion("Tiempo agotado esperando WhatsApp"))
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, repo=repo, ejecucion=ejecucion, configuracion=configuracion, whatsapp=whatsapp
    )
    resultado = orquestador.ejecutar()
    assert resultado == ResultadoJornada.ERROR_SESION
    assert epm.asegurar_llamado is True
    assert epm.consultas == []
    clientes = repo.listar_clientes(ejecucion.id)
    assert all(cliente.estado == EstadoProcesamiento.PENDIENTE for cliente in clientes)
    assert repo.obtener_ejecucion(ejecucion.id).estado == "error_sesion"


def test_detener_en_confirmacion_deja_pendientes(rutas_app):
    repo, ejecucion, configuracion = preparar_ejecucion(rutas_app)
    whatsapp = FakeWhatsApp(resultado="detenido")
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, repo=repo, ejecucion=ejecucion, configuracion=configuracion, whatsapp=whatsapp
    )
    resultado = orquestador.ejecutar()
    assert resultado == ResultadoJornada.DETENIDA
    assert sesion.cerrada
    clientes = repo.listar_clientes(ejecucion.id)
    assert all(cliente.estado == EstadoProcesamiento.PENDIENTE for cliente in clientes)
    assert epm.consultas == ["1234567"]
    assert repo.obtener_ejecucion(ejecucion.id).estado == "interrumpida"
    assert whatsapp.vistas_previas_limpiadas == 0
    eventos = [evento for evento in bus.vaciar() if evento.tipo == "confirmacion_resuelta"]
    assert len(eventos) == 1


def test_detener_antes_de_procesar(rutas_app):
    control = ControlEjecucion()
    control.detener()
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, control=control
    )
    resultado = orquestador.ejecutar()
    assert resultado == ResultadoJornada.DETENIDA
    assert epm.consultas == []
    clientes = orquestador.repositorio.listar_clientes(orquestador.ejecucion_id)
    assert all(cliente.estado == EstadoProcesamiento.PENDIENTE for cliente in clientes)
    ejecucion = orquestador.repositorio.obtener_ejecucion(orquestador.ejecucion_id)
    assert ejecucion.estado == "interrumpida"


def test_pagina_cerrada_aborta_sin_marcar_fallido(rutas_app):
    repo, ejecucion, configuracion = preparar_ejecucion(rutas_app)
    epm = FakeEPM(
        crear_pdf(),
        fallos={"1234567": ErrorPortal("Target page, context or browser has been closed")},
        cerrar_al_fallar=True,
    )
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, repo=repo, ejecucion=ejecucion, configuracion=configuracion, epm=epm
    )
    resultado = orquestador.ejecutar()
    assert resultado == ResultadoJornada.ERROR_SESION
    clientes = repo.listar_clientes(ejecucion.id)
    assert all(cliente.estado == EstadoProcesamiento.PENDIENTE for cliente in clientes)
    assert repo.obtener_ejecucion(ejecucion.id).estado == "error_sesion"
    assert any(evento.tipo == "error_global" for evento in bus.vaciar())


def test_sin_pendientes_no_abre_navegador(rutas_app):
    repo, ejecucion, configuracion = preparar_ejecucion(rutas_app, contratos=("1234567",))
    cliente = repo.listar_clientes(ejecucion.id)[0]
    repo.actualizar_cliente(cliente.id, estado=EstadoProcesamiento.CONFIRMADO_MANUALMENTE, confirmado_manualmente=True)
    sesion = SesionFalsa()
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, repo=repo, ejecucion=ejecucion, configuracion=configuracion, sesion=sesion
    )
    resultado = orquestador.ejecutar()
    assert resultado == ResultadoJornada.SIN_PENDIENTES
    assert sesion.iniciada is False
    assert epm.asegurar_llamado is False


def test_omitir_un_cliente_no_omite_el_siguiente(rutas_app):
    llamadas = {"total": 0}

    def decidir(control):
        llamadas["total"] += 1
        if llamadas["total"] == 1:
            control.saltar()
        if control.omision_solicitada():
            return "omitido"
        return "confirmado_enter"

    whatsapp = FakeWhatsApp(al_esperar=decidir)
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, whatsapp=whatsapp
    )
    resultado = orquestador.ejecutar()
    assert resultado == ResultadoJornada.COMPLETADA
    clientes = orquestador.repositorio.listar_clientes(orquestador.ejecucion_id)
    assert clientes[0].estado == EstadoProcesamiento.OMITIDO
    assert clientes[1].estado == EstadoProcesamiento.CONFIRMADO_MANUALMENTE
    assert control.omision_solicitada() is False
    assert control.confirmacion_solicitada() is False


def test_confirmacion_desactivada_no_permite_enter(rutas_app):
    repo, ejecucion, configuracion = preparar_ejecucion(rutas_app, contratos=("1234567",))
    configuracion.confirmar_con_enter = False
    whatsapp = FakeWhatsApp(resultado="omitido")
    orquestador, bus, control, sesion, epm, whatsapp = preparar_orquestador(
        rutas_app, repo=repo, ejecucion=ejecucion, configuracion=configuracion, whatsapp=whatsapp
    )
    orquestador.ejecutar()
    assert whatsapp.permitir_enter is False