import logging
from contextlib import suppress
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

from app import __version__
from app.config import ruta_recurso
from app.interface.componentes import (
    COLOR_BARRA,
    COLOR_BARRA_ACTIVO,
    COLOR_BORDE,
    COLOR_ERROR,
    COLOR_EXITO,
    COLOR_FONDO,
    COLOR_TARJETA,
    COLOR_TEXTO,
    COLOR_TEXTO_SUAVE,
    FUENTE,
    etiqueta_ejecucion,
)
from app.interface.contexto import ContextoApp
from app.interface.paginas.automatizacion import PaginaAutomatizacion
from app.interface.paginas.clientes import PaginaClientes
from app.interface.paginas.clientes_manual import PaginaClientesManual
from app.interface.paginas.configuracion import PaginaConfiguracion
from app.interface.paginas.dashboard import PaginaDashboard
from app.interface.paginas.historial import PaginaHistorial
from app.interface.paginas.whatsapp import PaginaWhatsApp

SECCIONES = [
    ("dashboard", "Panel general", PaginaDashboard),
    ("clientes", "Clientes", PaginaClientes),
    ("clientes_manual", "Clientes (alta manual)", PaginaClientesManual),
    ("automatizacion", "Automatización EPM", PaginaAutomatizacion),
    ("whatsapp", "WhatsApp", PaginaWhatsApp),
    ("historial", "Historial", PaginaHistorial),
    ("configuracion", "Configuración", PaginaConfiguracion),
]


class VentanaPrincipal(ctk.CTk):
    def __init__(self, contexto):
        super().__init__(fg_color=COLOR_FONDO)
        self.contexto = contexto
        self.title("EPM Facturas Manager")
        self.geometry("1240x800")
        self.minsize(1080, 700)
        self._aplicar_icono()
        self._paginas = {}
        self._clases_pagina = {clave: clase for clave, _, clase in SECCIONES}
        self._botones_navegacion = {}
        self._pagina_actual = None
        self._clave_actual = None
        self._ultimo_hilo_procesado = None
        self._cerrando = False
        self._construir()
        self.contexto.suscribir(self._al_cambiar_contexto)
        self.protocol("WM_DELETE_WINDOW", self._al_cerrar)
        self.after(80, self._procesar_eventos)
        self._ir_a("dashboard")

    def _aplicar_icono(self):
        ruta = Path(ruta_recurso("assets", "icono.ico"))
        if ruta.exists():
            with suppress(Exception):
                self.iconbitmap(str(ruta))

    def _construir(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        barra_lateral = ctk.CTkFrame(self, fg_color=COLOR_BARRA, corner_radius=0, width=228)
        barra_lateral.grid(row=0, column=0, sticky="nsew")
        barra_lateral.grid_propagate(False)
        barra_lateral.grid_rowconfigure(1, weight=1)

        cabecera_lateral = ctk.CTkFrame(barra_lateral, fg_color="transparent")
        cabecera_lateral.grid(row=0, column=0, sticky="ew", padx=18, pady=(22, 16))
        ctk.CTkLabel(
            cabecera_lateral,
            text="EPM Facturas",
            font=ctk.CTkFont(family=FUENTE, size=22, weight="bold"),
            text_color="#ffffff",
            anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            cabecera_lateral,
            text="Manager",
            font=ctk.CTkFont(family=FUENTE, size=14, weight="bold"),
            text_color="#9fc3ee",
            anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            cabecera_lateral,
            text="Gestión manual de facturas y WhatsApp",
            font=ctk.CTkFont(family=FUENTE, size=10),
            text_color="#8aa1bd",
            anchor="w",
            justify="left",
            wraplength=190,
        ).pack(fill="x", pady=(8, 0))

        menu = ctk.CTkFrame(barra_lateral, fg_color="transparent")
        menu.grid(row=1, column=0, sticky="new", padx=12)
        for clave, titulo, _ in SECCIONES:
            boton = ctk.CTkButton(
                menu,
                text=titulo,
                anchor="w",
                height=40,
                corner_radius=8,
                font=ctk.CTkFont(family=FUENTE, size=13, weight="bold"),
                fg_color="transparent",
                hover_color="#1a3a61",
                text_color="#dbe7f5",
                command=lambda clave=clave: self._ir_a(clave),
            )
            boton.pack(fill="x", pady=3)
            self._botones_navegacion[clave] = boton

        estado = ctk.CTkFrame(barra_lateral, fg_color="#163559", corner_radius=10)
        estado.grid(row=2, column=0, sticky="ew", padx=14, pady=(10, 8))
        ctk.CTkLabel(
            estado,
            text="Jornada actual",
            font=ctk.CTkFont(family=FUENTE, size=10, weight="bold"),
            text_color="#9fc3ee",
            anchor="w",
        ).pack(fill="x", padx=12, pady=(10, 2))
        self._label_lateral_ejecucion = ctk.CTkLabel(
            estado,
            text="Sin ejecución",
            font=ctk.CTkFont(family=FUENTE, size=12, weight="bold"),
            text_color="#ffffff",
            anchor="w",
        )
        self._label_lateral_ejecucion.pack(fill="x", padx=12)
        self._label_lateral_estado = ctk.CTkLabel(
            estado,
            text="",
            font=ctk.CTkFont(family=FUENTE, size=11),
            text_color="#b9cce3",
            anchor="w",
        )
        self._label_lateral_estado.pack(fill="x", padx=12, pady=(0, 10))

        ctk.CTkLabel(
            barra_lateral,
            text=f"Versión {__version__} · Uso local",
            font=ctk.CTkFont(family=FUENTE, size=10),
            text_color="#7d93ad",
        ).grid(row=3, column=0, padx=14, pady=(0, 14))

        area = ctk.CTkFrame(self, fg_color=COLOR_FONDO, corner_radius=0)
        area.grid(row=0, column=1, sticky="nsew")
        area.grid_rowconfigure(1, weight=1)
        area.grid_columnconfigure(0, weight=1)

        cabecera = ctk.CTkFrame(
            area, fg_color=COLOR_TARJETA, corner_radius=0, border_width=0, height=78
        )
        cabecera.grid(row=0, column=0, sticky="ew")
        cabecera.grid_propagate(False)
        cabecera.grid_columnconfigure(0, weight=1)
        textos = ctk.CTkFrame(cabecera, fg_color="transparent")
        textos.grid(row=0, column=0, sticky="w", padx=24, pady=12)
        self._label_titulo = ctk.CTkLabel(
            textos,
            text="",
            font=ctk.CTkFont(family=FUENTE, size=21, weight="bold"),
            text_color=COLOR_TEXTO,
            anchor="w",
        )
        self._label_titulo.pack(fill="x")
        self._label_subtitulo = ctk.CTkLabel(
            textos,
            text="",
            font=ctk.CTkFont(family=FUENTE, size=12),
            text_color=COLOR_TEXTO_SUAVE,
            anchor="w",
        )
        self._label_subtitulo.pack(fill="x")
        self._chip_jornada = ctk.CTkLabel(
            cabecera,
            text="Sin jornada activa",
            font=ctk.CTkFont(family=FUENTE, size=12, weight="bold"),
            text_color="#1f5f9e",
            fg_color="#e3edfb",
            corner_radius=10,
            height=28,
            padx=12,
        )
        self._chip_jornada.grid(row=0, column=1, sticky="e", padx=24)
        ctk.CTkFrame(area, fg_color=COLOR_BORDE, height=1, corner_radius=0).grid(
            row=0, column=0, sticky="sew"
        )

        self._contenedor_paginas = ctk.CTkFrame(area, fg_color=COLOR_FONDO, corner_radius=0)
        self._contenedor_paginas.grid(row=1, column=0, sticky="nsew")
        self._contenedor_paginas.grid_rowconfigure(0, weight=1)
        self._contenedor_paginas.grid_columnconfigure(0, weight=1)

    def _ir_a(self, clave):
        if clave not in self._clases_pagina:
            return
        if clave == self._clave_actual:
            if self._pagina_actual is not None:
                self._pagina_actual.al_mostrar()
            return
        if self._pagina_actual is not None:
            self._pagina_actual.visible = False
            self._pagina_actual.grid_remove()
        pagina = self._paginas.get(clave)
        if pagina is None:
            pagina = self._clases_pagina[clave](
                self._contenedor_paginas, self.contexto, self._ir_a
            )
            self._paginas[clave] = pagina
        pagina.grid(row=0, column=0, sticky="nsew")
        self._pagina_actual = pagina
        self._clave_actual = clave
        self._label_titulo.configure(text=pagina.titulo)
        self._label_subtitulo.configure(text=pagina.subtitulo)
        for clave_boton, boton in self._botones_navegacion.items():
            if clave_boton == clave:
                boton.configure(fg_color=COLOR_BARRA_ACTIVO, text_color="#ffffff")
            else:
                boton.configure(fg_color="transparent", text_color="#dbe7f5")
        pagina.al_mostrar()
        self._actualizar_estado_general()

    def _al_cambiar_contexto(self):
        if self._pagina_actual is not None:
            try:
                self._pagina_actual.al_cambiar_contexto()
            except Exception:
                logging.getLogger("epm_facturas").exception(
                    "Error al cambiar el contexto en la página %s", self._clave_actual
                )
        self._actualizar_estado_general()

    def _actualizar_estado_general(self):
        ejecucion = self.contexto.ejecucion_actual()
        if ejecucion is None:
            self._label_lateral_ejecucion.configure(text="Sin ejecución")
            self._label_lateral_estado.configure(text="Registre clientes para iniciar.")
        else:
            self._label_lateral_ejecucion.configure(text=f"Ejecución #{ejecucion.id}")
            self._label_lateral_estado.configure(text=etiqueta_ejecucion(ejecucion.estado))
        activo = self.contexto.trabajo_activo()
        pausado = self.contexto.control.pausa_activa()
        detenido = self.contexto.control.detencion_solicitada()
        if activo and detenido:
            texto, color, fondo = "Deteniendo jornada...", COLOR_ERROR, "#fde8e8"
        elif activo and pausado:
            texto, color, fondo = "Jornada pausada", "#b26a00", "#fdf0dc"
        elif activo:
            texto, color, fondo = "Jornada en curso", COLOR_EXITO, "#e3f4e8"
        else:
            texto, color, fondo = "Sin jornada activa", "#1f5f9e", "#e3edfb"
        self._chip_jornada.configure(text=texto, text_color=color, fg_color=fondo)

    def _procesar_eventos(self):
        if self._cerrando:
            return
        eventos = self.contexto.bus.vaciar()
        relevante = False
        for evento in eventos:
            if evento.tipo in (
                "jornada_iniciada",
                "jornada_finalizada",
                "jornada_sin_pendientes",
                "cliente_actualizado",
                "error_global",
            ):
                relevante = True
            if self._pagina_actual is not None:
                try:
                    self._pagina_actual.al_evento(evento)
                except Exception:
                    logging.getLogger("epm_facturas").exception(
                        "Error al procesar el evento %s en la interfaz", evento.tipo
                    )
        hilo = self.contexto.hilo
        if hilo is not None and not hilo.is_alive() and hilo is not self._ultimo_hilo_procesado:
            self._ultimo_hilo_procesado = hilo
            relevante = True
        if relevante:
            self._actualizar_estado_general()
            if self._pagina_actual is not None:
                try:
                    self._pagina_actual.al_mostrar()
                except Exception:
                    logging.getLogger("epm_facturas").exception(
                        "Error al refrescar la página %s", self._clave_actual
                    )
        self.after(80, self._procesar_eventos)

    def _al_cerrar(self):
        if self._cerrando:
            return
        if self.contexto.trabajo_activo():
            if not messagebox.askokcancel(
                "Cerrar aplicación",
                "Hay una jornada en curso. Si cierra ahora, el cliente actual quedará pendiente y "
                "la vista previa de WhatsApp se descartará.\n\n¿Desea detener y cerrar?",
            ):
                return
            self.contexto.control.detener()
            hilo = self.contexto.hilo
            if hilo is not None:
                hilo.join(timeout=8)
        self._cerrando = True
        self.destroy()


def abrir_ventana(rutas, repositorio, configuracion):
    contexto = ContextoApp(rutas, repositorio, configuracion)
    ventana = VentanaPrincipal(contexto)
    ventana.mainloop()
    return ventana
