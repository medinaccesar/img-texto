import os
import queue
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image, ImageTk
from pytesseract import TesseractError, TesseractNotFoundError
from tkinterdnd2 import COPY, DND_FILES, TkinterDnD

from constantes import Configuracion as conf
from gui import tema
from gui.acerca_de import AcercaDe
from gui.texto_emergente import TextoEmergente
from gui.visor_imagen import VisorImagen
from services.instalador import Instalador


class Ventana(ctk.CTk, TkinterDnD.DnDWrapper):

    EXTENSIONES = '*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff'
    SONDEO_MS = 80

    def __init__(self, img_texto, fichero, instalador):
        ctk.set_appearance_mode('dark')
        super().__init__(fg_color=tema.FONDO)
        self._img_texto = img_texto
        self._fichero = fichero
        self._instalador = instalador
        self._imagen = None
        self._ruta = ''
        self._ocupado = False

        self.title(conf.NOMBRE_AP)
        self._poner_icono()
        self.geometry('1100x700')
        self.minsize(900, 560)
        self.grid_columnconfigure((0, 1), weight=1, uniform='paneles')
        self.grid_rowconfigure(2, weight=1)

        self._crear_cabecera()
        self._crear_franja()
        self._crear_panel_imagen()
        self._crear_panel_texto()
        self._crear_pie()
        self._activar_arrastre()
        self._crear_atajos()
        self._actualizar_controles()
        self._comprobar_motor()

    # ---------------------------------------------------------------- Interfaz

    # Sin el archivo del icono, el programa funciona igual
    def _poner_icono(self):
        try:
            if sys.platform == 'win32':
                # Así customtkinter no pone después el suyo
                self.iconbitmap(conf.ICONO)
                return
            self._iconos = []
            for lado in (256, 48, 32, 16):
                with Image.open(conf.ICONO) as icono:
                    icono.size = (lado, lado)
                    self._iconos.append(ImageTk.PhotoImage(icono, master=self))
            self.iconphoto(True, *self._iconos)
        except (OSError, tk.TclError):
            pass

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
            text_color=tema.TEXTO, progress_color=tema.ACENTO,
            cursor='hand2')
        self._interruptor.select()
        self._interruptor.pack(side='right', padx=16)

    # Solo se ve si falta Tesseract o el español
    def _crear_franja(self):
        self._franja = ctk.CTkFrame(self, fg_color=tema.AVISO, corner_radius=12)
        self._franja.grid(row=1, column=0, columnspan=2, sticky='ew',
                          padx=24, pady=(0, 12))
        self._boton_comprobar = self._boton(
            self._franja, 'Comprobar', self._volver_a_comprobar,
            'Mirar otra vez si ya está instalado', ancho=100)
        self._boton_comprobar.pack(side='right', padx=(0, 12), pady=10)
        self._franja_accion = self._boton(
            self._franja, 'Instalar', self._instalar_motor,
            'Resolver lo que falta', principal=True, ancho=130)
        self._franja_texto = ctk.CTkLabel(
            self._franja, text='', text_color=tema.TEXTO, anchor='w',
            justify='left', wraplength=520)
        self._franja_texto.pack(side='left', padx=16, pady=10)

    def _crear_panel_imagen(self):
        panel = self._panel(0, 'Imagen')
        self._visor = VisorImagen(panel, self._elegir_archivo, self._zona_cambiada,
                                  self._zoom_cambiado)
        self._visor.grid(row=1, column=0, sticky='nsew', padx=16)
        self._crear_barra_vista(panel)
        barra = ctk.CTkFrame(panel, fg_color='transparent')
        barra.grid(row=2, column=0, sticky='ew', padx=16, pady=14)
        self._boton_abrir = self._boton(
            barra, 'Abrir imagen', self._elegir_archivo, 'Elegir una imagen (Ctrl+O)',
            ancho=112)
        self._boton_abrir.pack(side='left')
        self._boton_extraer = self._boton(
            barra, 'Extraer texto', self._extraer,
            'Leer el texto de la imagen o de la zona marcada (Ctrl+Intro)',
            principal=True, ancho=112)
        self._boton_extraer.pack(side='right')
        self._boton_extraer_archivo = self._boton(
            barra, 'Extraer a archivo', self._extraer_a_archivo,
            'Leer el texto y guardarlo directamente en un archivo', ancho=126)
        self._boton_extraer_archivo.pack(side='right', padx=8)

    # Va en la misma fila que el título del panel
    def _crear_barra_vista(self, panel):
        barra = ctk.CTkFrame(panel, fg_color='transparent')
        barra.grid(row=0, column=0, sticky='e', padx=16, pady=(10, 6))
        self._boton_zona = self._boton(
            barra, 'Quitar selección', self._visor.quitar_zona,
            'Volver a usar la imagen completa', ancho=116, alto=28)
        self._boton_alejar = self._boton(
            barra, '−', lambda: self._visor.ampliar(1 / self._visor.PASO_ZOOM),
            'Alejar (Ctrl+−)', ancho=30, alto=28)
        self._etiqueta_zoom = ctk.CTkLabel(
            barra, text='', width=44, text_color=tema.TEXTO_SUAVE)
        self._boton_acercar = self._boton(
            barra, '+', lambda: self._visor.ampliar(self._visor.PASO_ZOOM),
            'Acercar (Ctrl++ o rueda del ratón)', ancho=30, alto=28)
        self._boton_ajustar = self._boton(
            barra, '↺', self._visor.ajustar,
            'Restaurar el tamaño: ver la imagen entera (Ctrl+0)', ancho=30, alto=28)
        for control in (self._boton_zona, self._boton_alejar, self._etiqueta_zoom,
                        self._boton_acercar, self._boton_ajustar):
            control.pack(side='left', padx=(6, 0))

    def _crear_panel_texto(self):
        panel = self._panel(1, 'Texto')
        self._texto = ctk.CTkTextbox(
            panel, wrap='word', undo=True, corner_radius=12, border_width=2,
            fg_color=tema.LIENZO, border_color=tema.BORDE, text_color=tema.TEXTO,
            font=ctk.CTkFont(size=14))
        self._texto.grid(row=1, column=0, sticky='nsew', padx=16)
        self._editor = next(h for h in self._texto.winfo_children()
                            if isinstance(h, tk.Text))
        self._colorear_seleccion()
        self._texto.bind('<<Modified>>', self._texto_modificado)
        self._texto.bind('<Button-3>', self._mostrar_menu)
        self._menu = tk.Menu(self, tearoff=0)

        self._menu.bind('<FocusOut>',
                        lambda _e: self.tk.call('tk::MenuUnpost', self._menu))
        for etiqueta, accion in (('Cortar', '<<Cut>>'), ('Copiar', '<<Copy>>'),
                                 ('Pegar', '<<Paste>>'),
                                 ('Seleccionar todo', '<<SelectAll>>')):
            self._menu.add_command(
                label=etiqueta,
                command=lambda a=accion: self._editor.event_generate(a))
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
        marco.grid(row=3, column=0, columnspan=2, sticky='ew', padx=24, pady=(10, 14))
        self._estado = ctk.CTkLabel(marco, text='', anchor='w',
                                    text_color=tema.TEXTO_SUAVE)
        self._estado.pack(side='left', fill='x', expand=True)
        # Tesseract no informa del avance: la barra solo indica actividad
        self._progreso = ctk.CTkProgressBar(
            marco, mode='indeterminate', width=180, progress_color=tema.ACENTO)

    def _panel(self, columna, titulo):
        panel = ctk.CTkFrame(self, fg_color=tema.PANEL, corner_radius=16)
        panel.grid(row=2, column=columna, sticky='nsew',
                   padx=(24, 8) if columna == 0 else (8, 24))
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(panel, text=titulo, text_color=tema.TEXTO,
                     font=ctk.CTkFont(size=16, weight='bold')).grid(
                         row=0, column=0, sticky='w', padx=18, pady=(12, 8))
        return panel

    def _boton(self, master, texto, accion, ayuda, principal=False,
               ancho=120, alto=36):
        if principal:
            colores = dict(fg_color=tema.ACENTO, hover_color=tema.ACENTO_ENCIMA,
                           text_color='#ffffff')
        else:
            colores = dict(fg_color=tema.SECUNDARIO, text_color=tema.TEXTO,
                           hover_color=tema.SECUNDARIO_ENCIMA)
        boton = ctk.CTkButton(master, text=texto, command=accion, width=ancho,
                              height=alto, corner_radius=10,
                              cursor='hand2', **colores)
        TextoEmergente(boton, ayuda)
        return boton

    def _crear_atajos(self):
        self.bind('<Control-o>', lambda _e: self._elegir_archivo())
        self.bind('<Control-s>', lambda _e: self._guardar())
        self.bind('<Control-Return>', lambda _e: self._extraer())
        for tecla in ('plus', 'equal', 'KP_Add'):
            self.bind(f'<Control-{tecla}>',
                      lambda _e: self._visor.ampliar(self._visor.PASO_ZOOM))
        for tecla in ('minus', 'KP_Subtract'):
            self.bind(f'<Control-{tecla}>',
                      lambda _e: self._visor.ampliar(1 / self._visor.PASO_ZOOM))
        self.bind('<Control-Key-0>', lambda _e: self._visor.ajustar())
        # Text ya usa estas teclas: sin 'break' insertaría además un salto
        self._texto.bind('<Control-o>', self._atajo(self._elegir_archivo))
        self._texto.bind('<Control-Return>', self._atajo(self._extraer))
        # En Linux Ctrl+A lleva al principio de la línea
        self._texto.bind('<Control-a>', self._atajo(
            lambda: self._editor.event_generate('<<SelectAll>>')))

    @staticmethod
    def _atajo(accion):
        def manejar(_evento):
            accion()
            return 'break'
        return manejar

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
                     'Arrastra para marcar una zona, rueda para ampliar, '
                     'botón derecho para mover.')
        self._actualizar_controles()

    def _zona_cambiada(self, _zona):
        self._actualizar_controles()

    def _zoom_cambiado(self, escala):
        self._etiqueta_zoom.configure(text=f'{escala * 100:.0f} %')

    # Tkinter solo se toca desde el hilo principal, que recoge el resultado de
    # la cola. al_terminar recibe (resultado, error).
    def _en_segundo_plano(self, mensaje, trabajo, al_terminar):
        respuesta = queue.Queue()

        def ejecutar():
            try:
                respuesta.put((trabajo(), None))
            except Exception as error:
                # Sin respuesta la ventana se quedaría ocupada para siempre
                respuesta.put((None, error))

        def recoger():
            try:
                resultado, error = respuesta.get_nowait()
            except queue.Empty:
                self.after(self.SONDEO_MS, recoger)
                return
            self._ocupado = False
            self._progreso.stop()
            self._progreso.pack_forget()
            al_terminar(resultado, error)
            self._actualizar_controles()

        self._ocupado = True
        self._actualizar_controles()
        self._avisar(mensaje)
        self._progreso.pack(side='right')
        self._progreso.start()
        threading.Thread(target=ejecutar, daemon=True).start()
        self.after(self.SONDEO_MS, recoger)

    # La ruta se pide antes, para no hacer esperar y preguntar después
    def _extraer_a_archivo(self):
        if self._ocupado or self._imagen is None:
            return
        ruta = self._pedir_ruta_guardar()
        if ruta:
            self._extraer(ruta)

    # Con ruta, además de mostrar el texto lo guarda en ese archivo
    def _extraer(self, ruta=None):
        if self._ocupado or self._imagen is None:
            return
        imagen, zona = self._imagen, self._visor.zona
        if zona:
            def trabajo(): return self._img_texto.extraer_parte(imagen, zona)
        else:
            def trabajo(): return self._img_texto.extraer(imagen)
        self._en_segundo_plano('Extrayendo el texto…', trabajo,
                              lambda texto, error: self._fin_extraer(texto, error, ruta))

    def _fin_extraer(self, texto, error, ruta=None):
        if isinstance(error, TesseractNotFoundError):
            self._comprobar_motor()
            self._avisar(conf.AVISO_SIN_TESSERACT, error=True)
        elif isinstance(error, TesseractError):
            self._avisar(f'Error de Tesseract: {error.message}', error=True)
        elif error:
            self._avisar(f'No se ha podido extraer el texto: {error}', error=True)
        else:
            self._texto.delete('1.0', 'end')
            self._texto.insert('1.0', texto)
            if not texto:
                self._avisar('No se ha encontrado texto.'
                             + (' No se ha creado el archivo.' if ruta else ''))
            elif ruta:
                self._escribir(ruta)
            else:
                self._avisar('Texto extraído.')

    # Muestra u oculta la franja según falte algo o no
    def _comprobar_motor(self):
        self._img_texto.reiniciar_idioma()
        falta = self._instalador.comprobar()
        if falta is None:
            self._franja.grid_remove()
            return
        aviso = (conf.AVISO_SIN_TESSERACT if falta == Instalador.FALTA_TESSERACT
                 else conf.AVISO_SIN_ESPANNOL)
        if self._instalador.puede_instalar(falta):
            texto, accion = 'Instalar', self._instalar_motor
        else:
            aviso += '\n' + self._instalador.indicaciones()
            if self._instalador.comando():
                texto, accion = 'Copiar comando', self._copiar_comando
            elif self._instalador.windows:
                texto, accion = 'Abrir descarga', self._abrir_descarga
            else:
                texto = accion = None
        self._franja_texto.configure(text=aviso)
        if accion:
            self._franja_accion.configure(text=texto, command=accion)
            self._franja_accion.pack(side='right', padx=(0, 12))
        else:
            self._franja_accion.pack_forget()
        self._franja.grid()

    def _instalar_motor(self):
        if not self._ocupado:
            self._en_segundo_plano('Instalando… Puede pedirte permiso el sistema.',
                                   self._instalador.instalar, self._fin_instalar)

    def _fin_instalar(self, _resultado, error):
        self._comprobar_motor()
        if error:
            self._avisar(f'{error} {self._instalador.indicaciones()}', error=True)
        else:
            self._avisar('Instalado. Ya puedes extraer texto en español.')

    def _volver_a_comprobar(self):
        self._comprobar_motor()
        self._avisar('Sigue faltando.' if self._franja.winfo_manager()
                     else 'Todo listo.', error=bool(self._franja.winfo_manager()))

    def _copiar_comando(self):
        self.clipboard_clear()
        self.clipboard_append(self._instalador.comando())
        self._avisar('Comando copiado. Pégalo en una terminal y pulsa «Comprobar».')

    def _abrir_descarga(self):
        webbrowser.open(self._instalador.PAGINA_WINDOWS)

    def _contenido(self):
        return self._texto.get('1.0', 'end-1c')

    def _copiar(self):
        self.clipboard_clear()
        self.clipboard_append(self._contenido())
        self._avisar('Texto copiado al portapapeles.')

    def _guardar(self):
        if not self._contenido().strip():
            return
        ruta = self._pedir_ruta_guardar()
        if ruta:
            self._escribir(ruta)

    def _pedir_ruta_guardar(self):
        return filedialog.asksaveasfilename(
            parent=self, title='Guardar el texto', defaultextension='.txt',
            initialdir=os.path.dirname(self._ruta) or conf.DIR_DOCUMENTOS,
            initialfile=self._fichero.marca_temporal() + '_' + conf.NOMBRE_ARCHIVO_TEXTO,
            filetypes=[('Texto', '*.txt'), ('Todos los archivos', '*')])

    def _escribir(self, ruta):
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
        hay_seleccion = bool(self._editor.tag_ranges('sel'))
        for etiqueta in ('Cortar', 'Copiar'):
            self._menu.entryconfigure(
                etiqueta, state='normal' if hay_seleccion else 'disabled')

        self._menu.tk_popup(evento.x_root, evento.y_root)

    def _cambiar_tema(self):
        ctk.set_appearance_mode('dark' if self._interruptor.get() else 'light')
        self._visor.actualizar_tema()
        self._colorear_seleccion()

    def _colorear_seleccion(self):
        color = tema.SELECCION[ctk.get_appearance_mode() == 'Dark']
        self._editor.configure(selectbackground=color, selectforeground='#ffffff',
                               inactiveselectbackground=color)

    def _acerca_de(self):
        AcercaDe(self)

    def _avisar(self, mensaje, error=False):
        self._estado.configure(
            text=mensaje, text_color=tema.ERROR if error else tema.TEXTO_SUAVE)

    def _actualizar_controles(self):
        hay_imagen = self._imagen is not None and not self._ocupado
        hay_texto = bool(self._contenido().strip())
        for boton, activo in (
                (self._boton_abrir, not self._ocupado),
                (self._franja_accion, not self._ocupado),
                (self._boton_comprobar, not self._ocupado),
                (self._boton_extraer, hay_imagen),
                (self._boton_extraer_archivo, hay_imagen),
                (self._boton_alejar, self._imagen is not None),
                (self._boton_ajustar, self._imagen is not None),
                (self._boton_acercar, self._imagen is not None),
                (self._boton_zona, hay_imagen and self._visor.zona is not None),
                (self._boton_copiar, hay_texto),
                (self._boton_guardar, hay_texto)):
            boton.configure(state='normal' if activo else 'disabled')
            boton.configure(cursor='hand2' if activo else 'arrow')
        # El texto desactivado no se lee sobre el color de acento
        self._boton_extraer.configure(
            fg_color=tema.ACENTO if hay_imagen else tema.SECUNDARIO)
