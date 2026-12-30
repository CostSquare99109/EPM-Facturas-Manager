import threading
import time

from app.services.errores import ClienteOmitido, DetencionSolicitada


class ControlEjecucion:
    def __init__(self):
        self._pausa = threading.Event()
        self._detener = threading.Event()
        self._saltar = threading.Event()
        self._confirmar = threading.Event()
        self._esperando_confirmacion = threading.Event()

    def reiniciar(self):
        self._pausa.clear()
        self._detener.clear()
        self._saltar.clear()
        self._confirmar.clear()
        self._esperando_confirmacion.clear()

    def pausar(self):
        self._pausa.set()

    def reanudar(self):
        self._pausa.clear()

    def pausa_activa(self):
        return self._pausa.is_set()

    def esperar_si_pausado(self, intervalo=0.2):
        while self._pausa.is_set() and not self._detener.is_set():
            time.sleep(intervalo)

    def detener(self):
        self._detener.set()
        self._pausa.clear()

    def detencion_solicitada(self):
        return self._detener.is_set()

    def saltar(self):
        self._saltar.set()

    def omision_solicitada(self):
        return self._saltar.is_set()

    def limpiar_omision(self):
        self._saltar.clear()

    def iniciar_espera_confirmacion(self):
        self._confirmar.clear()
        self._esperando_confirmacion.set()

    def terminar_espera_confirmacion(self):
        self._esperando_confirmacion.clear()
        self._confirmar.clear()

    def confirmar(self):
        if self._esperando_confirmacion.is_set() and not self._detener.is_set():
            self._confirmar.set()

    def confirmacion_solicitada(self):
        return self._confirmar.is_set() and self._esperando_confirmacion.is_set()

    def limpiar_confirmacion(self):
        self._confirmar.clear()

    def verificar_detencion(self):
        if self._detener.is_set():
            raise DetencionSolicitada()

    def verificar_omision(self):
        if self._saltar.is_set():
            raise ClienteOmitido()
