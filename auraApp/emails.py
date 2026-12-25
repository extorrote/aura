"""Todos los correos del sitio."""
import logging

from django.conf import settings
from django.core.mail import EmailMessage, EmailMultiAlternatives
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.formats import date_format

from .models import SiteSettings
from .utils import traducir

logger = logging.getLogger(__name__)


def url_completa(path):
    return path if path.startswith('http') else f'{settings.SITE_URL}{path}'


def _base(idioma):
    return {'sitio': SiteSettings.load(), 'site_url': settings.SITE_URL, 'es': idioma == 'es',
            'year': timezone.localdate().year}


def fecha_evento(evento, idioma):
    if not evento.date:
        return ''
    with translation.override(idioma):
        formato = r'l j \d\e F' if idioma == 'es' else 'l, F j'
        texto = date_format(evento.date, formato)
    return texto[:1].upper() + texto[1:]


def _imagen_correo(evento):
    """JPG de 1000 px: Outlook de escritorio no muestra WebP."""
    if not evento.image:
        return ''
    try:
        from sorl.thumbnail import get_thumbnail
        return url_completa(get_thumbnail(evento.image, '1000', format='JPEG', quality=80).url)
    except Exception:
        logger.exception('Miniatura para correo')
        return url_completa(evento.image.url)


def correo_evento(evento, suscriptor, tipo, conexion=None):
    """tipo: 'anuncio' o 'recordatorio'."""
    es = suscriptor.idioma == 'es'
    idioma = 'es' if es else 'en'
    titulo = traducir(evento, 'title', idioma) or ('Nuevo evento' if es else 'New event')
    fecha = fecha_evento(evento, idioma)
    with translation.override(idioma):
        url_evento = url_completa(evento.get_absolute_url())
        url_baja = url_completa(reverse('unsubscribe', args=[suscriptor.token]))

    if tipo == 'anuncio':
        asunto = f'Nuevo en Aura: {titulo}' if es else f'New at Aura: {titulo}'
        plantilla = 'emails/event_announcement_email.html'
    else:
        dias = (evento.date - timezone.localdate()).days
        cuando = ({1: 'mañana', 2: 'en 2 días'} if es else {1: 'tomorrow', 2: 'in 2 days'}).get(dias, 'hoy' if es else 'today')
        asunto = f'{titulo} es {cuando}' if es else f'{titulo} is {cuando}'
        plantilla = 'emails/event_reminder_email.html'

    contexto = _base(idioma) | {
        'nombre': suscriptor.nombre, 'evento': evento, 'titulo': titulo, 'fecha': fecha,
        'descripcion': traducir(evento, 'description', idioma), 'notas': traducir(evento, 'special_notes', idioma),
        'imagen': _imagen_correo(evento), 'url_evento': url_evento, 'url_baja': url_baja, 'asunto': asunto,
    }
    texto = '\n'.join(filter(None, [asunto, fecha, evento.time, evento.lineup, '', url_evento, '',
                                    ('Cancelar suscripción: ' if es else 'Unsubscribe: ') + url_baja]))
    correo = EmailMultiAlternatives(asunto, texto, settings.DEFAULT_FROM_EMAIL, [suscriptor.email], connection=conexion,
                                    headers={'List-Unsubscribe': f'<{url_baja}>'})
    correo.attach_alternative(render_to_string(plantilla, contexto), 'text/html')
    return correo


def enviar_bienvenida(suscriptor):
    es = suscriptor.idioma == 'es'
    with translation.override(suscriptor.idioma):
        url_baja = url_completa(reverse('unsubscribe', args=[suscriptor.token]))
        url_eventos = url_completa(reverse('events'))
    asunto = 'Ya estás en la lista de Aura Beach Club' if es else "You're on the Aura Beach Club list"
    contexto = _base(suscriptor.idioma) | {'nombre': suscriptor.nombre, 'url_baja': url_baja,
                                           'url_evento': url_eventos, 'asunto': asunto}
    correo = EmailMultiAlternatives(asunto, f'{asunto}\n\n{url_eventos}\n\n{url_baja}', settings.DEFAULT_FROM_EMAIL,
                                    [suscriptor.email], headers={'List-Unsubscribe': f'<{url_baja}>'})
    correo.attach_alternative(render_to_string('emails/welcome_email.html', contexto), 'text/html')
    return _enviar(correo)


def notificar_mensaje(mensaje):
    """Aviso al equipo. Reservaciones y grupos van a booking; lo demás al correo general."""
    sitio = SiteSettings.load()
    destino = sitio.email if mensaje.motivo == 'general' else sitio.email_reservas
    lineas = [
        f'Motivo: {mensaje.get_motivo_display()}', f'Nombre: {mensaje.nombre}', f'Correo: {mensaje.email}',
        f'Teléfono: {mensaje.telefono or "-"}',
        f'Fecha: {mensaje.fecha:%d/%m/%Y}' if mensaje.fecha else 'Fecha: -',
        f'Hora: {mensaje.hora:%H:%M}' if mensaje.hora else 'Hora: -',
        f'Personas: {mensaje.personas or "-"}', f'Idioma: {"español" if mensaje.idioma == "es" else "inglés"}',
        '', mensaje.mensaje or '(sin mensaje)', '',
        #f'Ver en el panel: {settings.SITE_URL}/admin/auraApp/contactmessage/{mensaje.pk}/change/',
    ]
    nombre = ' '.join(mensaje.nombre.split())
    return _enviar(EmailMessage(f'[{mensaje.get_motivo_display()}] {nombre}', '\n'.join(lineas),
                                settings.DEFAULT_FROM_EMAIL, [destino], reply_to=[mensaje.email]))


def confirmar_compra(compra):
    """Confirmación al comprador y aviso al equipo."""
    es = compra.idioma == 'es'
    idioma = 'es' if es else 'en'
    titulo = traducir(compra.event, 'title', idioma)
    asunto = f'Tus boletos para {titulo}' if es else f'Your tickets for {titulo}'
    with translation.override(idioma):
        url_evento = url_completa(compra.event.get_absolute_url())
    contexto = _base(idioma) | {'compra': compra, 'evento': compra.event, 'titulo': titulo, 'asunto': asunto,
                                'fecha': fecha_evento(compra.event, idioma), 'url_evento': url_evento}
    correo = EmailMultiAlternatives(asunto, f'{asunto}\nFolio: {compra.folio}\n{url_evento}',
                                    settings.DEFAULT_FROM_EMAIL, [compra.email])
    correo.attach_alternative(render_to_string('emails/ticket_confirmation_email.html', contexto), 'text/html')
    ok = _enviar(correo)
    sitio = contexto['sitio']
    _enviar(EmailMessage(
        f'Venta: {compra.cantidad} boleto(s) para {titulo}',
        f'Folio: {compra.folio}\nNombre: {compra.nombre}\nCorreo: {compra.email}\nTeléfono: {compra.telefono or "-"}\n'
        f'Boletos: {compra.cantidad}\nTotal: ${compra.monto_total} MXN',
        settings.DEFAULT_FROM_EMAIL, [sitio.email_reservas], reply_to=[compra.email]))
    return ok


def _enviar(correo):
    try:
        correo.send()
        return True
    except Exception:
        logger.exception('No se pudo enviar el correo "%s"', correo.subject)
        return False
