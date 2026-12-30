from dataclasses import dataclass, field


@dataclass
class FilaExcel:
    numero_fila: int
    contrato_original: str
    telefono_original: str


@dataclass
class FilaValidada:
    numero_fila: int
    contrato_original: str
    telefono_original: str
    contrato: str = ""
    telefono: str = ""
    errores: list[str] = field(default_factory=list)
    advertencias: list[str] = field(default_factory=list)

    @property
    def valido(self):
        return not self.errores

    @property
    def detalle(self):
        return "; ".join(self.errores + self.advertencias)


@dataclass
class ResultadoImportacion:
    filas: list[FilaValidada] = field(default_factory=list)
    errores_generales: list[str] = field(default_factory=list)

    @property
    def total(self):
        return len(self.filas)

    @property
    def validas(self):
        return [fila for fila in self.filas if fila.valido]

    @property
    def invalidas(self):
        return [fila for fila in self.filas if not fila.valido]

    @property
    def puede_importar(self):
        return not self.errores_generales and bool(self.filas) and not self.invalidas
