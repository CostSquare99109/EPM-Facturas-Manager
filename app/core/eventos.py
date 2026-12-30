from contextlib import suppress
from dataclasses import dataclass, field
from queue import Empty, Queue


@dataclass
class Evento:
    tipo: str
    datos: dict = field(default_factory=dict)


class BusEventos:
    def __init__(self, maximo=5000):
        self._cola = Queue(maxsize=maximo)

    def publicar(self, tipo, **datos):
        with suppress(Exception):
            self._cola.put_nowait(Evento(tipo=tipo, datos=datos))

    def obtener(self, tiempo_espera=0.0):
        try:
            return self._cola.get(timeout=tiempo_espera)
        except Empty:
            return None

    def vaciar(self):
        eventos = []
        while True:
            evento = self.obtener(0)
            if evento is None:
                return eventos
            eventos.append(evento)
