from django.conf import settings
from django.urls import translate_url

from .forms import ContactForm, SubscribeForm, recaptcha_activo
from .models import Section, SiteSettings
from .utils import es_espanol


def sitio(request):
    """Datos disponibles en todas las páginas públicas."""
    if request.path.startswith('/admin/'):
        return {}
    config = SiteSettings.load()
    secciones = {s.clave: s for s in Section.objects.filter(visible=True).prefetch_related('imagenes')}
    es = es_espanol()
    url_en, url_es = translate_url(request.path, 'en'), translate_url(request.path, 'es')
    return {
        'sitio': config,
        's': secciones,
        'es': es,
        'site_url': settings.SITE_URL,
        'canonical': settings.SITE_URL + request.path,
        'url_en': url_en,
        'url_es': url_es,
        'tiene_otro_idioma': url_en != url_es,
        'static_version': settings.STATIC_VERSION,
        'recaptcha_site_key': settings.RECAPTCHA_PUBLIC_KEY if recaptcha_activo() else '',
        'es_post': request.method == 'POST',
    }


def contact_form(request):
    """
    Formularios disponibles en cualquier página. Para mostrar el de contacto en otra template:
    {% include "auraApp/partials/_contact_form.html" %}
    Si la view manda su propio contact_form (con errores), ese tiene prioridad.
    """
    if request.path.startswith('/admin/'):
        return {}
    return {
        'contact_form': ContactForm(initial={'motivo': 'reservation', 'personas': 2}),
        'subscribe_form': SubscribeForm(),
    }
