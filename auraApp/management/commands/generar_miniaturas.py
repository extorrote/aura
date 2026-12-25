"""Visita todas las páginas para crear las miniaturas de una vez. Así el primer visitante no espera."""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.test import Client
from django.urls import reverse
from django.utils import translation

from auraApp.sitemaps import EventosSitemap, PaginasSitemap


class Command(BaseCommand):
    help = 'Genera las miniaturas de todas las páginas públicas.'

    def handle(self, *args, **options):
        cliente = Client(HTTP_HOST=settings.DOMINIO, HTTP_X_FORWARDED_PROTO='https')
        for idioma in ('en', 'es'):
            with translation.override(idioma):
                rutas = [reverse(p) for p in PaginasSitemap().items()]
                rutas += [e.get_absolute_url() for e in EventosSitemap().items()]
            for ruta in rutas:
                estado = cliente.get(ruta).status_code
                self.stdout.write(f'{estado}  {ruta}')
