import customtkinter as ctk

from app.config import ErrorConfiguracion, formatear_mensaje
from app.interface.componentes import (
    COLOR_ACENTO,
    COLOR_ACENTO_HOVER,
    COLOR_AVISO,
    COLOR_EXITO,
    COLOR_TEXTO,
    COLOR_TEXTO_SUAVE,
    crear_panel,
    etiqueta_suave,
    fuente,
)
from app.interface.paginas.base import PaginaBase
from app.utils.tiempo import formatear_fecha

PASOS = [
    "1. La aplicación abre el chat del teléfono del cliente y verifica que el número solicitado sea el correcto.",
    "2. Adjunta el JPG de la segunda página de la factura y escribe el mensaje configurado.",
    "3. Usted revisa la imagen y el texto en WhatsApp Web y envía manualmente con Enter.",
    "4. La aplicación detecta el Enter o registra su confirmación con el botón de la sección Automatización EPM. "
    "El estado es 'Confirmado manualmente': nunca afirma que el mensaje haya sido entregado o leído.",
    "5. Si no se detecta el Enter, use 'Confirmar envío manual' únicamente después de haber enviado el mensaje en WhatsApp.",
]


class PaginaWhatsApp(PaginaBase):
    titulo = "WhatsApp"
    subtitulo = "Vista previa del mensaje, estado de la sesión y reglas de confirmación manual"

    def __init__(self, master, contexto, navegar):
        super().__init__(master, contexto, navegar)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._opciones = {}
        self._construir()

    def _construir(self):
        columnas = ctk.CTkFrame(self, fg_color="transparent")
        columnas.grid(row=0, column=0, sticky="nsew", padx=22, pady=(10, 8))
        columnas.grid_columnconfigure(0, weight=1, uniform="col")
        columnas.grid_columnconfigure(1, weight=1, uniform="col")
        columnas.grid_rowconfigure(0, weight=1)

        panel_flujo = crear_panel(columnas)
        panel_flujo.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        panel_flujo.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            panel_flujo,
            text="Flujo de confirmación manual",
            font=fuente(15, "bold"),
            text_color=COLOR_TEXTO,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(14, 8))
        for indice, paso in enumerate(PASOS, start=1):
            etiqueta = ctk.CTkLabel(
                panel_flujo,
                text=paso,
                font=fuente(12),
                text_color=COLOR_TEXTO,
                anchor="w",
                justify="left",
                wraplength=420,
            )
            etiqueta.grid(row=indice, column=0, sticky="w", padx=16, pady=(0, 10))
        ctk.CTkLabel(
            panel_flujo,
            text="La aplicación no pulsa Enviar, no programa envíos y no automatiza la confirmación.",
            font=fuente(12, "bold"),
            text_color=COLOR_AVISO,
            anchor="w",
            justify="left",
            wraplength=420,
        ).grid(row=len(PASOS) + 1, column=0, sticky="w", padx=16, pady=(4, 14))

        panel_vista = crear_panel(columnas)
        panel_vista.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        panel_vista.grid_columnconfigure(0, weight=1)
        panel_vista.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(
            panel_vista,
            text="Vista previa del mensaje",
            font=fuente(15, "bold"),
            text_color=COLOR_TEXTO,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(14, 6))
        fila_selector = ctk.CTkFrame(panel_vista, fg_color="transparent")
        fila_selector.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))
        fila_selector.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            fila_selector, text="Cliente:", font=fuente(12), text_color=COLOR_TEXTO
        ).grid(row=0, column=0, padx=(0, 8))
        self._menu_cliente = ctk.CTkOptionMenu(
            fila_selector,
            values=["Sin clientes"],
            width=260,
            height=34,
            font=fuente(12),
            fg_color="#e7edf5",
            button_color="#c7d5e8",
            button_hover_color="#b5c8e2",
            text_color=COLOR_TEXTO,
            dropdown_font=fuente(12),
            command=self._al_cambiar_cliente,
        )
        self._menu_cliente.set("Sin clientes")
        self._menu_cliente.grid(row=0, column=1, sticky="w")
        ctk.CTkButton(
            fila_selector,
            text="Actualizar",
            width=100,
            height=34,
            corner_radius=8,
            font=fuente(12, "bold"),
            fg_color=COLOR_ACENTO,
            hover_color=COLOR_ACENTO_HOVER,
            command=self.refrescar,
        ).grid(row=0, column=2, padx=(8, 0))
        self._texto_mensaje = ctk.CTkTextbox(
            panel_vista,
            height=190,
            corner_radius=8,
            border_width=1,
            border_color="#c7d2e0",
            fg_color="#f5f8fc",
            text_color=COLOR_TEXTO,
            font=fuente(13),
            wrap="word",
        )
        self._texto_mensaje.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 8))
        self._texto_mensaje.configure(state="disabled")
        self._nota_vista = etiqueta_suave(
            panel_vista,
            "La vista previa usa la plantilla configurada. El mensaje real se calcula al preparar cada cliente.",
            wraplength=420,
        )
        self._nota_vista.grid(row=3, column=0, sticky="w", padx=16, pady=(0, 14))

        panel_sesion = crear_panel(self)
        panel_sesion.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 8))
        panel_sesion.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            panel_sesion,
            text="Última sesión verificada",
            font=fuente(15, "bold"),
            text_color=COLOR_TEXTO,
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(12, 6))
        self._estado_epm = ctk.CTkLabel(
            panel_sesion, text="EPM: —", font=fuente(12), text_color=COLOR_TEXTO_SUAVE, anchor="w"
        )
        self._estado_epm.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 4))
        self._estado_whatsapp = ctk.CTkLabel(
            panel_sesion, text="WhatsApp: —", font=fuente(12), text_color=COLOR_TEXTO_SUAVE, anchor="w"
        )
        self._estado_whatsapp.grid(row=2, column=0, sticky="w", padx=16, pady=(0, 12))
        etiqueta_suave(
            panel_sesion,
            "La sesión se verifica al iniciar cada jornada. Si no existe sesión activa, la ventana visible de "
            "WhatsApp Web mostrará el código QR para que usted lo escanee.",
            wraplength=420,
        ).grid(row=1, column=1, rowspan=2, sticky="w", padx=16, pady=(0, 12))

        etiqueta_suave(
            self,
            "Privacidad: el perfil de WhatsApp se guarda solo en la carpeta local de datos de la aplicación "
            "(perfiles/whatsapp). No comparta esa carpeta ni la incluya en repositorios.",
            wraplength=1000,
        ).grid(row=2, column=0, sticky="w", padx=22, pady=(0, 16))

    def _cargar_clientes(self):
        self._opciones = {}
        ejecucion_id = self.contexto.ejecucion_id
        if ejecucion_id is None:
            self._menu_cliente.configure(values=["Sin clientes"])
            self._menu_cliente.set("Sin clientes")
            return
        clientes = self.contexto.repositorio.listar_clientes(ejecucion_id)
        etiquetas = []
        for cliente in clientes:
            etiqueta = f"Contrato {cliente.contrato} · {cliente.inquilino or 'sin inquilino'}"
            self._opciones[etiqueta] = (
                cliente.contrato,
                cliente.telefono,
                cliente.propietario,
                cliente.inquilino,
            )
            etiquetas.append(etiqueta)
        if not etiquetas:
            etiquetas = ["Sin clientes"]
        anterior = self._menu_cliente.get()
        self._menu_cliente.configure(values=etiquetas)
        self._menu_cliente.set(anterior if anterior in etiquetas else etiquetas[0])

    def _al_cambiar_cliente(self, _valor):
        self._actualizar_mensaje()

    def _actualizar_mensaje(self):
        etiqueta = self._menu_cliente.get()
        contrato, telefono, propietario, inquilino = self._opciones.get(
            etiqueta, ("1234567", "573001112233", "Propietario de ejemplo", "Inquilino de ejemplo")
        )
        try:
            mensaje = formatear_mensaje(
                self.contexto.configuracion.mensaje, contrato, telefono, propietario, inquilino
            )
        except ErrorConfiguracion as exc:
            mensaje = "No se puede generar la vista previa: " + str(exc)
        self._texto_mensaje.configure(state="normal")
        self._texto_mensaje.delete("1.0", "end")
        self._texto_mensaje.insert("1.0", mensaje)
        self._texto_mensaje.configure(state="disabled")
        if etiqueta == "Sin clientes":
            self._nota_vista.configure(
                text="Sin clientes en la ejecución actual: se muestra un ejemplo con datos ficticios."
            )
        else:
            self._nota_vista.configure(
                text="Vista previa con los datos del cliente seleccionado. El mensaje real se calcula al preparar cada cliente."
            )

    def _ultima_verificacion(self, clave):
        ejecucion = self.contexto.repositorio.ultima_ejecucion()
        if ejecucion is None:
            return None
        for evento in reversed(self.contexto.repositorio.listar_eventos(ejecucion.id, 1000)):
            if evento.get("tipo") == "sesion_verificada" and clave in str(evento.get("mensaje", "")).lower():
                return evento
        return None

    def _actualizar_sesiones(self):
        for clave, etiqueta in (("epm", self._estado_epm), ("whatsapp", self._estado_whatsapp)):
            evento = self._ultima_verificacion(clave)
            nombre = "EPM" if clave == "epm" else "WhatsApp"
            if evento is None:
                etiqueta.configure(
                    text=f"{nombre}: sin verificaciones registradas. Se solicitará la sesión al iniciar una jornada.",
                    text_color=COLOR_TEXTO_SUAVE,
                )
            else:
                fecha = formatear_fecha(evento.get("creado_en"))
                etiqueta.configure(
                    text=(
                        f"{nombre}: sesión verificada el {fecha} "
                        f"(ejecución #{evento.get('ejecucion_id')})."
                    ),
                    text_color=COLOR_EXITO,
                )

    def refrescar(self):
        self._cargar_clientes()
        self._actualizar_mensaje()
        self._actualizar_sesiones()

    def al_mostrar(self):
        self.visible = True
        self.refrescar()

    def al_evento(self, evento):
        if not self.visible:
            return
        if evento.tipo in ("sesion_verificada", "jornada_finalizada"):
            self._actualizar_sesiones()

    def al_cambiar_contexto(self):
        self.refrescar()
