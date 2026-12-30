import threading
import time

import pytest

from app.core.control import ControlEjecucion
from app.services.errores import ClienteOmitido, DetencionSolicitada


def test_confirmar_sin_espera_activa_no_tiene_efecto():
    control = ControlEjecucion()
    control.confirmar()
    assert control.confirmacion_solicitada() is False
    control.iniciar_espera_confirmacion()
    assert control.confirmacion_solicitada() is False
    control.confirmar()
    assert control.confirmacion_solicitada() is True
    control.terminar_espera_confirmacion()
    assert control.confirmacion_solicitada() is False


def test_confirmacion_previa_se_descarta_al_iniciar_espera():
    control = ControlEjecucion()
    control.iniciar_espera_confirmacion()
    control.confirmar()
    assert control.confirmacion_solicitada() is True
    control.terminar_espera_confirmacion()
    control.iniciar_espera_confirmacion()
    assert control.confirmacion_solicitada() is False


def test_confirmar_no_aplica_si_se_solicito_detener():
    control = ControlEjecucion()
    control.iniciar_espera_confirmacion()
    control.detener()
    control.confirmar()
    assert control.confirmacion_solicitada() is False


def test_detener_y_omitir_lanzan_excepciones():
    control = ControlEjecucion()
    control.saltar()
    with pytest.raises(ClienteOmitido):
        control.verificar_omision()
    control.limpiar_omision()
    control.verificar_omision()
    control.detener()
    with pytest.raises(DetencionSolicitada):
        control.verificar_detencion()


def test_espera_si_pausado_se_desbloquea_con_reanudar():
    control = ControlEjecucion()
    control.pausar()

    def reanudar():
        time.sleep(0.15)
        control.reanudar()

    hilo = threading.Thread(target=reanudar)
    inicio = time.monotonic()
    hilo.start()
    control.esperar_si_pausado(intervalo=0.02)
    hilo.join()
    assert time.monotonic() - inicio >= 0.1
    assert control.pausa_activa() is False


def test_espera_si_pausado_se_desbloquea_con_detener():
    control = ControlEjecucion()
    control.pausar()

    def detener():
        time.sleep(0.15)
        control.detener()

    hilo = threading.Thread(target=detener)
    hilo.start()
    control.esperar_si_pausado(intervalo=0.02)
    hilo.join()
    assert control.detencion_solicitada() is True
