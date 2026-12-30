from dataclasses import fields
from tkinter import messagebox

import customtkinter as ctk

from app.config import (
    CANALES_NAVEGADOR,
    Configuracion,
    ErrorConfiguracion,
    guardar_configuracion,
)
from app.interface.componentes import (
    COLOR_ACENTO,
    COLOR_ACENTO_HOVER,
    COLOR_ERROR,
    COLOR_EXITO,
    COLOR_FONDO,
    COLOR_TEXTO,
    COLOR_TEXTO_SUAVE,
    abrir_ruta,
    crear_panel,
    etiqueta_suave,
    fuente,
)
from app.interface.paginas.base import PaginaBase

CAMPOS_NUMERICOS = [
    ("dpi_imagen", "DPI de la imagen JPG", "Resolución de la segunda página convertida a JPG (72 a 300)."),
    ("tiempo_espera_login_epm", "Espera de inicio de sesión EPM (s)", "Tiempo máximo para que usted inicie sesión en EPM."),
    (
        "tiempo_espera_login_whatsapp",
        "Espera de inicio de sesión WhatsApp (s)",
        "Tiempo máximo para escanear el código QR de WhatsApp Web.",
    ),
    ("tiempo_espera_descarga", "Espera de descarga (s)", "Tiempo máximo para descargar el PDF de la factura."),
    ("tiempo_espera_chat", "Espera de chat (s)", "Tiempo máximo para que se abra el chat del cliente."),
    ("tiempo_espera_resultado_epm", "Espera de resultado EPM (s)", "Tiempo máximo para que EPM muestre la factura consultada."),
    ("reintentos_epm", "Reintentos de consulta EPM", "Número de intentos ante fallos de consulta en EPM (1 a 5)."),
]


class PaginaConfiguracion(PaginaBase):
    titulo = "Configuración"
    subtitulo = "Mensaje, direcciones, tiempos de espera y carpeta local de datos"

    def __init__(self, master, contexto, navegar):
        super().__init__(master, contexto, navegar)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._variables = {}
        self._construir()
        self._cargar_formulario(self.contexto.configuracion)

    def _construir(self):
        columna_izquierda = ctk.CTkScrollableFrame(self, fg_color=COLOR_FONDO)
        columna_izquierda.grid(row=0, column=0, sticky="nsew", padx=(22, 8), pady=(10, 10))
        columna_izquierda.grid_columnconfigure(0, weight=1)
        columna_derecha = ctk.CTkScrollableFrame(self, fg_color=COLOR_FONDO)
        columna_derecha.grid(row=0, column=1, sticky="nsew", padx=(8, 22), pady=(10, 10))
        columna_derecha.grid_columnconfigure(0, weight=1)

        panel_mensaje = crear_panel(columna_izquierda)
        panel_mensaje.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        panel_mensaje.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            panel_mensaje,
            text="Mensaje para WhatsApp",
            font=fuente(14, "bold"),
            text_color=COLOR_TEXTO,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 4))
        etiqueta_suave(
            panel_mensaje,
            "Use {contrato} y {telefono} como campos dinámicos. Máximo 4000 caracteres. "
            "El mensaje se escribe en el chat, pero usted lo envía manualmente.",
            wraplength=480,
        ).grid(row=1, column=0, sticky="w", padx=16, pady=(0, 8))
        self._texto_mensaje = ctk.CTkTextbox(
            panel_mensaje,
            height=150,
            corner_radius=8,
            border_width=1,
            border_color="#c7d2e0",
            fg_color="#f5f8fc",
            text_color=COLOR_TEXTO,
            font=fuente(13),
            wrap="word",
        )
        self._texto_mensaje.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 12))

        panel_urls = crear_panel(columna_izquierda)
        panel_urls.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        panel_urls.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            panel_urls,
            text="Direcciones https",
            font=fuente(14, "bold"),
            text_color=COLOR_TEXTO,
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(12, 8))
        self._entrada_url_epm_inicio = self._agregar_entrada(
            panel_urls, 1, "url_epm_inicio", "Inicio EPM"
        )
        self._entrada_url_epm_facturas = self._agregar_entrada(
            panel_urls, 2, "url_epm_facturas", "Facturas EPM"
        )
        self._entrada_url_whatsapp = self._agregar_entrada(
            panel_urls, 3, "url_whatsapp", "WhatsApp Web"
        )
        ctk.CTkLabel(
            panel_urls,
            text="Navegador",
            font=fuente(12),
            text_color=COLOR_TEXTO,
            anchor="w",
        ).grid(row=4, column=0, sticky="w", padx=(16, 10), pady=(4, 12))
        self._etiquetas_canal = {etiqueta: clave for clave, etiqueta in CANALES_NAVEGADOR.items()}
        self._menu_canal = ctk.CTkOptionMenu(
            panel_urls,
            values=list(self._etiquetas_canal.keys()),
            height=34,
            font=fuente(12),
            fg_color="#e7edf5",
            button_color="#c7d5e8",
            button_hover_color="#b5c8e2",
            text_color=COLOR_TEXTO,
            dropdown_font=fuente(12),
        )
        self._menu_canal.grid(row=4, column=1, sticky="ew", padx=(0, 16), pady=(4, 12))
        etiqueta_suave(
            panel_urls,
            "Chromium incluido es la opción recomendada. Microsoft Edge y Google Chrome requieren tenerlos instalados.",
            wraplength=480,
        ).grid(row=5, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 12))
        self._variables["url_epm_inicio"] = self._entrada_url_epm_inicio
        self._variables["url_epm_facturas"] = self._entrada_url_epm_facturas
        self._variables["url_whatsapp"] = self._entrada_url_whatsapp

        panel_tiempos = crear_panel(columna_derecha)
        panel_tiempos.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        panel_tiempos.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            panel_tiempos,
            text="Tiempos y procesamiento",
            font=fuente(14, "bold"),
            text_color=COLOR_TEXTO,
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(12, 8))
        fila = 1
        for clave, titulo, ayuda in CAMPOS_NUMERICOS:
            ctk.CTkLabel(
                panel_tiempos, text=titulo, font=fuente(12), text_color=COLOR_TEXTO, anchor="w"
            ).grid(row=fila, column=0, sticky="w", padx=(16, 10), pady=(2, 0))
            entrada = ctk.CTkEntry(
                panel_tiempos,
                width=110,
                height=32,
                corner_radius=8,
                font=fuente(12),
                fg_color="#f5f8fc",
                border_color="#c7d2e0",
                text_color=COLOR_TEXTO,
            )
            entrada.grid(row=fila, column=1, sticky="w", padx=(0, 16), pady=(2, 0))
            etiqueta_suave(panel_tiempos, ayuda, wraplength=420).grid(
                row=fila + 1, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 6)
            )
            self._variables[clave] = entrada
            fila += 2
        self._interruptor_enter = ctk.CTkSwitch(
            panel_tiempos,
            text="Detectar Enter en WhatsApp como confirmación manual",
            font=fuente(12),
            text_color=COLOR_TEXTO,
            progress_color=COLOR_EXITO,
        )
        self._interruptor_enter.grid(row=fila, column=0, columnspan=2, sticky="w", padx=16, pady=(4, 4))
        etiqueta_suave(
            panel_tiempos,
            "Si desactiva esta opción, solo el botón 'Confirmar envío manual' de Automatización EPM registra la confirmación.",
            wraplength=460,
        ).grid(row=fila + 1, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 12))

        panel_acciones = crear_panel(columna_derecha)
        panel_acciones.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        panel_acciones.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            panel_acciones,
            text="Guardar y mantenimiento",
            font=fuente(14, "bold"),
            text_color=COLOR_TEXTO,
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(12, 8))
        botones = ctk.CTkFrame(panel_acciones, fg_color="transparent")
        botones.grid(row=1, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 8))
        ctk.CTkButton(
            botones,
            text="Guardar cambios",
            width=150,
            height=36,
            corner_radius=8,
            font=fuente(12, "bold"),
            fg_color=COLOR_ACENTO,
            hover_color=COLOR_ACENTO_HOVER,
            command=self._guardar,
        ).pack(side="left")
        ctk.CTkButton(
            botones,
            text="Restaurar predeterminados",
            width=200,
            height=36,
            corner_radius=8,
            font=fuente(12),
            fg_color="transparent",
            text_color=COLOR_TEXTO,
            border_width=1,
            border_color="#c7d2e0",
            hover_color="#e8eef6",
            command=self._restaurar,
        ).pack(side="left", padx=(8, 0))
        self._mensaje_estado = ctk.CTkLabel(
            panel_acciones,
            text="",
            font=fuente(12, "bold"),
            text_color=COLOR_TEXTO_SUAVE,
            anchor="w",
        )
        self._mensaje_estado.grid(row=2, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 6))

        panel_rutas = crear_panel(columna_derecha)
        panel_rutas.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        panel_rutas.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            panel_rutas,
            text="Carpetas locales",
            font=fuente(14, "bold"),
            text_color=COLOR_TEXTO,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 6))
        rutas = self.contexto.rutas
        datos = [
            ("Carpeta de datos", rutas.base),
            ("Facturas (PDF y JPG)", rutas.facturas),
            ("Perfil de EPM", rutas.perfil_epm),
            ("Perfil de WhatsApp", rutas.perfil_whatsapp),
        ]
        for indice, (titulo, ruta) in enumerate(datos, start=1):
            fila_ruta = ctk.CTkFrame(panel_rutas, fg_color="transparent")
            fila_ruta.grid(row=indice, column=0, sticky="ew", padx=16, pady=(0, 4))
            fila_ruta.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(
                fila_ruta,
                text=titulo,
                font=fuente(12, "bold"),
                text_color=COLOR_TEXTO,
                anchor="w",
            ).grid(row=0, column=0, sticky="w")
            ctk.CTkLabel(
                fila_ruta,
                text=str(ruta),
                font=fuente(11),
                text_color=COLOR_TEXTO_SUAVE,
                anchor="w",
                justify="left",
                wraplength=420,
            ).grid(row=1, column=0, sticky="w")
            ctk.CTkButton(
                fila_ruta,
                text="Abrir",
                width=70,
                height=28,
                corner_radius=8,
                font=fuente(11),
                fg_color="transparent",
                text_color=COLOR_ACENTO,
                border_width=1,
                border_color=COLOR_ACENTO,
                hover_color="#e3edfb",
                command=lambda ruta=ruta: self._abrir_carpeta(ruta),
            ).grid(row=0, column=1, rowspan=2, padx=(10, 0))
        etiqueta_suave(
            panel_rutas,
            "Los perfiles de navegador contienen sus sesiones iniciadas. "
            "No comparta estas carpetas ni las incluya en repositorios.",
            wraplength=460,
        ).grid(row=len(datos) + 1, column=0, sticky="w", padx=16, pady=(6, 12))

    def _agregar_entrada(self, parent, fila, clave, titulo):
        ctk.CTkLabel(
            parent, text=titulo, font=fuente(12), text_color=COLOR_TEXTO, anchor="w"
        ).grid(row=fila, column=0, sticky="w", padx=(16, 10), pady=(2, 8))
        entrada = ctk.CTkEntry(
            parent,
            height=34,
            corner_radius=8,
            font=fuente(12),
            fg_color="#f5f8fc",
            border_color="#c7d2e0",
            text_color=COLOR_TEXTO,
        )
        entrada.grid(row=fila, column=1, sticky="ew", padx=(0, 16), pady=(2, 8))
        return entrada

    def _abrir_carpeta(self, ruta):
        if not abrir_ruta(ruta):
            messagebox.showwarning("Carpeta no disponible", "No se pudo abrir la carpeta:\n" + str(ruta))

    def _cargar_formulario(self, configuracion):
        self._texto_mensaje.delete("1.0", "end")
        self._texto_mensaje.insert("1.0", configuracion.mensaje)
        for clave, widget in self._variables.items():
            valor = getattr(configuracion, clave)
            if isinstance(widget, ctk.CTkEntry):
                widget.delete(0, "end")
                widget.insert(0, str(valor))
        etiqueta_canal = CANALES_NAVEGADOR.get(configuracion.canal_navegador, "Chromium incluido")
        self._menu_canal.set(etiqueta_canal)
        if configuracion.confirmar_con_enter:
            self._interruptor_enter.select()
        else:
            self._interruptor_enter.deselect()

    def _leer_formulario(self):
        datos = self.contexto.configuracion.a_dict()
        datos["mensaje"] = self._texto_mensaje.get("1.0", "end").strip()
        for clave, widget in self._variables.items():
            if isinstance(widget, ctk.CTkEntry):
                datos[clave] = widget.get().strip()
        datos["canal_navegador"] = self._etiquetas_canal.get(self._menu_canal.get(), "chromium")
        datos["confirmar_con_enter"] = bool(self._interruptor_enter.get())
        return datos

    def _guardar(self):
        if self.contexto.trabajo_activo():
            messagebox.showwarning(
                "Ejecución en curso",
                "Hay una jornada en marcha. Deténgala antes de cambiar la configuración.",
            )
            return
        try:
            nueva = Configuracion.desde_dict(self._leer_formulario())
            guardar_configuracion(self.contexto.rutas.configuracion, nueva)
        except (ErrorConfiguracion, OSError, ValueError) as exc:
            self._mensaje_estado.configure(text="No se guardó: " + str(exc), text_color=COLOR_ERROR)
            messagebox.showerror("Configuración no válida", str(exc))
            return
        for campo in fields(Configuracion):
            setattr(self.contexto.configuracion, campo.name, getattr(nueva, campo.name))
        self._cargar_formulario(self.contexto.configuracion)
        self._mensaje_estado.configure(
            text="Configuración guardada correctamente.", text_color=COLOR_EXITO
        )
        self.contexto.notificar()

    def _restaurar(self):
        if self.contexto.trabajo_activo():
            messagebox.showwarning(
                "Ejecución en curso",
                "Hay una jornada en marcha. Deténgala antes de cambiar la configuración.",
            )
            return
        if not messagebox.askokcancel(
            "Restaurar predeterminados",
            "¿Restaurar el mensaje, las direcciones y los tiempos predeterminados?\n\n"
            "Se conservarán el último Excel usado y las preferencias de carpetas.",
        ):
            return
        predeterminada = Configuracion()
        actual = self.contexto.configuracion
        predeterminada.ultimo_excel = actual.ultimo_excel
        predeterminada.ultima_hoja = actual.ultima_hoja
        predeterminada.ultima_columna_contrato = actual.ultima_columna_contrato
        predeterminada.ultima_columna_telefono = actual.ultima_columna_telefono
        self._cargar_formulario(predeterminada)
        self._mensaje_estado.configure(
            text="Valores predeterminados cargados. Pulse Guardar cambios para aplicarlos.",
            text_color=COLOR_TEXTO_SUAVE,
        )

    def al_mostrar(self):
        self.visible = True
        if not self._mensaje_estado.cget("text"):
            self._cargar_formulario(self.contexto.configuracion)

    def al_cambiar_contexto(self):
        pass
