from app.core.control import ControlEjecucion
from app.core.eventos import BusEventos


class ContextoApp:
    def __init__(self, rutas, repositorio, configuracion, bus=None):
        self.rutas = rutas
        self.repositorio = repositorio
        self.configuracion = configuracion
        self.bus = bus if bus is not None else BusEventos()
        self.control = ControlEjecucion()
        self.ejecucion_id = None
        self.hilo = None
        self._suscriptores = []

    def suscribir(self, callback):
        self._suscriptores.append(callback)

    def notificar(self):
        for callback in list(self._suscriptores):
            callback()

    def establecer_ejecucion(self, ejecucion_id):
        if self.ejecucion_id != ejecucion_id:
            self.ejecucion_id = ejecucion_id
            self.notificar()

    def ejecucion_actual(self):
        if self.ejecucion_id is None:
            return None
        return self.repositorio.obtener_ejecucion(self.ejecucion_id)

    def trabajo_activo(self):
        return self.hilo is not None and self.hilo.is_alive()
