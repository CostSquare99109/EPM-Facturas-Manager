from datetime import datetime


def ahora_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def formatear_fecha(valor):
    if not valor:
        return ""
    texto = str(valor)
    try:
        fecha = datetime.fromisoformat(texto)
        return fecha.strftime("%d/%m/%Y %H:%M:%S")
    except ValueError:
        return texto
