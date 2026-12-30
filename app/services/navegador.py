import os
import sys
from contextlib import suppress
from pathlib import Path

from app.services.errores import ErrorNavegador


def configurar_entorno_playwright():
    if getattr(sys, "frozen", False):
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "0")


def cargar_playwright():
    configurar_entorno_playwright()
    try:
        from playwright.sync_api import Error as ErrorPlaywright
        from playwright.sync_api import TimeoutError as TimeoutPlaywright
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        raise ErrorNavegador(
            "Playwright no está instalado o no se pudo cargar. Instale playwright==1.66.1"
        ) from exc
    return sync_playwright, ErrorPlaywright, TimeoutPlaywright


def opciones_contexto(canal="chromium", headless=False, directorio_descargas=None):
    opciones = {
        "headless": bool(headless),
        "accept_downloads": True,
        "locale": "es-CO",
        "args": ["--start-maximized"],
    }
    if not headless:
        opciones["no_viewport"] = True
    if directorio_descargas:
        opciones["downloads_path"] = str(directorio_descargas)
    if canal == "msedge":
        opciones["channel"] = "msedge"
    elif canal == "chrome":
        opciones["channel"] = "chrome"
    return opciones


def lanzar_contexto_persistente(playwright, ruta_perfil, canal="chromium", headless=False, directorio_descargas=None):
    opciones = opciones_contexto(canal, headless, directorio_descargas)
    try:
        return playwright.chromium.launch_persistent_context(str(ruta_perfil), **opciones)
    except Exception as exc:
        detalle = str(exc).splitlines()[0][:300]
        if canal in ("msedge", "chrome"):
            raise ErrorNavegador(
                f"No se pudo iniciar {canal} con el perfil indicado. "
                "Verifique que esté instalado o use Chromium incluido. "
                f"Detalle: {detalle}"
            ) from exc
        raise ErrorNavegador(
            "No se pudo iniciar Chromium incluido. Detalle: " + detalle
        ) from exc


def pagina_inicial(contexto):
    if contexto.pages:
        return contexto.pages[0]
    return contexto.new_page()


class SesionNavegadores:
    def __init__(self, rutas, configuracion, headless=False):
        self.rutas = rutas
        self.configuracion = configuracion
        self.headless = bool(headless)
        self._playwright = None
        self.contexto_epm = None
        self.contexto_whatsapp = None
        self.pagina_epm = None
        self.pagina_whatsapp = None

    def iniciar(self):
        sync_playwright, _, _ = cargar_playwright()
        self._playwright = sync_playwright().start()
        try:
            self._limpiar_descargas()
            self.contexto_epm = lanzar_contexto_persistente(
                self._playwright,
                self.rutas.perfil_epm,
                self.configuracion.canal_navegador,
                headless=self.headless,
                directorio_descargas=self.rutas.descargas_epm,
            )
            self.pagina_epm = pagina_inicial(self.contexto_epm)
            self.contexto_whatsapp = lanzar_contexto_persistente(
                self._playwright,
                self.rutas.perfil_whatsapp,
                self.configuracion.canal_navegador,
                headless=self.headless,
            )
            self.pagina_whatsapp = pagina_inicial(self.contexto_whatsapp)
            return self
        except Exception:
            self.cerrar()
            raise

    def _limpiar_descargas(self):
        carpeta = Path(self.rutas.descargas_epm)
        if not carpeta.exists():
            return
        for archivo in carpeta.iterdir():
            if archivo.is_file():
                with suppress(OSError):
                    archivo.unlink()

    def cerrar(self):
        for contexto in (self.contexto_epm, self.contexto_whatsapp):
            if contexto is not None:
                with suppress(Exception):
                    contexto.close()
        self.contexto_epm = None
        self.contexto_whatsapp = None
        self.pagina_epm = None
        self.pagina_whatsapp = None
        if self._playwright is not None:
            with suppress(Exception):
                self._playwright.stop()
            self._playwright = None
