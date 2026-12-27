import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image
from pytesseract import TesseractError, TesseractNotFoundError
from tkinterdnd2 import COPY, DND_FILES, TkinterDnD

from constantes import Configuracion as conf
from gui import tema
from gui.texto_emergente import TextoEmergente
from gui.visor_imagen import VisorImagen


class Ventana(ctk.CTk, TkinterDnD.DnDWrapper):

    EXTENSIONES = '*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff'
    SONDEO_MS = 80

    def __init__(self, img_texto, fichero):
        ctk.set_appearance_mode('dark')
        super().__init__(fg_color=tema.FONDO)
        self._img_texto = img_texto
        self._fichero = fichero
        self._imagen = None
        self._ruta = ''
        self._ocupado = False
        self._resultados = queue.Queue()

        self.title(conf.NOMBRE_AP)
        self.geometry('1100x700')
        self.minsize(820, 520)
        self.grid_columnconfigure((0, 1), weight=1, uniform='paneles')
        self.grid_rowconfigure(1, weight=1)

        self._crear_cabecera()
        self._crear_panel_imagen()
        self._crear_panel_texto()
        self._crear_pie()
        self._activar_arrastre()
        self._crear_atajos()
        self._actualizar_controles()

    # ---------------------------------------------------------------- Interfaz

    def _crear_cabecera(self):
        marco = ctk.CTkFrame(self, fg_color='transparent')
        marco.grid(row=0, column=0, columnspan=2, sticky='ew', padx=24, pady=(18, 12))
        ctk.CTkLabel(marco, text=conf.NOMBRE_AP, text_color=tema.TEXTO,
                     font=ctk.CTkFont(size=24, weight='bold')).pack(side='left')
        ctk.CTkLabel(marco, text=conf.DESCRIPCION_AP.strip(),
                     text_color=tema.TEXTO_SUAVE).pack(side='left', padx=14, pady=(6, 0))
        self._boton(marco, 'Acerca de', self._acerca_de,
                    'Versión y créditos', ancho=90).pack(side='right')
        self._interruptor = ctk.CTkSwitch(
            marco, text='Modo oscuro', command=self._cambiar_tema,
            text_color=tema.TEXTO, progress_color=tema.ACENTO)
        self._interruptor.select()
        self._interruptor.pack(side='right', padx=16)

    def _crear_panel_imagen(self):
        panel = self._panel(0, 'Imagen')
        self._visor = VisorImagen(panel, self._elegir_archivo, self._zona_cambiada)
        self._visor.grid(row=1, column=0, sticky='nsew', padx=16)
        barra = ctk.CTkFrame(panel, fg_color='transparent')
        barra.grid(row=2, column=0, sticky='ew', padx=16, pady=14)
        self._boton_abrir = self._boton(
            barra, 'Abrir imagen', self._elegir_archivo, 'Elegir una imagen (Ctrl+O)')
        self._boton_abrir.pack(side='left')
        self._boton_zona = self._boton(
            barra, 'Quitar selección', self._visor.quitar_zona,
            'Volver a usar la imagen completa')
        self._boton_zona.pack(side='left', padx=8)
        self._boton_extraer = self._boton(
            barra, 'Extraer texto', self._extraer,
            'Leer el texto de la imagen o de la zona marcada (Ctrl+Intro)',
            principal=True)
        self._boton_extraer.pack(side='right')

    def _crear_panel_texto(self):
        panel = self._panel(1, 'Texto')
        self._texto = ctk.CTkTextbox(
            panel, wrap='word', undo=True, corner_radius=12, border_width=2,
            fg_color=tema.LIENZO, border_color=tema.BORDE, text_color=tema.TEXTO,
            font=ctk.CTkFont(size=14))
        self._texto.grid(row=1, column=0, sticky='nsew', padx=16)
        self._texto.bind('<<Modified>>', self._texto_modificado)
        self._texto.bind('<Button-3>', self._mostrar_menu)
        self._menu = tk.Menu(self, tearoff=0)
        for etiqueta, accion in (('Cortar', '<<Cut>>'), ('Copiar', '<<Copy>>'),
                                 ('Pegar', '<<Paste>>'),
                                 ('Seleccionar todo', '<<SelectAll>>')):
            self._menu.add_command(
                label=etiqueta,
                command=lambda a=accion: self._texto.event_generate(a))
        barra = ctk.CTkFrame(panel, fg_color='transparent')
        barra.grid(row=2, column=0, sticky='ew', padx=16, pady=14)
        self._boton_copiar = self._boton(
            barra, 'Copiar todo', self._copiar, 'Copiar el texto al portapapeles')
        self._boton_copiar.pack(side='left')
        self._boton_guardar = self._boton(
            barra, 'Guardar', self._guardar, 'Guardar en un archivo (Ctrl+S)')
        self._boton_guardar.pack(side='right')

    def _crear_pie(self):
        marco = ctk.CTkFrame(self, fg_color='transparent', height=28)
        marco.grid(row=2, column=0, columnspan=2, sticky='ew', padx=24, pady=(10, 14))
        self._estado = ctk.CTkLabel(marco, text='', anchor='w',
                                    text_color=tema.TEXTO_SUAVE)
        self._estado.pack(side='left', fill='x', expand=True)
        # Tesseract no informa del avance: la barra solo indica actividad
        self._progreso = ctk.CTkProgressBar(
            marco, mode='indeterminate', width=180, progress_color=tema.ACENTO)

    def _panel(self, columna, titulo):
        panel = ctk.CTkFrame(self, fg_color=tema.PANEL, corner_radius=16)
        panel.grid(row=1, column=columna, sticky='nsew',
                   padx=(24, 8) if columna == 0 else (8, 24))
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(panel, text=titulo, text_color=tema.TEXTO,
                     font=ctk.CTkFont(size=16, weight='bold')).grid(
                         row=0, column=0, sticky='w', padx=18, pady=(12, 8))
        return panel

    def _boton(self, master, texto, accion, ayuda, principal=False, ancho=120):
        if principal:
            colores = dict(fg_color=tema.ACENTO, hover_color=tema.ACENTO_ENCIMA,
                           text_color='#ffffff')
        else:
            colores = dict(fg_color=tema.SECUNDARIO, text_color=tema.TEXTO,
                           hover_color=tema.SECUNDARIO_ENCIMA)
        boton = ctk.CTkButton(master, text=texto, command=accion, width=ancho,
                              height=36, corner_radius=10, **colores)
        TextoEmergente(boton, ayuda)
        return boton

    def _crear_atajos(self):
        self.bind('<Control-o>', lambda _e: self._elegir_archivo())
        self.bind('<Control-s>', lambda _e: self._guardar())
        self.bind('<Control-Return>', lambda _e: self._extraer())
        # Text ya usa estas teclas: sin 'break' insertaría además un salto
        self._texto.bind('<Control-o>', self._atajo(self._elegir_archivo))
        self._texto.bind('<Control-Return>', self._atajo(self._extraer))

    @staticmethod
    def _atajo(accion):
        def manejar(_evento):
            accion()
            return 'break'
        return manejar

    # Si falta la librería nativa, el resto de la aplicación sigue funcionando
    def _activar_arrastre(self):
        try:
            self.TkdndVersion = TkinterDnD._require(self)
        except RuntimeError:
            self._visor.mostrar_mensaje('Haz clic para elegir una imagen')
            return
        self.drop_target_register(DND_FILES)
        self.dnd_bind('<<DropEnter>>', lambda e: self._resaltar(e, True))
        self.dnd_bind('<<DropLeave>>', lambda e: self._resaltar(e, False))
        self.dnd_bind('<<Drop>>', self._archivo_soltado)
        self._visor.mostrar_mensaje(
            'Arrastra una imagen aquí\no haz clic para elegirla')

    # ---------------------------------------------------------------- Acciones

    def _resaltar(self, _evento, activo):
        self._visor.resaltar(activo)
        return COPY

    def _archivo_soltado(self, evento):
        self._visor.resaltar(False)
        # splitlist respeta las rutas con espacios
        rutas = self.tk.splitlist(evento.data)
        if rutas:
            self._cargar(rutas[0])
        return COPY

    def _elegir_archivo(self):
        if self._ocupado:
            return
        inicial = os.path.dirname(self._ruta) or conf.DIR_DOCUMENTOS
        ruta = filedialog.askopenfilename(
            parent=self, title='Elegir una imagen', initialdir=inicial,
            filetypes=[('Imágenes', self.EXTENSIONES), ('Todos los archivos', '*')])
        if ruta:
            self._cargar(ruta)

    def _cargar(self, ruta):
        if self._ocupado:
            return
        try:
            imagen = self._img_texto.abrir(ruta)
        except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
            self._avisar('No se puede abrir como imagen: '
                         + os.path.basename(ruta), error=True)
            return
        self._ruta = ruta
        self._imagen = imagen
        self._visor.mostrar(imagen)
        self._texto.delete('1.0', 'end')
        self._avisar(f'{os.path.basename(ruta)} · {imagen.width} × {imagen.height} px. '
                     'Marca una zona con el ratón si solo quieres una parte.')
        self._actualizar_controles()

    def _zona_cambiada(self, _zona):
        self._actualizar_controles()

    # El OCR va en otro hilo para no bloquear la ventana. Tkinter solo se toca
    # desde el hilo principal, que recoge el resultado de la cola.
    def _extraer(self):
        if self._ocupado or self._imagen is None:
            return
        self._ocupado = True
        self._actualizar_controles()
        self._avisar('Extrayendo el texto…')
        self._progreso.pack(side='right')
        self._progreso.start()
        threading.Thread(target=self._trabajo_ocr, daemon=True,
                         args=(self._imagen, self._visor.zona)).start()
        self.after(self.SONDEO_MS, self._recoger_resultado)

    def _trabajo_ocr(self, imagen, zona):
        try:
            if zona:
                texto = self._img_texto.extraer_parte(imagen, zona)
            else:
                texto = self._img_texto.extraer(imagen)
            self._resultados.put((texto, None))
        except TesseractNotFoundError:
            self._resultados.put((None, 'No se encuentra Tesseract. Hay que instalarlo.'))
        except TesseractError as error:
            self._resultados.put((None, f'Error de Tesseract: {error.message}'))
        except Exception as error:
            # Sin respuesta la ventana se quedaría ocupada para siempre
            self._resultados.put((None, f'No se ha podido extraer el texto: {error}'))

    def _recoger_resultado(self):
        try:
            texto, error = self._resultados.get_nowait()
        except queue.Empty:
            self.after(self.SONDEO_MS, self._recoger_resultado)
            return
        self._ocupado = False
        self._progreso.stop()
        self._progreso.pack_forget()
        if error:
            self._avisar(error, error=True)
        else:
            self._texto.delete('1.0', 'end')
            self._texto.insert('1.0', texto)
            if self._img_texto.falta_espannol():
                self._avisar(conf.AVISO_SIN_ESPANNOL, error=True)
            else:
                self._avisar('Texto extraído.' if texto else 'No se ha encontrado texto.')
        self._actualizar_controles()

    def _contenido(self):
        return self._texto.get('1.0', 'end-1c')

    def _copiar(self):
        self.clipboard_clear()
        self.clipboard_append(self._contenido())
        self._avisar('Texto copiado al portapapeles.')

    def _guardar(self):
        if not self._contenido().strip():
            return
        ruta = filedialog.asksaveasfilename(
            parent=self, title='Guardar el texto', defaultextension='.txt',
            initialdir=os.path.dirname(self._ruta) or conf.DIR_DOCUMENTOS,
            initialfile=self._fichero.marca_temporal() + '_' + conf.NOMBRE_ARCHIVO_TEXTO,
            filetypes=[('Texto', '*.txt'), ('Todos los archivos', '*')])
        if not ruta:
            return
        try:
            self._fichero.escribir_archivo_texto(ruta, self._contenido())
        except OSError as error:
            self._avisar(f'No se ha podido guardar: {error.strerror}', error=True)
        else:
            self._avisar('Guardado en ' + ruta)

    def _texto_modificado(self, _evento):
        # Tk no vuelve a avisar hasta que se baja la marca
        if self._texto.edit_modified():
            self._texto.edit_modified(False)
            self._actualizar_controles()

    def _mostrar_menu(self, evento):
        self._texto.focus_set()
        try:
            self._menu.tk_popup(evento.x_root, evento.y_root)
        finally:
            self._menu.grab_release()

    def _cambiar_tema(self):
        ctk.set_appearance_mode('dark' if self._interruptor.get() else 'light')
        self._visor.actualizar_tema()

    def _acerca_de(self):
        messagebox.showinfo(
            'Acerca de', f'{conf.NOMBRE_AP} {conf.VERSION}', parent=self,
            detail=f'{conf.DESCRIPCION_AP.strip()}\n\n{conf.CREDITOS}, 2023\n'
                   'Villalmanzo (España)')

    def _avisar(self, mensaje, error=False):
        self._estado.configure(
            text=mensaje, text_color=tema.ERROR if error else tema.TEXTO_SUAVE)

    def _actualizar_controles(self):
        hay_imagen = self._imagen is not None and not self._ocupado
        hay_texto = bool(self._contenido().strip())
        for boton, activo in (
                (self._boton_abrir, not self._ocupado),
                (self._boton_extraer, hay_imagen),
                (self._boton_zona, hay_imagen and self._visor.zona is not None),
                (self._boton_copiar, hay_texto),
                (self._boton_guardar, hay_texto)):
            boton.configure(state='normal' if activo else 'disabled')
        # El texto desactivado no se lee sobre el color de acento
        self._boton_extraer.configure(
            fg_color=tema.ACENTO if hay_imagen else tema.SECUNDARIO)
