import tkinter as tk
import customtkinter as ctk
from PIL import Image, ImageTk

from gui import tema


class VisorImagen(ctk.CTkFrame):
    """Muestra la imagen ajustada al hueco y permite marcar una zona.

    La zona se guarda en píxeles de la imagen original, así que sigue siendo
    válida al cambiar el tamaño de la ventana.
    """

    MARGEN = 12
    ARRASTRE_MINIMO = 5

    def __init__(self, master, al_pulsar_vacio, al_cambiar_zona, **kwargs):
        super().__init__(master, fg_color=tema.LIENZO, border_color=tema.BORDE,
                         border_width=2, corner_radius=12, **kwargs)
        self._al_pulsar_vacio = al_pulsar_vacio
        self._al_cambiar_zona = al_cambiar_zona
        self._imagen = None
        self._foto = None
        self._escala = 1
        self._origen = (0, 0)
        self._inicio = None
        self._mensaje = ''
        self.zona = None

        self.lienzo = tk.Canvas(self, highlightthickness=0, bd=0)
        self.lienzo.pack(fill='both', expand=True, padx=8, pady=8)
        self.lienzo.bind('<Configure>', lambda _e: self._dibujar())
        self.lienzo.bind('<ButtonPress-1>', self._pulsar)
        self.lienzo.bind('<B1-Motion>', self._arrastrar)
        self.lienzo.bind('<ButtonRelease-1>', self._soltar)

    def mostrar_mensaje(self, mensaje):
        self._mensaje = mensaje
        self._dibujar()

    def mostrar(self, imagen):
        self._imagen = imagen
        self.zona = None
        self._dibujar()

    def quitar_zona(self):
        self._inicio = None
        self.zona = None
        self._dibujar_zona()
        self._al_cambiar_zona(None)

    # El Canvas es de tkinter y no cambia de color solo
    def actualizar_tema(self):
        self._dibujar()

    def resaltar(self, activo):
        self.configure(border_color=tema.ACENTO if activo else tema.BORDE)

    def _color(self, color):
        return color[ctk.get_appearance_mode() == 'Dark']

    def _dibujar(self):
        ancho, alto = self.lienzo.winfo_width(), self.lienzo.winfo_height()
        self.lienzo.delete('all')
        self.lienzo.configure(bg=self._color(tema.LIENZO),
                              cursor='crosshair' if self._imagen else 'hand2')
        if ancho < 2 or alto < 2:
            return
        if self._imagen is None:
            self.lienzo.create_text(
                ancho // 2, alto // 2, text=self._mensaje, justify='center',
                width=max(ancho - 40, 1), fill=self._color(tema.TEXTO_SUAVE),
                font=ctk.CTkFont(size=15))
            return

        # Solo se reduce: ampliar una imagen pequeña la emborrona
        an, al = self._imagen.size
        self._escala = min(max(ancho - 2 * self.MARGEN, 1) / an,
                           max(alto - 2 * self.MARGEN, 1) / al, 1)
        medida = (max(round(an * self._escala), 1), max(round(al * self._escala), 1))
        self._foto = ImageTk.PhotoImage(
            self._imagen.convert('RGBA').resize(medida, Image.Resampling.LANCZOS))
        self._origen = ((ancho - medida[0]) // 2, (alto - medida[1]) // 2)
        self.lienzo.create_image(*self._origen, anchor='nw', image=self._foto)
        self._dibujar_zona()

    def _dibujar_zona(self):
        self.lienzo.delete('zona')
        if self.zona:
            ox, oy = self._origen
            x1, y1, x2, y2 = (v * self._escala for v in self.zona)
            self.lienzo.create_rectangle(
                ox + x1, oy + y1, ox + x2, oy + y2, width=2, tags='zona',
                outline=self._color(tema.ACENTO))

    # Pasa un punto del lienzo a la imagen original, sin salirse de ella
    def _a_imagen(self, x, y):
        ox, oy = self._origen
        an, al = self._imagen.size
        return (min(max((x - ox) / self._escala, 0), an),
                min(max((y - oy) / self._escala, 0), al))

    def _pulsar(self, evento):
        if self._imagen is None:
            self._al_pulsar_vacio()
            return
        self.quitar_zona()
        self._inicio = (evento.x, evento.y)

    def _arrastrar(self, evento):
        if self._inicio is None:
            return
        x0, y0 = self._inicio
        # Un clic con un leve temblor no es una selección
        if min(abs(evento.x - x0), abs(evento.y - y0)) < self.ARRASTRE_MINIMO:
            self.zona = None
        else:
            xa, ya = self._a_imagen(x0, y0)
            xb, yb = self._a_imagen(evento.x, evento.y)
            zona = tuple(round(v) for v in (min(xa, xb), min(ya, yb),
                                            max(xa, xb), max(ya, yb)))
            # Fuera de la imagen la zona queda sin superficie
            self.zona = zona if zona[2] > zona[0] and zona[3] > zona[1] else None
        self._dibujar_zona()

    def _soltar(self, _evento):
        if self._inicio is not None:
            self._inicio = None
            self._al_cambiar_zona(self.zona)
