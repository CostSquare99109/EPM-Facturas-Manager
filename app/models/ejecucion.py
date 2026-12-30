from dataclasses import dataclass


@dataclass
class Ejecucion:
    id: int
    creada_en: str
    archivo_origen: str
    hoja: str
    columna_contrato: str
    columna_telefono: str
    mensaje: str
    estado: str = "en_curso"
    finalizada_en: str | None = None

    @classmethod
    def desde_fila(cls, fila):
        datos = dict(fila)
        return cls(
            id=datos["id"],
            creada_en=datos.get("creada_en") or "",
            archivo_origen=datos.get("archivo_origen") or "",
            hoja=datos.get("hoja") or "",
            columna_contrato=datos.get("columna_contrato") or "",
            columna_telefono=datos.get("columna_telefono") or "",
            mensaje=datos.get("mensaje") or "",
            estado=datos.get("estado") or "en_curso",
            finalizada_en=datos.get("finalizada_en"),
        )
