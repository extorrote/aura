"""
Signals de Aura Beach Club.

IMÁGENES: funciona solo para TODOS los modelos de la app que tengan un ImageField o FileField,
incluidos los que agregues después. No hay que copiar 3 funciones por cada modelo nuevo.

- Al subir una imagen: se convierte a WebP optimizado.
- Al reemplazarla, vaciarla o borrar el registro: se borran el archivo viejo y sus miniaturas de sorl.
- El borrado ocurre DESPUÉS de que la base guardó el cambio (transaction.on_commit): si algo falla
  y la base se revierte, el archivo sigue ahí.
- Si otro registro usa el mismo archivo, no se borra.
"""
import logging

from django.apps import apps
from django.db import models, transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import Event, Subscriber
from .utils import optimize_image

logger = logging.getLogger(__name__)

# Tamaño máximo por campo: 'Modelo.campo': (ancho, alto, calidad)
TAMANO_NORMAL = (1920, 2400, 82)
TAMANOS = {
    'SiteSettings.logo': (800, 800, 90),
    'SiteSettings.og_image': (1200, 1200, 85),
    'SiteSettings.hero_poster': (2400, 1600, 80),
    'SiteSettings.video_2_poster': (2400, 1600, 80),
    'Section.image': (2400, 1800, 80),
    'MenuItem.image': (1200, 1200, 82),
}


def _campos_archivo(modelo):
    # ImageField hereda de FileField, así que esto incluye fotos, videos y PDF
    return [f for f in modelo._meta.concrete_fields if isinstance(f, models.FileField)]


# ============================================================
# BORRADO SEGURO
# ============================================================

def _en_uso(modelo, campo, nombre):
    return modelo._base_manager.filter(**{campo.name: nombre}).exists()


def _borrar_archivo(modelo, campo, nombre):
    if not nombre or _en_uso(modelo, campo, nombre):
        return
    try:
        if isinstance(campo, models.ImageField):
            from sorl.thumbnail import delete as borrar_miniaturas
            borrar_miniaturas(nombre, delete_file=False)
        campo.storage.delete(nombre)
    except Exception:
        # Un archivo que no se pudo borrar nunca debe romper el panel de admin
        logger.exception('No se pudo borrar %s', nombre)


def _borrar_al_confirmar(modelo, campo, nombre):
    transaction.on_commit(lambda: _borrar_archivo(modelo, campo, nombre))


# ============================================================
# SIGNALS GENÉRICOS DE ARCHIVOS
# ============================================================

def recordar_archivos(sender, instance, raw=False, **kwargs):
    """pre_save: anota qué archivos había antes de guardar."""
    instance._archivos_antes = {}
    if raw or not instance.pk:
        return
    nombres = [f.name for f in _campos_archivo(sender)]
    instance._archivos_antes = sender._base_manager.filter(pk=instance.pk).values(*nombres).first() or {}


def procesar_archivos(sender, instance, raw=False, **kwargs):
    """post_save: optimiza lo nuevo y borra lo que se reemplazó."""
    if raw:            # loaddata
        return
    antes = getattr(instance, '_archivos_antes', {})
    for campo in _campos_archivo(sender):
        archivo = getattr(instance, campo.name)
        viejo = antes.get(campo.name) or ''
        actual = archivo.name if archivo else ''
        if actual == viejo:
            continue   # el archivo no cambió: no se vuelve a comprimir en cada guardado

        if actual and isinstance(campo, models.ImageField):
            ancho, alto, calidad = TAMANOS.get(f'{sender.__name__}.{campo.name}', TAMANO_NORMAL)
            nuevo, original = optimize_image(archivo, ancho, alto, calidad)
            if nuevo:
                sender._base_manager.filter(pk=instance.pk).update(**{campo.name: nuevo})
                _borrar_al_confirmar(sender, campo, original)
        if viejo:
            _borrar_al_confirmar(sender, campo, viejo)
    instance._archivos_antes = {}


def borrar_archivos(sender, instance, **kwargs):
    """post_delete: también funciona al borrar varios registros a la vez desde el admin."""
    for campo in _campos_archivo(sender):
        archivo = getattr(instance, campo.name)
        if archivo:
            _borrar_al_confirmar(sender, campo, archivo.name)


def conectar_signals():
    """Se llama desde apps.py. Conecta los tres signals a cada modelo que tenga archivos."""
    for modelo in apps.get_app_config('auraApp').get_models():
        if _campos_archivo(modelo):
            uid = f'aura_archivos_{modelo.__name__}'
            pre_save.connect(recordar_archivos, sender=modelo, dispatch_uid=f'{uid}_pre')
            post_save.connect(procesar_archivos, sender=modelo, dispatch_uid=f'{uid}_post')
            post_delete.connect(borrar_archivos, sender=modelo, dispatch_uid=f'{uid}_delete')


# ============================================================
# EVENTOS: poner en cola el anuncio
# ============================================================

@receiver(post_save, sender=Event, dispatch_uid='aura_evento_anuncio')
def poner_anuncio_en_cola(sender, instance, raw=False, **kwargs):
    """
    Solo marca el evento; el envío lo hace "send_pending_all" en la tarea programada.
    También funciona si el evento se creó como borrador y se publicó después.
    """
    if raw or instance.anuncio_en_cola or instance.anuncio_enviado:
        return
    if instance.publicado and instance.avisar_suscriptores and not instance.es_pasado:
        Event.objects.filter(pk=instance.pk).update(anuncio_en_cola=True)
        instance.anuncio_en_cola = True


# ============================================================
# SUSCRIPTORES: bienvenida
# ============================================================

@receiver(post_save, sender=Subscriber, dispatch_uid='aura_bienvenida')
def bienvenida_suscriptor(sender, instance, created, raw=False, **kwargs):
    if raw or not created or not instance.activo or getattr(instance, '_sin_bienvenida', False):
        return
    from .emails import enviar_bienvenida
    transaction.on_commit(lambda: enviar_bienvenida(instance))
