import pytest

from app.config import Configuracion, RutasApp
from app.core.eventos import Evento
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
        "clientes_manual",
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


def test_pagina_clientes_manual_agrega_y_crea_ejecucion(tmp_path, monkeypatch):
    _requerir_entorno_grafico()
    monkeypatch.setattr(
        "app.interface.paginas.clientes_manual.messagebox.showinfo",
        lambda *args, **kwargs: None,
    )
    from app.interface.contexto import ContextoApp

    rutas = RutasApp(tmp_path / "datos2")
    repositorio = Repositorio(rutas.base_datos)
    configuracion = Configuracion().validar()
    contexto = ContextoApp(rutas, repositorio, configuracion)
    ventana = _crear_ventana(contexto)
    try:
        ventana._ir_a("clientes_manual")
        ventana.update()
        pagina = ventana._paginas["clientes_manual"]
        pagina._entrada_contrato.insert(0, "1234567")
        pagina._entrada_propietario.insert(0, "Ana Pérez")
        pagina._entrada_inquilino.insert(0, "Luis Gómez")
        pagina._entrada_telefono.insert(0, "3001112233")
        pagina._agregar_o_editar()
        ventana.update()
        assert len(pagina._filas) == 1
        assert pagina._filas[0]["contrato"] == "1234567"
        assert pagina._filas[0]["telefono"] == "573001112233"
        pagina._entrada_contrato.insert(0, "7654321")
        pagina._entrada_propietario.insert(0, "Marta Ruiz")
        pagina._entrada_inquilino.insert(0, "Pedro Díaz")
        pagina._entrada_telefono.insert(0, "3001112244")
        pagina._agregar_o_editar()
        ventana.update()
        assert len(pagina._filas) == 2
        assert pagina._boton_crear.cget("state") == "normal"
        pagina._crear_ejecucion()
        ventana.update()
        ejecucion = repositorio.ultima_ejecucion()
        assert ejecucion is not None
        assert len(repositorio.listar_clientes(ejecucion.id)) == 2
        assert contexto.ejecucion_id == ejecucion.id
        assert pagina._filas == []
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