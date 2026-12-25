import json
import logging

from django import template
from django.utils.dateformat import format as formato_fecha
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from ..models import OpeningHour
from ..utils import es_espanol, traducir

register = template.Library()
logger = logging.getLogger(__name__)


@register.simple_tag
def tr(ingles, espanol):
    """{% tr "Book a table" "Reservar mesa" %}: los dos idiomas a la vista, sin archivos .po."""
    return espanol if es_espanol() else ingles


@register.filter
def campo(obj, nombre):
    """{{ evento|campo:"title" }} devuelve title o title_es según el idioma."""
    return traducir(obj, nombre)


@register.filter
def hora(valor):
    if not valor:
        return ''
    if valor.hour == 23 and valor.minute == 59:
        return '12:00 AM'
    return f'{valor.hour % 12 or 12}:{valor.minute:02d} {"PM" if valor.hour >= 12 else "AM"}'


@register.filter
def dia(horario):
    return horario.get_dia_display() if es_espanol() else OpeningHour.DIAS_EN[horario.dia]


@register.filter
def fecha_corta(valor):
    """Dec 31 / 31 dic"""
    if not valor:
        return ''
    return formato_fecha(valor, 'j M' if es_espanol() else 'M j').lower() if es_espanol() else formato_fecha(valor, 'M j')


@register.filter
def fecha_larga(valor):
    if not valor:
        return ''
    texto = formato_fecha(valor, r'l j \d\e F \d\e Y' if es_espanol() else 'l, F j, Y')
    return texto[:1].upper() + texto[1:]


@register.filter
def pesos(valor):
    if valor is None:
        return ''
    return f'${valor:,.0f}' if valor == valor.to_integral_value() else f'${valor:,.2f}'


@register.simple_tag
def jsonld(datos):
    if not datos:
        return ''
    texto = json.dumps(datos, ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    return mark_safe(f'<script type="application/ld+json">{texto}</script>')


def _versiones(imagen, proporcion, anchos):
    """Miniaturas WebP con sorl. proporcion '4:5' recorta; None conserva la forma original."""
    from sorl.thumbnail import get_thumbnail
    lista = []
    for w in anchos:
        if proporcion:
            a, b = (int(n) for n in proporcion.split(':'))
            im = get_thumbnail(imagen, f'{w}x{round(w * b / a)}', crop='center')
        else:
            im = get_thumbnail(imagen, str(w))
        if not lista or im.width > lista[-1].width:      # nunca agranda fotos chicas
            lista.append(im)
    return lista


@register.simple_tag
def foto(imagen, proporcion='', sizes='100vw', alt='', anchos='480,800,1200', prioridad=False, clase=''):
    """
    {% foto espacio.image "9:19" sizes="(max-width: 700px) 50vw, 25vw" alt="..." %}
    <img> con srcset, width/height y lazy. Con prioridad=True es la imagen principal (LCP).
    """
    if not imagen:
        return ''
    extra = mark_safe('fetchpriority="high"') if prioridad else mark_safe('loading="lazy" decoding="async"')
    clase_html = format_html(' class="{}"', clase) if clase else ''
    try:
        vs = _versiones(imagen, proporcion, [int(a) for a in str(anchos).split(',')])
        mayor = vs[-1]
        srcset = ', '.join(f'{v.url} {v.width}w' for v in vs)
        return format_html('<img{} src="{}" srcset="{}" sizes="{}" width="{}" height="{}" alt="{}" {}>',
                           clase_html, mayor.url, srcset, sizes, mayor.width, mayor.height, alt, extra)
    except Exception:
        logger.exception('Miniatura de %s', imagen)
        return format_html('<img{} src="{}" alt="{}" {}>', clase_html, imagen.url, alt, extra)


@register.simple_tag
def precarga(imagen, proporcion='', sizes='100vw', anchos='640,1024,1600,2200'):
    """<link rel="preload"> de la imagen principal, con las mismas medidas que {% foto %}."""
    if not imagen:
        return ''
    try:
        vs = _versiones(imagen, proporcion, [int(a) for a in str(anchos).split(',')])
        return format_html('<link rel="preload" as="image" imagesrcset="{}" imagesizes="{}" fetchpriority="high">',
                           ', '.join(f'{v.url} {v.width}w' for v in vs), sizes)
    except Exception:
        return ''


@register.simple_tag
def imagen_og(sitio, imagen=None):
    """JPG 1200x630 para WhatsApp y Facebook."""
    origen = imagen or sitio.og_image or sitio.hero_poster
    if not origen:
        return ''
    try:
        from django.conf import settings
        from sorl.thumbnail import get_thumbnail
        url = get_thumbnail(origen, '1200x630', crop='center', format='JPEG', quality=82).url
        return url if url.startswith('http') else settings.SITE_URL + url
    except Exception:
        return ''
