import customtkinter as ctk


class PaginaBase(ctk.CTkFrame):
    titulo = ""
    subtitulo = ""

    def __init__(self, master, contexto, navegar):
        super().__init__(master, fg_color="transparent")
        self.contexto = contexto
        self.navegar = navegar
        self.visible = False

    def al_mostrar(self):
        pass

    def al_evento(self, evento):
        pass

    def al_cambiar_contexto(self):
        pass
