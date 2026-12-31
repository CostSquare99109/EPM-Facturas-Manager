from dataclasses import dataclass

from app.core.estados import EstadoProcesamiento, etiqueta_estado


@dataclass
class Cliente:
    id: int
    ejecucion_id: int
    fila_excel: int
    contrato: str
    telefono: str
    propietario: str = ""
    inquilino: str = ""
    estado: EstadoProcesamiento = EstadoProcesamiento.PENDIENTE
    ruta_pdf: str | None = None
    ruta_imagen: str | None = None
    hash_pdf: str | None = None
    error: str | None = None
    retrasos: int = 0
    precio: str | None = None
    precio_en_rojo: bool = False
    confirmado_manualmente: bool = False
    fecha_confirmacion: str | None = None
    fecha_actualizacion: str | None = None

    @property
    def etiqueta_estado(self):
        return etiqueta_estado(self.estado)

    @classmethod
    def desde_fila(cls, fila):
        datos = dict(fila)
        estado = datos.get("estado") or EstadoProcesamiento.PENDIENTE.value
        try:
            estado = EstadoProcesamiento(estado)
        except ValueError:
            estado = EstadoProcesamiento.PENDIENTE
        return cls(
            id=datos["id"],
            ejecucion_id=datos["ejecucion_id"],
            fila_excel=datos.get("fila_excel") or 0,
            contrato=datos.get("contrato") or "",
            telefono=datos.get("telefono") or "",
            propietario=datos.get("propietario") or "",
            inquilino=datos.get("inquilino") or "",
            estado=estado,
            ruta_pdf=datos.get("ruta_pdf"),
            ruta_imagen=datos.get("ruta_imagen"),
            hash_pdf=datos.get("hash_pdf"),
            error=datos.get("error"),
            retrasos=datos.get("retrasos") or 0,
            precio=datos.get("precio"),
            precio_en_rojo=bool(datos.get("precio_en_rojo")),
            confirmado_manualmente=bool(datos.get("confirmado_manualmente")),
            fecha_confirmacion=datos.get("fecha_confirmacion"),
            fecha_actualizacion=datos.get("fecha_actualizacion"),
        )