from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

from app.core.estados import ETIQUETAS_ESTADO, EstadoProcesamiento, etiqueta_estado
from app.interface.componentes import (
    COLOR_ACENTO,
    COLOR_ACENTO_HOVER,
    COLOR_PRECIO_ROJO,
    COLOR_TEXTO,
    COLORES_ESTADO,
    abrir_ruta,
    crear_tabla,
    etiqueta_suave,
    fuente,
    limpiar_tabla,
)
from app.interface.paginas.base import PaginaBase
from app.utils.normalizacion import formatear_telefono
from app.utils.tiempo import formatear_fecha

COLUMNAS = [
    ("fila", "Fila", 55),
    ("contrato", "Contrato", 105),
    ("telefono", "Teléfono", 140),
    ("retrasos", "Retrasos", 75),
    ("precio", "Precio", 120),
    ("estado", "Estado", 175),
    ("confirmado", "Confirmado", 95),
    ("fecha_confirmacion", "Fecha confirmación", 145),
    ("actualizado", "Última actualización", 145),
    ("detalle", "Detalle", 260),
]

TAG_PRECIO_ROJO = "precio_rojo"


def como_dict(cliente):
    if isinstance(cliente, dict):
        return cliente
    estado = cliente.estado.value if isinstance(cliente.estado, EstadoProcesamiento) else str(cliente.estado)
    return {
        "id": cliente.id,
        "fila_excel": cliente.fila_excel,
        "contrato": cliente.contrato,
        "telefono": cliente.telefono,
        "propietario": cliente.propietario,
        "inquilino": cliente.inquilino,
        "estado": estado,
        "retrasos": cliente.retrasos,
        "precio": cliente.precio,
        "precio_en_rojo": cliente.precio_en_rojo,
        "confirmado_manualmente": cliente.confirmado_manualmente,
        "fecha_confirmacion": cliente.fecha_confirmacion,
        "fecha_actualizacion": cliente.fecha_actualizacion,
        "error": cliente.error,
    }


def valores_fila(datos):
    retrasos = datos.get("retrasos") or 0
    precio = datos.get("precio") or ""
    return (
        datos.get("fila_excel", ""),
        datos.get("contrato", ""),
        formatear_telefono(datos.get("telefono", "")),
        retrasos,
        precio,
        etiqueta_estado(datos.get("estado", "")),
        "Sí" if datos.get("confirmado_manualmente") else "No",
        formatear_fecha(datos.get("fecha_confirmacion")) or "—",
        formatear_fecha(datos.get("fecha_actualizacion")) or "—",
        datos.get("error") or "",
    )


def _tags_fila(datos):
    tags = [datos.get("estado", "")]
    if datos.get("precio_en_rojo"):
        tags.append(TAG_PRECIO_ROJO)
    return tuple(tags)


class PaginaClientes(PaginaBase):
    titulo = "Clientes"
    subtitulo = "Clientes de la ejecución seleccionada y acceso a sus archivos generados"

    def __init__(self, master, contexto, navegar):
        super().__init__(master, contexto, navegar)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._opciones_filtro = ["Todos"] + [ETIQUETAS_ESTADO[estado] for estado in EstadoProcesamiento]
        self._filtro_por_etiqueta = {ETIQUETAS_ESTADO[estado]: estado for estado in EstadoProcesamiento}
        self._seleccionado_id = None
        self._construir()
        self._actualizar_botones_archivo(None)

    def _construir(self):
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.grid(row=0, column=0, sticky="ew", padx=22, pady=(10, 10))
        barra.grid_columnconfigure(2, weight=1)
        ctk.CTkLabel(
            barra, text="Filtrar por estado:", font=fuente(13), text_color=COLOR_TEXTO
        ).grid(row=0, column=0, padx=(0, 8))
        self._menu_filtro = ctk.CTkOptionMenu(
            barra,
            values=self._opciones_filtro,
            width=210,
            height=34,
            font=fuente(12),
            fg_color="#e7edf5",
            button_color="#c7d5e8",
            button_hover_color="#b5c8e2",
            text_color=COLOR_TEXTO,
            dropdown_font=fuente(12),
            command=self._al_cambiar_filtro,
        )
        self._menu_filtro.set("Todos")
        self._menu_filtro.grid(row=0, column=1, sticky="w")
        self._contador = etiqueta_suave(barra, "Sin ejecución seleccionada")
        self._contador.grid(row=0, column=2, sticky="e", padx=(10, 10))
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
        ).grid(row=0, column=3)
        tabla = crear_tabla(self, COLUMNAS, alto=18)
        tabla["contenedor"].grid(row=1, column=0, sticky="nsew", padx=22, pady=(0, 10))
        self._arbol = tabla["arbol"]
        for estado, color in COLORES_ESTADO.items():
            self._arbol.tag_configure(estado, foreground=color)
        self._arbol.tag_configure(TAG_PRECIO_ROJO, foreground=COLOR_PRECIO_ROJO)
        self._arbol.bind("<<TreeviewSelect>>", self._al_seleccionar)
        acciones = ctk.CTkFrame(self, fg_color="transparent")
        acciones.grid(row=2, column=0, sticky="ew", padx=22, pady=(0, 18))
        acciones.grid_columnconfigure(0, weight=1)
        self._detalle_seleccion = etiqueta_suave(acciones, "Seleccione un cliente para abrir sus archivos.")
        self._detalle_seleccion.grid(row=0, column=0, sticky="w")
        self._boton_pdf = ctk.CTkButton(
            acciones, text="Abrir PDF", width=110, height=34, corner_radius=8, font=fuente(12),
            fg_color="transparent", text_color=COLOR_ACENTO, border_width=1, border_color=COLOR_ACENTO,
            hover_color="#e3edfb", command=self._abrir_pdf,
        )
        self._boton_pdf.grid(row=0, column=1, padx=(8, 0))
        self._boton_jpg = ctk.CTkButton(
            acciones, text="Abrir JPG", width=110, height=34, corner_radius=8, font=fuente(12),
            fg_color="transparent", text_color=COLOR_ACENTO, border_width=1, border_color=COLOR_ACENTO,
            hover_color="#e3edfb", command=self._abrir_jpg,
        )
        self._boton_jpg.grid(row=0, column=2, padx=(8, 0))
        self._boton_carpeta = ctk.CTkButton(
            acciones, text="Abrir carpeta", width=130, height=34, corner_radius=8, font=fuente(12),
            fg_color="transparent", text_color=COLOR_TEXTO, border_width=1, border_color="#c7d2e0",
            hover_color="#e8eef6", command=self._abrir_carpeta,
        )
        self._boton_carpeta.grid(row=0, column=3, padx=(8, 0))

    def _al_cambiar_filtro(self, valor):
        self.refrescar()

    def _estado_filtro(self):
        etiqueta = self._menu_filtro.get()
        return self._filtro_por_etiqueta.get(etiqueta)

    def refrescar(self):
        limpiar_tabla(self._arbol)
        ejecucion = self.contexto.ejecucion_actual()
        if ejecucion is None:
            self._contador.configure(text="Sin ejecución seleccionada")
            self._detalle_seleccion.configure(text="Seleccione un cliente para abrir sus archivos.")
            self._actualizar_botones_archivo(None)
            return
        estado_filtro = self._estado_filtro()
        clientes = self.contexto.repositorio.listar_clientes(ejecucion.id, estado_filtro)
        total = self.contexto.repositorio.estadisticas(ejecucion.id)["total"]
        for cliente in clientes:
            datos = como_dict(cliente)
            iid = str(datos["id"])
            self._arbol.insert(
                "", "end", iid=iid, values=valores_fila(datos), tags=_tags_fila(datos)
            )
        if estado_filtro is None:
            self._contador.configure(text=f"{len(clientes)} clientes en la ejecución #{ejecucion.id}")
        else:
            self._contador.configure(
                text=f"{len(clientes)} de {total} clientes · filtro: {self._menu_filtro.get()}"
            )
        if self._seleccionado_id is not None and self._arbol.exists(str(self._seleccionado_id)):
            self._arbol.selection_set(str(self._seleccionado_id))
            self._arbol.see(str(self._seleccionado_id))
            self._al_seleccionar()
        else:
            self._seleccionado_id = None
            self._detalle_seleccion.configure(text="Seleccione un cliente para abrir sus archivos.")
            self._actualizar_botones_archivo(None)

    def _al_seleccionar(self, _evento=None):
        seleccion = self._arbol.selection()
        if not seleccion:
            self._seleccionado_id = None
            self._actualizar_botones_archivo(None)
            return
        self._seleccionado_id = int(seleccion[0])
        cliente = self.contexto.repositorio.obtener_cliente(self._seleccionado_id)
        if cliente is None:
            self._actualizar_botones_archivo(None)
            return
        self._detalle_seleccion.configure(
            text=(
                f"Cliente seleccionado: contrato {cliente.contrato} · "
                f"teléfono {formatear_telefono(cliente.telefono)} · estado {etiqueta_estado(cliente.estado)}"
            )
        )
        self._actualizar_botones_archivo(cliente)

    def _actualizar_botones_archivo(self, cliente):
        tiene_pdf = bool(cliente is not None and cliente.ruta_pdf and Path(cliente.ruta_pdf).exists())
        tiene_jpg = bool(cliente is not None and cliente.ruta_imagen and Path(cliente.ruta_imagen).exists())
        self._boton_pdf.configure(state="normal" if tiene_pdf else "disabled")
        self._boton_jpg.configure(state="normal" if tiene_jpg else "disabled")
        self._boton_carpeta.configure(state="normal" if (tiene_pdf or tiene_jpg) else "disabled")

    def _cliente_seleccionado(self):
        if self._seleccionado_id is None:
            return None
        return self.contexto.repositorio.obtener_cliente(self._seleccionado_id)

    def _abrir_pdf(self):
        cliente = self._cliente_seleccionado()
        if cliente is None or not cliente.ruta_pdf:
            return
        if not abrir_ruta(cliente.ruta_pdf):
            messagebox.showwarning("Archivo no disponible", "No se pudo abrir el PDF generado:\n" + cliente.ruta_pdf)

    def _abrir_jpg(self):
        cliente = self._cliente_seleccionado()
        if cliente is None or not cliente.ruta_imagen:
            return
        if not abrir_ruta(cliente.ruta_imagen):
            messagebox.showwarning("Archivo no disponible", "No se pudo abrir la imagen JPG generada:\n" + cliente.ruta_imagen)

    def _abrir_carpeta(self):
        cliente = self._cliente_seleccionado()
        if cliente is None:
            return
        ruta = cliente.ruta_pdf or cliente.ruta_imagen
        if not ruta:
            return
        carpeta = str(Path(ruta).parent)
        if not abrir_ruta(carpeta):
            messagebox.showwarning("Carpeta no disponible", "No se pudo abrir la carpeta:\n" + carpeta)

    def al_mostrar(self):
        self.visible = True
        self.refrescar()

    def al_evento(self, evento):
        if not self.visible:
            return
        if evento.tipo == "cliente_actualizado":
            datos = evento.datos.get("cliente") or {}
            if datos.get("ejecucion_id") not in (None, self.contexto.ejecucion_id):
                return
            iid = str(datos.get("id"))
            if self._arbol.exists(iid):
                self._arbol.item(iid, values=valores_fila(datos), tags=_tags_fila(datos))
                if self._seleccionado_id == datos.get("id"):
                    cliente = self._cliente_seleccionado()
                    if cliente is not None:
                        self._detalle_seleccion.configure(
                            text=(
                                f"Cliente seleccionado: contrato {cliente.contrato} · "
                                f"teléfono {formatear_telefono(cliente.telefono)} · estado {etiqueta_estado(cliente.estado)}"
                            )
                        )
                        self._actualizar_botones_archivo(cliente)
            elif self._estado_filtro() is None:
                self.refrescar()
        elif evento.tipo in ("jornada_iniciada", "jornada_finalizada"):
            if evento.datos.get("ejecucion_id") in (None, self.contexto.ejecucion_id):
                self.refrescar()

    def al_cambiar_contexto(self):
        self._seleccionado_id = None
        self._detalle_seleccion.configure(text="Seleccione un cliente para abrir sus archivos.")
        self._actualizar_botones_archivo(None)
        self.refrescar()
