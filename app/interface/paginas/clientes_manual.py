from tkinter import messagebox

import customtkinter as ctk

from app.interface.componentes import (
    COLOR_ACENTO,
    COLOR_ACENTO_HOVER,
    COLOR_ERROR,
    COLOR_EXITO,
    COLOR_TEXTO,
    COLOR_TEXTO_SUAVE,
    crear_panel,
    crear_tabla,
    etiqueta_suave,
    fuente,
    limpiar_tabla,
)
from app.interface.paginas.base import PaginaBase
from app.utils.normalizacion import (
    ErrorNormalizacion,
    formatear_telefono,
    normalizar_contrato,
    normalizar_telefono,
)

COLUMNAS = [
    ("numero", "#", 50),
    ("contrato", "Contrato EPM", 120),
    ("propietario", "Propietario", 200),
    ("inquilino", "Inquilino", 200),
    ("telefono", "Teléfono inquilino", 160),
]


class PaginaClientesManual(PaginaBase):
    titulo = "Clientes (alta manual)"
    subtitulo = "Registre los clientes a mano y cree la ejecución para iniciar la jornada"

    def __init__(self, master, contexto, navegar):
        super().__init__(master, contexto, navegar)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self._filas = []
        self._editando = None
        self._construir()
        self._actualizar_resumen()

    def _construir(self):
        panel_formulario = crear_panel(self)
        panel_formulario.grid(row=0, column=0, sticky="ew", padx=22, pady=(10, 8))
        panel_formulario.grid_columnconfigure(1, weight=1)
        panel_formulario.grid_columnconfigure(3, weight=1)
        self._entrada_contrato = self._crear_campo(panel_formulario, 0, "Número de contrato (EPM)")
        self._entrada_propietario = self._crear_campo(panel_formulario, 1, "Nombre del propietario")
        self._entrada_inquilino = self._crear_campo(panel_formulario, 2, "Nombre del inquilino")
        self._entrada_telefono = self._crear_campo(panel_formulario, 3, "Número de teléfono del inquilino")
        botones = ctk.CTkFrame(panel_formulario, fg_color="transparent")
        botones.grid(row=4, column=0, columnspan=4, sticky="ew", padx=16, pady=(6, 12))
        self._boton_agregar = ctk.CTkButton(
            botones,
            text="Agregar cliente",
            width=150,
            height=36,
            corner_radius=8,
            font=fuente(12, "bold"),
            fg_color=COLOR_ACENTO,
            hover_color=COLOR_ACENTO_HOVER,
            command=self._agregar_o_editar,
        )
        self._boton_agregar.pack(side="left")
        ctk.CTkButton(
            botones,
            text="Limpiar campos",
            width=130,
            height=36,
            corner_radius=8,
            font=fuente(12),
            fg_color="transparent",
            text_color=COLOR_TEXTO,
            border_width=1,
            border_color="#c7d2e0",
            hover_color="#e8eef6",
            command=self._limpiar_campos,
        ).pack(side="left", padx=(8, 0))
        self._boton_eliminar = ctk.CTkButton(
            botones,
            text="Eliminar cliente",
            width=140,
            height=36,
            corner_radius=8,
            font=fuente(12),
            fg_color="transparent",
            text_color=COLOR_ERROR,
            border_width=1,
            border_color=COLOR_ERROR,
            hover_color="#fde8e8",
            command=self._eliminar_seleccionado,
        )
        self._boton_eliminar.pack(side="left", padx=(8, 0))
        self._boton_eliminar.configure(state="disabled")
        etiqueta_suave(
            panel_formulario,
            "El contrato debe tener de 1 a 10 dígitos. El teléfono debe tener 10 dígitos o 12 con "
            "indicativo 57. Propietario e inquilino se usan en el mensaje de WhatsApp.",
        ).grid(row=5, column=0, columnspan=4, sticky="w", padx=16, pady=(0, 12))

        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.grid(row=1, column=0, sticky="ew", padx=22, pady=(2, 8))
        barra.grid_columnconfigure(0, weight=1)
        self._resumen = etiqueta_suave(barra, "Agregue clientes para crear la ejecución.")
        self._resumen.grid(row=0, column=0, sticky="w")
        self._boton_crear = ctk.CTkButton(
            barra,
            text="Iniciar jornada",
            width=190,
            height=38,
            corner_radius=8,
            font=fuente(13, "bold"),
            fg_color=COLOR_EXITO,
            hover_color="#16632f",
            state="disabled",
            command=self._crear_ejecucion,
        )
        self._boton_crear.grid(row=0, column=1, sticky="e")

        tabla = crear_tabla(self, COLUMNAS, alto=14)
        tabla["contenedor"].grid(row=2, column=0, sticky="nsew", padx=22, pady=(0, 18))
        self._arbol = tabla["arbol"]
        self._arbol.bind("<<TreeviewSelect>>", self._al_seleccionar)

    def _crear_campo(self, parent, columna, titulo):
        ctk.CTkLabel(
            parent, text=titulo, font=fuente(12), text_color=COLOR_TEXTO, anchor="w"
        ).grid(row=columna, column=0, sticky="w", padx=(16, 10), pady=(14, 4))
        entrada = ctk.CTkEntry(
            parent,
            height=34,
            corner_radius=8,
            font=fuente(12),
            fg_color="#f5f8fc",
            border_color="#c7d2e0",
            text_color=COLOR_TEXTO,
        )
        entrada.grid(row=columna, column=1, sticky="ew", padx=(0, 16), pady=(14, 4))
        return entrada

    def _actualizar_resumen(self):
        total = len(self._filas)
        if total == 0:
            self._resumen.configure(text="Agregue clientes para crear la ejecución.", text_color=COLOR_TEXTO_SUAVE)
        else:
            self._resumen.configure(
                text=f"{total} clientes listos. Puede editar o eliminar antes de crear la ejecución.",
                text_color=COLOR_EXITO,
            )
        self._boton_crear.configure(state="normal" if total > 0 else "disabled")
        self._boton_eliminar.configure(state="normal" if total > 0 else "disabled")

    def _redibujar_tabla(self):
        limpiar_tabla(self._arbol)
        for indice, fila in enumerate(self._filas, start=1):
            self._arbol.insert(
                "",
                "end",
                iid=str(indice),
                values=(
                    indice,
                    fila["contrato"],
                    fila["propietario"],
                    fila["inquilino"],
                    formatear_telefono(fila["telefono"]),
                ),
            )

    def _al_seleccionar(self, _evento=None):
        seleccion = self._arbol.selection()
        if not seleccion:
            return
        indice = int(seleccion[0]) - 1
        if indice < 0 or indice >= len(self._filas):
            return
        fila = self._filas[indice]
        self._limpiar_campos(silenciar=True)
        self._entrada_contrato.insert(0, fila["contrato"])
        self._entrada_propietario.insert(0, fila["propietario"])
        self._entrada_inquilino.insert(0, fila["inquilino"])
        self._entrada_telefono.insert(0, formatear_telefono(fila["telefono"]))
        self._editando = indice
        self._boton_agregar.configure(text="Guardar cambios")

    def _leer_campos(self):
        contrato_texto = self._entrada_contrato.get().strip()
        propietario = self._entrada_propietario.get().strip()
        inquilino = self._entrada_inquilino.get().strip()
        telefono_texto = self._entrada_telefono.get().strip()
        errores = []
        contrato = None
        telefono = None
        if not propietario:
            errores.append("El nombre del propietario es obligatorio")
        if not inquilino:
            errores.append("El nombre del inquilino es obligatorio")
        try:
            contrato = normalizar_contrato(contrato_texto)
        except ErrorNormalizacion as exc:
            errores.append("Contrato: " + str(exc))
        try:
            telefono = normalizar_telefono(telefono_texto)
        except ErrorNormalizacion as exc:
            errores.append("Teléfono: " + str(exc))
        if errores:
            messagebox.showerror("Datos incompletos", "\n".join(errores))
            return None
        return {"contrato": contrato, "propietario": propietario, "inquilino": inquilino, "telefono": telefono}

    def _agregar_o_editar(self):
        if self.contexto.trabajo_activo():
            messagebox.showwarning(
                "Ejecución en curso",
                "Hay una ejecución en curso. Deténgala antes de modificar la lista de clientes.",
            )
            return
        datos = self._leer_campos()
        if datos is None:
            return
        if self._editando is not None:
            indice = self._editando
            self._filas[indice] = datos
            self._editando = None
            self._boton_agregar.configure(text="Agregar cliente")
        else:
            for fila in self._filas:
                if fila["contrato"] == datos["contrato"]:
                    messagebox.showwarning(
                        "Cliente duplicado",
                        "Ya existe un cliente con el contrato " + datos["contrato"] + " en la lista.",
                    )
                    return
            self._filas.append(datos)
        self._limpiar_campos(silenciar=True)
        self._redibujar_tabla()
        self._actualizar_resumen()

    def _eliminar_seleccionado(self):
        if self.contexto.trabajo_activo():
            messagebox.showwarning(
                "Ejecución en curso",
                "Hay una ejecución en curso. Deténgala antes de modificar la lista de clientes.",
            )
            return
        seleccion = self._arbol.selection()
        if not seleccion:
            messagebox.showinfo("Sin selección", "Seleccione un cliente de la tabla para eliminarlo.")
            return
        indice = int(seleccion[0]) - 1
        if indice < 0 or indice >= len(self._filas):
            return
        fila = self._filas[indice]
        if not messagebox.askokcancel(
            "Eliminar cliente",
            f"¿Eliminar al cliente contrato {fila['contrato']} ({fila['inquilino']}) de la lista?",
        ):
            return
        del self._filas[indice]
        self._editando = None
        self._boton_agregar.configure(text="Agregar cliente")
        self._limpiar_campos(silenciar=True)
        self._redibujar_tabla()
        self._actualizar_resumen()

    def _limpiar_campos(self, silenciar=False):
        self._entrada_contrato.delete(0, "end")
        self._entrada_propietario.delete(0, "end")
        self._entrada_inquilino.delete(0, "end")
        self._entrada_telefono.delete(0, "end")
        if not silenciar:
            self._editando = None
            self._boton_agregar.configure(text="Agregar cliente")

    def _crear_ejecucion(self):
        if self.contexto.trabajo_activo():
            messagebox.showwarning(
                "Ejecución en curso",
                "Hay una ejecución en curso. Deténgala antes de crear otra.",
            )
            return
        if not self._filas:
            return
        filas = [
            {"numero_fila": indice + 1, **fila} for indice, fila in enumerate(self._filas)
        ]
        try:
            ejecucion = self.contexto.repositorio.crear_ejecucion(
                self.contexto.configuracion.mensaje, filas
            )
        except Exception as exc:
            messagebox.showerror("No se pudo crear la ejecución", str(exc))
            return
        self._filas = []
        self._editando = None
        self._boton_agregar.configure(text="Agregar cliente")
        self._limpiar_campos(silenciar=True)
        self._redibujar_tabla()
        self._actualizar_resumen()
        self.contexto.establecer_ejecucion(ejecucion.id)
        messagebox.showinfo(
            "Ejecución creada",
            f"Se creó la ejecución #{ejecucion.id} con {len(filas)} clientes.\n\n"
            "Continúe en Automatización EPM para iniciar el procesamiento.",
        )
        self.navegar("automatizacion")

    def al_mostrar(self):
        self.visible = True

    def al_cambiar_contexto(self):
        pass