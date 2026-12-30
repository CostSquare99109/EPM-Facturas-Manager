import sys

import pytest

import main as modulo_main
from app.diagnostico import (
    ReporteDiagnostico,
    _verificar_excel,
    _verificar_pdf_y_jpg,
    _verificar_repositorio,
)


def test_verificar_excel_sintetico(tmp_path):
    detalle = _verificar_excel(tmp_path)
    assert "2 filas válidas" in detalle


def test_verificar_repositorio_sqlite(tmp_path):
    detalle = _verificar_repositorio(tmp_path)
    assert "verificadas" in detalle


def test_verificar_pdf_y_jpg(tmp_path):
    detalle = _verificar_pdf_y_jpg(tmp_path)
    assert "px" in detalle
    assert "bytes" in detalle
    assert (tmp_path / "diagnostico.pdf").exists()
    assert (tmp_path / "diagnostico_pagina2.jpg").exists()


def test_reporte_registra_fallos_sin_propagar():
    reporte = ReporteDiagnostico()

    def falla():
        raise ValueError("algo salió mal")

    assert reporte.agregar("Prueba", falla) is False
    assert reporte.exitoso is False
    assert reporte.lineas == ["[FALLO] Prueba: algo salió mal"]
    assert reporte.agregar("Otra", lambda: "bien") is True
    assert reporte.lineas[-1] == "[OK] Otra: bien"


def test_main_version(capsys):
    assert modulo_main.main(["--version"]) == 0
    assert "EPM Facturas Manager 1.0.0" in capsys.readouterr().out


def test_main_version_con_reporte(tmp_path, capsys):
    ruta = tmp_path / "reporte.txt"
    assert modulo_main.main(["--version", "--reporte", str(ruta)]) == 0
    assert "1.0.0" in ruta.read_text(encoding="utf-8")
    assert "1.0.0" in capsys.readouterr().out


def test_main_autodiagnostico_exitoso(tmp_path, monkeypatch, capsys):
    reporte = ReporteDiagnostico()
    reporte.ok("SQLite", "correcto")
    monkeypatch.setattr(
        "app.diagnostico.realizar_autodiagnostico", lambda verificar_navegador=False: reporte
    )
    ruta = tmp_path / "salida" / "diag.txt"
    codigo = modulo_main.main(["--autodiagnostico", "--navegador", "--reporte", str(ruta)])
    assert codigo == 0
    texto = ruta.read_text(encoding="utf-8")
    assert "[OK] SQLite: correcto" in texto
    assert "Resultado: CORRECTO" in texto
    assert "Resultado: CORRECTO" in capsys.readouterr().out


def test_main_autodiagnostico_con_fallos(tmp_path, monkeypatch):
    reporte = ReporteDiagnostico()
    reporte.fallo("Navegador", "no encontrado")
    recibido = {}

    def falso_diagnostico(verificar_navegador=False):
        recibido["navegador"] = verificar_navegador
        return reporte

    monkeypatch.setattr("app.diagnostico.realizar_autodiagnostico", falso_diagnostico)
    ruta = tmp_path / "diag.txt"
    codigo = modulo_main.main(["--autodiagnostico", "--navegador", "--reporte", str(ruta)])
    assert codigo == 1
    assert recibido["navegador"] is True
    assert "Resultado: CON FALLOS" in ruta.read_text(encoding="utf-8")


def test_navegador_sin_autodiagnostico_es_error_de_uso(capsys):
    with pytest.raises(SystemExit) as error:
        modulo_main.main(["--navegador"])
    assert error.value.code == 2
    assert "--autodiagnostico" in capsys.readouterr().err


def test_escribir_salida_sin_stdout_no_falla(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "stdout", None)
    ruta = tmp_path / "salida.txt"
    modulo_main.escribir_salida("contenido", str(ruta))
    assert ruta.read_text(encoding="utf-8") == "contenido\n"
