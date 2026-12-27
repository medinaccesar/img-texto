import sys
import tkinter as tk

import customtkinter as ctk
from PIL import Image

from constantes import Configuracion as conf
from gui import tema


class AcercaDe(ctk.CTkToplevel):
    """Ventana con el icono, la versión y los créditos."""

    LADO_ICONO = 96

    def __init__(self, master):
        super().__init__(master, fg_color=tema.PANEL)
        # Oculta hasta colocarla, para que no se la vea saltar
        self.withdraw()
        self.title('Acerca de ' + conf.NOMBRE_AP)
        self.resizable(False, False)
        self.transient(master)

        self._poner_icono()
        ctk.CTkLabel(self, text=conf.NOMBRE_AP, text_color=tema.TEXTO,
                     font=ctk.CTkFont(size=22, weight='bold')).pack(padx=48)
        ctk.CTkLabel(self, text='Versión ' + conf.VERSION,
                     text_color=tema.TEXTO_SUAVE).pack()
        ctk.CTkLabel(self, text=conf.DESCRIPCION_AP.strip(),
                     text_color=tema.TEXTO).pack(padx=48, pady=(12, 0))
        ctk.CTkLabel(self, text=f'{conf.CREDITOS}, 2023\nVillalmanzo (España)',
                     text_color=tema.TEXTO_SUAVE).pack(pady=(8, 0))
        cerrar = ctk.CTkButton(
            self, text='Cerrar', command=self.destroy, width=112, height=36,
            corner_radius=10, cursor='hand2', fg_color=tema.ACENTO,
            hover_color=tema.ACENTO_ENCIMA, text_color='#ffffff')
        cerrar.pack(pady=(18, 24))
        for tecla in ('<Escape>', '<Return>'):
            self.bind(tecla, lambda _e: self.destroy())

        self._centrar(master)
        self.deiconify()
        # La captura falla si la ventana todavía no se ve
        self.wait_visibility()
        self.grab_set()
        self.focus_set()

    # Sin el archivo del icono, el resto se muestra igual
    def _poner_icono(self):
        try:
            with Image.open(conf.ICONO_PNG) as archivo:
                imagen = archivo.copy()
            if sys.platform == 'win32':
                self.iconbitmap(conf.ICONO)
        except (OSError, tk.TclError):
            ctk.CTkFrame(self, height=24, fg_color='transparent').pack()
            return
        ctk.CTkLabel(self, text='', image=ctk.CTkImage(
            imagen, size=(self.LADO_ICONO, self.LADO_ICONO))).pack(pady=(28, 12))

    def _centrar(self, master):
        self.update_idletasks()
        x = master.winfo_rootx() + (master.winfo_width() - self.winfo_reqwidth()) // 2
        y = master.winfo_rooty() + (master.winfo_height() - self.winfo_reqheight()) // 2
        # tk y no ctk: las medidas ya están en píxeles reales
        tk.Toplevel.geometry(self, f'+{max(x, 0)}+{max(y, 0)}')
