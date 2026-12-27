import os

class Configuracion:

    __slots__ = ()
    NOMBRE_AP = 'img-texto'
    DESCRIPCION_AP = ' Extractor simple del texto de una imagen'
    VERSION = '2.0.0'
    CREDITOS = 'César Medina'
    
   
    
    # Directorio de la aplicación
    DIR_APP = os.path.dirname(os.path.abspath(__file__))  
    DIR_DOCUMENTOS = os.path.expanduser("~") 
    DIR_IMA = 'rec'+os.path.sep  
    DIR_SALIDA = 'salida'+os.path.sep  
    DIR_TXT = DIR_IMA
    NOMBRE_ARCHIVO_TEXTO = 'salida.txt'   
    AVISO_SIN_TESSERACT = 'Falta Tesseract, el motor que lee el texto.'
    AVISO_SIN_ESPANNOL = 'Falta el idioma español de Tesseract: fallarán tildes y eñes.'
    
    # PID
    PID_FILE =  DIR_APP+os.path.sep+'pid.pid'
   
   
   
  
   
    
    
