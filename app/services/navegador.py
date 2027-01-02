import os
import socket
import subprocess
import sys
import time
import urllib.request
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


def ruta_chrome_real():
    for variable in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData"):
        base = (os.environ.get(variable) or "").strip()
        if not base:
            continue
        ruta = Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe"
        if ruta.is_file():
            return ruta
    return None


def _puerto_libre():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sonda:
        sonda.bind(("127.0.0.1", 0))
        return int(sonda.getsockname()[1])


def _esperar_puerto_depuracion(puerto, proceso):
    limite = time.monotonic() + 20
    direccion = f"http://127.0.0.1:{puerto}/json/version"
    while time.monotonic() < limite:
        if proceso.poll() is not None:
            raise ErrorNavegador(
                "Google Chrome se cerró al abrirse (código " + str(proceso.returncode) + ")."
            )
        try:
            with urllib.request.urlopen(direccion, timeout=2) as respuesta:
                if respuesta.status == 200:
                    return
        except Exception:
            pass
        time.sleep(0.25)
    raise ErrorNavegador("Chrome real no abrió su puerto local de conexión a tiempo.")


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
        self._proceso_chrome_real = None
        self._navegador_real = None

    def iniciar(self):
        sync_playwright, _, _ = cargar_playwright()
        self._playwright = sync_playwright().start()
        try:
            self._limpiar_descargas()
            canal = self.configuracion.canal_navegador
            if canal == "chrome_real":
                self._iniciar_epm_chrome_real()
            else:
                self.contexto_epm = lanzar_contexto_persistente(
                    self._playwright,
                    self.rutas.perfil_epm,
                    canal,
                    headless=self.headless,
                    directorio_descargas=self.rutas.descargas_epm,
                )
                self.pagina_epm = pagina_inicial(self.contexto_epm)
            canal_whatsapp = "chromium" if canal == "chrome_real" else canal
            self.contexto_whatsapp = lanzar_contexto_persistente(
                self._playwright,
                self.rutas.perfil_whatsapp,
                canal_whatsapp,
                headless=self.headless,
            )
            self.pagina_whatsapp = pagina_inicial(self.contexto_whatsapp)
            return self
        except Exception:
            self.cerrar()
            raise

    def _iniciar_epm_chrome_real(self):
        ejecutable = ruta_chrome_real()
        if ejecutable is None:
            raise ErrorNavegador(
                "No se encontró Google Chrome instalado en el equipo. Instálelo o vuelva "
                "al canal de navegador Chromium incluido."
            )
        puerto = _puerto_libre()
        perfil = Path(self.rutas.perfil_epm)
        perfil.mkdir(parents=True, exist_ok=True)
        argumentos = [
            str(ejecutable),
            f"--remote-debugging-port={puerto}",
            "--remote-debugging-address=127.0.0.1",
            f"--user-data-dir={perfil}",
            "--no-first-run",
            "--no-default-browser-check",
            "--start-maximized",
            "about:blank",
        ]
        try:
            self._proceso_chrome_real = subprocess.Popen(
                argumentos, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
        except OSError as exc:
            raise ErrorNavegador(
                "No se pudo abrir Google Chrome: " + str(exc).splitlines()[0][:200]
            ) from exc
        _esperar_puerto_depuracion(puerto, self._proceso_chrome_real)
        try:
            self._navegador_real = self._playwright.chromium.connect_over_cdp(
                f"http://127.0.0.1:{puerto}"
            )
        except Exception as exc:
            detalle = str(exc).splitlines()[0][:250]
            raise ErrorNavegador(
                "No se pudo conectar con la ventana de Chrome real. Detalle: " + detalle
            ) from exc
        if self._navegador_real.contexts:
            self.contexto_epm = self._navegador_real.contexts[0]
        else:
            self.contexto_epm = self._navegador_real.new_context()
        self.pagina_epm = pagina_inicial(self.contexto_epm)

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
        proceso = self._proceso_chrome_real
        self._proceso_chrome_real = None
        self._navegador_real = None
        if proceso is not None and proceso.poll() is None:
            with suppress(Exception):
                proceso.terminate()
                try:
                    proceso.wait(timeout=5)
                except Exception:
                    proceso.kill()
