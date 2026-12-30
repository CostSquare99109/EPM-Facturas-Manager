import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "integracion: pruebas con Playwright real y HTML local simulado"
    )


@pytest.fixture
def rutas_app(tmp_path):
    from app.config import RutasApp

    return RutasApp(tmp_path / "datos")
