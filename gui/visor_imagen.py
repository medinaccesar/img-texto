import math
import tkinter as tk
import customtkinter as ctk
from PIL import Image, ImageTk

from gui import tema


class VisorImagen(ctk.CTkFrame):
    """Muestra la imagen ajustada al hueco y permite ampliarla y seleccionar una zona.
    """

    MARGEN = 12
    ARRASTRE_MINIMO = 5
    PASO_ZOOM = 1.2
    ZOOM_MAXIMO = 8
    PASO_BARRA = 60
    # Parte del hueco que se pinta de más por cada lado, es  para poder deslizar
    SOBRANTE = 0.5
    REPOSO_MS = 150

    def __init__(self, master, al_pulsar_vacio, al_cambiar_zona,
                 al_cambiar_zoom, **kwargs):
        super().__init__(master, fg_color=tema.LIENZO, border_color=tema.BORDE,
                         border_width=2, corner_radius=12, **kwargs)
        self._al_pulsar_vacio = al_pulsar_vacio
        self._al_cambiar_zona = al_cambiar_zona
        self._al_cambiar_zoom = al_cambiar_zoom
        self._imagen = None
        self._vista = None
        self._ajustada = True
        self._dibujo_pendiente = None
        self._agarre = None
        self._foto = None
        self._pintado = None
        self._espera_sobrante = None
        self._escala = 1
        self._origen = (0, 0)
        self._inicio = None
        self._mensaje = ''
        self.zona = None

        self.lienzo = tk.Canvas(self, highlightthickness=0, bd=0)
        self.lienzo.pack(fill='both', expand=True, padx=8, pady=8)
        self.lienzo.bind('<Configure>', lambda _e: self._redibujar_zoom())
        self.lienzo.bind('<ButtonPress-1>', self._pulsar)
        self.lienzo.bind('<B1-Motion>', self._arrastrar)
        self.lienzo.bind('<ButtonRelease-1>', self._soltar)
        self._barras = tuple(
            ctk.CTkScrollbar(self.lienzo, orientation=orientacion, cursor='arrow',
                             border_spacing=2, minimum_pixel_length=30,
                             fg_color=tema.LIENZO, bg_color=tema.LIENZO,
                             button_color=tema.BARRA,
                             button_hover_color=tema.TEXTO_SUAVE,
                             command=lambda *orden, e=eje: self._desplazar(e, *orden),
                             **{lado: self.MARGEN})
            for eje, (orientacion, lado) in enumerate(
                (('horizontal', 'height'), ('vertical', 'width'))))
        for evento in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
            self.lienzo.bind(evento, self._rueda)
        for boton in (2, 3):
            self.lienzo.bind(f'<ButtonPress-{boton}>', self._empezar_mover)
            self.lienzo.bind(f'<B{boton}-Motion>', self._mover)

    def mostrar_mensaje(self, mensaje):
        self._mensaje = mensaje
        self._dibujar()

    def mostrar(self, imagen):
        self._imagen = imagen

        self._vista = imagen.convert(
            'RGBA' if imagen.has_transparency_data else 'RGB')
        self._pintado = None
        self.zona = None
        self.ajustar()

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
        self.lienzo.delete('mensaje')
        self.lienzo.configure(bg=self._color(tema.LIENZO),
                              cursor='crosshair' if self._imagen else 'hand2')
        if ancho < 2 or alto < 2:
            return
        if self._imagen is None:
            self._actualizar_barras()
            self.lienzo.create_text(
                ancho // 2, alto // 2, tags='mensaje', text=self._mensaje, justify='center',
                width=max(ancho - 40, 1), fill=self._color(tema.TEXTO_SUAVE),
                font=ctk.CTkFont(size=15))
            return

        if self._ajustada:
            self._escala = self._escala_ajuste()
        self._encuadrar()
        self._actualizar_barras()
        self._pintar_imagen(ancho, alto)
        self._dibujar_zona()

    def _escala_ajuste(self):
        an, al = self._imagen.size
        return min(max(self.lienzo.winfo_width() - 2 * self.MARGEN, 1) / an,
                   max(self.lienzo.winfo_height() - 2 * self.MARGEN, 1) / al, 1)

    def _encuadrar(self):
        origen = []
        for hueco, medida, pos in zip(
                (self.lienzo.winfo_width(), self.lienzo.winfo_height()),
                self._imagen.size, self._origen):
            medida *= self._escala
            if medida <= hueco - 2 * self.MARGEN:
                origen.append((hueco - medida) / 2)
            else:
                origen.append(min(max(pos, hueco - self.MARGEN - medida), self.MARGEN))
        self._origen = tuple(origen)


    def _pintar_imagen(self, ancho, alto):
        ox, oy = self._origen
        visible = self._recortar(-ox, -oy, ancho - ox, alto - oy)
        escala, caja = self._pintado or (None, None)
        if escala != self._escala:
            caja = visible
            self._generar(caja)
        elif not self._contiene(caja, visible):
            caja = self._caja_con_sobrante()
            self._generar(caja)
        self._colocar()
        if self._espera_sobrante is not None:
            self.after_cancel(self._espera_sobrante)
        self._espera_sobrante = self.after(self.REPOSO_MS, self._preparar_sobrante)

    def _preparar_sobrante(self):
        self._espera_sobrante = None
        if self._imagen is None:
            return
        caja = self._caja_con_sobrante()
        if not self._contiene(self._pintado[1], caja):
            self._generar(caja)
            self._colocar()

    def _colocar(self):
        caja = self._pintado[1]
        self.lienzo.coords('imagen', round(self._origen[0] + caja[0] * self._escala),
                           round(self._origen[1] + caja[1] * self._escala))

    @staticmethod
    def _contiene(caja, otra):
        return (caja[0] <= otra[0] and caja[1] <= otra[1]
                and caja[2] >= otra[2] and caja[3] >= otra[3])

    def _caja_con_sobrante(self):
        ox, oy = self._origen
        ancho, alto = self.lienzo.winfo_width(), self.lienzo.winfo_height()
        dx, dy = ancho * self.SOBRANTE, alto * self.SOBRANTE
        return self._recortar(-ox - dx, -oy - dy, ancho - ox + dx, alto - oy + dy)

    def _recortar(self, x1, y1, x2, y2):
        an, al = self._imagen.size
        return (max(math.floor(x1 / self._escala), 0),
                max(math.floor(y1 / self._escala), 0),
                min(math.ceil(x2 / self._escala), an),
                min(math.ceil(y2 / self._escala), al))

    def _generar(self, caja):
        medida = (max(round((caja[2] - caja[0]) * self._escala), 1),
                  max(round((caja[3] - caja[1]) * self._escala), 1))
        foto = ImageTk.PhotoImage(self._vista.resize(
            medida, Image.Resampling.BICUBIC, box=caja, reducing_gap=2))
        if self.lienzo.find_withtag('imagen'):
            self.lienzo.itemconfigure('imagen', image=foto)
        else:
            self.lienzo.create_image(0, 0, anchor='nw', image=foto, tags='imagen')
        # La anterior se suelta después de cambiarla, para que no parpadee
        self._foto = foto
        self._pintado = (self._escala, caja)

    # ------------------------------------------------------------------ Zoom

    def ajustar(self):
        self._ajustada = True
        self._redibujar_zoom()

    def ampliar(self, factor, punto=None):
        if self._imagen is None or self._inicio is not None:
            return
        x, y = punto or (self.lienzo.winfo_width() / 2, self.lienzo.winfo_height() / 2)
        minima = self._escala_ajuste()
        nueva = min(max(self._escala * factor, minima), self.ZOOM_MAXIMO)

        proporcion = nueva / self._escala
        ox, oy = self._origen
        self._origen = (x - (x - ox) * proporcion, y - (y - oy) * proporcion)
        self._escala = nueva
        self._ajustada = nueva <= minima
        self._redibujar_zoom()

    def _redibujar_zoom(self):
        self._pedir_dibujo()
        if self._imagen is not None:
            escala = self._escala_ajuste() if self._ajustada else self._escala
            self._al_cambiar_zoom(escala)

    def _pedir_dibujo(self):
        if self._dibujo_pendiente is None:
            self._dibujo_pendiente = self.after_idle(self._dibujar_pendiente)

    def _dibujar_pendiente(self):
        self._dibujo_pendiente = None
        self._dibujar()

    def _rueda(self, evento):
        # En Linux la rueda va en botones 4 y 5
        acercar = evento.num == 4 or evento.delta > 0
        self.ampliar(self.PASO_ZOOM if acercar else 1 / self.PASO_ZOOM,
                     (evento.x, evento.y))

    # ---------------------------------------------------------------- Barras

    # ojo, el eje 0 es el horizontal y 1 el vertical
    def _medidas(self, eje):
        hueco = (self.lienzo.winfo_width(), self.lienzo.winfo_height())[eje]
        return hueco, self._imagen.size[eje] * self._escala + 2 * self.MARGEN

    def _actualizar_barras(self):
        visibles = [False, False]
        if self._imagen is not None:
            for eje, barra in enumerate(self._barras):
                hueco, total = self._medidas(eje)
                # El margen de un píxel evita que asome por el redondeo
                visibles[eje] = total > hueco + 1
                if visibles[eje]:
                    inicio = self.MARGEN - self._origen[eje]
                    barra.set(inicio / total, (inicio + hueco) / total)
        horizontal, vertical = self._barras
        if visibles[0]:
            horizontal.place(relx=0, rely=1, relwidth=1, anchor='sw')
        else:
            horizontal.place_forget()
        if visibles[1]:
            vertical.place(relx=1, rely=0, relheight=1, anchor='ne')
        else:
            vertical.place_forget()

    def _desplazar(self, eje, orden, valor, _unidad=None):
        if self._imagen is None:
            return
        origen = list(self._origen)
        if orden == 'moveto':
            origen[eje] = self.MARGEN - float(valor) * self._medidas(eje)[1]
        else:
            origen[eje] -= math.copysign(self.PASO_BARRA, float(valor))
        self._origen = tuple(origen)
        self._pedir_dibujo()

    def _empezar_mover(self, evento):
        self._agarre = (evento.x, evento.y)

    def _mover(self, evento):
        if self._imagen is None or self._agarre is None or self._inicio is not None:
            return
        self._origen = (self._origen[0] + evento.x - self._agarre[0],
                        self._origen[1] + evento.y - self._agarre[1])
        self._agarre = (evento.x, evento.y)
        self._pedir_dibujo()

    # ------------------------------------------------------------------ Zona

    def _dibujar_zona(self):
        self.lienzo.delete('zona')
        if self.zona:
            ox, oy = self._origen
            x1, y1, x2, y2 = (v * self._escala for v in self.zona)
            self.lienzo.create_rectangle(
                ox + x1, oy + y1, ox + x2, oy + y2, width=2, tags='zona',
                outline=self._color(tema.ACENTO))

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

        if min(abs(evento.x - x0), abs(evento.y - y0)) < self.ARRASTRE_MINIMO:
            self.zona = None
        else:
            xa, ya = self._a_imagen(x0, y0)
            xb, yb = self._a_imagen(evento.x, evento.y)
            zona = tuple(round(v) for v in (min(xa, xb), min(ya, yb),
                                            max(xa, xb), max(ya, yb)))
            self.zona = zona if zona[2] > zona[0] and zona[3] > zona[1] else None
        self._dibujar_zona()

    def _soltar(self, _evento):
        if self._inicio is not None:
            self._inicio = None
            self._al_cambiar_zona(self.zona)
