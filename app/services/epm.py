import re
import time
from contextlib import suppress
from pathlib import Path

from app.services.errores import DetencionSolicitada, ErrorAutenticacion, ErrorDescarga, ErrorPortal
from app.services.pdf_service import ErrorPdf, validar_pdf

TIMEOUT_SELECCION_TIPO_CONSULTA = 120


class AutomatizadorEPM:
    SELECTORES_FORMULARIO = (
        "app-formulario-historicos",
        ".cardSeletcTypeConsulta",
    )
    SELECTORES_SELECT_CONTRATO = (
        'epm-select[formControlName="numeroBusqueda"]',
    )
    SELECTOR_SELECT_CONTRATO_INTERNO = 'epm-select[formControlName="numeroBusqueda"] select'
    SELECTORES_BOTON_CONSULTAR = (
        "app-formulario-historicos epm-button:has-text('Consultar')",
        "epm-button:has-text('Consultar')",
    )
    SELECTOR_TABLA = "app-custom-epm-table table[aria-label='table']:visible"
    SELECTOR_BOTON_PDF = "button[aria-label='Abrir documento']:visible"
    PATRON_SIN_RESULTADOS = re.compile(
        r"no se encontr[oó]|no hay facturas|sin facturas|contrato no encontrado|no existe factura",
        re.IGNORECASE,
    )
    PATRON_VALOR_MONETARIO = re.compile(
        r"^\$?\s?\d{1,3}(?:\.\d{3})*,\d{2}$|^\$?\s?\d{1,3}(?:\.\d{3})+$|^\d{1,3}(?:,\d{3})*\.\d{2}$"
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
            if (
                self.pagina.locator("app-consultar-historico-factura:visible").count() > 0
                or self.pagina.locator("app-formulario-historicos:visible").count() > 0
            ):
                return True
            texto = self.pagina.locator("body").inner_text(timeout=3000)
            if re.search(r"Reg[ií]strate o inicia sesi[oó]n", texto, re.IGNORECASE):
                return False
            return bool(
                re.search(
                    r"Servicios p[uú]blicos|Cerrar sesi[oó]n|Mis facturas|Panel|Hist[oó]ricos",
                    texto,
                    re.IGNORECASE,
                )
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
        if self.sesion_iniciada() and self._formulario_listo():
            self._esperar_seleccion_tipo_consulta(control, al_esperar)
            return True
        if not self.sesion_iniciada():
            self.abrir_portal()
            self.esperar_sesion(control, al_esperar)
        try:
            self.pagina.goto(self.url_facturas, wait_until="domcontentloaded", timeout=60000)
        except Exception as exc:
            raise ErrorPortal(
                "No se pudo abrir la consulta de históricos de EPM: " + str(exc).splitlines()[0][:200]
            ) from exc
        formulario = self._esperar_visible(self.SELECTORES_FORMULARIO, 30, control)
        if formulario is None:
            if not self.sesion_iniciada():
                self.esperar_sesion(control, al_esperar)
                return self.asegurar_acceso_facturas(control, al_esperar)
            raise ErrorPortal(
                "No se encontró el formulario de Históricos Factura. El portal pudo cambiar; "
                "revise docs/INVESTIGACION_PORTAL.md"
            )
        self._esperar_seleccion_tipo_consulta(control, al_esperar)
        return formulario

    def _formulario_listo(self):
        for selector in self.SELECTORES_FORMULARIO:
            try:
                localizador = self.pagina.locator(selector).first
                if localizador.count() and localizador.is_visible():
                    return True
            except Exception:
                continue
        return False

    def _esperar_seleccion_tipo_consulta(self, control, al_esperar=None):
        limite = time.monotonic() + TIMEOUT_SELECCION_TIPO_CONSULTA
        aviso_dado = False
        while time.monotonic() < limite:
            self._verificar_detencion(control)
            if self._opciones_contrato_disponibles():
                return True
            if not aviso_dado and al_esperar is not None:
                aviso_dado = True
                al_esperar()
            if not self.sesion_iniciada():
                self.esperar_sesion(control, None)
                return self.asegurar_acceso_facturas(control, None)
            self.pagina.wait_for_timeout(500)
        raise ErrorPortal(
            "No apareció el selector de factura. En la ventana de EPM elija el tipo de consulta "
            "'Facturas Inscritas' y seleccione el contrato, o vuelva a iniciar la jornada."
        )

    def _localizar_select_contrato(self):
        for selector in self.SELECTORES_SELECT_CONTRATO:
            try:
                localizador = self.pagina.locator(selector).first
                if localizador.count() and localizador.is_visible():
                    return localizador
            except Exception:
                continue
        return None

    def _opciones_contrato_disponibles(self):
        host = self._localizar_select_contrato()
        if host is None:
            return False
        with suppress(Exception):
            opciones = host.locator("option")
            if opciones.count() > 0:
                return True
        with suppress(Exception):
            total = self.pagina.evaluate(
                """(selector) => {
                    const host = document.querySelector(selector);
                    if (!host) return 0;
                    const select = host.shadowRoot ? host.shadowRoot.querySelector('select') : null;
                    return select ? select.options.length : 0;
                }""",
                self.SELECTORES_SELECT_CONTRATO[0],
            )
            return total > 1
        return False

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
            with suppress(Exception):
                nueva.on("close", lambda _: None)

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

    def _indices_encabezados(self):
        encabezados = {}
        try:
            columnas = self.pagina.locator("app-custom-epm-table thead tr th")
            for indice in range(columnas.count()):
                texto = columnas.nth(indice).inner_text(timeout=2000).strip()
                if texto:
                    encabezados[indice] = texto
        except Exception:
            pass
        return encabezados

    def _indice_columna_pagado(self, encabezados):
        for indice, texto in encabezados.items():
            if re.search(r"pagado\s*en", texto, re.IGNORECASE):
                return indice
        return None

    def _texto_celda(self, fila, indice_columna):
        celdas = fila.locator("td")
        if celdas.count() <= indice_columna:
            return None
        with suppress(Exception):
            return celdas.nth(indice_columna).inner_text(timeout=3000).strip()
        return None

    def _esperar_tabla(self, control):
        limite = time.monotonic() + int(self.configuracion.tiempo_espera_resultado_epm)
        while time.monotonic() < limite:
            self._verificar_detencion(control)
            try:
                tabla = self.pagina.locator(self.SELECTOR_TABLA)
                if tabla.count() and tabla.first.is_visible():
                    filas = self.pagina.locator("app-custom-epm-table tbody tr")
                    if filas.count() > 0:
                        return filas
            except Exception:
                pass
            try:
                alertas = self.pagina.locator(
                    "[role='alert']:visible, epm-notification:visible, .epm-notification:visible"
                )
                for indice in range(alertas.count()):
                    texto = alertas.nth(indice).inner_text(timeout=1500)
                    if self.PATRON_SIN_RESULTADOS.search(texto):
                        raise ErrorPortal(
                            "EPM no devolvió facturas para el contrato consultado en Históricos"
                        )
            except ErrorPortal:
                raise
            except Exception:
                pass
            self.pagina.wait_for_timeout(250)
        return None

    def _analizar_historicos(self, control):
        filas = self._esperar_tabla(control)
        if filas is None:
            raise ErrorPortal("No se encontró la tabla de históricos tras consultar el contrato")
        encabezados = self._indices_encabezados()
        indice_pagado = self._indice_columna_pagado(encabezados)
        if indice_pagado is None:
            raise ErrorPortal(
                "No se encontró la columna 'Pagado en' en la tabla de históricos"
            )
        primera_fila = filas.nth(0)
        valor_pagado = self._texto_celda(primera_fila, indice_pagado)
        if valor_pagado is None:
            raise ErrorPortal("La primera fila de la tabla no contiene la columna 'Pagado en'")
        if valor_pagado:
            return True, 0
        retrasos = 1
        indice = 1
        total_filas = filas.count()
        while indice < total_filas:
            self._verificar_detencion(control)
            valor_fila = self._texto_celda(filas.nth(indice), indice_pagado)
            if valor_fila:
                break
            retrasos += 1
            indice += 1
        return False, retrasos

    def _seleccionar_contrato_locator(self, contrato):
        try:
            select = self.pagina.locator(self.SELECTOR_SELECT_CONTRATO_INTERNO).first
            select.wait_for(state="visible", timeout=5000)
            select.select_option(contrato)
            return select.input_value() == contrato
        except Exception:
            return False

    def _seleccionar_contrato_evaluate(self, contrato):
        try:
            resultado = self.pagina.evaluate(
                """([selector, contrato]) => {
                    const host = document.querySelector(selector);
                    if (!host) return 'no-host';
                    const select = host.shadowRoot ? host.shadowRoot.querySelector('select') : null;
                    if (!select) return 'no-select';
                    const opcion = Array.from(select.options).find((item) => item.value === contrato);
                    if (!opcion) return 'no-opcion';
                    select.value = contrato;
                    select.dispatchEvent(new Event('change', { bubbles: true }));
                    return 'ok';
                }""",
                [self.SELECTORES_SELECT_CONTRATO[0], contrato],
            )
            return resultado == "ok"
        except Exception:
            return False

    def _boton_habilitado(self, boton, control):
        limite = time.monotonic() + 10
        while time.monotonic() < limite:
            self._verificar_detencion(control)
            with suppress(Exception):
                if boton.get_attribute("disabled") is None:
                    return True
            self.pagina.wait_for_timeout(250)
        return False

    def _seleccionar_contrato(self, contrato, control):
        for metodo in (self._seleccionar_contrato_locator, self._seleccionar_contrato_evaluate):
            if not metodo(contrato):
                continue
            boton = self._esperar_visible(self.SELECTORES_BOTON_CONSULTAR, 10, control)
            if boton is None:
                raise ErrorPortal("No se encontró el botón Consultar en el formulario de Históricos")
            if self._boton_habilitado(boton, control):
                return boton
        raise ErrorPortal(
            "No se pudo seleccionar el contrato en el formulario de Históricos. "
            "Verifique que el contrato esté inscrito en la cuenta."
        )

    def _hacer_clic_consultar(self, boton, control):
        self._verificar_detencion(control)
        with suppress(Exception):
            boton.click(timeout=15000)
            return
        with suppress(Exception):
            boton.dispatch_event("epmClick")

    def _boton_pdf_primera_fila(self):
        filas = self.pagina.locator("app-custom-epm-table tbody tr")
        if filas.count() == 0:
            return None
        boton = filas.nth(0).locator(self.SELECTOR_BOTON_PDF).first
        if boton.count() == 0:
            return None
        return boton

    def _intento_descarga(self, contrato, control):
        if not self._formulario_listo():
            self.asegurar_acceso_facturas(control)
        self._esperar_seleccion_tipo_consulta(control)
        self._seleccionar_contrato(contrato, control)
        boton_consultar = self._esperar_visible(self.SELECTORES_BOTON_CONSULTAR, 10, control)
        if boton_consultar is None:
            raise ErrorPortal("No se encontró el botón Consultar en el formulario de Históricos")
        self._hacer_clic_consultar(boton_consultar, control)
        pagada, retrasos = self._analizar_historicos(control)
        if pagada:
            return {
                "datos": None,
                "pagada": True,
                "retrasos": retrasos,
                "precio": None,
                "precio_en_rojo": False,
            }
        boton_pdf = self._boton_pdf_primera_fila()
        if boton_pdf is None:
            raise ErrorDescarga("No se encontró el botón de descarga del PDF en la tabla de históricos")
        datos = self._capturar_descarga(boton_pdf, control)
        if not datos:
            raise ErrorDescarga("EPM no entregó el PDF dentro del tiempo configurado")
        try:
            informacion = validar_pdf(datos, contrato)
        except ErrorPdf as exc:
            raise ErrorDescarga("El PDF descargado no superó la validación: " + str(exc)) from exc
        informacion["datos"] = datos
        informacion["pagada"] = False
        informacion["retrasos"] = retrasos
        informacion["precio"] = None
        informacion["precio_en_rojo"] = False
        return informacion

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