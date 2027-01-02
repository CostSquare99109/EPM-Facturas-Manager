import re
from dataclasses import dataclass
from datetime import datetime


class ErrorConfiguracion(ValueError):
    pass


CAMPOS_MENSAJE_PERMITIDOS = {
    "contrato",
    "telefono",
    "propietario",
    "inquilino",
    "mes_actual",
    "mes_pasado",
}
CANALES_NAVEGADOR = {
    "chromium": "Chromium incluido",
    "msedge": "Microsoft Edge",
    "chrome": "Google Chrome",
    "chrome_real": "Chrome real conectado",
}

MESES_ES = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]


def _mes_actual():
    return MESES_ES[datetime.now().astimezone().month - 1]


def _mes_pasado():
    mes = datetime.now().astimezone().month - 1
    if mes == 0:
        mes = 12
    return MESES_ES[mes - 1]


def formatear_mensaje(plantilla, contrato, telefono=None, propietario=None, inquilino=None):
    validar_mensaje(plantilla)
    valores = {
        "contrato": str(contrato),
        "telefono": str(telefono or ""),
        "propietario": str(propietario or ""),
        "inquilino": str(inquilino or ""),
        "mes_actual": _mes_actual(),
        "mes_pasado": _mes_pasado(),
    }
    try:
        return plantilla.format(**valores)
    except (KeyError, IndexError, ValueError) as exc:
        raise ErrorConfiguracion("La plantilla del mensaje no es válida") from exc


def validar_mensaje(plantilla):
    from string import Formatter

    if not isinstance(plantilla, str) or not plantilla.strip():
        raise ErrorConfiguracion("El mensaje no puede estar vacío")
    if len(plantilla) > 4000:
        raise ErrorConfiguracion("El mensaje supera los 4000 caracteres")
    try:
        partes = list(Formatter().parse(plantilla))
    except ValueError as exc:
        raise ErrorConfiguracion("El mensaje tiene llaves desbalanceadas") from exc
    for _, campo, especificacion, conversion in partes:
        if campo is None:
            continue
        if campo not in CAMPOS_MENSAJE_PERMITIDOS:
            raise ErrorConfiguracion(
                "Campo de mensaje no permitido: " + str(campo)
                + ". Use solo {contrato}, {telefono}, {propietario}, {inquilino}, "
                "{mes_actual} o {mes_pasado}"
            )
        if especificacion or conversion:
            raise ErrorConfiguracion("El mensaje no admite formatos ni conversiones en los campos")
    return plantilla


def normalizar_canal(valor):
    valor = (valor or "chromium").strip().lower()
    if valor not in CANALES_NAVEGADOR:
        raise ErrorConfiguracion("Canal de navegador no válido: " + valor)
    return valor


def validar_url_https(valor, nombre):
    texto = (valor or "").strip()
    if not texto.startswith("https://") or " " in texto:
        raise ErrorConfiguracion(nombre + " debe ser una URL https válida")
    return texto


def _entero_en_rango(valor, nombre, minimo, maximo):
    if isinstance(valor, bool):
        raise ErrorConfiguracion(nombre + " debe ser un número entero")
    try:
        numero = int(valor)
    except (TypeError, ValueError) as exc:
        raise ErrorConfiguracion(nombre + " debe ser un número entero") from exc
    if numero != valor and not isinstance(valor, str):
        raise ErrorConfiguracion(nombre + " debe ser un número entero")
    if not minimo <= numero <= maximo:
        raise ErrorConfiguracion(f"{nombre} debe estar entre {minimo} y {maximo}")
    return numero


@dataclass
class Configuracion:
    mensaje: str = (
        "Estimado {inquilino}\n"
        "Adjunto la factura correspondiente a los servicios públicos del mes de "
        "{mes_actual} (Consumo de {mes_pasado})\n"
        "Agradezco su pago oportuno\n"
        "ATT: Karelis Roa"
    )
    url_epm_inicio: str = "https://aplicaciones.epm.com.co/facturaweb/"
    url_epm_facturas: str = (
        "https://aplicaciones.epm.com.co/facturaweb/#/panelUsuario/historico-factura"
    )
    url_whatsapp: str = "https://web.whatsapp.com"
    canal_navegador: str = "chromium"
    dpi_imagen: int = 150
    tiempo_espera_login_epm: int = 300
    tiempo_espera_login_whatsapp: int = 300
    tiempo_espera_descarga: int = 45
    tiempo_espera_chat: int = 60
    tiempo_espera_resultado_epm: int = 30
    reintentos_epm: int = 2
    confirmar_con_enter: bool = True

    def validar(self):
        validar_mensaje(self.mensaje)
        self.url_epm_inicio = validar_url_https(self.url_epm_inicio, "La URL de EPM")
        self.url_epm_facturas = validar_url_https(self.url_epm_facturas, "La URL de facturas EPM")
        self.url_whatsapp = validar_url_https(self.url_whatsapp, "La URL de WhatsApp")
        self.canal_navegador = normalizar_canal(self.canal_navegador)
        self.dpi_imagen = _entero_en_rango(self.dpi_imagen, "DPI de imagen", 72, 300)
        self.tiempo_espera_login_epm = _entero_en_rango(
            self.tiempo_espera_login_epm, "Espera de inicio de sesión EPM", 30, 1800
        )
        self.tiempo_espera_login_whatsapp = _entero_en_rango(
            self.tiempo_espera_login_whatsapp, "Espera de inicio de sesión WhatsApp", 30, 1800
        )
        self.tiempo_espera_descarga = _entero_en_rango(
            self.tiempo_espera_descarga, "Espera de descarga", 10, 300
        )
        self.tiempo_espera_chat = _entero_en_rango(self.tiempo_espera_chat, "Espera de chat", 10, 300)
        self.tiempo_espera_resultado_epm = _entero_en_rango(
            self.tiempo_espera_resultado_epm, "Espera de resultado EPM", 10, 300
        )
        self.reintentos_epm = _entero_en_rango(self.reintentos_epm, "Reintentos EPM", 1, 5)
        self.confirmar_con_enter = bool(self.confirmar_con_enter)
        return self

    def a_dict(self):
        return {
            "mensaje": self.mensaje,
            "url_epm_inicio": self.url_epm_inicio,
            "url_epm_facturas": self.url_epm_facturas,
            "url_whatsapp": self.url_whatsapp,
            "canal_navegador": self.canal_navegador,
            "dpi_imagen": self.dpi_imagen,
            "tiempo_espera_login_epm": self.tiempo_espera_login_epm,
            "tiempo_espera_login_whatsapp": self.tiempo_espera_login_whatsapp,
            "tiempo_espera_descarga": self.tiempo_espera_descarga,
            "tiempo_espera_chat": self.tiempo_espera_chat,
            "tiempo_espera_resultado_epm": self.tiempo_espera_resultado_epm,
            "reintentos_epm": self.reintentos_epm,
            "confirmar_con_enter": self.confirmar_con_enter,
        }

    @classmethod
    def desde_dict(cls, datos):
        if not isinstance(datos, dict):
            raise ErrorConfiguracion("La configuración debe ser un objeto JSON")
        campos = cls.__dataclass_fields__
        filtrados = {clave: valor for clave, valor in datos.items() if clave in campos}
        return cls(**filtrados).validar()


def cargar_configuracion(ruta, respaldar_corrupta=True):
    import json
    from datetime import datetime
    from pathlib import Path

    ruta = Path(ruta)
    if not ruta.exists():
        return Configuracion().validar()
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        return Configuracion.desde_dict(datos)
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        if respaldar_corrupta:
            try:
                sello = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
                ruta.replace(ruta.with_name(ruta.name + ".corrupta-" + sello))
            except OSError:
                pass
        return Configuracion().validar()


def guardar_configuracion(ruta, configuracion):
    import json
    from pathlib import Path

    configuracion.validar()
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(ruta.suffix + ".tmp")
    temporal.write_text(
        json.dumps(configuracion.a_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporal.replace(ruta)


class RutasApp:
    def __init__(self, base, datos_personales=None):
        from pathlib import Path

        self.base = Path(base).expanduser().resolve()
        self.facturas = self.base / "facturas"
        self.perfiles = self.base / "perfiles"
        self.perfil_epm = self.perfiles / "epm"
        self.perfil_whatsapp = self.perfiles / "whatsapp"
        self.base_datos = self.base / "datos.db"
        self.configuracion = self.base / "config.json"
        self.logs = self.base / "logs"
        self.temporales = self.base / "temporales"
        self.descargas_epm = self.temporales / "descargas_epm"
        self._crear_directorios()

    def _crear_directorios(self):
        for ruta in (
            self.base,
            self.facturas,
            self.perfiles,
            self.perfil_epm,
            self.perfil_whatsapp,
            self.logs,
            self.temporales,
            self.descargas_epm,
        ):
            ruta.mkdir(parents=True, exist_ok=True)

    @classmethod
    def desde_entorno(cls, directorio_datos=None):
        import os
        from pathlib import Path

        if directorio_datos:
            base = Path(directorio_datos)
        elif os.environ.get("EPM_FACTURAS_DATOS"):
            base = Path(os.environ["EPM_FACTURAS_DATOS"])
        elif os.name == "nt":
            local = os.environ.get("LOCALAPPDATA")
            base = (Path(local) if local else Path.home() / "AppData" / "Local") / "EPMFacturas"
        else:
            xdg = os.environ.get("XDG_DATA_HOME")
            base = (Path(xdg) if xdg else Path.home() / ".local" / "share") / "EPMFacturas"
        return cls(base)


def directorio_recursos():
    import sys
    from pathlib import Path

    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def ruta_recurso(*partes):
    return directorio_recursos().joinpath(*partes)


def enmascarar_contrato(contrato):
    texto = str(contrato or "")
    if len(texto) <= 2:
        return "***"
    return "***" + texto[-2:]


def enmascarar_telefono(telefono):
    digitos = re.sub(r"\D", "", str(telefono or ""))
    if len(digitos) < 4:
        return "***"
    return "***" + digitos[-3:]


def sanitizar_error(texto, contratos=(), telefonos=()):
    resultado = str(texto or "")
    for telefono in sorted({str(t) for t in telefonos if t}, key=len, reverse=True):
        variantes = {
            telefono,
            re.sub(r"\D", "", telefono),
            str(telefono).removeprefix("57") if str(telefono).startswith("57") else "",
        }
        for variante in sorted(variantes, key=len, reverse=True):
            if variante and len(variante) >= 4:
                resultado = resultado.replace(variante, enmascarar_telefono(telefono))
    for contrato in sorted({str(c) for c in contratos if c}, key=len, reverse=True):
        if len(contrato) >= 3:
            resultado = resultado.replace(contrato, enmascarar_contrato(contrato))
    resultado = re.sub(r"\s+", " ", resultado).strip()
    return resultado[:600]
