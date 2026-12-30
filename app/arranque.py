import logging
from dataclasses import dataclass
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.config import RutasApp, cargar_configuracion
from app.services.repositorio import Repositorio


@dataclass
class AplicacionPreparada:
    rutas: RutasApp
    configuracion: object
    repositorio: Repositorio
    recuperados: int
    ejecucion_recuperada: int | None


def configurar_registro_archivo(rutas):
    logger = logging.getLogger("epm_facturas")
    logger.setLevel(logging.INFO)
    ruta_log = (rutas.logs / "aplicacion.log").resolve()
    for handler in list(logger.handlers):
        if not isinstance(handler, RotatingFileHandler):
            continue
        if Path(handler.baseFilename).resolve() == ruta_log:
            return logger
        logger.removeHandler(handler)
        handler.close()
    try:
        handler = RotatingFileHandler(ruta_log, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    except OSError:
        return logger
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logger.addHandler(handler)
    return logger


def preparar_aplicacion(directorio_datos=None):
    rutas = RutasApp.desde_entorno(directorio_datos)
    configuracion = cargar_configuracion(rutas.configuracion)
    repositorio = Repositorio(rutas.base_datos)
    recuperados, ejecucion_recuperada = repositorio.recuperar_interrumpidas()
    configurar_registro_archivo(rutas)
    return AplicacionPreparada(
        rutas=rutas,
        configuracion=configuracion,
        repositorio=repositorio,
        recuperados=recuperados,
        ejecucion_recuperada=ejecucion_recuperada,
    )


def elegir_ejecucion_inicial(aplicacion):
    if aplicacion.ejecucion_recuperada is not None:
        return aplicacion.ejecucion_recuperada
    ultima = aplicacion.repositorio.ultima_ejecucion()
    return ultima.id if ultima is not None else None


def iniciar_aplicacion(directorio_datos=None):
    aplicacion = preparar_aplicacion(directorio_datos)
    from tkinter import messagebox

    from app.interface.contexto import ContextoApp
    from app.interface.ventana import VentanaPrincipal

    contexto = ContextoApp(aplicacion.rutas, aplicacion.repositorio, aplicacion.configuracion)
    contexto.ejecucion_id = elegir_ejecucion_inicial(aplicacion)
    ventana = VentanaPrincipal(contexto)
    if aplicacion.recuperados:
        mensaje = (
            f"Se recuperó una ejecución interrumpida: {aplicacion.recuperados} clientes que estaban en "
            "proceso volvieron a estado pendiente.\n\n"
            "Revise el Historial y vuelva a iniciar la jornada. La vista previa de WhatsApp no se conserva."
        )
        ventana.after(200, lambda: messagebox.showinfo("Ejecución recuperada", mensaje, parent=ventana))
    ventana.mainloop()
    return 0
