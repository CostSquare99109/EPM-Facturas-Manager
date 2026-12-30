import argparse
import sys
from datetime import datetime
from pathlib import Path

from app import __version__

NOMBRE_APP = "EPM Facturas Manager"


def construir_parser():
    parser = argparse.ArgumentParser(
        prog=NOMBRE_APP,
        description="Gestión local de facturas EPM y preparación manual de mensajes de WhatsApp.",
    )
    parser.add_argument("--version", action="store_true", help="Muestra la versión y termina.")
    parser.add_argument(
        "--autodiagnostico",
        action="store_true",
        help="Verifica dependencias, SQLite, Excel, conversión PDF a JPG y sale.",
    )
    parser.add_argument(
        "--navegador",
        action="store_true",
        help="Con --autodiagnostico, inicia Chromium headless para verificar el navegador incluido.",
    )
    parser.add_argument(
        "--datos",
        metavar="DIRECTORIO",
        help="Carpeta local de datos (por defecto la carpeta de usuario de la aplicación).",
    )
    parser.add_argument(
        "--reporte",
        metavar="ARCHIVO",
        help="Con --version o --autodiagnostico, guarda el resultado en un archivo de texto UTF-8.",
    )
    return parser


def escribir_salida(texto, ruta_reporte=None):
    salida = sys.stdout
    if salida is not None:
        try:
            salida.write(texto + "\n")
            salida.flush()
        except OSError:
            pass
    if ruta_reporte:
        ruta = Path(ruta_reporte)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto + "\n", encoding="utf-8")


def ejecutar_autodiagnostico(args):
    from app.diagnostico import realizar_autodiagnostico

    reporte = realizar_autodiagnostico(verificar_navegador=bool(args.navegador))
    lineas = [
        f"{NOMBRE_APP} {__version__} - Autodiagnóstico",
        f"Fecha: {datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]
    lineas.extend(reporte.lineas)
    lineas.append("")
    lineas.append("Resultado: " + ("CORRECTO" if reporte.exitoso else "CON FALLOS"))
    escribir_salida("\n".join(lineas), args.reporte)
    return 0 if reporte.exitoso else 1


def main(argv=None):
    parser = construir_parser()
    args = parser.parse_args(argv)
    if args.version:
        escribir_salida(f"{NOMBRE_APP} {__version__}", args.reporte)
        return 0
    if args.navegador and not args.autodiagnostico:
        parser.error("--navegador solo puede usarse junto con --autodiagnostico")
    if args.autodiagnostico:
        return ejecutar_autodiagnostico(args)
    from app.arranque import iniciar_aplicacion

    return iniciar_aplicacion(args.datos)


if __name__ == "__main__":
    sys.exit(main())
