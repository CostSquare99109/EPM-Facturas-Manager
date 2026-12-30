class ErrorAutomatizacion(Exception):
    pass


class ErrorNavegador(ErrorAutomatizacion):
    pass


class ErrorAutenticacion(ErrorAutomatizacion):
    pass


class ErrorPortal(ErrorAutomatizacion):
    pass


class ErrorDescarga(ErrorAutomatizacion):
    pass


class ErrorChat(ErrorAutomatizacion):
    pass


class DetencionSolicitada(Exception):
    pass


class ClienteOmitido(Exception):
    pass
