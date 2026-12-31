from enum import StrEnum


class EstadoProcesamiento(StrEnum):
    PENDIENTE = "pendiente"
    CONSULTANDO_EPM = "consultando_epm"
    DESCARGANDO = "descargando"
    PROCESANDO_PDF = "procesando_pdf"
    PREPARANDO_WHATSAPP = "preparando_whatsapp"
    ESPERANDO_CONFIRMACION = "esperando_confirmacion"
    CONFIRMADO_MANUALMENTE = "confirmado_manualmente"
    FACTURA_PAGADA = "factura_pagada"
    OMITIDO = "omitido"
    FALLIDO = "fallido"


ETIQUETAS_ESTADO = {
    EstadoProcesamiento.PENDIENTE: "Pendiente",
    EstadoProcesamiento.CONSULTANDO_EPM: "Consultando EPM",
    EstadoProcesamiento.DESCARGANDO: "Descargando",
    EstadoProcesamiento.PROCESANDO_PDF: "Procesando PDF",
    EstadoProcesamiento.PREPARANDO_WHATSAPP: "Preparando WhatsApp",
    EstadoProcesamiento.ESPERANDO_CONFIRMACION: "Esperando confirmación",
    EstadoProcesamiento.CONFIRMADO_MANUALMENTE: "Confirmado manualmente",
    EstadoProcesamiento.FACTURA_PAGADA: "Factura Pagada",
    EstadoProcesamiento.OMITIDO: "Omitido",
    EstadoProcesamiento.FALLIDO: "Fallido",
}

ESTADOS_EN_CURSO = {
    EstadoProcesamiento.CONSULTANDO_EPM,
    EstadoProcesamiento.DESCARGANDO,
    EstadoProcesamiento.PROCESANDO_PDF,
    EstadoProcesamiento.PREPARANDO_WHATSAPP,
    EstadoProcesamiento.ESPERANDO_CONFIRMACION,
}

ESTADOS_FINALES = {
    EstadoProcesamiento.CONFIRMADO_MANUALMENTE,
    EstadoProcesamiento.FACTURA_PAGADA,
    EstadoProcesamiento.OMITIDO,
    EstadoProcesamiento.FALLIDO,
}


def etiqueta_estado(estado):
    if isinstance(estado, str):
        try:
            estado = EstadoProcesamiento(estado)
        except ValueError:
            return str(estado)
    return ETIQUETAS_ESTADO.get(estado, str(estado))
