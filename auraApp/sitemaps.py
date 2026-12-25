from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Event


class BaseSitemap(Sitemap):
    """Cada página sale en inglés y español, con sus hreflang."""
    i18n = True
    alternates = True
    x_default = True

    def get_protocol(self, protocol=None):
        return urlsplit(settings.SITE_URL).scheme

    def get_domain(self, site=None):
        return urlsplit(settings.SITE_URL).netloc


class PaginasSitemap(BaseSitemap):
    # Privacidad, boletos y bajas quedan fuera a propósito
    def items(self):
        return ['home', 'about', 'menu', 'events', 'gallery', 'contact']

    def location(self, item):
        return reverse(item)


class EventosSitemap(BaseSitemap):
    def items(self):
        # Fuera los eventos pasados y los de solo imagen (llevan noindex)
        return [e for e in Event.objects.proximos() if e.indexable]

    def lastmod(self, item):
        return item.updated_at

    def location(self, item):
        return item.get_absolute_url()


sitemaps = {'paginas': PaginasSitemap, 'eventos': EventosSitemap}
