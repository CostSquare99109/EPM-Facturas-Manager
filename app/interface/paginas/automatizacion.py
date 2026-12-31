import threading
from contextlib import suppress
from datetime import datetime
from tkinter import messagebox

import customtkinter as ctk

from app.config import sanitizar_error
from app.core.estados import ESTADOS_FINALES, EstadoProcesamiento, etiqueta_estado
from app.interface.componentes import (
    COLOR_ACENTO,
    COLOR_ACENTO_HOVER,
    COLOR_AVISO,
    COLOR_ERROR,
    COLOR_EXITO,
    COLOR_PRECIO_ROJO,
    COLOR_TEXTO,
    COLOR_TEXTO_SUAVE,
    agregar_registro,
    color_estado,
    crear_panel,
    crear_registro_texto,
    escribir_registro,
    etiqueta_ejecucion,
    etiqueta_suave,
    fuente,
)
from app.interface.paginas.base import PaginaBase
from app.interface.paginas.dashboard import color_ejecucion
from app.services.orquestador import Orquestador
from app.utils.normalizacion import formatear_telefono
from app.utils.tiempo import formatear_fecha


class PaginaAutomatizacion(PaginaBase):
    titulo = "Automatización EPM"
    subtitulo = "Descarga la factura, prepara la vista previa en WhatsApp y registra tu confirmación manual"

    def __init__(self, master, contexto, navegar):
        super().__init__(master, contexto, navegar)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)
        self._cliente_actual = None
        self._confirmacion_pendiente = False
        self._ultimo_aviso_login = None
        self._registro_ejecucion_id = None
        self._construir()

    def _construir(self):
        panel_resumen = crear_panel(self)
        panel_resumen.grid(row=0, column=0, sticky="ew", padx=22, pady=(10, 8))
        panel_resumen.grid_columnconfigure(0, weight=1)
        self._label_ejecucion = ctk.CTkLabel(
            panel_resumen, text="", font=fuente(13, "bold"), text_color=COLOR_TEXTO, anchor="w"
        )
        self._label_ejecucion.grid(row=0, column=0, sticky="w", padx=16, pady=(12, 4))
        self._label_estado_ejecucion = ctk.CTkLabel(
            panel_resumen, text="", font=fuente(13, "bold"), text_color=COLOR_TEXTO, anchor="e"
        )
        self._label_estado_ejecucion.grid(row=0, column=1, sticky="e", padx=16, pady=(12, 4))
        self._barra_progreso = ctk.CTkProgressBar(
            panel_resumen, height=12, corner_radius=6, progress_color=COLOR_ACENTO, fg_color="#e3e9f2"
        )
        self._barra_progreso.grid(row=1, column=0, columnspan=2, sticky="ew", padx=16, pady=(4, 6))
        self._barra_progreso.set(0)
        self._label_contadores = etiqueta_suave(panel_resumen, "")
        self._label_contadores.grid(row=2, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 12))

        panel_cliente = crear_panel(self)
        panel_cliente.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 8))
        panel_cliente.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            panel_cliente, text="Cliente en curso", font=fuente(13, "bold"), text_color=COLOR_TEXTO, anchor="w"
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(10, 4))
        datos = ctk.CTkFrame(panel_cliente, fg_color="transparent")
        datos.grid(row=1, column=0, sticky="ew", padx=16)
        for columna in range(6):
            datos.grid_columnconfigure(columna, weight=1)
        self._cliente_contrato = self._crear_bloque_dato(datos, 0, "Contrato")
        self._cliente_telefono = self._crear_bloque_dato(datos, 1, "Teléfono")
        self._cliente_retrasos = self._crear_bloque_dato(datos, 2, "Retrasos")
        self._cliente_precio = self._crear_bloque_dato(datos, 3, "Precio")
        self._cliente_estado = self._crear_bloque_dato(datos, 4, "Estado")
        self._cliente_confirmacion = self._crear_bloque_dato(datos, 5, "Confirmación manual")
        self._aviso_confirmacion = ctk.CTkLabel(
            panel_cliente,
            text="",
            font=fuente(12, "bold"),
            text_color=COLOR_TEXTO_SUAVE,
            anchor="w",
            justify="left",
        )
        self._aviso_confirmacion.grid(row=2, column=0, sticky="w", padx=16, pady=(8, 10))

        panel_controles = crear_panel(self)
        panel_controles.grid(row=2, column=0, sticky="ew", padx=22, pady=(0, 8))
        panel_controles.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            panel_controles, text="Controles de la jornada", font=fuente(13, "bold"), text_color=COLOR_TEXTO, anchor="w"
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(10, 6))
        botones = ctk.CTkFrame(panel_controles, fg_color="transparent")
        botones.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 4))
        self._boton_iniciar = self._crear_boton(
            botones, "Iniciar / Reanudar", COLOR_ACENTO, COLOR_ACENTO_HOVER, "#ffffff", self._iniciar, 155
        )
        self._boton_iniciar.pack(side="left")
        self._boton_pausar = self._crear_boton(
            botones, "Pausar", "#e7edf5", "#d7e2f0", COLOR_TEXTO, self._pausar, 100
        )
        self._boton_pausar.pack(side="left", padx=(8, 0))
        self._boton_reanudar = self._crear_boton(
            botones, "Reanudar", COLOR_EXITO, "#16632f", "#ffffff", self._reanudar, 105
        )
        self._boton_reanudar.pack(side="left", padx=(8, 0))
        self._boton_saltar = self._crear_boton(
            botones, "Saltar cliente", "#e7edf5", "#d7e2f0", COLOR_TEXTO, self._saltar, 125
        )
        self._boton_saltar.pack(side="left", padx=(8, 0))
        self._boton_detener = self._crear_boton(
            botones, "Detener", COLOR_ERROR, "#9e1f1f", "#ffffff", self._detener, 100
        )
        self._boton_detener.pack(side="left", padx=(8, 0))
        self._boton_confirmar = self._crear_boton(
            botones,
            "Confirmar envío manual",
            COLOR_AVISO,
            "#8f5500",
            "#ffffff",
            self._confirmar_manual,
            190,
        )
        self._boton_confirmar.pack(side="left", padx=(8, 0))
        self._boton_reintentar = self._crear_boton(
            botones,
            "Reintentar fallidos",
            "#e7edf5",
            "#d7e2f0",
            COLOR_TEXTO,
            self._reintentar_fallidos,
            160,
        )
        self._boton_reintentar.pack(side="left", padx=(8, 0))
        etiqueta_suave(
            panel_controles,
            "Iniciar abre dos ventanas visibles (EPM y WhatsApp) para que usted inicie sesión manualmente. "
            "La aplicación nunca pulsa Enviar por sí sola: prepara la vista previa y espera su confirmación.",
        ).grid(row=2, column=0, sticky="w", padx=16, pady=(2, 10))

        contenedor_registro = ctk.CTkFrame(self, fg_color="transparent")
        contenedor_registro.grid(row=3, column=0, sticky="nsew", padx=22, pady=(0, 18))
        contenedor_registro.grid_columnconfigure(0, weight=1)
        contenedor_registro.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(
            contenedor_registro, text="Registro de actividad", font=fuente(13, "bold"), text_color=COLOR_TEXTO, anchor="w"
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))
        self._registro = crear_registro_texto(contenedor_registro, alto=8)
        self._registro["contenedor"].grid(row=1, column=0, sticky="nsew")

    def _crear_bloque_dato(self, parent, columna, titulo):
        titulo_label = etiqueta_suave(
            parent, titulo, font=fuente(11), text_color=COLOR_TEXTO_SUAVE, anchor="w"
        )
        titulo_label.grid(row=0, column=columna, sticky="w", padx=(0, 10))
        valor_label = ctk.CTkLabel(
            parent, text="—", font=fuente(14, "bold"), text_color=COLOR_TEXTO_SUAVE, anchor="w"
        )
        valor_label.grid(row=1, column=columna, sticky="w", padx=(0, 10), pady=(0, 4))
        return valor_label

    def _crear_boton(self, parent, texto, color, color_hover, color_texto, comando, ancho):
        return ctk.CTkButton(
            parent,
            text=texto,
            width=ancho,
            height=36,
            corner_radius=8,
            font=fuente(12, "bold"),
            fg_color=color,
            hover_color=color_hover,
            text_color=color_texto,
            state="disabled",
            command=comando,
        )

    def _agregar_log(self, texto, _nivel="info"):
        hora = datetime.now().astimezone().strftime("%H:%M:%S")
        agregar_registro(self._registro, f"[{hora}] {texto}")

    def _cargar_registro_persistido(self):
        ejecucion_id = self.contexto.ejecucion_id
        if ejecucion_id is None or self.contexto.trabajo_activo():
            return
        if self._registro_ejecucion_id == ejecucion_id:
            return
        eventos = self.contexto.repositorio.listar_eventos(ejecucion_id, 80)
        if eventos:
            lineas = [
                f"[{formatear_fecha(evento.get('creado_en'))}] {evento.get('mensaje')}"
                for evento in eventos
            ]
        else:
            lineas = ["Sin actividad registrada para esta ejecución."]
        escribir_registro(self._registro, lineas)
        self._registro_ejecucion_id = ejecucion_id

    def _actualizar_resumen(self):
        ejecucion = self.contexto.ejecucion_actual()
        if ejecucion is None:
            self._label_ejecucion.configure(text="No hay una ejecución seleccionada. Registre clientes para comenzar.")
            self._label_estado_ejecucion.configure(text="")
            self._barra_progreso.set(0)
            self._label_contadores.configure(text="")
            return
        estadisticas = self.contexto.repositorio.estadisticas(ejecucion.id)
        self._label_ejecucion.configure(text=f"Ejecución #{ejecucion.id}")
        self._label_estado_ejecucion.configure(
            text="Estado: " + etiqueta_ejecucion(ejecucion.estado),
            text_color=color_ejecucion(ejecucion.estado),
        )
        self._barra_progreso.set(estadisticas["progreso"])
        self._label_contadores.configure(
            text=(
                f"Total: {estadisticas['total']} · Confirmados manualmente: {estadisticas['confirmados']} · "
                f"Facturas pagadas: {estadisticas['pagadas']} · "
                f"Pendientes: {estadisticas['pendientes']} · En proceso: {estadisticas['en_curso']} · "
                f"Fallidos: {estadisticas['errores']} · Omitidos: {estadisticas['omitidos']} · "
                f"PDF: {estadisticas['descargadas']} · JPG: {estadisticas['imagenes']}"
            )
        )

    def _mostrar_cliente_actual(self):
        if self._cliente_actual is None:
            for etiqueta in (
                self._cliente_contrato,
                self._cliente_telefono,
                self._cliente_retrasos,
                self._cliente_precio,
                self._cliente_estado,
                self._cliente_confirmacion,
            ):
                etiqueta.configure(text="—", text_color=COLOR_TEXTO_SUAVE)
        else:
            datos = self._cliente_actual
            self._cliente_contrato.configure(text=datos.get("contrato") or "—", text_color=COLOR_TEXTO)
            self._cliente_telefono.configure(
                text=formatear_telefono(datos.get("telefono") or ""), text_color=COLOR_TEXTO
            )
            retrasos = datos.get("retrasos") or 0
            self._cliente_retrasos.configure(
                text=str(retrasos),
                text_color=COLOR_ERROR if retrasos > 0 else COLOR_TEXTO,
            )
            precio = datos.get("precio") or ""
            if precio:
                self._cliente_precio.configure(
                    text=precio,
                    text_color=COLOR_PRECIO_ROJO if datos.get("precio_en_rojo") else COLOR_TEXTO,
                )
            else:
                self._cliente_precio.configure(text="—", text_color=COLOR_TEXTO_SUAVE)
            estado = datos.get("estado", "")
            self._cliente_estado.configure(text=etiqueta_estado(estado), text_color=color_estado(estado))
            if datos.get("confirmado_manualmente"):
                fecha = formatear_fecha(datos.get("fecha_confirmacion"))
                self._cliente_confirmacion.configure(
                    text="Sí · " + fecha if fecha else "Sí", text_color=COLOR_EXITO
                )
            else:
                self._cliente_confirmacion.configure(text="No", text_color=COLOR_TEXTO_SUAVE)
        if self._confirmacion_pendiente and self._cliente_actual is not None:
            contrato = self._cliente_actual.get("contrato", "")
            self._aviso_confirmacion.configure(
                text=(
                    f"Acción requerida: revise la vista previa en WhatsApp Web para el contrato {contrato}. "
                    "Pulse Enter en WhatsApp para enviar o, si ya lo envió manualmente, use 'Confirmar envío manual'."
                ),
                text_color=COLOR_AVISO,
            )
        else:
            self._aviso_confirmacion.configure(
                text="Sin confirmaciones pendientes. La aplicación nunca envía mensajes por sí sola.",
                text_color=COLOR_TEXTO_SUAVE,
            )

    def _actualizar_botones(self):
        activo = self.contexto.trabajo_activo()
        control = self.contexto.control
        detenido = control.detencion_solicitada()
        pausado = control.pausa_activa()
        ejecucion_id = self.contexto.ejecucion_id
        estadisticas = (
            self.contexto.repositorio.estadisticas(ejecucion_id) if ejecucion_id is not None else None
        )
        hay_pendientes = bool(estadisticas and estadisticas["pendientes"] > 0)
        hay_fallidos = bool(estadisticas and estadisticas["errores"] > 0)
        self._boton_iniciar.configure(
            state="normal" if (ejecucion_id is not None and hay_pendientes and not activo) else "disabled"
        )
        self._boton_pausar.configure(state="normal" if (activo and not pausado and not detenido) else "disabled")
        self._boton_reanudar.configure(state="normal" if (activo and pausado and not detenido) else "disabled")
        self._boton_saltar.configure(state="normal" if (activo and not detenido) else "disabled")
        self._boton_detener.configure(state="normal" if (activo and not detenido) else "disabled")
        self._boton_confirmar.configure(
            state="normal"
            if (activo and self._confirmacion_pendiente and not detenido)
            else "disabled"
        )
        self._boton_reintentar.configure(
            state="normal" if (ejecucion_id is not None and hay_fallidos and not activo) else "disabled"
        )

    def _iniciar(self):
        if self.contexto.trabajo_activo():
            return
        ejecucion = self.contexto.ejecucion_actual()
        if ejecucion is None:
            messagebox.showwarning("Sin ejecución", "Seleccione o cree una ejecución primero.")
            return
        try:
            self.contexto.configuracion.validar()
        except Exception as exc:
            messagebox.showerror(
                "Configuración no válida",
                f"{exc}\n\nRevise la sección Configuración antes de iniciar.",
            )
            return
        pendientes = self.contexto.repositorio.listar_clientes(ejecucion.id, EstadoProcesamiento.PENDIENTE)
        if not pendientes:
            messagebox.showinfo(
                "Sin pendientes",
                "No hay clientes pendientes en esta ejecución. Si hay clientes fallidos, use 'Reintentar fallidos'.",
            )
            return
        mensaje = (
            f"Se procesarán {len(pendientes)} clientes pendientes de la ejecución #{ejecucion.id}.\n\n"
            "Se abrirán dos ventanas de Chromium: EPM y WhatsApp Web.\n"
            "- Inicie sesión manualmente en ambas si se solicita (WhatsApp puede pedir código QR).\n"
            "- En la ventana de EPM elija el tipo de consulta 'Facturas Inscritas' cuando se solicite.\n"
            "- La aplicación consultará cada contrato y preparará el chat con la imagen JPG y el mensaje.\n"
            "- Usted deberá revisar la vista previa y enviar el mensaje manualmente en WhatsApp.\n"
            "- La aplicación registrará la confirmación cuando detecte Enter en WhatsApp o cuando use el botón "
            "Confirmar envío manual. Nunca envía mensajes por sí sola ni puede verificar la entrega.\n\n"
            "¿Desea iniciar ahora?"
        )
        if not messagebox.askokcancel("Iniciar automatización", mensaje):
            return
        self.contexto.control.reiniciar()
        self._cliente_actual = None
        self._confirmacion_pendiente = False
        self._ultimo_aviso_login = None
        self._registro_ejecucion_id = ejecucion.id
        self._agregar_log("Iniciando jornada. Abriendo navegadores...")
        hilo = threading.Thread(
            target=self._trabajar, args=(ejecucion.id,), name="jornada-epm", daemon=True
        )
        self.contexto.hilo = hilo
        hilo.start()
        self._actualizar_resumen()
        self._mostrar_cliente_actual()
        self._actualizar_botones()

    def _trabajar(self, ejecucion_id):
        try:
            orquestador = Orquestador(
                self.contexto.rutas,
                self.contexto.repositorio,
                self.contexto.configuracion,
                ejecucion_id,
                self.contexto.bus,
                self.contexto.control,
            )
            orquestador.ejecutar()
        except Exception as exc:
            mensaje = sanitizar_error(str(exc)) or "Error sin detalle"
            with suppress(Exception):
                self.contexto.repositorio.registrar_evento(ejecucion_id, "error_hilo", mensaje)
            self.contexto.bus.publicar(
                "error_global",
                ejecucion_id=ejecucion_id,
                mensaje="Error inesperado en el hilo de trabajo: " + mensaje,
            )
            self.contexto.bus.publicar(
                "jornada_finalizada",
                ejecucion_id=ejecucion_id,
                resultado="error_interno",
                estado="error",
            )

    def _pausar(self):
        self.contexto.control.pausar()
        self._agregar_log("Pausa solicitada: se aplicará antes de iniciar el siguiente cliente.")
        self._actualizar_botones()

    def _reanudar(self):
        self.contexto.control.reanudar()
        self._agregar_log("Ejecución reanudada.")
        self._actualizar_botones()

    def _saltar(self):
        if not self.contexto.trabajo_activo():
            return
        self.contexto.control.saltar()
        self._agregar_log("Omisión solicitada para el cliente en curso. Se aplicará en el próximo punto de control.")
        if self.contexto.control.pausa_activa():
            self._agregar_log("La ejecución está pausada; pulse Reanudar para aplicar la omisión.")
        self._actualizar_botones()

    def _detener(self):
        if not self.contexto.trabajo_activo():
            return
        if not messagebox.askokcancel(
            "Detener ejecución",
            "¿Desea detener la ejecución?\n\nEl cliente en curso volverá a quedar pendiente y la vista previa "
            "de WhatsApp se descartará. Los clientes ya confirmados manualmente no se modifican.",
        ):
            return
        self.contexto.control.detener()
        self._confirmacion_pendiente = False
        self._agregar_log(
            "Detención solicitada. Esperando a que la automatización termine la operación en curso..."
        )
        self._mostrar_cliente_actual()
        self._actualizar_botones()

    def _confirmar_manual(self):
        if not (self.contexto.trabajo_activo() and self._confirmacion_pendiente):
            return
        cliente = self._cliente_actual or {}
        contrato = cliente.get("contrato", "")
        mensaje = (
            f"¿Ya envió manualmente en WhatsApp Web la imagen y el mensaje del contrato {contrato}?\n\n"
            "Use esta opción solo si el envío ya se realizó en WhatsApp. La aplicación registrará la "
            "confirmación, pero no puede verificar la entrega ni la lectura del mensaje."
        )
        if not messagebox.askokcancel("Confirmar envío manual", mensaje):
            return
        self.contexto.control.confirmar()
        self._confirmacion_pendiente = False
        self._agregar_log(
            "Confirmación manual enviada a la automatización mediante el botón (sin detección de Enter)."
        )
        self._mostrar_cliente_actual()
        self._actualizar_botones()

    def _reintentar_fallidos(self):
        if self.contexto.trabajo_activo() or self.contexto.ejecucion_id is None:
            return
        cantidad = self.contexto.repositorio.reiniciar_fallidos(self.contexto.ejecucion_id)
        if not cantidad:
            messagebox.showinfo("Reintentar fallidos", "No hay clientes fallidos para reintentar.")
            self._actualizar_botones()
            return
        self._agregar_log(f"{cantidad} clientes fallidos volvieron a estado pendiente.")
        self._actualizar_resumen()
        self._actualizar_botones()
        self._iniciar()

    def al_evento(self, evento):
        ejecucion_id = self.contexto.ejecucion_id
        if evento.tipo == "registro":
            if evento.datos.get("ejecucion_id") == ejecucion_id:
                self._agregar_log(evento.datos.get("mensaje", ""), evento.datos.get("nivel", "info"))
            return
        if evento.tipo == "error_global":
            if evento.datos.get("ejecucion_id") == ejecucion_id:
                self._agregar_log("ERROR: " + evento.datos.get("mensaje", ""), "error")
            return
        if evento.tipo == "solicitud_login":
            texto = evento.datos.get("mensaje", "")
            if texto and texto != self._ultimo_aviso_login:
                self._ultimo_aviso_login = texto
                self._agregar_log(texto, "aviso")
            return
        if evento.tipo == "sesion_verificada":
            self._ultimo_aviso_login = None
            return
        if evento.tipo == "jornada_iniciada":
            if evento.datos.get("ejecucion_id") == ejecucion_id:
                self._actualizar_resumen()
                self._actualizar_botones()
            return
        if evento.tipo == "cliente_actualizado":
            datos = evento.datos.get("cliente") or {}
            if datos.get("ejecucion_id") != ejecucion_id:
                return
            self._cliente_actual = datos
            estado = datos.get("estado")
            if estado == EstadoProcesamiento.ESPERANDO_CONFIRMACION.value:
                self._confirmacion_pendiente = True
            elif estado == EstadoProcesamiento.PENDIENTE.value or estado in {
                item.value for item in ESTADOS_FINALES
            }:
                self._confirmacion_pendiente = False
            self._mostrar_cliente_actual()
            self._actualizar_resumen()
            self._actualizar_botones()
            return
        if evento.tipo == "confirmacion_pendiente":
            datos = evento.datos.get("cliente") or {}
            if datos.get("ejecucion_id") == ejecucion_id:
                self._cliente_actual = datos
                self._confirmacion_pendiente = True
                self._mostrar_cliente_actual()
                self._actualizar_botones()
            return
        if evento.tipo == "confirmacion_resuelta":
            if evento.datos.get("ejecucion_id") == ejecucion_id:
                self._confirmacion_pendiente = False
                self._mostrar_cliente_actual()
                self._actualizar_botones()
            return
        if evento.tipo == "jornada_finalizada":
            if evento.datos.get("ejecucion_id") == ejecucion_id:
                self._confirmacion_pendiente = False
                self._cliente_actual = None
                self._ultimo_aviso_login = None
                self._mostrar_cliente_actual()
                self._actualizar_resumen()
                self._actualizar_botones()
            return
        if (
            evento.tipo == "jornada_sin_pendientes"
            and evento.datos.get("ejecucion_id") == ejecucion_id
        ):
            self._actualizar_resumen()
            self._actualizar_botones()

    def al_mostrar(self):
        self.visible = True
        if not self.contexto.trabajo_activo():
            self._cliente_actual = None
            self._confirmacion_pendiente = False
            self._ultimo_aviso_login = None
        self._actualizar_resumen()
        self._mostrar_cliente_actual()
        self._actualizar_botones()
        self._cargar_registro_persistido()

    def al_cambiar_contexto(self):
        if not self.contexto.trabajo_activo():
            self._cliente_actual = None
            self._confirmacion_pendiente = False
            self._ultimo_aviso_login = None
            self._registro_ejecucion_id = None
            escribir_registro(self._registro, [])
            self._cargar_registro_persistido()
        self._actualizar_resumen()
        self._mostrar_cliente_actual()
        self._actualizar_botones()
