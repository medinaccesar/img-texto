from PIL import Image, ImageOps
import pytesseract


class ImgTexto():

    # Por orden de preferencia; se usan los que tenga instalados Tesseract
    IDIOMAS = ('spa', 'eng')

    def __init__(self):
        self._idioma = None

    # Abre la imagen ya cargada en memoria y con la orientación correcta
    def abrir(self, ruta):
        with Image.open(ruta) as imagen:
            return ImageOps.exif_transpose(imagen)

    def extraer(self, imagen):
        if not self.es_imagen(imagen):
            # Se trata de una ruta a la imagen, se abre
            imagen = self.abrir(imagen)
        texto = pytesseract.image_to_string(imagen, lang=self.obtener_idioma())
        return self.limpiar_texto(texto)

    # El recorte es (izquierda, arriba, derecha, abajo) en píxeles de la imagen
    def extraer_parte(self, imagen, recorte):
        if not self.es_imagen(imagen):
            imagen = self.abrir(imagen)
        return self.extraer(imagen.crop(recorte))

    # Si no está ninguno de los preferidos, decide Tesseract
    def obtener_idioma(self):
        if self._idioma is None:
            instalados = pytesseract.get_languages()
            self._idioma = '+'.join(i for i in self.IDIOMAS if i in instalados)
        return self._idioma or None

    # Tras instalar un idioma hay que volver a mirar cuáles hay
    def reiniciar_idioma(self):
        self._idioma = None

    def es_imagen(self, obj):
        return isinstance(obj, Image.Image)

    # Tesseract separa las páginas con un salto de página
    def limpiar_texto(self, texto):
        return texto.replace('\f', '').strip()
