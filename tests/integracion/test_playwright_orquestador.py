import threading
import time
from contextlib import suppress
from pathlib import Path

import pytest
from PIL import Image
from simuladores import ServidorEPM, instalar_rutas_whatsapp, requerir_playwright

from app.config import Configuracion, RutasApp
from app.core.control import ControlEjecucion
from app.core.estados import EstadoProcesamiento
from app.core.eventos import BusEventos
from app.services.epm import AutomatizadorEPM
from app.services.navegador import opciones_contexto
from app.services.orquestador import Orquestador, ResultadoJornada
from app.services.repositorio import Repositorio


class SesionSimulada:
    def __init__(self, rutas, telefono_auto_enter):
        sync_playwright, _, _ = requerir_playwright()
        self._playwright = sync_playwright().start()
        self._contextos = []
        self.contexto_epm = self._playwright.chromium.launch_persistent_context(
            str(rutas.perfil_epm),
            **opciones_contexto(
                "chromium", headless=True, directorio_descargas=rutas.descargas_epm
            ),
        )
        self._contextos.append(self.contexto_epm)
        self.contexto_whatsapp = self._playwright.chromium.launch_persistent_context(
            str(rutas.perfil_whatsapp), **opciones_contexto("chromium", headless=True)
        )
        self._contextos.append(self.contexto_whatsapp)
        self.pagina_epm = (
            self.contexto_epm.pages[0] if self.contexto_epm.pages else self.contexto_epm.new_page()
        )
        self.pagina_whatsapp = (
            self.contexto_whatsapp.pages[0]
            if self.contexto_whatsapp.pages
            else self.contexto_whatsapp.new_page()
        )
        instalar_rutas_whatsapp(self.pagina_whatsapp, telefono_auto_enter)

    def iniciar(self):
        return self

    def cerrar(self):
        for contexto in self._contextos:
            with suppress(Exception):
                contexto.close()
        with suppress(Exception):
            self._playwright.stop()


def _confirmar_por_boton(repositorio, cliente_id, control, terminar):
    while not terminar.is_set():
        cliente = repositorio.obtener_cliente(cliente_id)
        if cliente is not None and cliente.estado == EstadoProcesamiento.ESPERANDO_CONFIRMACION:
            control.confirmar()
        time.sleep(0.1)


def _dejar_formulario_listo(pagina_epm, url_facturas):
    pagina_epm.goto(url_facturas, wait_until="domcontentloaded", timeout=30000)
    select_tipo = pagina_epm.locator('epm-select[formControlName="tipoFactura"] select').first
    select_tipo.wait_for(state="visible", timeout=5000)
    select_tipo.select_option("1")


@pytest.mark.integracion
def test_orquestador_completo_con_navegador_real_y_html_simulado(tmp_path):
    requerir_playwright()
    servidor = ServidorEPM()
    servidor.iniciar()
    rutas = RutasApp(tmp_path / "datos")
    repositorio = Repositorio(rutas.base_datos)
    configuracion = Configuracion(
        url_whatsapp="https://whatsapp.test",
        dpi_imagen=72,
        tiempo_espera_resultado_epm=10,
        tiempo_espera_descarga=10,
        tiempo_espera_chat=10,
        reintentos_epm=1,
        confirmar_con_enter=True,
    ).validar()
    filas = [
        {
            "numero_fila": 1,
            "contrato": "1234567",
            "telefono": "573001112233",
            "propietario": "Ana Pérez",
            "inquilino": "Luis Gómez",
        },
        {
            "numero_fila": 2,
            "contrato": "7654321",
            "telefono": "573001112244",
            "propietario": "Marta Ruiz",
            "inquilino": "Pedro Díaz",
        },
    ]
    ejecucion = repositorio.crear_ejecucion(configuracion.mensaje, filas)
    clientes = repositorio.listar_clientes(ejecucion.id)
    sesion = SesionSimulada(rutas, telefono_auto_enter="573001112233")
    _dejar_formulario_listo(sesion.pagina_epm, f"{servidor.url}/facturas")
    control = ControlEjecucion()
    bus = BusEventos()
    terminar = threading.Event()
    hilo_confirmador = threading.Thread(
        target=_confirmar_por_boton,
        args=(repositorio, clientes[1].id, control, terminar),
        daemon=True,
    )
    hilo_confirmador.start()
    try:
        orquestador = Orquestador(
            rutas,
            repositorio,
            configuracion,
            ejecucion.id,
            bus,
            control,
            fabrica_sesion=lambda: sesion,
            fabrica_epm=lambda pagina, config, registrar: AutomatizadorEPM(
                pagina,
                config,
                url_inicio=f"{servidor.url}/inicio",
                url_facturas=f"{servidor.url}/facturas",
                registrar=registrar,
            ),
            headless=True,
        )
        resultado = orquestador.ejecutar()
    finally:
        terminar.set()
        hilo_confirmador.join(timeout=5)
        sesion.cerrar()
        servidor.cerrar()
    assert resultado == ResultadoJornada.COMPLETADA
    actualizados = repositorio.listar_clientes(ejecucion.id)
    assert all(cliente.estado == EstadoProcesamiento.CONFIRMADO_MANUALMENTE for cliente in actualizados)
    assert all(cliente.confirmado_manualmente for cliente in actualizados)
    for cliente in actualizados:
        assert cliente.ruta_pdf and cliente.ruta_pdf.endswith(f"contrato_{cliente.contrato}.pdf")
        assert cliente.ruta_imagen and cliente.ruta_imagen.endswith("_pagina2.jpg")
        assert Path(cliente.ruta_pdf).read_bytes().startswith(b"%PDF-")
        assert cliente.retrasos == 1
        assert cliente.precio == "$ 156.789,00"
        assert cliente.precio_en_rojo is False
        with Image.open(cliente.ruta_imagen) as imagen:
            assert imagen.format == "JPEG"
            assert imagen.size[0] > 500
    eventos = repositorio.listar_eventos(ejecucion.id, 500)
    confirmaciones = [
        evento["mensaje"] for evento in eventos if evento["tipo"] == "confirmacion_manual"
    ]
    assert any("Enter detectado" in mensaje for mensaje in confirmaciones)
    assert any("botón Confirmar" in mensaje for mensaje in confirmaciones)
    ejecucion_final = repositorio.obtener_ejecucion(ejecucion.id)
    assert ejecucion_final.estado == "finalizada"
    tipos = [evento["tipo"] for evento in eventos]
    assert tipos.count("sesion_verificada") == 2
    assert tipos.count("confirmacion_manual") == 2


@pytest.mark.integracion
def test_orquestador_omite_factura_pagada_con_navegador_real(tmp_path):
    requerir_playwright()
    servidor = ServidorEPM(configuracion={"pagados": ["1234567"]})
    servidor.iniciar()
    rutas = RutasApp(tmp_path / "datos")
    repositorio = Repositorio(rutas.base_datos)
    configuracion = Configuracion(
        url_whatsapp="https://whatsapp.test",
        dpi_imagen=72,
        tiempo_espera_resultado_epm=10,
        tiempo_espera_descarga=10,
        tiempo_espera_chat=10,
        reintentos_epm=1,
    ).validar()
    filas = [
        {
            "numero_fila": 1,
            "contrato": "1234567",
            "telefono": "573001112233",
            "propietario": "Ana Pérez",
            "inquilino": "Luis Gómez",
        },
        {
            "numero_fila": 2,
            "contrato": "7654321",
            "telefono": "573001112244",
            "propietario": "Marta Ruiz",
            "inquilino": "Pedro Díaz",
        },
    ]
    ejecucion = repositorio.crear_ejecucion(configuracion.mensaje, filas)
    sesion = SesionSimulada(rutas, telefono_auto_enter="573001112244")
    _dejar_formulario_listo(sesion.pagina_epm, f"{servidor.url}/facturas")
    control = ControlEjecucion()
    bus = BusEventos()
    try:
        orquestador = Orquestador(
            rutas,
            repositorio,
            configuracion,
            ejecucion.id,
            bus,
            control,
            fabrica_sesion=lambda: sesion,
            fabrica_epm=lambda pagina, config, registrar: AutomatizadorEPM(
                pagina,
                config,
                url_inicio=f"{servidor.url}/inicio",
                url_facturas=f"{servidor.url}/facturas",
                registrar=registrar,
            ),
            headless=True,
        )
        resultado = orquestador.ejecutar()
    finally:
        sesion.cerrar()
        servidor.cerrar()
    assert resultado == ResultadoJornada.COMPLETADA
    pagado, pendiente = repositorio.listar_clientes(ejecucion.id)
    assert pagado.estado == EstadoProcesamiento.FACTURA_PAGADA
    assert pagado.ruta_pdf is None
    assert pagado.ruta_imagen is None
    assert pendiente.estado == EstadoProcesamiento.CONFIRMADO_MANUALMENTE
    assert pendiente.ruta_pdf is not None
    estadisticas = repositorio.estadisticas(ejecucion.id)
    assert estadisticas["pagadas"] == 1
    assert estadisticas["confirmados"] == 1
    eventos = repositorio.listar_eventos(ejecucion.id, 500)
    assert any(evento["tipo"] == "factura_pagada" for evento in eventos)