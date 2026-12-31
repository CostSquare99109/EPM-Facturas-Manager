from contextlib import suppress
from enum import StrEnum

from app.config import enmascarar_contrato, formatear_mensaje, sanitizar_error
from app.core.estados import EstadoProcesamiento
from app.services.errores import (
    ClienteOmitido,
    DetencionSolicitada,
    ErrorAutenticacion,
    ErrorDescarga,
    ErrorNavegador,
    ErrorPortal,
)
from app.services.pdf_service import calcular_hash, generar_jpg_segunda_pagina, guardar_bytes
from app.services.whatsapp import ResultadoConfirmacion
from app.utils.tiempo import ahora_iso


class ResultadoJornada(StrEnum):
    COMPLETADA = "completada"
    DETENIDA = "detenida"
    ERROR_SESION = "error_sesion"
    ERROR_INTERNO = "error_interno"
    SIN_PENDIENTES = "sin_pendientes"


class ErrorSesion(Exception):
    pass


def crear_sesion_por_defecto(rutas, configuracion, headless=False):
    from app.services.navegador import SesionNavegadores

    return SesionNavegadores(rutas, configuracion, headless=headless)


def crear_epm_por_defecto(pagina, configuracion, registrar):
    from app.services.epm import AutomatizadorEPM

    return AutomatizadorEPM(pagina, configuracion, registrar=registrar)


def crear_whatsapp_por_defecto(pagina, configuracion, registrar):
    from app.services.whatsapp import AutomatizadorWhatsApp

    return AutomatizadorWhatsApp(pagina, configuracion, registrar=registrar)


class Orquestador:
    def __init__(
        self,
        rutas,
        repositorio,
        configuracion,
        ejecucion_id,
        bus,
        control,
        fabrica_sesion=None,
        fabrica_epm=None,
        fabrica_whatsapp=None,
        headless=False,
    ):
        self.rutas = rutas
        self.repositorio = repositorio
        self.configuracion = configuracion
        self.ejecucion_id = ejecucion_id
        self.bus = bus
        self.control = control
        self._fabrica_sesion = fabrica_sesion or (
            lambda: crear_sesion_por_defecto(rutas, configuracion, headless=headless)
        )
        self._fabrica_epm = fabrica_epm or crear_epm_por_defecto
        self._fabrica_whatsapp = fabrica_whatsapp or crear_whatsapp_por_defecto

    def _publicar(self, tipo, **datos):
        self.bus.publicar(tipo, **datos)

    def _log(self, mensaje, nivel="info"):
        self._publicar("registro", ejecucion_id=self.ejecucion_id, mensaje=str(mensaje), nivel=nivel)

    @staticmethod
    def _cliente_a_dict(cliente):
        return {
            "id": cliente.id,
            "ejecucion_id": cliente.ejecucion_id,
            "fila_excel": cliente.fila_excel,
            "contrato": cliente.contrato,
            "telefono": cliente.telefono,
            "propietario": cliente.propietario,
            "inquilino": cliente.inquilino,
            "estado": cliente.estado.value,
            "etiqueta_estado": cliente.etiqueta_estado,
            "ruta_pdf": cliente.ruta_pdf,
            "ruta_imagen": cliente.ruta_imagen,
            "hash_pdf": cliente.hash_pdf,
            "error": cliente.error,
            "retrasos": cliente.retrasos,
            "precio": cliente.precio,
            "precio_en_rojo": cliente.precio_en_rojo,
            "confirmado_manualmente": cliente.confirmado_manualmente,
            "fecha_confirmacion": cliente.fecha_confirmacion,
            "fecha_actualizacion": cliente.fecha_actualizacion,
        }

    def _pendientes(self):
        return self.repositorio.listar_clientes(self.ejecucion_id, EstadoProcesamiento.PENDIENTE)

    def _publicar_estadisticas(self):
        estadisticas = self.repositorio.estadisticas(self.ejecucion_id)
        self._publicar("estadisticas", ejecucion_id=self.ejecucion_id, estadisticas=estadisticas)
        return estadisticas

    def _actualizar_cliente(self, cliente, estado=None, **campos):
        if estado is not None:
            campos["estado"] = estado
        actualizado = self.repositorio.actualizar_cliente(cliente.id, **campos)
        self._publicar(
            "cliente_actualizado",
            ejecucion_id=self.ejecucion_id,
            cliente=self._cliente_a_dict(actualizado),
            cliente_actual=self._cliente_a_dict(actualizado),
        )
        self._publicar_estadisticas()
        return actualizado

    @staticmethod
    def _sanitizar(exc, cliente=None):
        contratos = [cliente.contrato] if cliente is not None else []
        telefonos = [cliente.telefono] if cliente is not None else []
        texto = sanitizar_error(str(exc), contratos=contratos, telefonos=telefonos)
        return texto or "Error sin detalle"

    def _registrar_error_global(self, mensaje):
        self.repositorio.registrar_evento(self.ejecucion_id, "error_global", mensaje)
        self._log(mensaje, "error")
        self._publicar("error_global", ejecucion_id=self.ejecucion_id, mensaje=mensaje)

    def _preparar_sesiones(self, epm, whatsapp):
        self._log("Abriendo el portal de EPM en una ventana visible. Inicie sesión manualmente si se solicita.")
        self._publicar("solicitud_login", servicio="epm", mensaje="Inicie sesión manualmente en la ventana de EPM")
        epm.asegurar_acceso_facturas(
            control=self.control,
            al_esperar=lambda: self._publicar(
                "solicitud_login",
                servicio="epm",
                mensaje="Inicie sesión manualmente en la ventana de EPM",
            ),
        )
        self._log("Sesión de EPM verificada.")
        self.repositorio.registrar_evento(self.ejecucion_id, "sesion_verificada", "Sesión de EPM verificada")
        self._publicar("sesion_verificada", servicio="epm")
        self._verificar_detencion()
        self._log("Abriendo WhatsApp Web en una ventana visible. Escanee el código QR si se solicita.")
        self._publicar(
            "solicitud_login",
            servicio="whatsapp",
            mensaje="Inicie sesión en WhatsApp Web escaneando el código QR en la ventana",
        )
        whatsapp.abrir_y_esperar_sesion(
            control=self.control,
            al_esperar=lambda: self._publicar(
                "solicitud_login",
                servicio="whatsapp",
                mensaje="Inicie sesión en WhatsApp Web escaneando el código QR en la ventana",
            ),
        )
        self._log("Sesión de WhatsApp Web verificada.")
        self.repositorio.registrar_evento(
            self.ejecucion_id, "sesion_verificada", "Sesión de WhatsApp Web verificada"
        )
        self._publicar("sesion_verificada", servicio="whatsapp")

    def _verificar_detencion(self):
        self.control.verificar_detencion()

    @staticmethod
    def _paginas_abiertas(epm, whatsapp):
        try:
            if not epm.pagina_abierta():
                return False
            return bool(whatsapp.pagina_abierta())
        except Exception:
            return False

    @staticmethod
    def _descartar_vista_previa(whatsapp):
        with suppress(Exception):
            whatsapp.limpiar_vista_previa()

    def _carpeta_cliente(self, cliente):
        return (
            self.rutas.facturas
            / f"ejecucion_{self.ejecucion_id:04d}"
            / f"cliente_{cliente.id:05d}"
        )

    def _procesar_cliente(self, cliente, epm, whatsapp):
        confirmacion_publicada = False
        try:
            self._actualizar_cliente(cliente, EstadoProcesamiento.CONSULTANDO_EPM, error=None)
            self._verificar_detencion()
            informacion = epm.consultar_y_descargar(cliente.contrato, control=self.control)
            self._actualizar_cliente(cliente, EstadoProcesamiento.DESCARGANDO)
            self._verificar_detencion()
            if isinstance(informacion, dict) and informacion.get("pagada"):
                retrasos = int(informacion.get("retrasos") or 0)
                self._actualizar_cliente(
                    cliente,
                    EstadoProcesamiento.FACTURA_PAGADA,
                    retrasos=retrasos,
                    error=None,
                )
                texto = (
                    "La factura del contrato "
                    + enmascarar_contrato(cliente.contrato)
                    + " aparece pagada en el portal EPM. No se descargó ni se preparó mensaje."
                )
                self._log(texto)
                self.repositorio.registrar_evento(
                    self.ejecucion_id, "factura_pagada", texto, cliente.id
                )
                return "continuar", ""
            datos = informacion.get("datos") if isinstance(informacion, dict) else None
            if not datos:
                raise ErrorDescarga("EPM no entregó los datos del PDF")
            retrasos = int(informacion.get("retrasos") or 0)
            carpeta = self._carpeta_cliente(cliente)
            ruta_pdf = carpeta / f"contrato_{cliente.contrato}.pdf"
            guardar_bytes(datos, ruta_pdf)
            hash_pdf = calcular_hash(datos)
            self._actualizar_cliente(
                cliente,
                EstadoProcesamiento.PROCESANDO_PDF,
                ruta_pdf=str(ruta_pdf),
                hash_pdf=hash_pdf,
                retrasos=retrasos,
            )
            self._verificar_detencion()
            ruta_jpg = carpeta / f"contrato_{cliente.contrato}_pagina2.jpg"
            metricas = generar_jpg_segunda_pagina(ruta_pdf, ruta_jpg, dpi=self.configuracion.dpi_imagen)
            self._log(
                "Segunda página convertida a JPG para el contrato "
                + enmascarar_contrato(cliente.contrato)
                + f" ({metricas.get('ancho')}x{metricas.get('alto')} px)."
            )
            self._actualizar_cliente(
                cliente,
                ruta_imagen=str(ruta_jpg),
                precio=metricas.get("precio"),
                precio_en_rojo=bool(metricas.get("precio_en_rojo")),
            )
            self._verificar_detencion()
            self._actualizar_cliente(cliente, EstadoProcesamiento.PREPARANDO_WHATSAPP)
            mensaje = formatear_mensaje(
                self.configuracion.mensaje,
                cliente.contrato,
                cliente.telefono,
                cliente.propietario,
                cliente.inquilino,
            )
            whatsapp.preparar_mensaje(cliente.telefono, ruta_jpg, mensaje, control=self.control)
            self._verificar_detencion()
            cliente = self._actualizar_cliente(cliente, EstadoProcesamiento.ESPERANDO_CONFIRMACION)
            confirmacion_publicada = True
            self.control.iniciar_espera_confirmacion()
            try:
                self._publicar(
                    "confirmacion_pendiente",
                    ejecucion_id=self.ejecucion_id,
                    cliente=self._cliente_a_dict(cliente),
                )
                self._log(
                    "Vista previa lista en WhatsApp Web para el contrato "
                    + enmascarar_contrato(cliente.contrato)
                    + ". Revise la imagen y confirme manualmente con Enter en WhatsApp o con el botón Confirmar.",
                    "aviso",
                )
                resultado = whatsapp.esperar_confirmacion(
                    self.control, permitir_enter=bool(self.configuracion.confirmar_con_enter)
                )
            finally:
                self.control.limpiar_omision()
                self.control.terminar_espera_confirmacion()
            try:
                resultado = ResultadoConfirmacion(resultado)
            except ValueError:
                resultado = ResultadoConfirmacion.DETENIDO
            self._publicar("confirmacion_resuelta", ejecucion_id=self.ejecucion_id, cliente_id=cliente.id)
            confirmacion_publicada = False
            if resultado in (ResultadoConfirmacion.CONFIRMADO_ENTER, ResultadoConfirmacion.CONFIRMADO_BOTON):
                metodo = (
                    "Enter detectado en WhatsApp Web"
                    if resultado == ResultadoConfirmacion.CONFIRMADO_ENTER
                    else "botón Confirmar de la aplicación (sin detección de Enter)"
                )
                self._actualizar_cliente(
                    cliente,
                    EstadoProcesamiento.CONFIRMADO_MANUALMENTE,
                    confirmado_manualmente=True,
                    fecha_confirmacion=ahora_iso(),
                    error=None,
                )
                texto = (
                    "Confirmación manual registrada para el contrato "
                    + enmascarar_contrato(cliente.contrato)
                    + " mediante "
                    + metodo
                    + ". La aplicación no verifica la entrega ni la lectura del mensaje."
                )
                self._log(texto)
                self.repositorio.registrar_evento(self.ejecucion_id, "confirmacion_manual", texto, cliente.id)
                return "continuar", ""
            if resultado == ResultadoConfirmacion.OMITIDO:
                self._actualizar_cliente(cliente, EstadoProcesamiento.OMITIDO, error=None)
                self._log("Cliente omitido por el usuario para el contrato " + enmascarar_contrato(cliente.contrato) + ".")
                return "continuar", ""
            self._actualizar_cliente(cliente, EstadoProcesamiento.PENDIENTE, error=None)
            self._log("Ejecución detenida: el cliente en curso volvió a pendiente.", "aviso")
            return "detener", ""
        except ClienteOmitido:
            self._publicar_confirmacion_resuelta(confirmacion_publicada, cliente)
            self._descartar_vista_previa(whatsapp)
            self._actualizar_cliente(cliente, EstadoProcesamiento.OMITIDO, error=None)
            self._log("Cliente omitido por el usuario para el contrato " + enmascarar_contrato(cliente.contrato) + ".")
            return "continuar", ""
        except DetencionSolicitada:
            self._publicar_confirmacion_resuelta(confirmacion_publicada, cliente)
            self._descartar_vista_previa(whatsapp)
            self._actualizar_cliente(cliente, EstadoProcesamiento.PENDIENTE, error=None)
            self._log("Ejecución detenida por el usuario: el cliente en curso volvió a pendiente.", "aviso")
            return "detener", ""
        except ErrorAutenticacion as exc:
            self._publicar_confirmacion_resuelta(confirmacion_publicada, cliente)
            self._descartar_vista_previa(whatsapp)
            self._actualizar_cliente(cliente, EstadoProcesamiento.PENDIENTE, error=None)
            return "error_sesion", self._sanitizar(exc, cliente)
        except ErrorNavegador as exc:
            self._publicar_confirmacion_resuelta(confirmacion_publicada, cliente)
            self._descartar_vista_previa(whatsapp)
            self._actualizar_cliente(cliente, EstadoProcesamiento.PENDIENTE, error=None)
            return "error_sesion", self._sanitizar(exc, cliente)
        except Exception as exc:
            self._publicar_confirmacion_resuelta(confirmacion_publicada, cliente)
            if not self._paginas_abiertas(epm, whatsapp):
                self._actualizar_cliente(cliente, EstadoProcesamiento.PENDIENTE, error=None)
                return (
                    "error_sesion",
                    "Se cerró una ventana del navegador durante el procesamiento. Vuelva a iniciar la ejecución.",
                )
            mensaje = self._sanitizar(exc, cliente)
            self._actualizar_cliente(cliente, EstadoProcesamiento.FALLIDO, error=mensaje)
            self.repositorio.registrar_evento(
                self.ejecucion_id,
                "fallo_cliente",
                f"Fallo en el contrato {enmascarar_contrato(cliente.contrato)}: {mensaje}",
                cliente.id,
            )
            self._log(
                "Fallo en el contrato " + enmascarar_contrato(cliente.contrato) + ": " + mensaje,
                "error",
            )
            return "continuar", ""

    def _publicar_confirmacion_resuelta(self, publicada, cliente):
        if publicada:
            self._publicar("confirmacion_resuelta", ejecucion_id=self.ejecucion_id, cliente_id=cliente.id)

    def ejecutar(self):
        pendientes = self._pendientes()
        if not pendientes:
            self._publicar("jornada_sin_pendientes", ejecucion_id=self.ejecucion_id)
            self._log("No hay clientes pendientes en esta ejecución.", "aviso")
            return ResultadoJornada.SIN_PENDIENTES
        self.repositorio.marcar_ejecucion(self.ejecucion_id, "en_curso")
        self.repositorio.registrar_evento(
            self.ejecucion_id,
            "jornada_iniciada",
            f"Jornada iniciada con {len(pendientes)} clientes pendientes",
        )
        self._log(f"Jornada iniciada con {len(pendientes)} clientes pendientes.")
        self._publicar("jornada_iniciada", ejecucion_id=self.ejecucion_id)
        self._publicar_estadisticas()
        sesion = None
        resultado = ResultadoJornada.COMPLETADA
        try:
            self._verificar_detencion()
            try:
                sesion = self._fabrica_sesion()
                sesion.iniciar()
            except DetencionSolicitada:
                raise
            except Exception as exc:
                raise ErrorSesion("No se pudo iniciar el navegador: " + str(exc)) from exc
            try:
                def registrar(mensaje):
                    return self._log(mensaje)

                epm = self._fabrica_epm(sesion.pagina_epm, self.configuracion, registrar)
                whatsapp = self._fabrica_whatsapp(sesion.pagina_whatsapp, self.configuracion, registrar)
            except DetencionSolicitada:
                raise
            except Exception as exc:
                raise ErrorSesion("No se pudo preparar la automatización: " + str(exc)) from exc
            try:
                self._preparar_sesiones(epm, whatsapp)
            except (ErrorAutenticacion, ErrorPortal, ErrorNavegador, ErrorSesion) as exc:
                resultado = ResultadoJornada.ERROR_SESION
                self._registrar_error_global(self._sanitizar(exc))
            except DetencionSolicitada:
                resultado = ResultadoJornada.DETENIDA
                self._log("Ejecución detenida durante la preparación de las sesiones.", "aviso")
            except Exception as exc:
                resultado = ResultadoJornada.ERROR_INTERNO
                self._registrar_error_global("Error inesperado al preparar las sesiones: " + self._sanitizar(exc))
            if resultado == ResultadoJornada.COMPLETADA:
                for cliente in pendientes:
                    if resultado != ResultadoJornada.COMPLETADA:
                        break
                    self.control.esperar_si_pausado()
                    if self.control.detencion_solicitada():
                        resultado = ResultadoJornada.DETENIDA
                        break
                    actual = self.repositorio.obtener_cliente(cliente.id)
                    if actual is None or actual.estado != EstadoProcesamiento.PENDIENTE:
                        continue
                    accion, motivo = self._procesar_cliente(actual, epm, whatsapp)
                    self.control.limpiar_omision()
                    if accion == "detener":
                        resultado = ResultadoJornada.DETENIDA
                    elif accion == "error_sesion":
                        resultado = ResultadoJornada.ERROR_SESION
                        self._registrar_error_global(motivo or "La sesión del navegador se perdió durante la ejecución.")
                if resultado == ResultadoJornada.COMPLETADA and self.control.detencion_solicitada():
                    resultado = ResultadoJornada.DETENIDA
        except DetencionSolicitada:
            resultado = ResultadoJornada.DETENIDA
            self._log("Ejecución detenida antes de iniciar el procesamiento.", "aviso")
        except ErrorSesion as exc:
            resultado = ResultadoJornada.ERROR_SESION
            self._registrar_error_global(self._sanitizar(exc))
        except Exception as exc:
            resultado = ResultadoJornada.ERROR_INTERNO
            self._registrar_error_global("Error inesperado durante la ejecución: " + self._sanitizar(exc))
        finally:
            if sesion is not None:
                with suppress(Exception):
                    sesion.cerrar()
            estado_ejecucion = self._cerrar_jornada(resultado)
        self._publicar(
            "jornada_finalizada",
            ejecucion_id=self.ejecucion_id,
            resultado=resultado.value,
            estado=estado_ejecucion,
        )
        return resultado

    def _cerrar_jornada(self, resultado):
        if resultado == ResultadoJornada.ERROR_SESION:
            estado = "error_sesion"
        elif resultado == ResultadoJornada.ERROR_INTERNO:
            estado = "error"
        else:
            pendientes = len(self._pendientes())
            fallidos = len(self.repositorio.listar_clientes(self.ejecucion_id, EstadoProcesamiento.FALLIDO))
            if pendientes:
                estado = "interrumpida"
            elif fallidos:
                estado = "finalizada_con_errores"
            else:
                estado = "finalizada"
        self.repositorio.marcar_ejecucion(self.ejecucion_id, estado, finalizada=True)
        self.repositorio.registrar_evento(
            self.ejecucion_id, "jornada_finalizada", f"Jornada finalizada con estado {estado}"
        )
        self._publicar_estadisticas()
        self._log(f"Jornada finalizada: {estado}.")
        return estado
