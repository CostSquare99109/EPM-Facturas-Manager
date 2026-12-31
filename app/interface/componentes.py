import os
import subprocess
import sys
from contextlib import suppress
from pathlib import Path
from tkinter import ttk

import customtkinter as ctk

COLOR_FONDO = "#f2f5f9"
COLOR_BARRA = "#0f2744"
COLOR_BARRA_ACTIVO = "#1f5f9e"
COLOR_TARJETA = "#ffffff"
COLOR_BORDE = "#dbe3ee"
COLOR_TEXTO = "#17212f"
COLOR_TEXTO_SUAVE = "#5b6b80"
COLOR_ACENTO = "#1f6feb"
COLOR_ACENTO_HOVER = "#1858c4"
COLOR_EXITO = "#1e7d3c"
COLOR_ERROR = "#c62828"
COLOR_AVISO = "#b26a00"
COLOR_INFO = "#1f5f9e"
FUENTE = "Segoe UI"
FUENTE_MONO = "Consolas"

ETIQUETAS_EJECUCION = {
    "en_curso": "En curso",
    "recuperada": "Recuperada",
    "interrumpida": "Interrumpida",
    "finalizada": "Finalizada",
    "finalizada_con_errores": "Finalizada con errores",
    "error_sesion": "Error de sesión",
    "error": "Error",
}

COLORES_ESTADO = {
    "pendiente": COLOR_TEXTO_SUAVE,
    "consultando_epm": COLOR_INFO,
    "descargando": COLOR_INFO,
    "procesando_pdf": COLOR_INFO,
    "preparando_whatsapp": COLOR_INFO,
    "esperando_confirmacion": COLOR_AVISO,
    "confirmado_manualmente": COLOR_EXITO,
    "factura_pagada": "#1f5f9e",
    "omitido": "#6b7280",
    "fallido": COLOR_ERROR,
}

COLOR_PRECIO_ROJO = "#c62828"


def fuente(tamano=13, peso="normal"):
    return ctk.CTkFont(family=FUENTE, size=tamano, weight=peso)


def etiqueta_ejecucion(estado):
    return ETIQUETAS_EJECUCION.get(estado, estado or "")


def color_estado(estado):
    return COLORES_ESTADO.get(str(estado), COLOR_TEXTO_SUAVE)


def crear_panel(parent, fg_color=COLOR_TARJETA):
    return ctk.CTkFrame(
        parent,
        fg_color=fg_color,
        corner_radius=12,
        border_width=1,
        border_color=COLOR_BORDE,
    )


def crear_tarjeta(parent, titulo, valor="0", color_valor=COLOR_TEXTO):
    marco = crear_panel(parent)
    etiqueta_titulo = ctk.CTkLabel(
        marco,
        text=titulo,
        font=fuente(12),
        text_color=COLOR_TEXTO_SUAVE,
        anchor="w",
    )
    etiqueta_titulo.pack(fill="x", padx=16, pady=(12, 0))
    etiqueta_valor = ctk.CTkLabel(
        marco,
        text=str(valor),
        font=fuente(28, "bold"),
        text_color=color_valor,
        anchor="w",
    )
    etiqueta_valor.pack(fill="x", padx=16, pady=(0, 12))
    return {"marco": marco, "titulo": etiqueta_titulo, "valor": etiqueta_valor}


def actualizar_tarjeta(tarjeta, valor, color=None):
    tarjeta["valor"].configure(text=str(valor))
    if color is not None:
        tarjeta["valor"].configure(text_color=color)


def configurar_estilos_tabla():
    estilo = ttk.Style()
    with suppress(Exception):
        estilo.theme_use("clam")
    estilo.configure(
        "Epm.Treeview",
        background=COLOR_TARJETA,
        foreground=COLOR_TEXTO,
        fieldbackground=COLOR_TARJETA,
        rowheight=28,
        font=(FUENTE, 10),
        borderwidth=0,
    )
    estilo.configure(
        "Epm.Treeview.Heading",
        background="#e7edf5",
        foreground=COLOR_TEXTO,
        font=(FUENTE, 10, "bold"),
        relief="flat",
        padding=(6, 4),
    )
    estilo.map(
        "Epm.Treeview",
        background=[("selected", "#cfe2ff")],
        foreground=[("selected", COLOR_TEXTO)],
    )
    estilo.map("Epm.Treeview.Heading", background=[("active", "#d7e3f2")])


def crear_tabla(parent, columnas, alto=10):
    configurar_estilos_tabla()
    contenedor = crear_panel(parent)
    contenedor.grid_rowconfigure(0, weight=1)
    contenedor.grid_columnconfigure(0, weight=1)
    arbol = ttk.Treeview(
        contenedor,
        columns=[columna[0] for columna in columnas],
        show="headings",
        style="Epm.Treeview",
        height=alto,
        selectmode="browse",
    )
    for clave, titulo, ancho in columnas:
        arbol.heading(clave, text=titulo, anchor="w")
        arbol.column(clave, width=ancho, minwidth=50, anchor="w", stretch=True)
    barra = ttk.Scrollbar(contenedor, orient="vertical", command=arbol.yview)
    arbol.configure(yscrollcommand=barra.set)
    arbol.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)
    barra.grid(row=0, column=1, sticky="ns", padx=(0, 8), pady=8)
    return {"contenedor": contenedor, "arbol": arbol, "barra": barra}


def limpiar_tabla(arbol):
    for item in arbol.get_children():
        arbol.delete(item)


def crear_registro_texto(parent, alto=10):
    contenedor = crear_panel(parent)
    contenedor.grid_rowconfigure(0, weight=1)
    contenedor.grid_columnconfigure(0, weight=1)
    texto = ctk.CTkTextbox(
        contenedor,
        height=max(120, int(alto) * 18),
        corner_radius=8,
        fg_color="#101827",
        text_color="#e5edf7",
        font=(FUENTE_MONO, 10),
        wrap="word",
        activate_scrollbars=True,
    )
    texto.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
    texto.configure(state="disabled")
    return {"contenedor": contenedor, "texto": texto, "alto": alto}


def escribir_registro(registro, lineas):
    texto = registro["texto"]
    texto.configure(state="normal")
    texto.delete("1.0", "end")
    if isinstance(lineas, str):
        lineas = [lineas]
    texto.insert("1.0", "\n".join(lineas))
    texto.configure(state="disabled")
    texto.see("end")


def agregar_registro(registro, linea):
    texto = registro["texto"]
    texto.configure(state="normal")
    texto.insert("end", linea + "\n")
    texto.configure(state="disabled")
    texto.see("end")


def abrir_ruta(ruta):
    ruta = Path(ruta)
    if not ruta.exists():
        return False
    try:
        if os.name == "nt":
            os.startfile(str(ruta))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(ruta)])
        else:
            subprocess.Popen(["xdg-open", str(ruta)])
        return True
    except Exception:
        return False


def etiqueta_seccion(parent, texto):
    return ctk.CTkLabel(
        parent,
        text=texto,
        font=fuente(15, "bold"),
        text_color=COLOR_TEXTO,
        anchor="w",
    )


def etiqueta_suave(parent, texto, **kwargs):
    opciones = {
        "font": fuente(12),
        "text_color": COLOR_TEXTO_SUAVE,
        "anchor": "w",
        "justify": "left",
    }
    opciones.update(kwargs)
    return ctk.CTkLabel(parent, text=texto, **opciones)
