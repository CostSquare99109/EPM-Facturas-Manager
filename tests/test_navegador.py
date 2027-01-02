from pathlib import Path

from app.config import Configuracion
from app.services.navegador import _puerto_libre, ruta_chrome_real


def test_puerto_libre_en_rango():
    puerto = _puerto_libre()
    assert 1 <= puerto <= 65535


def test_ruta_chrome_real_no_instalado(monkeypatch):
    for variable in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData"):
        monkeypatch.delenv(variable, raising=False)
    assert ruta_chrome_real() is None


def test_ruta_chrome_real_encontrado(tmp_path, monkeypatch):
    ruta = tmp_path / "Google" / "Chrome" / "Application" / "chrome.exe"
    ruta.parent.mkdir(parents=True)
    ruta.write_bytes(b"")
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.delenv("ProgramFiles(x86)", raising=False)
    monkeypatch.delenv("LocalAppData", raising=False)
    assert ruta_chrome_real() == Path(ruta)


def test_canal_chrome_real_es_valido():
    configuracion = Configuracion(canal_navegador="chrome_real").validar()
    assert configuracion.canal_navegador == "chrome_real"