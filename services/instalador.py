import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request

import pytesseract


class ErrorInstalacion(Exception):
    pass


class Instalador():
    """Comprueba si están Tesseract y el español, y ayuda a instalarlos."""

    FALTA_TESSERACT = 'tesseract'
    FALTA_ESPANNOL = 'espannol'

    PAGINA_WINDOWS = 'https://github.com/UB-Mannheim/tesseract/wiki'
    PAQUETE_WINGET = 'tesseract-ocr.tesseract'

    URL_IDIOMA = 'https://github.com/tesseract-ocr/tessdata_fast/raw/4.1.0/{}.traineddata'
    HUELLAS = {
        'spa': '6f2e04d02774a18f01bed44b1111f2cd7f3ba7ac9dc4373cd3f898a40ea6b464',
        'eng': '7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2',
    }

    COMANDOS_LINUX = (
        ('apt-get', 'sudo apt-get install tesseract-ocr tesseract-ocr-spa'),
        ('dnf', 'sudo dnf install tesseract tesseract-langpack-spa'),
        ('pacman', 'sudo pacman -S tesseract tesseract-data-spa tesseract-data-eng'),
        ('zypper', 'sudo zypper install tesseract-ocr tesseract-ocr-traineddata-spanish'),
    )

    def __init__(self):
        self.windows = sys.platform == 'win32'
        self.mac = sys.platform == 'darwin'

    # Devuelve lo que falta, o None si está todo
    def comprobar(self):
        ejecutable = self._buscar_tesseract()
        if ejecutable is None:
            return self.FALTA_TESSERACT
        pytesseract.pytesseract.tesseract_cmd = ejecutable
        if self._hay_espannol():
            return None
        # Puede estar en la carpeta del usuario, de una descarga anterior
        if self._idiomas_descargados():
            os.environ['TESSDATA_PREFIX'] = self._dir_idiomas()
            if self._hay_espannol():
                return None
        return self.FALTA_ESPANNOL

    # Si no, solo se puede indicar cómo hacerlo
    def puede_instalar(self, falta):
        if self.windows:
            return falta == self.FALTA_ESPANNOL or shutil.which('winget') is not None
        return (not self.mac and shutil.which('apt-get') is not None
                and shutil.which('pkexec') is not None)

    # Comando para instalarlo a mano, o None si no se conoce
    def comando(self):
        if self.windows:
            return None
        if self.mac:
            return 'brew install tesseract tesseract-lang'
        for gestor, comando in self.COMANDOS_LINUX:
            if shutil.which(gestor):
                return comando
        return None

    def indicaciones(self):
        comando = self.comando()
        if comando:
            return 'Se instala con: ' + comando
        if self.windows:
            return 'Se descarga de ' + self.PAGINA_WINDOWS + ' (marca el idioma español)'
        return 'Instala Tesseract y su idioma español con el gestor de paquetes de tu sistema'

    # Tarda: hay que llamarlo fuera del hilo de la interfaz
    def instalar(self):
        if self.windows:
            self._instalar_windows()
        else:
            self._instalar_apt()
        if self.comprobar() is not None:
            raise ErrorInstalacion('La instalación no se ha completado.')

    def _instalar_apt(self):
        # pkexec pide la contraseña en la ventana del propio sistema
        proceso = subprocess.run(
            ['pkexec', 'apt-get', 'install', '-y', '-o', 'DPkg::Lock::Timeout=60',
             'tesseract-ocr', 'tesseract-ocr-spa'],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            text=True, errors='replace')
        if proceso.returncode in (126, 127):
            raise ErrorInstalacion('Instalación cancelada o sin autorización.')
        if proceso.returncode:
            lineas = proceso.stderr.strip().splitlines()
            raise ErrorInstalacion('No se ha podido instalar. '
                                   + (lineas[-1] if lineas else ''))

    def _instalar_windows(self):
        if self._buscar_tesseract() is None:
            # En su propia consola, para que se vea el avance de la descarga
            subprocess.run(
                ['winget', 'install', '--id', self.PAQUETE_WINGET, '--exact',
                 '--source', 'winget', '--accept-package-agreements',
                 '--accept-source-agreements'],
                creationflags=subprocess.CREATE_NEW_CONSOLE)
            if self._buscar_tesseract() is None:
                raise ErrorInstalacion('Tesseract no se ha instalado.')
        if self.comprobar() == self.FALTA_ESPANNOL:
            self.descargar_idiomas()

    # Tesseract solo mira en una carpeta, por eso se baja también el inglés
    def descargar_idiomas(self):
        destino = self._dir_idiomas()
        os.makedirs(destino, exist_ok=True)
        for idioma, huella in self.HUELLAS.items():
            try:
                with urllib.request.urlopen(
                        self.URL_IDIOMA.format(idioma), timeout=60) as respuesta:
                    datos = respuesta.read()
            except OSError as error:
                raise ErrorInstalacion(
                    'No se ha podido descargar el idioma. ¿Hay conexión?') from error
            if hashlib.sha256(datos).hexdigest() != huella:
                raise ErrorInstalacion('La descarga del idioma ha llegado dañada.')
            ruta = self._ruta_idioma(idioma)
            with open(ruta + '.parcial', 'wb') as archivo:
                archivo.write(datos)
            os.replace(ruta + '.parcial', ruta)

    # Ni Windows ni las aplicaciones de macOS suelen tenerlo en el PATH
    def _buscar_tesseract(self):
        encontrado = shutil.which('tesseract')
        if encontrado:
            return encontrado
        if self.windows:
            carpetas = [os.path.join(os.environ[v], *resto) for v, resto in (
                ('ProgramFiles', ('Tesseract-OCR',)),
                ('ProgramFiles(x86)', ('Tesseract-OCR',)),
                ('LOCALAPPDATA', ('Programs', 'Tesseract-OCR'))) if v in os.environ]
            rutas = [os.path.join(c, 'tesseract.exe') for c in carpetas]
        elif self.mac:
            rutas = ['/opt/homebrew/bin/tesseract', '/usr/local/bin/tesseract']
        else:
            rutas = []
        return next((r for r in rutas if os.path.isfile(r)), None)

    def _hay_espannol(self):
        return 'spa' in pytesseract.get_languages()

    def _dir_idiomas(self):
        base = (os.environ.get('LOCALAPPDATA') if self.windows else None) \
            or os.path.join(os.path.expanduser('~'), '.local', 'share')
        return os.path.join(base, 'img-texto', 'tessdata')

    def _ruta_idioma(self, idioma):
        return os.path.join(self._dir_idiomas(), idioma + '.traineddata')

    def _idiomas_descargados(self):
        return all(os.path.isfile(self._ruta_idioma(i)) for i in self.HUELLAS)
