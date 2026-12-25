"""
Utilidades de imágenes, idioma y textos.
"""
import logging
import os
import tempfile
from io import BytesIO

from django.utils.translation import get_language
from PIL import Image as PilImage, ImageCms, ImageOps

logger = logging.getLogger(__name__)


# ============================================================
# IDIOMA
# ============================================================

def es_espanol():
    return (get_language() or 'en').startswith('es')


def traducir(obj, campo, idioma=None):
    """
    Devuelve obj.campo (inglés) u obj.campo_es (español) según el idioma activo.
    Si falta uno de los dos textos, usa el otro para no dejar huecos.
    """
    if obj is None:
        return ''
    ingles = getattr(obj, campo, '') or ''
    espanol = getattr(obj, f'{campo}_es', '') or ''
    usar_es = idioma == 'es' if idioma else es_espanol()
    return (espanol or ingles) if usar_es else (ingles or espanol)


# ============================================================
# IMÁGENES
# ============================================================

def _a_srgb(img):
    """Convierte el perfil de color (iPhone usa Display P3) a sRGB para que no cambien los tonos."""
    icc = img.info.get('icc_profile')
    if not icc or img.mode not in ('RGB', 'RGBA'):
        return img
    try:
        origen = ImageCms.ImageCmsProfile(BytesIO(icc))
        return ImageCms.profileToProfile(img, origen, ImageCms.createProfile('sRGB'), outputMode=img.mode)
    except (ImageCms.PyCMSError, OSError, ValueError):
        return img


def _guardar_webp(img, destino, quality):
    """Escribe primero en un temporal: si algo falla a la mitad, el archivo bueno queda intacto."""
    carpeta = os.path.dirname(destino)
    fd, temporal = tempfile.mkstemp(suffix='.webp', dir=carpeta)
    os.close(fd)
    try:
        img.save(temporal, 'WEBP', quality=quality, method=6)   # sin EXIF: tampoco se publica el GPS
        os.chmod(temporal, 0o644)
        os.replace(temporal, destino)
    except Exception:
        if os.path.exists(temporal):
            os.remove(temporal)
        raise


def optimize_image(field, max_width=1920, max_height=2400, quality=82):
    """
    Convierte cualquier ImageField a WebP optimizado.

    Retorna (nuevo_nombre, nombre_original). Si no cambió el nombre, nuevo_nombre es None.
    NO borra el original: eso lo hace signals.py cuando la base de datos ya guardó el cambio.

    Mejoras sobre la versión anterior:
    - Limita también el ALTO (antes una foto vertical de celular quedaba de 1200 x 2600).
    - Conserva los colores de fotos de iPhone (perfil P3 -> sRGB) y acepta HEIC.
    - Guarda en un archivo temporal, así un error nunca deja una imagen rota.
    - No toca GIF/WebP animados.
    - Quita los datos EXIF (ubicación GPS de quien tomó la foto).
    """
    if not field or not field.name:
        return None, None

    original = field.name
    try:
        path = field.path
    except NotImplementedError:      # storages remotos (S3, etc.)
        return None, original
    if not os.path.isfile(path):
        return None, original

    ya_es_webp = path.lower().endswith('.webp')

    try:
        with PilImage.open(path) as src:
            if getattr(src, 'is_animated', False) and src.format in ('GIF', 'WEBP', 'PNG'):
                return None, original
            rotada = src.getexif().get(0x0112, 1) != 1
            img = ImageOps.exif_transpose(src)
            alpha = img.mode in ('RGBA', 'LA') or 'transparency' in img.info
            icc = img.info.get('icc_profile')
            if img.mode == 'CMYK':
                icc = None
            img = img.convert('RGBA' if alpha else 'RGB')
            if icc:
                img.info['icc_profile'] = icc
            img = _a_srgb(img)

        redimensionada = img.width > max_width or img.height > max_height
        if redimensionada:
            img.thumbnail((max_width, max_height), PilImage.Resampling.LANCZOS)
        img.info.clear()

        if ya_es_webp:
            if redimensionada or rotada:
                _guardar_webp(img, path, quality)
            return None, original

        # Evita sobrescribir otro archivo (foto.jpg y foto.png -> foto.webp)
        rel_base = os.path.splitext(original)[0]
        abs_base = os.path.splitext(path)[0]
        sufijo, n = '', 0
        while os.path.exists(f'{abs_base}{sufijo}.webp'):
            n += 1
            sufijo = f'_{n}'

        _guardar_webp(img, f'{abs_base}{sufijo}.webp', quality)
        nuevo = f'{rel_base}{sufijo}.webp'
        field.name = nuevo           # mantiene la instancia en memoria sincronizada
        return nuevo, original

    except Exception:
        logger.exception('optimize_image: no se pudo procesar %s', original)
        return None, original


# ============================================================
# CONTRASTE (WCAG) para avisar en el admin
# ============================================================

def contraste(hex1, hex2):
    def luminancia(h):
        h = h.lstrip('#')
        canales = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    a, b = sorted((luminancia(hex1), luminancia(hex2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


# ============================================================
# GRID SIN HUECOS
# ============================================================

def acomodar_galeria(imagenes):
    """
    Asigna a cada foto cuántas columnas ocupa para que NUNCA queden huecos,
    sin importar cuántas fotos haya. Escritorio: 6 columnas. Celular: 2 columnas.
    """
    imagenes = list(imagenes)
    total = len(imagenes)

    escritorio, patron, i = [], [[4, 2], [2, 2, 2], [2, 4], [2, 2, 2]], 0
    restantes = total
    while restantes:
        fila = patron[i % len(patron)]
        if restantes == 1:
            fila = [6]
        elif restantes == 2:
            fila = [3, 3]
        elif restantes == 3:
            fila = [2, 2, 2]
        elif restantes == 4:
            fila = [4, 2]
        elif len(fila) > restantes:
            fila = [2, 2, 2]
        escritorio += fila
        restantes -= len(fila)
        i += 1

    celular = []
    while len(celular) < total:
        faltan = total - len(celular)
        celular += [2] if faltan == 1 or len(celular) % 3 == 0 else [1, 1]

    for img, d, m in zip(imagenes, escritorio, celular):
        img.col_d, img.col_m = d, m
    return imagenes
