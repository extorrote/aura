from django.urls import path
from django.utils.functional import lazy

from . import views
from .utils import es_espanol


def ruta(ingles, espanol):
    """Misma vista con dirección propia en cada idioma: /events/ y /es/eventos/"""
    return lazy(lambda: espanol if es_espanol() else ingles, str)()


urlpatterns = [
    path('', views.home, name='home'),
    path(ruta('about/', 'nosotros/'), views.about, name='about'),
    path('menu/', views.menu, name='menu'),
    path(ruta('events/', 'eventos/'), views.events, name='events'),
    path(ruta('events/<slug:slug>/', 'eventos/<slug:slug>/'), views.event_detail, name='event_detail'),
    path(ruta('events/<slug:slug>/tickets/', 'eventos/<slug:slug>/boletos/'), views.buy_tickets, name='buy_tickets'),
    path(ruta('tickets/<uuid:codigo>/', 'boletos/<uuid:codigo>/'), views.ticket_success, name='ticket_success'),
    path(ruta('gallery/', 'galeria/'), views.gallery, name='gallery'),
    path(ruta('contact/', 'contacto/'), views.contact, name='contact'),
    path(ruta('subscribe/', 'suscribirse/'), views.subscribe, name='subscribe'),
    path(ruta('unsubscribe/<uuid:token>/', 'cancelar-suscripcion/<uuid:token>/'), views.unsubscribe, name='unsubscribe'),
    path(ruta('privacy/', 'aviso-de-privacidad/'), views.privacy, name='privacy'),
]
