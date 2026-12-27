import tkinter as tk
import customtkinter as ctk

from gui import tema


class TextoEmergente():
    """Ayuda breve que aparece al dejar el ratón sobre un control."""

    RETARDO_MS = 500

    def __init__(self, control, texto):
        self._control = control
        self._texto = texto
        self._pendiente = None
        self._ventana = None
        control.bind('<Enter>', self._programar, add='+')
        control.bind('<Leave>', self._ocultar, add='+')
        control.bind('<ButtonPress>', self._ocultar, add='+')
        control.bind('<Destroy>', self._ocultar, add='+')

    def _programar(self, _evento=None):
        self._ocultar()
        self._pendiente = self._control.after(self.RETARDO_MS, self._mostrar)

    def _mostrar(self):
        self._pendiente = None
        self._ventana = tk.Toplevel(self._control)
        self._ventana.withdraw()
        self._ventana.overrideredirect(True)
        ctk.CTkLabel(self._ventana, text=self._texto, corner_radius=0,
                     fg_color=tema.TEXTO, text_color=tema.PANEL,
                     padx=10, pady=4).pack()
        self._ventana.update_idletasks()

        # Centrado bajo el control, sin salirse de la pantalla
        ancho = self._ventana.winfo_reqwidth()
        alto = self._ventana.winfo_reqheight()
        x = self._control.winfo_rootx() + (self._control.winfo_width() - ancho) // 2
        y = self._control.winfo_rooty() + self._control.winfo_height() + 6
        x = max(0, min(x, self._control.winfo_screenwidth() - ancho))
        if y + alto > self._control.winfo_screenheight():
            y = self._control.winfo_rooty() - alto - 6
        self._ventana.geometry(f'+{x}+{y}')
        self._ventana.deiconify()

    def _ocultar(self, _evento=None):
        if self._pendiente is not None:
            self._control.after_cancel(self._pendiente)
            self._pendiente = None
        if self._ventana is not None:
            self._ventana.destroy()
            self._ventana = None
