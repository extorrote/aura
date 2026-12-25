from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from auraApp import views
from auraApp.sitemaps import sitemaps

# Rutas sin idioma
urlpatterns = [
    path('admin/', admin.site.urls),
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='sitemap'),
    path('robots.txt', views.robots_txt, name='robots_txt'),
    path('llms.txt', views.llms_txt, name='llms_txt'),
    path('stripe/webhook/', views.stripe_webhook, name='stripe_webhook'),
]

# Páginas: inglés en "/" y español en "/es/"
urlpatterns += i18n_patterns(
    path('', include('auraApp.urls')),
    prefix_default_language=False,
)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = 'auraApp.views.error_404'
handler500 = 'auraApp.views.error_500'
