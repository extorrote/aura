import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.staticfiles import finders
from django.db.models import Prefetch
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import schema, services
from .emails import notificar_mensaje, url_completa
from .forms import ContactForm, SubscribeForm, TicketForm
from .models import (
    FAQ, ContactMessage, Event, EventTicketPurchase, GalleryImage, MenuCategory, MenuItem, OpeningHour, SiteSettings,
    Space, Subscriber,
)
from .utils import acomodar_galeria, es_espanol, traducir

logger = logging.getLogger(__name__)


def _(en, es):
    return es if es_espanol() else en


def _idioma():
    return 'es' if es_espanol() else 'en'


def _regresar(request, respaldo, ancla):
    """Vuelve a la página donde estaba el formulario, solo si es de este sitio."""
    destino = request.POST.get('next', '')
    if not url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        destino = reverse(respaldo)
    return HttpResponseRedirect(f'{destino.split("#")[0]}#{ancla}')


def _negocio():
    sitio = SiteSettings.load()
    horarios = list(OpeningHour.objects.all())
    return sitio, horarios, [schema.sitio_web(sitio), schema.negocio(sitio, horarios)]


def _url(nombre, *args):
    return url_completa(reverse(nombre, args=args))


# ============================================================
# PÁGINAS
# ============================================================
def home(request):
    sitio, horarios, base = _negocio()
    faqs = list(FAQ.objects.filter(activo=True))
    proximos = list(Event.objects.proximos()[:8])
    return render(request, 'auraApp/home.html', {
        'horarios': horarios,
        'eventos': proximos,
        'espacios': Space.objects.filter(activo=True)[:4],
        'galeria': acomodar_galeria(GalleryImage.objects.filter(activo=True, en_inicio=True)[:12]),
        'destacados': MenuItem.objects.filter(activo=True, destacado=True, categoria__activo=True)[:6],
        'faqs': faqs,
        'jsonld': schema.grafo(*base, schema.pagina('WebPage', _url('home'), sitio.nombre),
                               *[schema.evento(e, sitio) for e in proximos if e.indexable],
                               schema.preguntas(faqs) if faqs else None),
    })


def about(request):
    sitio, horarios, base = _negocio()
    nombre = _('About us', 'Nosotros')
    return render(request, 'auraApp/about.html', {
        'horarios': horarios,
        'espacios': Space.objects.filter(activo=True),
        'jsonld': schema.grafo(*base, schema.pagina('AboutPage', _url('about'), nombre),
                               schema.migas((nombre, _url('about')))),
    })


def _pdfs(sitio):
    """
    Botones de PDF en el idioma de la página. Orden: archivo subido en el admin y, si no hay,
    static/menus/menu_en.pdf, drinks_en.pdf, menu_es.pdf y drinks_es.pdf.
    Si falta el PDF en inglés se ofrece el de español, y se avisa.
    """
    lista = []
    for clave, nombre in (('menu', _('Food menu', 'Menú de alimentos')), ('drinks', _('Drinks menu', 'Menú de bebidas'))):
        for idioma in ([_idioma()] + [i for i in ('es', 'en') if i != _idioma()]):
            archivo = getattr(sitio, f'{clave}_{idioma}_pdf')
            ruta = f'menus/{clave}_{idioma}.pdf'
            url = archivo.url if archivo else (static(ruta) if finders.find(ruta) else '')
            if url:
                otro = '' if idioma == _idioma() else _(' (in Spanish)', ' (en inglés)')
                lista.append({'nombre': nombre + otro, 'url': url, 'idioma': idioma})
                break
    return lista


def menu(request):
    sitio, _h, base = _negocio()
    categorias = list(MenuCategory.objects.filter(activo=True).prefetch_related(
        Prefetch('platillos', MenuItem.objects.filter(activo=True), to_attr='lista')))
    categorias = [c for c in categorias if c.lista]
    grupos = [{'tipo': t, 'nombre': n, 'categorias': [c for c in categorias if c.tipo == t]}
              for t, n in (('food', _('Food', 'Alimentos')), ('drinks', _('Drinks', 'Bebidas')))]
    nombre = _('Menu', 'Menú')
    return render(request, 'auraApp/menu.html', {
        'grupos': [g for g in grupos if g['categorias']],
        'pdfs': _pdfs(sitio),
        'jsonld': schema.grafo(*base, schema.pagina('WebPage', _url('menu'), nombre), schema.carta(categorias, _url('menu')),
                               schema.migas((nombre, _url('menu')))),
    })


def events(request):
    sitio, _h, base = _negocio()
    proximos = list(Event.objects.proximos())
    nombre = _('Events', 'Eventos')
    return render(request, 'auraApp/events.html', {
        'eventos': proximos,
        'pasados': Event.objects.pasados().exclude(image='').exclude(image__isnull=True)[:8],
        'jsonld': schema.grafo(*base, schema.pagina('CollectionPage', _url('events'), nombre),
                               *[schema.evento(e, sitio) for e in proximos if e.indexable],
                               schema.migas((nombre, _url('events')))),
    })


def _contexto_evento(evento, form):
    sitio, _h, base = _negocio()
    titulo = traducir(evento, 'title') or _('Event', 'Evento')
    return {
        'evento': evento,
        'titulo': titulo,
        'form': form,
        'disponibles': evento.tickets_disponibles() if evento.venta_abierta else None,
        'otros': Event.objects.proximos().exclude(pk=evento.pk)[:4],
        'jsonld': schema.grafo(*base, schema.evento(evento, sitio) if evento.indexable else None,
                               schema.migas((_('Events', 'Eventos'), _url('events')),
                                            (titulo, _url('event_detail', evento.slug)))),
    }


def event_detail(request, slug):
    evento = get_object_or_404(Event.objects.publicados(), slug=slug)
    return render(request, 'auraApp/event_detail.html', _contexto_evento(evento, TicketForm(initial={'cantidad': 1})))


def gallery(request):
    _s, _h, base = _negocio()
    nombre = _('Gallery', 'Galería')
    return render(request, 'auraApp/gallery.html', {
        'galeria': acomodar_galeria(GalleryImage.objects.filter(activo=True)),
        'jsonld': schema.grafo(*base, schema.pagina('ImageGallery', _url('gallery'), nombre),
                               schema.migas((nombre, _url('gallery')))),
    })


def privacy(request):
    return render(request, 'auraApp/privacy.html')


# ============================================================
# FORMULARIOS
# ============================================================
@require_http_methods(['GET', 'HEAD', 'POST'])
def contact(request):
    """Página de contacto y destino de todos los formularios de contacto del sitio."""
    form = ContactForm(initial={'motivo': request.GET.get('about', 'reservation'), 'personas': 2})
    if request.method == 'POST':
        form = ContactForm(request.POST)
        gracias = _('Got it. We will reply by email or phone to confirm.',
                    'Recibido. Te respondemos por correo o teléfono para confirmar.')
        if form.es_bot:
            messages.success(request, gracias, extra_tags='contacto')      # el bot no se entera
            return _regresar(request, 'contact', 'contact-form')
        if form.is_valid():
            if services.demasiados_envios(request, 'contacto'):
                form.add_error(None, _('Too many messages. Try again later or call us.',
                                       'Demasiados mensajes. Intenta más tarde o llámanos.'))
            else:
                mensaje = form.save(commit=False)
                mensaje.idioma = _idioma()
                mensaje.save()
                notificar_mensaje(mensaje)     # si el correo falla, el mensaje ya quedó en el admin
                messages.success(request, gracias, extra_tags='contacto')
                return _regresar(request, 'contact', 'contact-form')

    _s, horarios, base = _negocio()
    nombre = _('Contact', 'Contacto')
    faqs = list(FAQ.objects.filter(activo=True))
    return render(request, 'auraApp/contact.html', {
        'contact_form': form,
        'horarios': horarios, 'faqs': faqs,
        'jsonld': schema.grafo(*base, schema.pagina('ContactPage', _url('contact'), nombre),
                               schema.preguntas(faqs) if faqs else None, schema.migas((nombre, _url('contact')))),
    })


@require_POST
def subscribe(request):
    form = SubscribeForm(request.POST)
    listo = _('You are on the list. We will write when there is a new event.',
              'Ya estás en la lista. Te escribimos cuando haya un nuevo evento.')
    if form.es_bot:
        messages.success(request, listo, extra_tags='newsletter')
    elif not form.is_valid():
        if 'captcha' in form.errors:
            error = _('We could not verify you are not a robot. Try again.', 'No pudimos verificar que no eres un robot. Intenta de nuevo.')
        else:
            error = next(iter(form.errors.values()))[0]
        messages.error(request, error, extra_tags='newsletter')
    elif services.demasiados_envios(request, 'newsletter'):
        messages.error(request, _('We could not add you. Try again in a few minutes.',
                                  'No pudimos agregarte. Intenta en unos minutos.'), extra_tags='newsletter')
    else:
        form.guardar(_idioma())
        messages.success(request, listo, extra_tags='newsletter')
    return _regresar(request, 'home', 'newsletter')


@require_http_methods(['GET', 'HEAD', 'POST'])
def unsubscribe(request, token):
    """GET solo pregunta; la baja se hace con POST (los antivirus de correo abren los links solos)."""
    sub = get_object_or_404(Subscriber, token=token)
    if request.method == 'POST':
        sub.activo = False
        sub.save(update_fields=['activo'])
    return render(request, 'auraApp/unsubscribe.html', {'sub': sub})


# ============================================================
# BOLETOS
# ============================================================
@require_http_methods(['GET', 'HEAD', 'POST'])
def buy_tickets(request, slug):
    evento = get_object_or_404(Event.objects.publicados(), slug=slug)
    if request.method != 'POST' or not evento.venta_abierta:
        return redirect(evento)
    form = TicketForm(request.POST)
    if form.es_bot:
        return redirect(evento)
    if form.is_valid():
        if services.demasiados_envios(request, 'boletos', limite=10):
            form.add_error(None, _('Too many attempts. Try again in a few minutes.',
                                   'Demasiados intentos. Prueba en unos minutos.'))
        else:
            try:
                return HttpResponseRedirect(services.crear_checkout(evento, form.cleaned_data, _idioma()))
            except services.SinBoletos:
                form.add_error('cantidad', _('There are not that many tickets left.', 'Ya no quedan tantos boletos.'))
            except Exception:
                logger.exception('Stripe Checkout')
                form.add_error(None, _('The payment page did not open. You were not charged. Try again or call us.',
                                       'No se abrió la página de pago. No se hizo ningún cargo. Intenta otra vez o llámanos.'))
    return render(request, 'auraApp/event_detail.html', _contexto_evento(evento, form), status=422)


def ticket_success(request, codigo):
    compra = get_object_or_404(EventTicketPurchase.objects.select_related('event'), codigo=codigo)
    return render(request, 'auraApp/ticket_success.html', {'compra': compra, 'titulo': traducir(compra.event, 'title')})


@csrf_exempt
@require_POST
def stripe_webhook(request):
    if not settings.STRIPE_WEBHOOK_SECRET:
        return HttpResponseBadRequest('webhook sin configurar')
    import stripe
    try:
        services.procesar_webhook(request.body, request.META.get('HTTP_STRIPE_SIGNATURE', ''))
    except (stripe.SignatureVerificationError, ValueError, KeyError):
        return HttpResponseBadRequest('firma o datos inválidos')
    return HttpResponse('ok')


# ============================================================
# ARCHIVOS PARA BUSCADORES E IA
# ============================================================
@require_GET
def robots_txt(request):
    return render(request, 'robots.txt', {'site_url': settings.SITE_URL}, content_type='text/plain; charset=utf-8')


@require_GET
def llms_txt(request):
    sitio, horarios, _b = _negocio()
    return render(request, 'llms.txt', {
        'horarios': horarios, 'faqs': FAQ.objects.filter(activo=True),
        'eventos': [e for e in Event.objects.proximos() if e.indexable],
        'categorias': MenuCategory.objects.filter(activo=True),
    }, content_type='text/plain; charset=utf-8')


def error_404(request, exception=None):
    return render(request, '404.html', status=404)


def error_500(request):
    # Sin base de datos ni context processors: debe funcionar aunque todo lo demás falle
    from django.template.loader import get_template
    return HttpResponse(get_template('500.html').template.render(_contexto_vacio()), status=500)


def _contexto_vacio():
    from django.template import Context
    return Context({'es': es_espanol()})
