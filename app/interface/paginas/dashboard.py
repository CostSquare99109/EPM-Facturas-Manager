from pathlib import Path

import customtkinter as ctk

from app.interface.componentes import (
    COLOR_ACENTO,
    COLOR_ACENTO_HOVER,
    COLOR_AVISO,
    COLOR_ERROR,
    COLOR_EXITO,
    COLOR_INFO,
    COLOR_TEXTO,
    COLOR_TEXTO_SUAVE,
    actualizar_tarjeta,
    crear_panel,
    crear_registro_texto,
    crear_tarjeta,
    escribir_registro,
    etiqueta_ejecucion,
    etiqueta_suave,
    fuente,
)
from app.interface.paginas.base import PaginaBase
from app.utils.tiempo import formatear_fecha


def color_ejecucion(estado):
    if estado == "finalizada":
        return COLOR_EXITO
    if estado in ("finalizada_con_errores", "error_sesion", "error"):
        return COLOR_ERROR
    if estado == "interrumpida":
        return COLOR_AVISO
    return COLOR_INFO


class PaginaDashboard(PaginaBase):
    titulo = "Panel general"
    subtitulo = "Resumen de la ejecución actual y accesos rápidos"

    def __init__(self, master, contexto, navegar):
        super().__init__(master, contexto, navegar)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self._contenido = ctk.CTkFrame(self, fg_color="transparent")
        self._contenido.grid(row=0, column=0, sticky="nsew", padx=22, pady=(10, 18))
        self._contenido.grid_rowconfigure(0, weight=1)
        self._contenido.grid_columnconfigure(0, weight=1)
        self._tarjetas = {}
        self._construir_vacio()
        self._construir_detalle()

    def _construir_vacio(self):
        self._vacio = crear_panel(self._contenido)
        self._vacio.grid_columnconfigure(0, weight=1)
        interior = ctk.CTkFrame(self._vacio, fg_color="transparent")
        interior.grid(row=0, column=0, pady=70, padx=40)
        ctk.CTkLabel(
            interior,
            text="Aún no hay una ejecución cargada",
            font=fuente(22, "bold"),
            text_color=COLOR_TEXTO,
        ).pack(pady=(0, 8))
        etiqueta_suave(
            interior,
            "Importe un archivo Excel con los contratos y teléfonos de sus clientes para comenzar.\n"
            "El archivo original no se modifica y las filas con errores se muestran antes de importar.",
            font=fuente(13),
            justify="center",
            anchor="center",
        ).pack(pady=(0, 20))
        ctk.CTkButton(
            interior,
            text="Importar Excel",
            font=fuente(14, "bold"),
            fg_color=COLOR_ACENTO,
            hover_color=COLOR_ACENTO_HOVER,
            height=40,
            width=190,
            corner_radius=8,
            command=lambda: self.navegar("importar"),
        ).pack()

    def _construir_detalle(self):
        self._detalle = ctk.CTkFrame(self._contenido, fg_color="transparent")
        self._detalle.grid_columnconfigure(0, weight=1)
        self._detalle.grid_rowconfigure(4, weight=1)
        cabecera = ctk.CTkFrame(self._detalle, fg_color="transparent")
        cabecera.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        cabecera.grid_columnconfigure(0, weight=1)
        self._info_ejecucion = ctk.CTkLabel(
            cabecera, text="", font=fuente(13, "bold"), text_color=COLOR_TEXTO, anchor="w"
        )
        self._info_ejecucion.grid(row=0, column=0, sticky="w")
        self._estado_ejecucion = ctk.CTkLabel(
            cabecera, text="", font=fuente(13, "bold"), text_color=COLOR_INFO, anchor="e"
        )
        self._estado_ejecucion.grid(row=0, column=1, sticky="e")
        contenedor_tarjetas = ctk.CTkFrame(self._detalle, fg_color="transparent")
        contenedor_tarjetas.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        definicion = [
            ("total", "Total de clientes"),
            ("confirmados", "Confirmados manualmente"),
            ("pendientes", "Pendientes"),
            ("en_curso", "En proceso"),
            ("descargadas", "Facturas descargadas"),
            ("imagenes", "Imágenes JPG listas"),
            ("errores", "Fallidos"),
            ("omitidos", "Omitidos"),
        ]
        for indice, (clave, titulo) in enumerate(definicion):
            tarjeta = crear_tarjeta(contenedor_tarjetas, titulo, "0")
            tarjeta["marco"].grid(
                row=indice // 4, column=indice % 4, sticky="ew", padx=5, pady=5
            )
            self._tarjetas[clave] = tarjeta
        for columna in range(4):
            contenedor_tarjetas.grid_columnconfigure(columna, weight=1)
        progreso = crear_panel(self._detalle)
        progreso.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        progreso.grid_columnconfigure(0, weight=1)
        self._label_progreso = ctk.CTkLabel(
            progreso, text="", font=fuente(13, "bold"), text_color=COLOR_TEXTO, anchor="w"
        )
        self._label_progreso.grid(row=0, column=0, sticky="w", padx=16, pady=(12, 4))
        self._label_porcentaje = ctk.CTkLabel(
            progreso, text="0 %", font=fuente(13, "bold"), text_color=COLOR_ACENTO, anchor="e"
        )
        self._label_porcentaje.grid(row=0, column=1, sticky="e", padx=16, pady=(12, 4))
        self._barra = ctk.CTkProgressBar(
            progreso, height=12, corner_radius=6, progress_color=COLOR_ACENTO, fg_color="#e3e9f2"
        )
        self._barra.grid(row=1, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 12))
        self._barra.set(0)
        acciones = ctk.CTkFrame(self._detalle, fg_color="transparent")
        acciones.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        ctk.CTkButton(
            acciones,
            text="Ir a Automatización EPM",
            font=fuente(13, "bold"),
            fg_color=COLOR_ACENTO,
            hover_color=COLOR_ACENTO_HOVER,
            height=36,
            corner_radius=8,
            command=lambda: self.navegar("automatizacion"),
        ).pack(side="left")
        ctk.CTkButton(
            acciones,
            text="Ver clientes",
            font=fuente(13),
            fg_color="transparent",
            text_color=COLOR_ACENTO,
            border_width=1,
            border_color=COLOR_ACENTO,
            hover_color="#e3edfb",
            height=36,
            corner_radius=8,
            command=lambda: self.navegar("clientes"),
        ).pack(side="left", padx=(10, 0))
        ctk.CTkButton(
            acciones,
            text="Importar otro Excel",
            font=fuente(13),
            fg_color="transparent",
            text_color=COLOR_TEXTO_SUAVE,
            border_width=1,
            border_color="#c7d2e0",
            hover_color="#e8eef6",
            height=36,
            corner_radius=8,
            command=lambda: self.navegar("importar"),
        ).pack(side="left", padx=(10, 0))
        marco_registro = ctk.CTkFrame(self._detalle, fg_color="transparent")
        marco_registro.grid(row=4, column=0, sticky="nsew")
        marco_registro.grid_columnconfigure(0, weight=1)
        marco_registro.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(
            marco_registro,
            text="Últimos eventos de la ejecución",
            font=fuente(13, "bold"),
            text_color=COLOR_TEXTO,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))
        self._registro = crear_registro_texto(marco_registro, alto=8)
        self._registro["contenedor"].grid(row=1, column=0, sticky="nsew")

    def refrescar(self):
        ejecucion = self.contexto.ejecucion_actual()
        if ejecucion is None:
            self._detalle.grid_remove()
            self._vacio.grid(row=0, column=0, sticky="nsew")
            return
        self._vacio.grid_remove()
        self._detalle.grid(row=0, column=0, sticky="nsew")
        estadisticas = self.contexto.repositorio.estadisticas(ejecucion.id)
        archivo = Path(ejecucion.archivo_origen).name
        self._info_ejecucion.configure(
            text=(
                f"Ejecución #{ejecucion.id}  |  {archivo}  |  Hoja: {ejecucion.hoja}"
                f"  |  Creada: {formatear_fecha(ejecucion.creada_en)}"
            )
        )
        self._estado_ejecucion.configure(
            text="Estado: " + etiqueta_ejecucion(ejecucion.estado),
            text_color=color_ejecucion(ejecucion.estado),
        )
        actualizar_tarjeta(self._tarjetas["total"], estadisticas["total"], COLOR_TEXTO)
        actualizar_tarjeta(self._tarjetas["confirmados"], estadisticas["confirmados"], COLOR_EXITO)
        actualizar_tarjeta(self._tarjetas["pendientes"], estadisticas["pendientes"], COLOR_TEXTO_SUAVE)
        actualizar_tarjeta(self._tarjetas["en_curso"], estadisticas["en_curso"], COLOR_INFO)
        actualizar_tarjeta(self._tarjetas["descargadas"], estadisticas["descargadas"], COLOR_TEXTO)
        actualizar_tarjeta(self._tarjetas["imagenes"], estadisticas["imagenes"], COLOR_TEXTO)
        actualizar_tarjeta(self._tarjetas["errores"], estadisticas["errores"], COLOR_ERROR)
        actualizar_tarjeta(self._tarjetas["omitidos"], estadisticas["omitidos"], COLOR_TEXTO_SUAVE)
        self._barra.set(estadisticas["progreso"])
        self._label_progreso.configure(
            text=f"{estadisticas['finalizados']} de {estadisticas['total']} clientes finalizados"
        )
        self._label_porcentaje.configure(text=f"{round(estadisticas['progreso'] * 100)} %")
        eventos = self.contexto.repositorio.listar_eventos(ejecucion.id, 15)
        if eventos:
            lineas = [
                f"[{formatear_fecha(evento.get('creado_en'))}]  {evento.get('mensaje')}"
                for evento in eventos
            ]
        else:
            lineas = ["Sin eventos registrados."]
        escribir_registro(self._registro, lineas)

    def al_mostrar(self):
        self.visible = True
        self.refrescar()

    def al_evento(self, evento):
        if not self.visible:
            return
        if evento.tipo not in (
            "cliente_actualizado",
            "jornada_iniciada",
            "jornada_finalizada",
            "jornada_sin_pendientes",
        ):
            return
        ejecucion_id = evento.datos.get("ejecucion_id")
        if ejecucion_id is not None and ejecucion_id != self.contexto.ejecucion_id:
            return
        self.refrescar()

    def al_cambiar_contexto(self):
        self.refrescar()
