import re
import time
from contextlib import suppress
from pathlib import Path

from app.services.errores import DetencionSolicitada, ErrorAutenticacion, ErrorDescarga, ErrorPortal
from app.services.pdf_service import ErrorPdf, validar_pdf


class AutomatizadorEPM:
    SELECTORES_CAMPO_CONTRATO = (
        "#numeroContrato input:visible",
        "input#numeroContrato:visible",
        "input[name='numeroContrato']:visible",
        "epm-input#numeroContrato input:visible",
        "app-card-consulta-factura input[type='text']:visible",
    )
    SELECTORES_BOTON_CONSULTAR = (
        "#consultarFactura button:visible",
        "button#consultarFactura:visible",
        "#consultarFactura:visible",
        "app-card-consulta-factura button:has-text('Consultar'):visible",
        "app-card-consulta-factura epm-button:has-text('Consultar'):visible",
    )
    SELECTOR_TARJETA = "app-card-factura:visible"
    SELECTOR_DESCARGAR = "button[aria-label='Descargar factura']:visible"
    PATRON_SIN_RESULTADOS = re.compile(
        r"no se encontr[oó]|no hay facturas|sin facturas|contrato no encontrado|no existe factura",
        re.IGNORECASE,
    )

    def __init__(self, pagina, configuracion, url_inicio=None, url_facturas=None, registrar=None):
        self.pagina = pagina
        self.configuracion = configuracion
        self.url_inicio = url_inicio or configuracion.url_epm_inicio
        self.url_facturas = url_facturas or configuracion.url_epm_facturas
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

    def sesion_iniciada(self):
        if self.pagina is None or self.pagina.is_closed():
            return False
        try:
            url = self.pagina.url.lower()
            if any(clave in url for clave in ("b2c.epm.com.co", "login.microsoftonline", "login.live.com")):
                return False
            if self.pagina.locator("#signInName:visible, input[type='password']:visible").count() > 0:
                return False
            if self.pagina.locator("app-card-consulta-factura:visible").count() > 0:
                return True
            texto = self.pagina.locator("body").inner_text(timeout=3000)
            if re.search(r"Reg[ií]strate o inicia sesi[oó]n", texto, re.IGNORECASE):
                return False
            return bool(
                re.search(r"Servicios p[uú]blicos|Cerrar sesi[oó]n|Mis facturas|Panel", texto, re.IGNORECASE)
            )
        except Exception:
            return False

    def abrir_portal(self):
        try:
            self.pagina.goto(self.url_inicio, wait_until="domcontentloaded", timeout=60000)
        except Exception as exc:
            raise ErrorPortal("No se pudo abrir el portal de EPM: " + str(exc).splitlines()[0][:200]) from exc

    def esperar_sesion(self, control=None, al_esperar=None):
        limite = time.monotonic() + int(self.configuracion.tiempo_espera_login_epm)
        aviso_dado = False
        while time.monotonic() < limite:
            self._verificar_detencion(control)
            if self.sesion_iniciada():
                return True
            if not aviso_dado and al_esperar is not None:
                al_esperar()
                aviso_dado = True
            self.pagina.wait_for_timeout(1000)
        raise ErrorAutenticacion(
            "Tiempo agotado esperando el inicio de sesión manual en EPM. Inicie sesión en la ventana del navegador y reintente."
        )

    def asegurar_acceso_facturas(self, control=None, al_esperar=None):
        if not self.sesion_iniciada():
            self.abrir_portal()
            self.esperar_sesion(control, al_esperar)
        try:
            self.pagina.goto(self.url_facturas, wait_until="domcontentloaded", timeout=60000)
        except Exception as exc:
            raise ErrorPortal("No se pudo abrir la consulta de facturas de EPM: " + str(exc).splitlines()[0][:200]) from exc
        campo = self._esperar_visible(self.SELECTORES_CAMPO_CONTRATO, 30, control)
        if campo is None:
            if not self.sesion_iniciada():
                self.esperar_sesion(control, al_esperar)
                return self.asegurar_acceso_facturas(control, al_esperar)
            raise ErrorPortal(
                "No se encontró el campo de contrato en Factura Web. El portal pudo cambiar; revise docs/INVESTIGACION_PORTAL.md"
            )
        return campo

    def _leer_pdf_descargado(self, descargas, respuestas_pdf, tiempo_maximo, control):
        limite = time.monotonic() + tiempo_maximo
        while time.monotonic() < limite:
            self._verificar_detencion(control)
            if descargas:
                descarga = descargas[0]
                fallo = descarga.failure()
                if fallo:
                    raise ErrorDescarga("EPM reportó un fallo de descarga: " + str(fallo)[:200])
                ruta = descarga.path()
                if ruta:
                    datos = Path(ruta).read_bytes()
                    if datos.lstrip().startswith(b"%PDF-"):
                        return datos
            for respuesta in list(respuestas_pdf):
                try:
                    datos = respuesta.body()
                    if datos and datos.lstrip().startswith(b"%PDF-"):
                        return datos
                except Exception:
                    continue
            self.pagina.wait_for_timeout(200)
        return None

    def _capturar_descarga(self, boton, control):
        pagina = self.pagina
        contexto = pagina.context
        descargas = []
        respuestas_pdf = []
        paginas_nuevas = []

        def al_descargar(descarga):
            descargas.append(descarga)

        def al_respuesta(respuesta):
            with suppress(Exception):
                tipo = (respuesta.headers.get("content-type") or "").lower()
                if "pdf" in tipo:
                    respuestas_pdf.append(respuesta)

        def al_abrir_pagina(nueva):
            paginas_nuevas.append(nueva)
            with suppress(Exception):
                nueva.on("download", al_descargar)

        pagina.on("download", al_descargar)
        contexto.on("response", al_respuesta)
        contexto.on("page", al_abrir_pagina)
        try:
            boton.click(timeout=15000)
            return self._leer_pdf_descargado(
                descargas,
                respuestas_pdf,
                int(self.configuracion.tiempo_espera_descarga),
                control,
            )
        finally:
            with suppress(Exception):
                pagina.remove_listener("download", al_descargar)
            with suppress(Exception):
                contexto.remove_listener("response", al_respuesta)
            with suppress(Exception):
                contexto.remove_listener("page", al_abrir_pagina)
            for nueva in paginas_nuevas:
                with suppress(Exception):
                    if not nueva.is_closed():
                        nueva.close()

    def _tarjetas_del_contrato(self, contrato):
        tarjetas = []
        total = self.pagina.locator(self.SELECTOR_TARJETA).count()
        for indice in range(total):
            tarjeta = self.pagina.locator(self.SELECTOR_TARJETA).nth(indice)
            try:
                texto = tarjeta.inner_text(timeout=3000)
            except Exception:
                continue
            digitos = re.sub(r"\D", "", texto)
            if contrato in digitos:
                tarjetas.append(tarjeta)
        return tarjetas

    def _esperar_tarjetas(self, contrato, control):
        limite = time.monotonic() + int(self.configuracion.tiempo_espera_resultado_epm)
        while time.monotonic() < limite:
            self._verificar_detencion(control)
            tarjetas = self._tarjetas_del_contrato(contrato)
            descargables = [t for t in tarjetas if t.locator(self.SELECTOR_DESCARGAR).count() > 0]
            if descargables:
                return descargables
            try:
                alertas = self.pagina.locator("[role='alert']:visible, epm-notification:visible, .epm-notification:visible")
                for indice in range(alertas.count()):
                    if self.PATRON_SIN_RESULTADOS.search(alertas.nth(indice).inner_text(timeout=1500)):
                        raise ErrorPortal("EPM no devolvió facturas descargables para el contrato consultado")
            except ErrorPortal:
                raise
            except Exception:
                pass
            self.pagina.wait_for_timeout(250)
        return []

    def _intento_descarga(self, contrato, control):
        campo = self.asegurar_acceso_facturas(control)
        campo.click()
        campo.fill("")
        campo.press_sequentially(contrato, delay=40)
        boton = self._esperar_visible(self.SELECTORES_BOTON_CONSULTAR, 10, control)
        if boton is None:
            raise ErrorPortal("No se encontró el botón Consultar en Factura Web")
        boton.click(timeout=15000)
        tarjetas = self._esperar_tarjetas(contrato, control)
        if not tarjetas:
            raise ErrorPortal("No se encontraron facturas descargables para el contrato consultado")
        ultimo_error = None
        for tarjeta in tarjetas[:3]:
            self._verificar_detencion(control)
            boton_descarga = tarjeta.locator(self.SELECTOR_DESCARGAR).first
            if not boton_descarga.count():
                continue
            datos = self._capturar_descarga(boton_descarga, control)
            if not datos:
                ultimo_error = ErrorDescarga("EPM no entregó el PDF dentro del tiempo configurado")
                continue
            try:
                informacion = validar_pdf(datos, contrato)
            except ErrorPdf as exc:
                ultimo_error = ErrorDescarga("El PDF descargado no superó la validación: " + str(exc))
                continue
            informacion["datos"] = datos
            return informacion
        if ultimo_error is not None:
            raise ultimo_error
        raise ErrorDescarga("No se pudo descargar un PDF válido de la factura")

    def consultar_y_descargar(self, contrato, control=None):
        ultimo_error = None
        intentos = max(1, int(self.configuracion.reintentos_epm))
        for intento in range(1, intentos + 1):
            self._verificar_detencion(control)
            try:
                return self._intento_descarga(contrato, control)
            except (DetencionSolicitada, ErrorAutenticacion):
                raise
            except Exception as exc:
                ultimo_error = exc
                if intento < intentos:
                    self._avisar(f"Reintento {intento + 1} de {intentos} para la consulta en EPM")
                    self.pagina.wait_for_timeout(1000)
        if isinstance(ultimo_error, ErrorDescarga):
            raise ultimo_error
        if isinstance(ultimo_error, ErrorPortal):
            raise ultimo_error
        raise ErrorDescarga("No se pudo completar la consulta en EPM: " + str(ultimo_error)[:250])
