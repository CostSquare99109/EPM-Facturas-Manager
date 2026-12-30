import pytest
from openpyxl import Workbook

from app.config import Configuracion, RutasApp
from app.core.eventos import Evento
from app.models.importacion import FilaValidada
from app.services.repositorio import Repositorio
from app.utils.tiempo import ahora_iso


def _requerir_entorno_grafico():
    tkinter = pytest.importorskip("tkinter")
    pytest.importorskip("customtkinter")
    try:
        raiz = tkinter.Tk()
    except tkinter.TclError as exc:
        pytest.skip(f"Sin entorno gráfico disponible: {exc}")
    raiz.destroy()


def _crear_contexto(base):
    from app.interface.contexto import ContextoApp

    rutas = RutasApp(base)
    repositorio = Repositorio(rutas.base_datos)
    configuracion = Configuracion().validar()
    filas = [
        FilaValidada(2, "1234567", "3001112233", "1234567", "573001112233"),
        FilaValidada(3, "7654321", "3001112244", "7654321", "573001112244"),
    ]
    ejecucion = repositorio.crear_ejecucion(
        "clientes.xlsx", "Clientes", "A", "B", configuracion.mensaje, filas
    )
    clientes = repositorio.listar_clientes(ejecucion.id)
    repositorio.actualizar_cliente(
        clientes[0].id,
        estado="confirmado_manualmente",
        confirmado_manualmente=True,
        fecha_confirmacion=ahora_iso(),
    )
    contexto = ContextoApp(rutas, repositorio, configuracion)
    contexto.ejecucion_id = ejecucion.id
    return contexto, ejecucion.id


def _crear_ventana(contexto):
    from app.interface.ventana import VentanaPrincipal

    ventana = VentanaPrincipal(contexto)
    ventana.withdraw()
    ventana.update()
    return ventana


def test_ventana_principal_recorre_las_siete_secciones(tmp_path):
    _requerir_entorno_grafico()
    from app.interface.ventana import SECCIONES

    assert [clave for clave, _, _ in SECCIONES] == [
        "dashboard",
        "clientes",
        "importar",
        "automatizacion",
        "whatsapp",
        "historial",
        "configuracion",
    ]
    contexto, ejecucion_id = _crear_contexto(tmp_path / "datos")
    ventana = _crear_ventana(contexto)
    try:
        for clave, titulo, _ in SECCIONES:
            ventana._ir_a(clave)
            ventana.update()
            assert ventana._clave_actual == clave
            assert ventana._label_titulo.cget("text") == titulo
            assert ventana._pagina_actual is not None
        ventana._ir_a("clientes")
        ventana.update()
        pagina_clientes = ventana._paginas["clientes"]
        assert len(pagina_clientes._arbol.get_children()) == 2
        ventana._ir_a("dashboard")
        ventana.update()
        panel = ventana._paginas["dashboard"]
        assert panel._tarjetas["total"]["valor"].cget("text") == "2"
        assert panel._tarjetas["confirmados"]["valor"].cget("text") == "1"
        assert f"#{ejecucion_id}" in panel._info_ejecucion.cget("text")
    finally:
        ventana.destroy()


def test_pagina_automatizacion_muestra_confirmacion_pendiente(tmp_path):
    _requerir_entorno_grafico()
    contexto, ejecucion_id = _crear_contexto(tmp_path / "datos")
    ventana = _crear_ventana(contexto)
    try:
        ventana._ir_a("automatizacion")
        ventana.update()
        pagina = ventana._paginas["automatizacion"]
        cliente = contexto.repositorio.listar_clientes(ejecucion_id)[1]
        datos = {
            "id": cliente.id,
            "ejecucion_id": ejecucion_id,
            "fila_excel": cliente.fila_excel,
            "contrato": cliente.contrato,
            "telefono": cliente.telefono,
            "estado": "esperando_confirmacion",
            "confirmado_manualmente": False,
            "fecha_confirmacion": None,
            "fecha_actualizacion": ahora_iso(),
            "error": None,
        }
        pagina.al_evento(Evento(tipo="confirmacion_pendiente", datos={"cliente": datos}))
        ventana.update()
        assert pagina._confirmacion_pendiente is True
        assert "Acción requerida" in pagina._aviso_confirmacion.cget("text")
        pagina.al_evento(
            Evento(tipo="confirmacion_resuelta", datos={"ejecucion_id": ejecucion_id, "cliente_id": cliente.id})
        )
        ventana.update()
        assert pagina._confirmacion_pendiente is False
        assert "Sin confirmaciones pendientes" in pagina._aviso_confirmacion.cget("text")
    finally:
        ventana.destroy()


def test_pagina_importar_analiza_excel_y_habilita_importacion(tmp_path):
    _requerir_entorno_grafico()
    contexto, _ = _crear_contexto(tmp_path / "datos")
    ruta_excel = tmp_path / "clientes_prueba.xlsx"
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Clientes"
    hoja.append(["Contrato", "Teléfono"])
    hoja.append([1234567, "3001112233"])
    libro.save(ruta_excel)
    ventana = _crear_ventana(contexto)
    try:
        ventana._ir_a("importar")
        ventana.update()
        pagina = ventana._paginas["importar"]
        assert pagina._cargar_archivo(str(ruta_excel)) is True
        pagina._analizar()
        ventana.update()
        assert pagina._analisis is not None
        assert pagina._boton_importar.cget("state") == "normal"
        assert "1 filas válidas" in pagina._resumen.cget("text")
    finally:
        ventana.destroy()


def test_pagina_configuracion_guarda_cambios_validos(tmp_path):
    _requerir_entorno_grafico()
    contexto, _ = _crear_contexto(tmp_path / "datos")
    ventana = _crear_ventana(contexto)
    try:
        ventana._ir_a("configuracion")
        ventana.update()
        pagina = ventana._paginas["configuracion"]
        pagina._texto_mensaje.delete("1.0", "end")
        pagina._texto_mensaje.insert("1.0", "Hola, factura del contrato {contrato}")
        pagina._guardar()
        ventana.update()
        assert contexto.configuracion.mensaje == "Hola, factura del contrato {contrato}"
        assert contexto.rutas.configuracion.exists()
        assert "guardada correctamente" in pagina._mensaje_estado.cget("text")
    finally:
        ventana.destroy()


def test_procesar_eventos_actualiza_pagina_visible(tmp_path):
    _requerir_entorno_grafico()
    contexto, ejecucion_id = _crear_contexto(tmp_path / "datos")
    ventana = _crear_ventana(contexto)
    try:
        ventana._ir_a("automatizacion")
        ventana.update()
        pagina = ventana._paginas["automatizacion"]
        contexto.bus.publicar(
            "registro",
            ejecucion_id=ejecucion_id,
            mensaje="Mensaje de prueba para la interfaz",
            nivel="info",
        )
        ventana._procesar_eventos()
        ventana.update()
        contenido = pagina._registro["texto"].get("1.0", "end")
        assert "Mensaje de prueba para la interfaz" in contenido
    finally:
        ventana.destroy()
