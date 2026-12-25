"""
Datos estructurados (JSON-LD) para Google y buscadores con IA.
Se arman en Python con los mismos datos que se ven en la página: siempre coinciden.
"""
from django.conf import settings
from django.urls import reverse

from .emails import url_completa
from .models import OpeningHour
from .utils import es_espanol, traducir


def _idioma():
    return 'es' if es_espanol() else 'en'


def negocio(sitio, horarios):
    raiz = settings.SITE_URL
    datos = {
        '@type': 'Restaurant',
        '@id': f'{raiz}/#organization',
        'name': sitio.nombre,
        'url': f'{raiz}/',
        'telephone': sitio.telefono,
        'email': sitio.email,
        'address': {
            '@type': 'PostalAddress', 'streetAddress': sitio.direccion, 'addressLocality': sitio.colonia,
            'addressRegion': sitio.estado, 'postalCode': sitio.codigo_postal, 'addressCountry': 'MX',
        },
        'geo': {'@type': 'GeoCoordinates', 'latitude': float(sitio.latitud), 'longitude': float(sitio.longitud)},
        'servesCuisine': ['Seafood', 'Mexican', 'Sushi'],
        'currenciesAccepted': 'MXN',
        'acceptsReservations': True,
        'hasMenu': url_completa(reverse('menu')),
        'knowsLanguage': ['en', 'es'],
        'contactPoint': {'@type': 'ContactPoint', 'contactType': 'reservations', 'telephone': sitio.telefono,
                         'email': sitio.email_reservas, 'availableLanguage': ['en', 'es']},
    }
    imagen = sitio.og_image or sitio.hero_poster
    if imagen:
        datos['image'] = url_completa(imagen.url)
    if sitio.logo:
        datos['logo'] = url_completa(sitio.logo.url)
    if sitio.rango_precios:
        datos['priceRange'] = sitio.rango_precios
    if sitio.redes:
        datos['sameAs'] = [r['url'] for r in sitio.redes]

    grupos = {}
    for h in horarios:
        if not h.cerrado and h.abre and h.cierra:
            grupos.setdefault((h.abre, h.cierra), []).append(OpeningHour.DIAS_EN[h.dia])
    if grupos:
        datos['openingHoursSpecification'] = [
            {'@type': 'OpeningHoursSpecification', 'dayOfWeek': dias, 'opens': f'{a:%H:%M}', 'closes': f'{c:%H:%M}'}
            for (a, c), dias in grupos.items()]
    return datos


def sitio_web(sitio):
    raiz = settings.SITE_URL
    return {'@type': 'WebSite', '@id': f'{raiz}/#website', 'url': f'{raiz}/', 'name': sitio.nombre,
            'inLanguage': ['en', 'es'], 'publisher': {'@id': f'{raiz}/#organization'}}


def pagina(tipo, url, nombre):
    return {'@type': tipo, '@id': f'{url}#webpage', 'url': url, 'name': nombre, 'inLanguage': _idioma(),
            'isPartOf': {'@id': f'{settings.SITE_URL}/#website'}, 'about': {'@id': f'{settings.SITE_URL}/#organization'}}


def migas(*pasos):
    """migas((nombre, url), ...) sin incluir Inicio."""
    todos = [('Inicio' if es_espanol() else 'Home', url_completa(reverse('home')))] + list(pasos)
    return {'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i, 'name': n, 'item': u} for i, (n, u) in enumerate(todos, 1)]}


def preguntas(faqs):
    return {'@type': 'FAQPage', 'mainEntity': [
        {'@type': 'Question', 'name': traducir(f, 'question'),
         'acceptedAnswer': {'@type': 'Answer', 'text': traducir(f, 'answer')}} for f in faqs]}


def carta(categorias, url):
    return {'@type': 'Menu', '@id': f'{url}#menu', 'url': url, 'inLanguage': _idioma(), 'hasMenuSection': [
        {'@type': 'MenuSection', 'name': traducir(c, 'name'), 'hasMenuItem': [
            {k: v for k, v in {
                '@type': 'MenuItem', 'name': traducir(p, 'name'), 'description': traducir(p, 'description'),
                'offers': {'@type': 'Offer', 'price': str(p.precio), 'priceCurrency': 'MXN'} if p.precio else None,
            }.items() if v} for p in c.lista]} for c in categorias]}


def evento(ev, sitio):
    datos = {
        '@type': 'MusicEvent' if ev.lineup else 'Event',
        'name': traducir(ev, 'title'),
        'startDate': ev.date.isoformat(),
        'eventStatus': 'https://schema.org/EventScheduled',
        'eventAttendanceMode': 'https://schema.org/OfflineEventAttendanceMode',
        'url': url_completa(ev.get_absolute_url()),
        'location': {'@type': 'Place', 'name': ev.address or sitio.nombre, 'address': {
            '@type': 'PostalAddress', 'streetAddress': sitio.direccion, 'addressLocality': sitio.colonia,
            'addressRegion': sitio.estado, 'postalCode': sitio.codigo_postal, 'addressCountry': 'MX'}},
        'organizer': {'@id': f'{settings.SITE_URL}/#organization'},
    }
    descripcion = traducir(ev, 'description')
    if descripcion:
        datos['description'] = descripcion
    if ev.image:
        datos['image'] = [url_completa(ev.image.url)]
    if ev.lineup:
        datos['performer'] = [{'@type': 'PerformingGroup', 'name': n.strip()} for n in ev.lineup.split('|') if n.strip()]
    if ev.venta_abierta:
        datos['offers'] = {
            '@type': 'Offer', 'price': str(ev.precio_preventa), 'priceCurrency': 'MXN',
            'url': url_completa(ev.get_absolute_url()),
            'availability': 'https://schema.org/InStock' if ev.hay_tickets_disponibles() else 'https://schema.org/SoldOut'}
    return datos


def grafo(*nodos):
    return {'@context': 'https://schema.org', '@graph': [n for n in nodos if n]}
