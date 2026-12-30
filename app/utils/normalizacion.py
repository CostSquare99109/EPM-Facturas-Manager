import re


class ErrorNormalizacion(ValueError):
    pass


def texto_celda(valor):
    from datetime import date, datetime, time

    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "VERDADERO" if valor else "FALSO"
    if isinstance(valor, float):
        if valor.is_integer():
            return str(int(valor))
        return format(valor, ".15g")
    if isinstance(valor, (datetime, date, time)):
        return valor.isoformat()
    return str(valor).strip()


def normalizar_contrato(valor):
    texto = texto_celda(valor).strip()
    if not texto:
        raise ErrorNormalizacion("Contrato vacío")
    limpio = re.sub(r"[\s\-.]", "", texto)
    if not limpio:
        raise ErrorNormalizacion("Contrato vacío")
    if not limpio.isdigit():
        raise ErrorNormalizacion("El contrato contiene caracteres no numéricos")
    if not 1 <= len(limpio) <= 10:
        raise ErrorNormalizacion("El contrato debe tener entre 1 y 10 dígitos")
    return limpio


def normalizar_telefono(valor):
    texto = texto_celda(valor).strip()
    if not texto:
        raise ErrorNormalizacion("Teléfono vacío")
    if re.search(r"[A-Za-z]", texto):
        raise ErrorNormalizacion("El teléfono contiene letras")
    digitos = re.sub(r"\D", "", texto)
    if not digitos:
        raise ErrorNormalizacion("Teléfono vacío o sin dígitos")
    digitos = digitos.removeprefix("00")
    if len(digitos) == 10:
        nacional = digitos
    elif len(digitos) == 12 and digitos.startswith("57"):
        nacional = digitos[2:]
    else:
        raise ErrorNormalizacion("Teléfono inválido: use 10 dígitos o 12 con indicativo 57")
    if len(nacional) != 10 or not nacional.startswith("3"):
        raise ErrorNormalizacion("Teléfono móvil colombiano inválido: debe empezar por 3 y tener 10 dígitos")
    return "57" + nacional


def formatear_telefono(telefono):
    digitos = re.sub(r"\D", "", str(telefono or ""))
    if len(digitos) == 12 and digitos.startswith("57"):
        return f"+57 {digitos[2:5]} {digitos[5:8]} {digitos[8:]}"
    return str(telefono or "")
