from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from app.models.importacion import FilaExcel, FilaValidada, ResultadoImportacion
from app.utils.normalizacion import ErrorNormalizacion, normalizar_contrato, normalizar_telefono, texto_celda

EXTENSIONES_PERMITIDAS = {".xlsx", ".xlsm"}


class ErrorExcel(ValueError):
    pass


def validar_archivo_excel(ruta):
    ruta = Path(ruta)
    if not ruta.exists() or not ruta.is_file():
        raise ErrorExcel("El archivo Excel no existe")
    if ruta.suffix.lower() not in EXTENSIONES_PERMITIDAS:
        raise ErrorExcel("Formato no compatible. Use un archivo .xlsx o .xlsm")
    return ruta


def _abrir_libro(ruta):
    ruta = validar_archivo_excel(ruta)
    try:
        return load_workbook(filename=ruta, read_only=True, data_only=True, keep_links=False)
    except Exception as exc:
        raise ErrorExcel("No se pudo abrir el Excel: " + str(exc)) from exc


def listar_hojas(ruta):
    libro = _abrir_libro(ruta)
    try:
        return list(libro.sheetnames)
    finally:
        libro.close()


def leer_encabezados(ruta, hoja, limite_columnas=200):
    libro = _abrir_libro(ruta)
    try:
        if hoja not in libro.sheetnames:
            raise ErrorExcel("La hoja seleccionada no existe")
        hoja_activa = libro[hoja]
        muestra = []
        for numero, fila in enumerate(hoja_activa.iter_rows(min_row=1, max_row=30, values_only=True), start=1):
            muestra.append(fila)
            if numero >= 30:
                break
        if not muestra:
            return []
        cantidad = min(max((len(fila) for fila in muestra), default=0), int(limite_columnas))
        if cantidad == 0:
            return []
        fila_encabezado = muestra[0]
        encabezados = []
        for indice in range(1, cantidad + 1):
            valor = fila_encabezado[indice - 1] if indice - 1 < len(fila_encabezado) else None
            titulo = texto_celda(valor)
            letra = get_column_letter(indice)
            if not titulo:
                titulo = "Columna " + letra
            encabezados.append({"indice": indice, "letra": letra, "titulo": titulo})
        return encabezados
    finally:
        libro.close()


def leer_filas(ruta, hoja, columna_contrato, columna_telefono):
    columna_contrato = int(columna_contrato)
    columna_telefono = int(columna_telefono)
    if columna_contrato < 1 or columna_telefono < 1:
        raise ErrorExcel("Las columnas seleccionadas no son válidas")
    libro = _abrir_libro(ruta)
    try:
        if hoja not in libro.sheetnames:
            raise ErrorExcel("La hoja seleccionada no existe")
        hoja_activa = libro[hoja]
        filas = []
        for numero, fila in enumerate(hoja_activa.iter_rows(min_row=2, values_only=True), start=2):
            contrato = fila[columna_contrato - 1] if columna_contrato - 1 < len(fila) else None
            telefono = fila[columna_telefono - 1] if columna_telefono - 1 < len(fila) else None
            contrato_texto = texto_celda(contrato)
            telefono_texto = texto_celda(telefono)
            if not contrato_texto and not telefono_texto:
                continue
            filas.append(
                FilaExcel(
                    numero_fila=numero,
                    contrato_original=contrato_texto,
                    telefono_original=telefono_texto,
                )
            )
        return filas
    except ErrorExcel:
        raise
    except Exception as exc:
        raise ErrorExcel("No se pudieron leer las filas del Excel: " + str(exc)) from exc
    finally:
        libro.close()


def validar_columnas(columna_contrato, columna_telefono):
    try:
        contrato = int(columna_contrato)
        telefono = int(columna_telefono)
    except (TypeError, ValueError) as exc:
        raise ErrorExcel("Debe seleccionar las columnas de contrato y teléfono") from exc
    if contrato < 1 or telefono < 1:
        raise ErrorExcel("Debe seleccionar las columnas de contrato y teléfono")
    if contrato == telefono:
        raise ErrorExcel("Las columnas de contrato y teléfono deben ser diferentes")
    return contrato, telefono


def validar_filas(filas, columna_contrato=None, columna_telefono=None):
    resultado = ResultadoImportacion()
    if columna_contrato is not None or columna_telefono is not None:
        try:
            validar_columnas(columna_contrato, columna_telefono)
        except ErrorExcel as exc:
            resultado.errores_generales.append(str(exc))
            return resultado
    if not filas:
        resultado.errores_generales.append("La hoja no contiene filas de datos después del encabezado")
        return resultado
    validadas = []
    for fila in filas:
        validada = FilaValidada(
            numero_fila=fila.numero_fila,
            contrato_original=fila.contrato_original,
            telefono_original=fila.telefono_original,
        )
        if not fila.contrato_original.strip() and not fila.telefono_original.strip():
            validada.errores.append("Fila incompleta: contrato y teléfono vacíos")
        else:
            if not fila.contrato_original.strip():
                validada.errores.append("Contrato vacío")
            else:
                try:
                    validada.contrato = normalizar_contrato(fila.contrato_original)
                except ErrorNormalizacion as exc:
                    validada.errores.append(str(exc))
            if not fila.telefono_original.strip():
                validada.errores.append("Teléfono vacío")
            else:
                try:
                    validada.telefono = normalizar_telefono(fila.telefono_original)
                except ErrorNormalizacion as exc:
                    validada.errores.append(str(exc))
            if not fila.contrato_original.strip() or not fila.telefono_original.strip():
                validada.errores.append("Fila incompleta")
        validadas.append(validada)

    contratos = {}
    telefonos = {}
    for validada in validadas:
        if validada.contrato:
            contratos.setdefault(validada.contrato, []).append(validada)
        if validada.telefono:
            telefonos.setdefault(validada.telefono, []).append(validada)

    for grupo in contratos.values():
        if len(grupo) > 1:
            filas_grupo = ", ".join(str(item.numero_fila) for item in grupo)
            for item in grupo:
                item.errores.append(f"Contrato duplicado en las filas {filas_grupo}")

    for grupo in telefonos.values():
        if len(grupo) > 1:
            filas_grupo = ", ".join(str(item.numero_fila) for item in grupo)
            for item in grupo:
                item.errores.append(f"Teléfono duplicado en las filas {filas_grupo}")

    for validada in validadas:
        validada.errores = list(dict.fromkeys(validada.errores))
    resultado.filas = validadas
    return resultado


def analizar_excel(ruta, hoja, columna_contrato, columna_telefono):
    try:
        contrato, telefono = validar_columnas(columna_contrato, columna_telefono)
        filas = leer_filas(ruta, hoja, contrato, telefono)
        return validar_filas(filas, contrato, telefono)
    except ErrorExcel as exc:
        resultado = ResultadoImportacion()
        resultado.errores_generales.append(str(exc))
        return resultado
