from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

from app.interface.componentes import (
    COLOR_ACENTO,
    COLOR_ACENTO_HOVER,
    abrir_ruta,
    crear_registro_texto,
    crear_tabla,
    escribir_registro,
    etiqueta_ejecucion,
    etiqueta_suave,
    fuente,
    limpiar_tabla,
)
from app.interface.paginas.base import PaginaBase
from app.utils.tiempo import formatear_fecha

COLUMNAS = [
    ("id", "#", 50),
    ("creada", "Creada", 145),
    ("archivo", "Archivo", 210),
    ("hoja", "Hoja", 110),
    ("estado", "Estado", 160),
    ("total", "Total", 65),
    ("confirmados", "Confirmados", 100),
    ("errores", "Fallidos", 75),
    ("omitidos", "Omitidos", 75),
]

COLORES_FILA = {
    "finalizada": "#1e7d3c",
    "finalizada_con_errores": "#c62828",
    "error_sesion": "#c62828",
    "error": "#c62828",
    "interrumpida": "#b26a00",
    "recuperada": "#b26a00",
    "en_curso": "#1f5f9e",
}


class PaginaHistorial(PaginaBase):
    titulo = "Historial"
    subtitulo = "Ejecuciones anteriores, selección de la ejecución activa y eventos registrados"

    def __init__(self, master, contexto, navegar):
        super().__init__(master, contexto, navegar)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=3)
        self.grid_rowconfigure(4, weight=2)
        self._seleccionada = None
        self._construir()

    def _construir(self):
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.grid(row=0, column=0, sticky="ew", padx=22, pady=(10, 8))
        barra.grid_columnconfigure(0, weight=1)
        self._resumen = etiqueta_suave(barra, "Cargando historial...")
        self._resumen.grid(row=0, column=0, sticky="w")
        ctk.CTkButton(
            barra,
            text="Abrir carpeta de datos",
            width=165,
            height=34,
            corner_radius=8,
            font=fuente(12),
            fg_color="transparent",
            text_color=COLOR_ACENTO,
            border_width=1,
            border_color=COLOR_ACENTO,
            hover_color="#e3edfb",
            command=self._abrir_datos,
        ).grid(row=0, column=1, padx=(8, 0))
        ctk.CTkButton(
            barra,
            text="Actualizar",
            width=110,
            height=34,
            corner_radius=8,
            font=fuente(12, "bold"),
            fg_color=COLOR_ACENTO,
            hover_color=COLOR_ACENTO_HOVER,
            command=self.refrescar,
        ).grid(row=0, column=2, padx=(8, 0))

        tabla = crear_tabla(self, COLUMNAS, alto=9)
        tabla["contenedor"].grid(row=1, column=0, sticky="nsew", padx=22, pady=(0, 8))
        self._arbol = tabla["arbol"]
        for estado, color in COLORES_FILA.items():
            self._arbol.tag_configure(estado, foreground=color)
        self._arbol.bind("<<TreeviewSelect>>", self._al_seleccionar)

        acciones = ctk.CTkFrame(self, fg_color="transparent")
        acciones.grid(row=2, column=0, sticky="ew", padx=22, pady=(0, 10))
        acciones.grid_columnconfigure(0, weight=1)
        self._detalle = etiqueta_suave(acciones, "Seleccione una ejecución para ver sus eventos.")
        self._detalle.grid(row=0, column=0, sticky="w")
        self._boton_activar = ctk.CTkButton(
            acciones,
            text="Usar esta ejecución",
            width=165,
            height=34,
            corner_radius=8,
            font=fuente(12, "bold"),
            fg_color=COLOR_ACENTO,
            hover_color=COLOR_ACENTO_HOVER,
            state="disabled",
            command=self._activar_ejecucion,
        )
        self._boton_activar.grid(row=0, column=1, padx=(8, 0))
        self._boton_clientes = ctk.CTkButton(
            acciones,
            text="Ver clientes",
            width=120,
            height=34,
            corner_radius=8,
            font=fuente(12),
            fg_color="transparent",
            text_color=COLOR_ACENTO,
            border_width=1,
            border_color=COLOR_ACENTO,
            hover_color="#e3edfb",
            state="disabled",
            command=self._ver_clientes,
        )
        self._boton_clientes.grid(row=0, column=2, padx=(8, 0))

        etiqueta_suave(self, "Eventos de la ejecución seleccionada").grid(
            row=3, column=0, sticky="w", padx=22
        )
        self._registro = crear_registro_texto(self, alto=8)
        self._registro["contenedor"].grid(row=4, column=0, sticky="nsew", padx=22, pady=(6, 16))

    def _abrir_datos(self):
        if not abrir_ruta(self.contexto.rutas.base):
            messagebox.showwarning(
                "Carpeta no disponible",
                "No se pudo abrir la carpeta de datos:\n" + str(self.contexto.rutas.base),
            )

    def refrescar(self):
        self._seleccionada = None
        limpiar_tabla(self._arbol)
        filas = self.contexto.repositorio.listar_ejecuciones_con_resumen(200)
        for fila in filas:
            iid = str(fila["id"])
            self._arbol.insert(
                "",
                "end",
                iid=iid,
                values=(
                    fila["id"],
                    formatear_fecha(fila.get("creada_en")),
                    Path(fila["archivo_origen"]).name,
                    fila["hoja"],
                    etiqueta_ejecucion(fila.get("estado")),
                    fila.get("total", 0),
                    fila.get("confirmados", 0),
                    fila.get("errores", 0),
                    fila.get("omitidos", 0),
                ),
                tags=(fila.get("estado", ""),),
            )
        if filas:
            self._resumen.configure(
                text=f"{len(filas)} ejecuciones registradas. Se muestran las más recientes primero."
            )
        else:
            self._resumen.configure(text="Aún no hay ejecuciones registradas.")
        self._actualizar_detalle(None)

    def _al_seleccionar(self, _evento=None):
        seleccion = self._arbol.selection()
        if not seleccion:
            self._seleccionada = None
            self._actualizar_detalle(None)
            return
        self._seleccionada = int(seleccion[0])
        self._actualizar_detalle(self._seleccionada)

    def _actualizar_detalle(self, ejecucion_id):
        if ejecucion_id is None:
            self._detalle.configure(text="Seleccione una ejecución para ver sus eventos.")
            self._boton_activar.configure(state="disabled")
            self._boton_clientes.configure(state="disabled")
            escribir_registro(self._registro, ["Seleccione una ejecución en la tabla."])
            return
        ejecucion = self.contexto.repositorio.obtener_ejecucion(ejecucion_id)
        if ejecucion is None:
            return
        es_actual = ejecucion.id == self.contexto.ejecucion_id
        self._detalle.configure(
            text=(
                f"Ejecución #{ejecucion.id} · estado {etiqueta_ejecucion(ejecucion.estado)} · "
                f"creada {formatear_fecha(ejecucion.creada_en)}"
                + (" · es la ejecución activa" if es_actual else "")
            )
        )
        self._boton_activar.configure(state="disabled" if es_actual else "normal")
        self._boton_clientes.configure(state="normal")
        eventos = self.contexto.repositorio.listar_eventos(ejecucion.id, 300)
        if eventos:
            lineas = [
                f"[{formatear_fecha(evento.get('creado_en'))}]  {evento.get('mensaje')}"
                for evento in eventos
            ]
        else:
            lineas = ["Sin eventos registrados."]
        escribir_registro(self._registro, lineas)

    def _activar_ejecucion(self):
        if self._seleccionada is None:
            return
        if self.contexto.trabajo_activo():
            messagebox.showwarning(
                "Ejecución en curso",
                "Hay una jornada en marcha. Deténgala antes de cambiar la ejecución activa.",
            )
            return
        self.contexto.establecer_ejecucion(self._seleccionada)
        messagebox.showinfo(
            "Ejecución activa",
            f"La ejecución #{self._seleccionada} ahora es la ejecución activa.",
        )
        self._actualizar_detalle(self._seleccionada)
        self.navegar("dashboard")

    def _ver_clientes(self):
        if self._seleccionada is None:
            return
        if self.contexto.trabajo_activo():
            messagebox.showwarning(
                "Ejecución en curso",
                "Hay una jornada en marcha. Deténgala antes de cambiar la ejecución activa.",
            )
            return
        self.contexto.establecer_ejecucion(self._seleccionada)
        self.navegar("clientes")

    def al_mostrar(self):
        self.visible = True
        self.refrescar()

    def al_cambiar_contexto(self):
        if self.visible:
            self.refrescar()
