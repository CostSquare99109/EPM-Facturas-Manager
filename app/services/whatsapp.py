import re
import time
from contextlib import suppress
from enum import StrEnum
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from app.services.errores import ErrorAutenticacion, ErrorChat


class ResultadoConfirmacion(StrEnum):
    CONFIRMADO_ENTER = "confirmado_enter"
    CONFIRMADO_BOTON = "confirmado_boton"
    OMITIDO = "omitido"
    DETENIDO = "detenido"


class AutomatizadorWhatsApp:
    SELECTORES_ADJUNTAR = (
        "button[aria-label='Adjuntar']:visible",
        "button[title='Adjuntar']:visible",
        "[aria-label='Adjuntar']:visible",
        "[title='Adjuntar']:visible",
        "span[data-icon='plus-rounded']:visible",
        "span[data-icon='plus']:visible",
        "[data-icon='plus-rounded']:visible",
        "[data-icon='plus']:visible",
        "button[aria-label='Attach']:visible",
        "button[title='Attach']:visible",
    )
    SELECTORES_EDITABLES = (
        "div[contenteditable='true']:visible",
        "[contenteditable='true'][role='textbox']:visible",
    )
    PATRON_MENU_FOTOS = re.compile(r"^\s*(Fotos y videos|Photos (&|and) videos)\s*$", re.IGNORECASE)
    PATRON_QR = re.compile(
        r"Vincular un dispositivo|Link a device|Escanea el c[oó]digo QR|Scan this QR code|Para usar WhatsApp Web",
        re.IGNORECASE,
    )
    PATRON_TELEFONO_INVALIDO = re.compile(
        r"n[uú]mero de tel[eé]fono compartido mediante la URL no es v[aá]lido|"
        r"phone number shared via url is invalid|"
        r"URL de tel[eé]fono no v[aá]lida",
        re.IGNORECASE,
    )

    def __init__(self, pagina, configuracion, url_base=None, registrar=None):
        self.pagina = pagina
        self.configuracion = configuracion
        self.url_base = (url_base or configuracion.url_whatsapp).rstrip("/")
        self.registrar = registrar or (lambda mensaje: None)

    def _avisar(self, mensaje):
        with suppress(Exception):
            self.registrar(mensaje)

    def _verificar_detencion(self, control):
        if control is not None:
            control.verificar_detencion()

    def _esperar_visible(self, selectores, tiempo_maximo, control=None):
        limite = time.monotonic() + tiempo_maximo
        while time.monotonic() < limite:
            self._verificar_detencion(control)
            for selector in selectores:
                try:
                    localizador = self.pagina.locator(selector).first
                    if localizador.count() and localizador.is_visible():
                        return localizador
                except Exception:
                    continue
            self.pagina.wait_for_timeout(200)
        return None

    def pagina_abierta(self):
        return self.pagina is not None and not self.pagina.is_closed()

    def estado_sesion(self):
        if self.pagina is None or self.pagina.is_closed():
            return "cerrada"
        try:
            if self.pagina.locator("#pane-side").count() > 0 or self.pagina.locator("#main").count() > 0:
                return "activa"
            if self.pagina.locator("canvas[aria-label*='QR' i]:visible, canvas[aria-label*='c[oó]digo' i]:visible").count() > 0:
                return "qr"
            texto = self.pagina.locator("body").inner_text(timeout=3000)
            if self.PATRON_QR.search(texto):
                return "qr"
            return "cargando"
        except Exception:
            return "cargando"

    def abrir_y_esperar_sesion(self, control=None, al_esperar=None):
        try:
            self.pagina.goto(self.url_base, wait_until="domcontentloaded", timeout=60000)
        except Exception as exc:
            raise ErrorAutenticacion("No se pudo abrir WhatsApp Web: " + str(exc).splitlines()[0][:200]) from exc
        return self.esperar_sesion(control, al_esperar)

    def esperar_sesion(self, control=None, al_esperar=None):
        limite = time.monotonic() + int(self.configuracion.tiempo_espera_login_whatsapp)
        aviso_dado = False
        while time.monotonic() < limite:
            self._verificar_detencion(control)
            estado = self.estado_sesion()
            if estado == "activa":
                return True
            if estado == "qr" and not aviso_dado and al_esperar is not None:
                al_esperar()
                aviso_dado = True
            self.pagina.wait_for_timeout(1000)
        raise ErrorAutenticacion(
            "Tiempo agotado esperando la sesión de WhatsApp Web. Escanee el código QR en la ventana del navegador y reintente."
        )

    def _dialogo_error_telefono(self):
        try:
            dialogos = self.pagina.locator("[role='dialog']:visible")
            for indice in range(dialogos.count()):
                if self.PATRON_TELEFONO_INVALIDO.search(dialogos.nth(indice).inner_text(timeout=1500)):
                    return True
            texto = self.pagina.locator("body").inner_text(timeout=2000)
            return bool(self.PATRON_TELEFONO_INVALIDO.search(texto))
        except Exception:
            return False

    def _verificar_chat(self, telefono):
        cabecera = self._esperar_visible(("#main header:visible",), 15)
        if cabecera is None:
            raise ErrorChat("WhatsApp no mostró la cabecera del chat")
        texto = cabecera.inner_text(timeout=3000)
        ultimos = str(telefono)[-10:]
        secuencias = re.findall(r"\+?\d[\d\s().-]{5,}\d", texto)
        if secuencias:
            coincide = False
            for secuencia in secuencias:
                digitos = re.sub(r"\D", "", secuencia)
                if len(digitos) >= 7 and (digitos.endswith(ultimos) or ultimos in digitos or str(telefono) in digitos):
                    coincide = True
                    break
            if not coincide:
                raise ErrorChat("El chat abierto no corresponde al teléfono solicitado")
        try:
            consulta = parse_qs(urlparse(self.pagina.url).query)
            telefonos_url = consulta.get("phone")
            if telefonos_url and re.sub(r"\D", "", telefonos_url[0]) != str(telefono):
                raise ErrorChat("La URL del chat no corresponde al teléfono solicitado")
        except ErrorChat:
            raise
        except Exception:
            pass

    def _esperar_chat(self, telefono, control):
        limite = time.monotonic() + int(self.configuracion.tiempo_espera_chat)
        while time.monotonic() < limite:
            self._verificar_detencion(control)
            if self._dialogo_error_telefono():
                raise ErrorChat("WhatsApp rechazó el número de teléfono o el enlace del chat")
            estado = self.estado_sesion()
            if estado == "qr":
                raise ErrorAutenticacion(
                    "La sesión de WhatsApp Web no está activa. Abra WhatsApp Web, escanee el código QR y reintente."
                )
            if self.pagina.locator("#main:visible").count() > 0:
                self._verificar_chat(telefono)
                return True
            self.pagina.wait_for_timeout(300)
        raise ErrorChat("WhatsApp no abrió el chat dentro del tiempo configurado")

    def _abrir_chat(self, telefono):
        url = f"{self.url_base}/send?phone={telefono}"
        try:
            self.pagina.goto(url, wait_until="domcontentloaded", timeout=60000)
        except Exception as exc:
            raise ErrorChat("No se pudo abrir el chat de WhatsApp: " + str(exc).splitlines()[0][:200]) from exc

    def _localizar_campo_mensaje(self):
        editables = self.pagina.locator(", ".join(self.SELECTORES_EDITABLES))
        total = editables.count()
        if total == 0:
            return None
        for indice in range(total - 1, -1, -1):
            candidato = editables.nth(indice)
            try:
                etiqueta = (candidato.get_attribute("aria-label") or "") + " " + (
                    candidato.get_attribute("aria-placeholder") or ""
                )
                if re.search(r"comentario|caption|descripci[oó]n|description", etiqueta, re.IGNORECASE):
                    return candidato
            except Exception:
                continue
        return editables.nth(total - 1)

    def _esperar_campo_mensaje(self, control, tiempo_maximo=30):
        limite = time.monotonic() + tiempo_maximo
        while time.monotonic() < limite:
            self._verificar_detencion(control)
            candidato = self._localizar_campo_mensaje()
            if candidato is not None:
                return candidato
            self.pagina.wait_for_timeout(200)
        return None

    def _adjuntar_imagen(self, ruta_imagen, control):
        adjuntar = self._esperar_visible(self.SELECTORES_ADJUNTAR, 30, control)
        if adjuntar is None:
            raise ErrorChat("No se encontró el botón Adjuntar de WhatsApp Web")
        adjuntar.click()
        opcion = self.pagina.get_by_text(self.PATRON_MENU_FOTOS).first
        try:
            opcion.wait_for(state="visible", timeout=10000)
        except Exception as exc:
            raise ErrorChat("No apareció la opción Fotos y videos de WhatsApp Web") from exc
        try:
            with self.pagina.expect_file_chooser(timeout=15000) as informacion:
                opcion.click()
            informacion.value.set_files(str(ruta_imagen))
        except Exception as exc:
            raise ErrorChat("No se pudo adjuntar la imagen en WhatsApp Web: " + str(exc).splitlines()[0][:200]) from exc

    def _escribir_mensaje(self, campo, mensaje, control):
        campo.click()
        self.pagina.keyboard.press("Control+A")
        self.pagina.keyboard.press("Backspace")
        self.pagina.keyboard.insert_text(mensaje)
        esperado = re.sub(r"\s+", " ", mensaje).strip()
        limite = time.monotonic() + 8
        while time.monotonic() < limite:
            self._verificar_detencion(control)
            try:
                editables = self.pagina.locator(", ".join(self.SELECTORES_EDITABLES))
                for indice in range(editables.count()):
                    actual = re.sub(r"\s+", " ", editables.nth(indice).inner_text(timeout=1500)).strip()
                    if actual == esperado:
                        return True
            except Exception:
                pass
            self.pagina.wait_for_timeout(200)
        raise ErrorChat("El mensaje no quedó escrito correctamente en la vista previa de WhatsApp Web")

    def _instalar_detector_enter(self):
        self.pagina.evaluate(
            """
            () => {
                window.__epmConfirmacionEnter = false;
                if (window.__epmListenerEnterInstalado) return;
                window.__epmListenerEnterInstalado = true;
                window.addEventListener('keydown', function (evento) {
                    if (evento.key === 'Enter' && !evento.shiftKey && !evento.isComposing) {
                        window.__epmConfirmacionEnter = true;
                    }
                }, true);
            }
            """
        )

    def preparar_mensaje(self, telefono, ruta_imagen, mensaje, control=None):
        ruta_imagen = Path(ruta_imagen)
        if not ruta_imagen.exists():
            raise ErrorChat("La imagen JPG de la factura no existe")
        self._abrir_chat(telefono)
        self._esperar_chat(telefono, control)
        self._adjuntar_imagen(ruta_imagen, control)
        campo = self._esperar_campo_mensaje(control, 30)
        if campo is None:
            raise ErrorChat("No apareció el campo de comentario de la imagen en WhatsApp Web")
        self._escribir_mensaje(campo, mensaje, control)
        self._instalar_detector_enter()
        with suppress(Exception):
            self.pagina.bring_to_front()
        return True

    def limpiar_vista_previa(self):
        try:
            if self.pagina is None or self.pagina.is_closed():
                return
            self.pagina.keyboard.press("Escape")
            limite = time.monotonic() + 1.5
            patron = re.compile(r"Descartar|Discard|Salir|Leave", re.IGNORECASE)
            while time.monotonic() < limite:
                try:
                    botones = self.pagina.locator("button:visible, [role='button']:visible")
                    for indice in range(botones.count()):
                        boton = botones.nth(indice)
                        texto = (boton.inner_text(timeout=500) or "").strip()
                        if texto and patron.fullmatch(texto):
                            boton.click()
                            return
                except Exception:
                    pass
                self.pagina.wait_for_timeout(150)
        except Exception:
            pass

    def esperar_confirmacion(self, control, permitir_enter=True):
        while True:
            if control.omision_solicitada():
                control.limpiar_omision()
                self.limpiar_vista_previa()
                return ResultadoConfirmacion.OMITIDO
            if control.detencion_solicitada():
                self.limpiar_vista_previa()
                return ResultadoConfirmacion.DETENIDO
            if control.confirmacion_solicitada():
                control.limpiar_confirmacion()
                return ResultadoConfirmacion.CONFIRMADO_BOTON
            if permitir_enter:
                try:
                    detectado = self.pagina.evaluate("() => window.__epmConfirmacionEnter === true")
                except Exception as exc:
                    raise ErrorChat("La ventana de WhatsApp se cerró antes de la confirmación manual") from exc
                if detectado:
                    return ResultadoConfirmacion.CONFIRMADO_ENTER
            self.pagina.wait_for_timeout(250)
