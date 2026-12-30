import unicodedata
from contextlib import suppress
from pathlib import Path
from tkinter import StringVar, filedialog, messagebox

import customtkinter as ctk

from app.config import guardar_configuracion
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
from app.services.excel_import import ErrorExcel, analizar_excel, leer_encabezados, listar_hojas

COLUMNAS = [
    ("fila", "Fila", 55),
    ("contrato_original", "Contrato (Excel)", 130),
    ("telefono_original", "Teléfono (Excel)", 135),
    ("contrato", "Contrato normalizado", 150),
    ("telefono", "Teléfono normalizado", 150),
    ("resultado", "Resultado", 80),
    ("detalle", "Detalle", 330),
]

CLAVES_CONTRATO = ("contrato",)
CLAVES_TELEFONO = ("whatsapp", "telefono", "celular", "movil")
MAXIMO_FILAS_VISTA = 1000


def normalizar_para_buscar(texto):
    sin_acentos = "".join(
        caracter
        for caracter in unicodedata.normalize("NFD", texto)
        if unicodedata.category(caracter) != "Mn"
    )
    return sin_acentos.lower()


class PaginaImportar(PaginaBase):
    titulo = "Importar Excel"
    subtitulo = "Elija la hoja y las columnas de contrato y teléfono, revise la vista previa y cree la ejecución"

    def __init__(self, master, contexto, navegar):
        super().__init__(master, contexto, navegar)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self._ruta = None
        self._hojas = []
        self._mapa_columnas = {}
        self._analisis = None
        self._cargado_inicial = False
        self._ruta_var = StringVar(value="")
        self._construir()

    def _construir(self):
        panel = crear_panel(self)
        panel.grid(row=0, column=0, sticky="ew", padx=22, pady=(10, 8))
        panel.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            panel, text="Archivo Excel", font=fuente(13, "bold"), text_color=COLOR_TEXTO
        ).grid(row=0, column=0, sticky="w", padx=(16, 10), pady=(14, 8))
        self._entrada_ruta = ctk.CTkEntry(
            panel,
            textvariable=self._ruta_var,
            state="readonly",
            height=34,
            font=fuente(12),
            fg_color="#f5f8fc",
            border_color="#c7d2e0",
            text_color=COLOR_TEXTO,
        )
        self._entrada_ruta.grid(row=0, column=1, columnspan=5, sticky="ew", pady=(14, 8))
        ctk.CTkButton(
            panel,
            text="Seleccionar archivo",
            width=150,
            height=34,
            corner_radius=8,
            font=fuente(12, "bold"),
            fg_color=COLOR_ACENTO,
            hover_color=COLOR_ACENTO_HOVER,
            command=self._seleccionar_archivo,
        ).grid(row=0, column=6, padx=(10, 16), pady=(14, 8))
        selectores = ctk.CTkFrame(panel, fg_color="transparent")
        selectores.grid(row=1, column=0, columnspan=7, sticky="ew", padx=16, pady=(2, 4))
        ctk.CTkLabel(
            selectores, text="Hoja", font=fuente(12), text_color=COLOR_TEXTO
        ).grid(row=0, column=0, padx=(0, 6), sticky="w")
        self._menu_hoja = self._crear_menu(selectores, 230, self._al_cambiar_hoja)
        self._menu_hoja.grid(row=0, column=1, padx=(0, 18), sticky="w")
        ctk.CTkLabel(
            selectores, text="Columna de contrato", font=fuente(12), text_color=COLOR_TEXTO
        ).grid(row=0, column=2, padx=(0, 6), sticky="w")
        self._menu_contrato = self._crear_menu(selectores, 250, self._al_cambiar_columna)
        self._menu_contrato.grid(row=0, column=3, padx=(0, 18), sticky="w")
        ctk.CTkLabel(
            selectores, text="Columna de teléfono", font=fuente(12), text_color=COLOR_TEXTO
        ).grid(row=0, column=4, padx=(0, 6), sticky="w")
        self._menu_telefono = self._crear_menu(selectores, 250, self._al_cambiar_columna)
        self._menu_telefono.grid(row=0, column=5, padx=(0, 18), sticky="w")
        self._boton_analizar = ctk.CTkButton(
            selectores,
            text="Analizar",
            width=120,
            height=34,
            corner_radius=8,
            font=fuente(12, "bold"),
            fg_color=COLOR_ACENTO,
            hover_color=COLOR_ACENTO_HOVER,
            state="disabled",
            command=self._analizar,
        )
        self._boton_analizar.grid(row=0, column=6, sticky="w")
        etiqueta_suave(
            panel,
            "La primera fila del Excel debe contener los encabezados. Se aceptan archivos .xlsx y .xlsm; "
            "el archivo original no se modifica. Los celulares deben tener 10 dígitos o 12 con indicativo 57.",
        ).grid(row=2, column=0, columnspan=7, sticky="w", padx=16, pady=(4, 12))

        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.grid(row=1, column=0, sticky="ew", padx=22, pady=(2, 8))
        barra.grid_columnconfigure(0, weight=1)
        self._resumen = ctk.CTkLabel(
            barra,
            text="Seleccione un archivo Excel para comenzar.",
            font=fuente(13, "bold"),
            text_color=COLOR_TEXTO_SUAVE,
            anchor="w",
        )
        self._resumen.grid(row=0, column=0, sticky="w")
        self._boton_importar = ctk.CTkButton(
            barra,
            text="Crear ejecución e importar",
            width=220,
            height=38,
            corner_radius=8,
            font=fuente(13, "bold"),
            fg_color=COLOR_EXITO,
            hover_color="#16632f",
            state="disabled",
            command=self._crear_ejecucion,
        )
        self._boton_importar.grid(row=0, column=1, sticky="e")

        tabla = crear_tabla(self, COLUMNAS, alto=16)
        tabla["contenedor"].grid(row=2, column=0, sticky="nsew", padx=22, pady=(0, 18))
        self._arbol = tabla["arbol"]
        self._arbol.tag_configure("valida", foreground=COLOR_EXITO)
        self._arbol.tag_configure("invalida", foreground=COLOR_ERROR)

    def _crear_menu(self, parent, ancho, comando):
        return ctk.CTkOptionMenu(
            parent,
            values=["—"],
            width=ancho,
            height=34,
            font=fuente(12),
            fg_color="#e7edf5",
            button_color="#c7d5e8",
            button_hover_color="#b5c8e2",
            text_color=COLOR_TEXTO,
            dropdown_font=fuente(12),
            state="disabled",
            command=comando,
        )

    def _seleccionar_archivo(self):
        if self.contexto.trabajo_activo():
            messagebox.showwarning(
                "Ejecución en curso",
                "Hay una ejecución en curso. Deténgala antes de importar otro archivo.",
            )
            return
        ruta = filedialog.askopenfilename(
            title="Seleccionar archivo Excel",
            filetypes=[("Archivos Excel", "*.xlsx *.xlsm"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return
        self._cargar_archivo(ruta)

    def _cargar_archivo(self, ruta, hoja_preferida=None, contrato_preferido=None, telefono_preferido=None):
        try:
            hojas = listar_hojas(ruta)
        except ErrorExcel as exc:
            messagebox.showerror("Excel no válido", str(exc))
            return False
        if not hojas:
            messagebox.showerror("Excel vacío", "El libro no contiene hojas.")
            return False
        self._ruta = str(ruta)
        self._ruta_var.set(self._ruta)
        self._hojas = hojas
        self._menu_hoja.configure(values=hojas, state="normal")
        hoja = hoja_preferida if hoja_preferida in hojas else hojas[0]
        self._menu_hoja.set(hoja)
        self._cargar_columnas(hoja, contrato_preferido, telefono_preferido)
        return True

    def _cargar_columnas(self, hoja, contrato_preferido=None, telefono_preferido=None):
        if not self._ruta:
            return
        try:
            encabezados = leer_encabezados(self._ruta, hoja)
        except ErrorExcel as exc:
            messagebox.showerror("No se pudo leer la hoja", str(exc))
            self._reiniciar_columnas()
            return
        if not encabezados:
            self._reiniciar_columnas()
            self._resumen.configure(
                text="La hoja seleccionada no contiene encabezados.", text_color=COLOR_ERROR
            )
            return
        self._mapa_columnas = {}
        etiquetas = []
        for encabezado in encabezados:
            etiqueta = f"{encabezado['letra']} - {encabezado['titulo']}"
            self._mapa_columnas[etiqueta] = encabezado
            etiquetas.append(etiqueta)
        self._menu_contrato.configure(values=etiquetas, state="normal")
        self._menu_telefono.configure(values=etiquetas, state="normal")
        opcion_contrato = self._elegir_columna(etiquetas, contrato_preferido, CLAVES_CONTRATO)
        letra_contrato = self._mapa_columnas[opcion_contrato]["letra"] if opcion_contrato else None
        opcion_telefono = self._elegir_columna(
            etiquetas, telefono_preferido, CLAVES_TELEFONO, excluir=letra_contrato
        )
        self._menu_contrato.set(opcion_contrato or etiquetas[0])
        self._menu_telefono.set(opcion_telefono or etiquetas[-1])
        self._boton_analizar.configure(state="normal")
        self._invalidar_analisis()

    def _reiniciar_columnas(self):
        self._mapa_columnas = {}
        for menu in (self._menu_contrato, self._menu_telefono):
            menu.configure(values=["—"], state="disabled")
            menu.set("—")
        self._boton_analizar.configure(state="disabled")
        self._invalidar_analisis()

    def _elegir_columna(self, opciones, letra_preferida, claves, excluir=None):
        if letra_preferida:
            for opcion in opciones:
                if self._mapa_columnas[opcion]["letra"] == letra_preferida:
                    return opcion
        for clave in claves:
            for opcion in opciones:
                if (
                    clave in normalizar_para_buscar(self._mapa_columnas[opcion]["titulo"])
                    and self._mapa_columnas[opcion]["letra"] != excluir
                ):
                    return opcion
        for opcion in opciones:
            if self._mapa_columnas[opcion]["letra"] != excluir:
                return opcion
        return opciones[0]

    def _al_cambiar_hoja(self, valor):
        self._cargar_columnas(valor)

    def _al_cambiar_columna(self, _valor):
        self._invalidar_analisis()

    def _invalidar_analisis(self):
        self._analisis = None
        limpiar_tabla(self._arbol)
        self._boton_importar.configure(state="disabled")
        self._resumen.configure(
            text="Revise las columnas seleccionadas y pulse Analizar.",
            text_color=COLOR_TEXTO_SUAVE,
        )

    def _analizar(self):
        if not self._ruta:
            return
        hoja = self._menu_hoja.get()
        encabezado_contrato = self._mapa_columnas.get(self._menu_contrato.get())
        encabezado_telefono = self._mapa_columnas.get(self._menu_telefono.get())
        if encabezado_contrato is None or encabezado_telefono is None:
            messagebox.showwarning(
                "Columnas incompletas",
                "Seleccione una columna para el contrato y otra para el teléfono.",
            )
            return
        resultado = analizar_excel(
            self._ruta, hoja, encabezado_contrato["indice"], encabezado_telefono["indice"]
        )
        self._analisis = {
            "ruta": self._ruta,
            "hoja": hoja,
            "contrato": encabezado_contrato,
            "telefono": encabezado_telefono,
            "resultado": resultado,
        }
        self._mostrar_resultado(resultado)

    def _mostrar_resultado(self, resultado):
        limpiar_tabla(self._arbol)
        for fila in resultado.filas[:MAXIMO_FILAS_VISTA]:
            etiqueta = "Válida" if fila.valido else "Error"
            detalle = fila.detalle or "Sin observaciones"
            self._arbol.insert(
                "",
                "end",
                values=(
                    fila.numero_fila,
                    fila.contrato_original,
                    fila.telefono_original,
                    fila.contrato,
                    fila.telefono,
                    etiqueta,
                    detalle,
                ),
                tags=("valida" if fila.valido else "invalida",),
            )
        if resultado.errores_generales:
            self._resumen.configure(
                text="No se puede importar: " + " ".join(resultado.errores_generales),
                text_color=COLOR_ERROR,
            )
            self._boton_importar.configure(state="disabled")
            return
        aviso_limite = ""
        if resultado.total > MAXIMO_FILAS_VISTA:
            aviso_limite = f" La vista previa muestra las primeras {MAXIMO_FILAS_VISTA} filas."
        if resultado.invalidas:
            self._resumen.configure(
                text=(
                    f"{resultado.total} filas: {len(resultado.validas)} válidas y "
                    f"{len(resultado.invalidas)} con errores. Corrija el archivo y vuelva a analizar; "
                    f"no se importan filas inválidas.{aviso_limite}"
                ),
                text_color=COLOR_ERROR,
            )
            self._boton_importar.configure(state="disabled")
            return
        self._resumen.configure(
            text=f"{len(resultado.validas)} filas válidas listas para importar.{aviso_limite}",
            text_color=COLOR_EXITO,
        )
        self._boton_importar.configure(state="normal")

    def _crear_ejecucion(self):
        if self.contexto.trabajo_activo():
            messagebox.showwarning(
                "Ejecución en curso",
                "Hay una ejecución en curso. Deténgala antes de importar otro archivo.",
            )
            return
        if not self._analisis:
            return
        datos = self._analisis
        resultado = datos["resultado"]
        if not resultado.puede_importar:
            return
        configuracion = self.contexto.configuracion
        try:
            ejecucion = self.contexto.repositorio.crear_ejecucion(
                datos["ruta"],
                datos["hoja"],
                datos["contrato"]["letra"],
                datos["telefono"]["letra"],
                configuracion.mensaje,
                resultado.validas,
            )
        except Exception as exc:
            messagebox.showerror("No se pudo crear la ejecución", str(exc))
            return
        configuracion.ultimo_excel = datos["ruta"]
        configuracion.ultima_hoja = datos["hoja"]
        configuracion.ultima_columna_contrato = datos["contrato"]["letra"]
        configuracion.ultima_columna_telefono = datos["telefono"]["letra"]
        with suppress(Exception):
            guardar_configuracion(self.contexto.rutas.configuracion, configuracion)
        self._invalidar_analisis()
        self.contexto.establecer_ejecucion(ejecucion.id)
        messagebox.showinfo(
            "Ejecución creada",
            f"Se creó la ejecución #{ejecucion.id} con {len(resultado.validas)} clientes válidos.\n\n"
            "Continúe en Automatización EPM para iniciar el procesamiento.",
        )
        self.navegar("automatizacion")

    def al_mostrar(self):
        self.visible = True
        if self._cargado_inicial or self._ruta:
            return
        self._cargado_inicial = True
        configuracion = self.contexto.configuracion
        if configuracion.ultimo_excel and Path(configuracion.ultimo_excel).is_file():
            self._cargar_archivo(
                configuracion.ultimo_excel,
                hoja_preferida=configuracion.ultima_hoja or None,
                contrato_preferido=configuracion.ultima_columna_contrato or None,
                telefono_preferido=configuracion.ultima_columna_telefono or None,
            )

    def al_cambiar_contexto(self):
        pass
