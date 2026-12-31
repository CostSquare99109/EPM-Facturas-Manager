import hashlib
import re
from pathlib import Path

import pymupdf
from PIL import Image, ImageStat


class ErrorPdf(ValueError):
    pass


class PdfIncompleto(ErrorPdf):
    pass


class ImagenIlegible(ErrorPdf):
    pass


PATRON_MONEDA = re.compile(
    r"^\$?\s?\d{1,3}(?:\.\d{3})*,\d{2}$|^\$?\s?\d{1,3}(?:\.\d{3})+$|^\d{1,3}(?:,\d{3})*\.\d{2}$"
)


def calcular_hash(datos):
    return hashlib.sha256(datos).hexdigest()


def _abrir_documento(origen):
    try:
        if isinstance(origen, (bytes, bytearray)):
            return pymupdf.open(stream=bytes(origen), filetype="pdf")
        return pymupdf.open(str(origen))
    except Exception as exc:
        raise ErrorPdf("El archivo no es un PDF válido: " + str(exc)) from exc


def validar_pdf(origen, contrato=None):
    if isinstance(origen, (bytes, bytearray)):
        datos = bytes(origen)
        if len(datos) < 500:
            raise ErrorPdf("El PDF está vacío o truncado")
        if not datos.lstrip().startswith(b"%PDF-"):
            raise ErrorPdf("El archivo descargado no tiene cabecera PDF")
    documento = _abrir_documento(origen)
    try:
        if documento.needs_pass:
            raise ErrorPdf("El PDF está protegido con contraseña")
        paginas = documento.page_count
        if paginas < 2:
            raise PdfIncompleto("El PDF no tiene segunda página")
        textos = [documento.load_page(indice).get_text("text") or "" for indice in range(paginas)]
        texto = "\n".join(textos)
        if contrato is not None:
            contrato_texto = str(contrato).strip()
            if not contrato_texto:
                raise ErrorPdf("Contrato vacío para validar el PDF")
            patron = r"\D*".join(re.escape(digito) for digito in contrato_texto)
            if not re.search(patron, texto):
                raise ErrorPdf("El contrato no aparece en el texto del PDF; factura incorrecta o sin texto")
        metadatos = documento.metadata or {}
        return {
            "paginas": paginas,
            "texto": texto,
            "titulo": str(metadatos.get("title") or ""),
            "tamano": len(origen) if isinstance(origen, (bytes, bytearray)) else Path(origen).stat().st_size,
        }
    except ErrorPdf:
        raise
    except Exception as exc:
        raise ErrorPdf("No se pudo leer el PDF: " + str(exc)) from exc
    finally:
        documento.close()


def _region_inferior_derecha(bbox, ancho, alto):
    return bbox[1] >= alto * 0.5 and bbox[0] >= ancho * 0.35


def _distancia_entre(caja_a, caja_b):
    centro_a = ((caja_a[0] + caja_a[2]) / 2, (caja_a[1] + caja_a[3]) / 2)
    centro_b = ((caja_b[0] + caja_b[2]) / 2, (caja_b[1] + caja_b[3]) / 2)
    return ((centro_a[0] - centro_b[0]) ** 2 + (centro_a[1] - centro_b[1]) ** 2) ** 0.5


def _color_span_rojo(color):
    rojo = (color >> 16) & 255
    verde = (color >> 8) & 255
    azul = color & 255
    return rojo > 120 and verde < 100 and azul < 100


def _union_bbox(caja_a, caja_b):
    return (
        min(caja_a[0], caja_b[0]),
        min(caja_a[1], caja_b[1]),
        max(caja_a[2], caja_b[2]),
        max(caja_a[3], caja_b[3]),
    )


def _unidades_de_palabras(palabras):
    unidades = []
    pendiente = None
    for palabra in palabras:
        caja = tuple(palabra[:4])
        texto = str(palabra[4])
        if texto == "$":
            pendiente = caja
            continue
        if pendiente is not None:
            texto = "$ " + texto
            caja = _union_bbox(pendiente, caja)
            pendiente = None
        unidades.append((caja, texto))
    return unidades


def _caja_titulo(pagina):
    patron = re.compile(r"valor\s*a\s*pagar|valor\s*a\s*cancelar|total\s*a\s*pagar", re.IGNORECASE)
    for bloque in pagina.get_text("dict").get("blocks", []):
        for linea in bloque.get("lines", []):
            for span in linea.get("spans", []):
                if patron.search(span.get("text", "")):
                    return tuple(span.get("bbox") or (0, 0, 0, 0))
    return None


def _color_de_bbox(pagina, bbox):
    try:
        mapa = pagina.get_pixmap(clip=pymupdf.Rect(bbox), dpi=120, alpha=False)
        datos = mapa.samples
        ancho = mapa.width
        alto = mapa.height
    except Exception:
        return None
    if ancho <= 0 or alto <= 0:
        return None
    rojos = 0
    verdes = 0
    for indice in range(0, len(datos), 3):
        rojo, verde, azul = datos[indice], datos[indice + 1], datos[indice + 2]
        if rojo > 120 and verde < 100 and azul < 100:
            rojos += 1
        elif verde > 100 and rojo < 100 and azul < 100:
            verdes += 1
    if rojos > verdes and rojos > 5:
        return "rojo"
    if verdes > rojos and verdes > 5:
        return "verde"
    return None


def leer_precio_pagina2(origen):
    documento = _abrir_documento(origen)
    try:
        if documento.needs_pass:
            raise ErrorPdf("El PDF está protegido con contraseña")
        if documento.page_count < 2:
            raise PdfIncompleto("El PDF no tiene segunda página")
        pagina = documento.load_page(1)
        ancho = pagina.rect.width
        alto = pagina.rect.height
        posicion_titulo = _caja_titulo(pagina)
        candidatas = []
        for bbox, texto in _unidades_de_palabras(pagina.get_text("words") or []):
            if PATRON_MONEDA.match(texto) and _region_inferior_derecha(bbox, ancho, alto):
                candidatas.append((bbox, texto))
        if not candidatas:
            return {"precio": None, "precio_en_rojo": False}
        if posicion_titulo is not None:
            caja_precio, precio = min(candidatas, key=lambda item: _distancia_entre(item[0], posicion_titulo))
        else:
            caja_precio, precio = candidatas[0]
        en_rojo = False
        for bloque in pagina.get_text("dict").get("blocks", []):
            for linea in bloque.get("lines", []):
                for span in linea.get("spans", []):
                    if span.get("text", "").strip() == precio:
                        if _color_span_rojo(int(span.get("color", 0))):
                            en_rojo = True
                        break
        if not en_rojo and _color_de_bbox(pagina, caja_precio) == "rojo":
            en_rojo = True
        return {"precio": precio, "precio_en_rojo": en_rojo}
    except ErrorPdf:
        raise
    except Exception as exc:
        raise ErrorPdf("No se pudo leer el precio de la factura: " + str(exc)) from exc
    finally:
        documento.close()


def guardar_bytes(datos, destino):
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + ".tmp")
    temporal.write_bytes(bytes(datos))
    temporal.replace(destino)
    return destino


def generar_jpg_segunda_pagina(origen, destino_jpg, dpi=150):
    documento = _abrir_documento(origen)
    try:
        if documento.needs_pass:
            raise ErrorPdf("El PDF está protegido con contraseña")
        if documento.page_count < 2:
            raise PdfIncompleto("El PDF no tiene segunda página")
        pagina = documento.load_page(1)
        mapa = pagina.get_pixmap(dpi=int(dpi), alpha=False, colorspace=pymupdf.csRGB)
        if mapa.width <= 0 or mapa.height <= 0:
            raise ImagenIlegible("La segunda página del PDF está vacía")
        imagen = Image.frombytes("RGB", (mapa.width, mapa.height), mapa.samples)
        destino = Path(destino_jpg)
        destino.parent.mkdir(parents=True, exist_ok=True)
        temporal = destino.with_name(destino.name + ".tmp")
        imagen.save(temporal, format="JPEG", quality=90, optimize=True, dpi=(int(dpi), int(dpi)))
        temporal.replace(destino)
        metricas = verificar_imagen_jpg(destino)
        metricas["dpi"] = int(dpi)
        try:
            metricas.update(leer_precio_pagina2(origen))
        except ErrorPdf:
            metricas["precio"] = None
            metricas["precio_en_rojo"] = False
        return metricas
    except ErrorPdf:
        raise
    except Exception as exc:
        raise ErrorPdf("No se pudo convertir la segunda página a JPG: " + str(exc)) from exc
    finally:
        documento.close()


def verificar_imagen_jpg(ruta):
    ruta = Path(ruta)
    if not ruta.exists() or ruta.stat().st_size < 3000:
        raise ImagenIlegible("La imagen JPG no existe o es demasiado pequeña")
    try:
        with Image.open(ruta) as imagen:
            if imagen.format != "JPEG":
                raise ImagenIlegible("La imagen generada no está en formato JPEG")
            ancho, alto = imagen.size
            if ancho < 500 or alto < 700:
                raise ImagenIlegible("La imagen es demasiado pequeña para ser legible")
            gris = imagen.convert("L")
            estadistica = ImageStat.Stat(gris)
            desviacion = float(estadistica.stddev[0])
            histograma = gris.histogram()
            total = float(ancho * alto)
            tinta = sum(histograma[:200]) / total
            entropia = _entropia(histograma, total)
    except ImagenIlegible:
        raise
    except Exception as exc:
        raise ImagenIlegible("No se pudo verificar la imagen JPG: " + str(exc)) from exc
    if tinta < 0.0003:
        raise ImagenIlegible("La segunda página parece en blanco; no se enviará una imagen vacía")
    if tinta > 0.75:
        raise ImagenIlegible("La imagen parece saturada o corrupta")
    if desviacion < 5.0 or entropia < 0.8:
        raise ImagenIlegible("La imagen no tiene contraste suficiente para considerarse legible")
    return {
        "ancho": ancho,
        "alto": alto,
        "bytes": ruta.stat().st_size,
        "tinta": round(tinta, 5),
        "contraste": round(desviacion, 2),
        "entropia": round(entropia, 2),
    }


def _entropia(histograma, total):
    import math

    suma = 0.0
    for cantidad in histograma:
        if cantidad:
            probabilidad = cantidad / total
            suma -= probabilidad * math.log2(probabilidad)
    return suma
