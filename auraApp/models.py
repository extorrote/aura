import re
import uuid
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q, Sum
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

color_hex = RegexValidator(r'^#[0-9a-fA-F]{6}$', 'Usa un color hexadecimal de 6 dígitos, por ejemplo #4e2f1b.')
solo_video = FileExtensionValidator(['mp4', 'webm'])
solo_pdf = FileExtensionValidator(['pdf'])


# ============================================================
# RUTAS DE SUBIDA (una carpeta por registro, evita choques de nombres)
# ============================================================
def _limpio(texto, respaldo):
    return re.sub(r'[^a-z0-9]+', '_', slugify(texto or '')).strip('_')[:60] or respaldo


def _ruta(carpeta, titulo, filename):
    base, _, ext = filename.rpartition('.')
    return f'auraApp/{carpeta}/{_limpio(titulo, "sin_titulo")}/{_limpio(base or filename, "archivo")}.{ext.lower()}'


def event_image_path(instance, filename):
    return _ruta('event_images', instance.title, filename)


def section_image_path(instance, filename):
    seccion = getattr(instance, 'section', instance)
    return _ruta('sections', seccion.clave, filename)


def space_image_path(instance, filename):
    return _ruta('spaces', instance.name, filename)


def gallery_image_path(instance, filename):
    return _ruta('gallery', instance.categoria, filename)


def menu_image_path(instance, filename):
    return _ruta('menu', instance.name, filename)


def site_file_path(instance, filename):
    return _ruta('site', 'general', filename)


# ============================================================
# CONFIGURACIÓN GENERAL (un solo registro)
# ============================================================
class SiteSettings(models.Model):
    # ── Negocio ──
    nombre = models.CharField('Nombre', max_length=80, default='Aura Beach Club')
    lugar = models.CharField('Lugar (debajo del logo)', max_length=80, default='Punta Mita', blank=True)
    logo = models.ImageField(
        'Logo', upload_to=site_file_path, blank=True, null=True,
        help_text='PNG con fondo transparente, en blanco o dorado claro. Si está vacío se muestra el nombre en texto.')

    # ── Contacto ──
    telefono = models.CharField('Teléfono', max_length=30, default='+52 322 369 3075')
    whatsapp = models.CharField('WhatsApp', max_length=30, default='+52 322 369 3075', blank=True,
                                help_text='Vacío = se oculta el botón de WhatsApp.')
    email = models.EmailField('Correo general', default='aurapuntamita@gmail.com')
    email_reservas = models.EmailField('Correo de reservaciones', default='bookingaurabeachclub@gmail.com',
                                       help_text='Aquí llegan las reservaciones y las ventas de boletos.')
    url_reservas = models.URLField('Link externo de reservaciones', blank=True, max_length=500,
                                   help_text='OpenTable, etc. Vacío = el botón Reservar lleva al formulario del sitio.')

    # ── Ubicación ──
    direccion = models.CharField('Calle y número', max_length=160, default='Rinconada Careyeros SN')
    colonia = models.CharField('Localidad', max_length=80, default='Punta Negra')
    estado = models.CharField('Estado', max_length=40, default='Nayarit')
    codigo_postal = models.CharField('Código postal', max_length=10, default='63727')
    latitud = models.DecimalField('Latitud', max_digits=9, decimal_places=6, default=Decimal('20.783528'))
    longitud = models.DecimalField('Longitud', max_digits=9, decimal_places=6, default=Decimal('-105.502960'))
    maps_embed_url = models.TextField(
        'Mapa de Google (iframe)', blank=True,default="https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d3730.19176633934!2d-105.50553532471034!3d20.783528396156335!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x8421134e09939071%3A0x11a3612854d6517b!2sAURA%20BEACH%20CLUB!5e0!3m2!1ses!2smx!4v1798159372234!5m2!1ses!2smx")
    como_llegar = models.TextField('Cómo llegar (inglés)', blank=True)
    como_llegar_es = models.TextField('Cómo llegar (español)', blank=True)

    # ── Horario ──
    nota_horario = models.CharField('Nota del horario (inglés)', max_length=200, blank=True)
    nota_horario_es = models.CharField('Nota del horario (español)', max_length=200, blank=True)

    # ── Redes ──
    instagram = models.URLField(blank=True,default="https://www.instagram.com/aurapuntamita/")
    facebook = models.URLField(blank=True,default="https://www.facebook.com/aurapuntamita/")
    youtube = models.URLField('YouTube', blank=True,default="https://youtu.be/tSc2zrgwlN8?si=0I8sLRMfVVDnCItS")
    x_twitter = models.URLField('X', blank=True)
    tiktok = models.URLField('TikTok', blank=True,default="https://www.tiktok.com/@aurapuntamita")
    google_perfil = models.URLField('Perfil de Google', blank=True, max_length=500,default="https://maps.app.goo.gl/xirSoKJLkZLRwNMZA")

    # ── Portada y videos ──
    hero_video = models.FileField('Video de portada (archivo)', upload_to=site_file_path, blank=True, null=True,
                                  validators=[solo_video], help_text='MP4 sin audio, menos de 8 MB, 10 a 20 segundos.')
    hero_video_url = models.URLField('Video de portada (link .mp4)', blank=True, max_length=500,
                                     help_text='Se usa solo si no subiste un archivo.')
    hero_poster = models.ImageField('Imagen de portada', upload_to=site_file_path, blank=True, null=True,
                                    help_text='Se ve mientras carga el video. Horizontal, mínimo 1920 px de ancho.')
    video_2 = models.FileField('Segundo video (archivo)', upload_to=site_file_path, blank=True, null=True,
                               validators=[solo_video])
    video_2_url = models.URLField('Segundo video (link .mp4)', blank=True, max_length=500)
    video_2_poster = models.ImageField('Imagen del segundo video', upload_to=site_file_path, blank=True, null=True)

    # ── Menús en PDF ──
    menu_en_pdf = models.FileField('Menú de alimentos (inglés)', upload_to=site_file_path, blank=True, null=True, validators=[solo_pdf])
    menu_es_pdf = models.FileField('Menú de alimentos (español)', upload_to=site_file_path, blank=True, null=True, validators=[solo_pdf])
    drinks_en_pdf = models.FileField('Menú de bebidas (inglés)', upload_to=site_file_path, blank=True, null=True, validators=[solo_pdf])
    drinks_es_pdf = models.FileField('Menú de bebidas (español)', upload_to=site_file_path, blank=True, null=True, validators=[solo_pdf])

    # ── Colores ──
    color_texto = models.CharField('Color de texto y franja oscura', max_length=7, default='#4e2f1b', validators=[color_hex])
    color_arena = models.CharField('Color de fondo arena', max_length=7, default='#efe6d9', validators=[color_hex])
    color_dorado = models.CharField('Color dorado (pie de página)', max_length=7, default='#dcc08e', validators=[color_hex])

    # ── SEO ──
    seo_title = models.CharField('Título para Google (inglés)', max_length=70, blank=True, help_text='Unos 60 caracteres.')
    seo_title_es = models.CharField('Título para Google (español)', max_length=70, blank=True)
    seo_description = models.CharField('Descripción para Google (inglés)', max_length=170, blank=True, help_text='De 120 a 155 caracteres.')
    seo_description_es = models.CharField('Descripción para Google (español)', max_length=170, blank=True)
    og_image = models.ImageField('Imagen al compartir en redes', upload_to=site_file_path, blank=True, null=True,
                                 help_text='1200 x 630 px. Vacío = imagen de portada.')
    rango_precios = models.CharField('Rango de precios', max_length=5, default='$$', blank=True)
    google_verification = models.CharField('Código de Google Search Console', max_length=120, blank=True)
    bing_verification = models.CharField('Código de Bing Webmaster', max_length=120, blank=True)

    class Meta:
        verbose_name = 'Configuración del sitio'
        verbose_name_plural = 'Configuración del sitio'

    def __str__(self):
        return self.nombre

    def clean(self):
        valor = (self.maps_embed_url or '').strip()
        if '<iframe' in valor:
            encontrado = re.search(r'src="([^"]+)"', valor)
            valor = encontrado.group(1).replace('&amp;', '&') if encontrado else ''
        if valor and not valor.startswith('https://www.google.com/maps/embed'):
            raise ValidationError({'maps_embed_url': 'Pega el código de Google Maps: Compartir > Insertar un mapa.'})
        self.maps_embed_url = valor

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('La configuración del sitio no se puede borrar.')

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def telefono_link(self):
        return re.sub(r'[^\d+]', '', self.telefono)

    @property
    def whatsapp_link(self):
        numero = re.sub(r'\D', '', self.whatsapp)
        return f'https://wa.me/{numero}' if numero else ''

    @property
    def hero_video_src(self):
        return self.hero_video.url if self.hero_video else self.hero_video_url

    @property
    def video_2_src(self):
        return self.video_2.url if self.video_2 else self.video_2_url

    @property
    def redes(self):
        """Solo las redes que tienen link: las vacías no se muestran ni van en los datos de Google."""
        lista = [('instagram', 'Instagram', self.instagram), ('facebook', 'Facebook', self.facebook),
                 ('youtube', 'YouTube', self.youtube), ('x', 'X', self.x_twitter),
                 ('tiktok', 'TikTok', self.tiktok), ('google', 'Google', self.google_perfil)]
        return [{'icono': i, 'nombre': n, 'url': u} for i, n, u in lista if u]


class OpeningHour(models.Model):
    DIAS = [(0, 'Lunes'), (1, 'Martes'), (2, 'Miércoles'), (3, 'Jueves'), (4, 'Viernes'), (5, 'Sábado'), (6, 'Domingo')]
    DIAS_EN = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

    sitio = models.ForeignKey(SiteSettings, on_delete=models.CASCADE, related_name='horarios')
    dia = models.PositiveSmallIntegerField('Día', choices=DIAS, unique=True)
    cerrado = models.BooleanField('Cerrado', default=False)
    abre = models.TimeField('Abre', blank=True, null=True)
    cierra = models.TimeField('Cierra', blank=True, null=True, help_text='Medianoche = 23:59')

    class Meta:
        verbose_name = 'Horario'
        verbose_name_plural = 'Horario'
        ordering = ['dia']

    def __str__(self):
        return self.get_dia_display()

    def clean(self):
        if not self.cerrado and not (self.abre and self.cierra):
            raise ValidationError('Pon la hora de apertura y de cierre, o marca "Cerrado".')


# ============================================================
# SECCIONES DE TEXTO EDITABLES
# ============================================================
class Section(models.Model):
    CLAVES = [
        ('home_intro', 'Inicio · 1. Presentación (con 3 fotos)'),
        ('home_events', 'Inicio · 3. Próximos eventos'),
        ('home_spaces', 'Inicio · 4. Espacios'),
        ('home_wide', 'Inicio · 5. Foto a todo lo ancho'),
        ('home_dining', 'Inicio · 6. Comida (texto y foto)'),
        ('home_banner', 'Inicio · 7. Banner de celebraciones'),
        ('home_music', 'Inicio · 8. Música'),
        ('home_visit', 'Inicio · 9. Horario y visita'),
        ('about_hero', 'Nosotros · Encabezado'),
        ('about_story', 'Nosotros · Historia'),
        ('about_place', 'Nosotros · La playa'),
        ('menu_hero', 'Menú · Encabezado'),
        ('events_hero', 'Eventos · Encabezado'),
        ('gallery_hero', 'Galería · Encabezado'),
        ('contact_hero', 'Contacto · Encabezado'),
        ('newsletter', 'Suscripción (todas las páginas)'),
    ]
    clave = models.CharField('Dónde aparece', max_length=30, choices=CLAVES, unique=True)
    title = models.CharField('Título (inglés)', max_length=160, blank=True)
    title_es = models.CharField('Título (español)', max_length=160, blank=True)
    body = models.TextField('Texto (inglés)', blank=True, help_text='Deja una línea en blanco para separar párrafos.')
    body_es = models.TextField('Texto (español)', blank=True)
    button = models.CharField('Botón (inglés)', max_length=40, blank=True)
    button_es = models.CharField('Botón (español)', max_length=40, blank=True)
    button_url = models.CharField('Link del botón', max_length=300, blank=True,
                                  help_text='Vacío = el link normal de esa sección. También acepta https://...')
    image = models.ImageField('Imagen', upload_to=section_image_path, blank=True, null=True)
    image_alt = models.CharField('Descripción de la imagen (inglés)', max_length=160, blank=True)
    image_alt_es = models.CharField('Descripción de la imagen (español)', max_length=160, blank=True)
    visible = models.BooleanField('Visible', default=True)

    class Meta:
        verbose_name = 'Sección'
        verbose_name_plural = 'Secciones (textos y fotos)'
        ordering = ['clave']

    def __str__(self):
        return self.get_clave_display()

    def clean(self):
        url = self.button_url.strip()
        if url and not url.startswith(('/', '#', 'https://', 'http://', 'mailto:', 'tel:')):
            raise ValidationError({'button_url': 'El link debe empezar con / o con https://'})


class SectionImage(models.Model):
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='imagenes')
    image = models.ImageField('Imagen', upload_to=section_image_path)
    image_alt = models.CharField('Descripción (inglés)', max_length=160, blank=True)
    image_alt_es = models.CharField('Descripción (español)', max_length=160, blank=True)
    orden = models.PositiveSmallIntegerField('Orden', default=0)

    class Meta:
        verbose_name = 'Foto de la sección'
        verbose_name_plural = 'Fotos de la sección'
        ordering = ['orden', 'pk']

    def __str__(self):
        return self.image_alt or f'Foto {self.pk}'


class Space(models.Model):
    name = models.CharField('Nombre (inglés)', max_length=80)
    name_es = models.CharField('Nombre (español)', max_length=80, blank=True)
    description = models.CharField('Descripción (inglés)', max_length=240, blank=True)
    description_es = models.CharField('Descripción (español)', max_length=240, blank=True)
    image = models.ImageField('Foto (vertical)', upload_to=space_image_path)
    orden = models.PositiveSmallIntegerField('Orden', default=0)
    activo = models.BooleanField('Visible', default=True)

    class Meta:
        verbose_name = 'Espacio'
        verbose_name_plural = 'Espacios'
        ordering = ['orden', 'pk']

    def __str__(self):
        return self.name_es or self.name


class GalleryImage(models.Model):
    CATEGORIAS = [('beach', 'Playa'), ('food', 'Comida y bebida'), ('music', 'Música y eventos'), ('spaces', 'Espacios')]
    image = models.ImageField('Foto', upload_to=gallery_image_path)
    image_alt = models.CharField('Descripción (inglés)', max_length=160, blank=True,
                                 help_text='Qué se ve en la foto. Ayuda a Google y a personas ciegas.')
    image_alt_es = models.CharField('Descripción (español)', max_length=160, blank=True)
    categoria = models.CharField('Categoría', max_length=10, choices=CATEGORIAS, default='beach')
    en_inicio = models.BooleanField('Mostrar en inicio', default=False)
    orden = models.PositiveSmallIntegerField('Orden', default=0)
    activo = models.BooleanField('Visible', default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Foto de galería'
        verbose_name_plural = 'Galería'
        ordering = ['orden', '-pk']

    def __str__(self):
        return self.image_alt_es or self.image_alt or f'Foto {self.pk}'


# ============================================================
# MENÚ
# ============================================================
class MenuCategory(models.Model):
    TIPOS = [('food', 'Alimentos'), ('drinks', 'Bebidas')]
    tipo = models.CharField('Tipo', max_length=10, choices=TIPOS, default='food')
    name = models.CharField('Nombre (inglés)', max_length=80)
    name_es = models.CharField('Nombre (español)', max_length=80, blank=True)
    orden = models.PositiveSmallIntegerField('Orden', default=0)
    activo = models.BooleanField('Visible', default=True)

    class Meta:
        verbose_name = 'Categoría del menú'
        verbose_name_plural = 'Menú (categorías y platillos)'
        ordering = ['-tipo', 'orden', 'pk']   # alimentos primero

    def __str__(self):
        return self.name_es or self.name


class MenuItem(models.Model):
    categoria = models.ForeignKey(MenuCategory, on_delete=models.CASCADE, related_name='platillos')
    name = models.CharField('Nombre (inglés)', max_length=100)
    name_es = models.CharField('Nombre (español)', max_length=100, blank=True)
    description = models.TextField('Descripción (inglés)', blank=True)
    description_es = models.TextField('Descripción (español)', blank=True)
    precio = models.DecimalField('Precio (MXN)', max_digits=8, decimal_places=2, blank=True, null=True,
                                 validators=[MinValueValidator(0)])
    image = models.ImageField('Foto', upload_to=menu_image_path, blank=True, null=True)
    destacado = models.BooleanField('Destacado en inicio', default=False)
    orden = models.PositiveSmallIntegerField('Orden', default=0)
    activo = models.BooleanField('Disponible', default=True)

    class Meta:
        verbose_name = 'Platillo o bebida'
        verbose_name_plural = 'Platillos y bebidas'
        ordering = ['orden', 'pk']

    def __str__(self):
        return self.name_es or self.name


class FAQ(models.Model):
    question = models.CharField('Pregunta (inglés)', max_length=200)
    question_es = models.CharField('Pregunta (español)', max_length=200, blank=True)
    answer = models.TextField('Respuesta (inglés)')
    answer_es = models.TextField('Respuesta (español)', blank=True)
    orden = models.PositiveSmallIntegerField('Orden', default=0)
    activo = models.BooleanField('Visible', default=True)

    class Meta:
        verbose_name = 'Pregunta frecuente'
        verbose_name_plural = 'Preguntas frecuentes'
        ordering = ['orden', 'pk']

    def __str__(self):
        return self.question_es or self.question


# ============================================================
# SUSCRIPTORES Y MENSAJES
# ============================================================
class Subscriber(models.Model):
    nombre = models.CharField('Nombre', max_length=100, blank=True)
    email = models.EmailField('Correo', unique=True)
    idioma = models.CharField('Idioma', max_length=2, choices=[('en', 'Inglés'), ('es', 'Español')], default='en')
    activo = models.BooleanField('Activo', default=True)
    # El link de baja usa este código, no el correo: así nadie puede dar de baja a otra persona
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    fecha_suscripcion = models.DateTimeField('Fecha', auto_now_add=True)

    class Meta:
        verbose_name = 'Suscriptor'
        verbose_name_plural = 'Suscriptores'
        ordering = ['-fecha_suscripcion']

    def __str__(self):
        return self.email


class ContactMessage(models.Model):
    MOTIVOS = [('reservation', 'Reservación'), ('group', 'Grupo o celebración'), ('general', 'Información')]
    motivo = models.CharField('Motivo', max_length=12, choices=MOTIVOS, default='reservation')
    nombre = models.CharField('Nombre', max_length=100)
    email = models.EmailField('Correo')
    telefono = models.CharField('Teléfono', max_length=30, blank=True)
    fecha = models.DateField('Fecha de visita', blank=True, null=True)
    hora = models.TimeField('Hora', blank=True, null=True)
    personas = models.PositiveSmallIntegerField('Personas', blank=True, null=True)
    mensaje = models.TextField('Mensaje', blank=True, max_length=3000)
    idioma = models.CharField('Idioma', max_length=2, default='en')
    atendido = models.BooleanField('Atendido', default=False)
    created_at = models.DateTimeField('Recibido', auto_now_add=True)

    class Meta:
        verbose_name = 'Mensaje o reservación'
        verbose_name_plural = 'Mensajes y reservaciones'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.nombre} · {self.get_motivo_display()}'


# ============================================================
# EVENTOS
# ============================================================
class EventQuerySet(models.QuerySet):
    def publicados(self):
        return self.filter(publicado=True)

    def proximos(self):
        """Los que faltan (o son hoy). Los que no tienen fecha se consideran vigentes y van al final."""
        return self.publicados().filter(
            Q(date__gte=timezone.localdate()) | Q(date__isnull=True)
        ).order_by(models.F('date').asc(nulls_last=True), 'pk')

    def pasados(self):
        return self.publicados().filter(date__lt=timezone.localdate()).order_by('-date')


class Event(models.Model):
    title         = models.CharField('Título (inglés)', max_length=200, blank=True, null=True,
                                     help_text='Puedes subir solo la imagen; con título y fecha el evento aparece en Google.')
    title_es      = models.CharField('Título (español)', max_length=200, blank=True, null=True)
    slug          = models.SlugField('Dirección web', max_length=120, unique=True, blank=True,
                                     help_text='Se llena solo.')
    lineup        = models.CharField('Artistas', max_length=200, blank=True, help_text='Ej: DJ Uno | DJ Dos')
    date          = models.DateField('Fecha', blank=True, null=True)
    time          = models.CharField('Hora', blank=True, null=True, max_length=100, help_text='Ej: 5:00 PM')
    address       = models.CharField('Lugar', max_length=100, blank=True, null=True,
                                     help_text='Vacío = Aura Beach Club.')
    duration      = models.CharField('Duración', max_length=100, blank=True, null=True)
    description   = models.TextField('Descripción (inglés)', blank=True, null=True)
    description_es = models.TextField('Descripción (español)', blank=True, null=True)
    special_notes = models.TextField('Notas especiales (inglés)', blank=True, null=True)
    special_notes_es = models.TextField('Notas especiales (español)', blank=True, null=True)
    image         = models.ImageField('Imagen o flyer', upload_to=event_image_path, blank=True, null=True,
                                      help_text='Ideal 1080 x 1350 px (el tamaño vertical de Instagram). Nunca se recorta.')
    publicado     = models.BooleanField('Publicado', default=True)
    ticket_link   = models.URLField(
        'Link externo de boletos (opcional)', max_length=500, blank=True, null=True,
        help_text='Stripe Payment Link u otra boletera, en lugar de la venta integrada de abajo.')
    created_at    = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)

    # ── Venta integrada con Stripe Checkout ──
    venta_online_activa = models.BooleanField(
        'Activar venta de boletos en línea', default=False,
        help_text='Muestra el botón "Comprar boletos" con Stripe. Necesita precio de preventa.')
    precio_preventa = models.DecimalField('Precio de preventa (MXN)', max_digits=8, decimal_places=2, blank=True,
                                          null=True, validators=[MinValueValidator(10)])
    precio_puerta = models.DecimalField('Precio en puerta (MXN)', max_digits=8, decimal_places=2, blank=True, null=True,
                                        help_text='Solo informativo, no se cobra en el sitio.')
    limite_tickets = models.PositiveIntegerField('Límite de boletos en línea', blank=True, null=True,
                                                 help_text='Vacío = sin límite.')

    # ── Correos automáticos: anuncio y recordatorio 2 días antes ──
    avisar_suscriptores  = models.BooleanField('Avisar por correo a los suscriptores', default=True,
                                               help_text='Anuncio al publicarlo y recordatorio 2 días antes.')
    anuncio_en_cola      = models.BooleanField(default=False, editable=False)
    anuncio_enviado      = models.BooleanField(default=False, editable=False)
    recordatorio_en_cola = models.BooleanField(default=False, editable=False)
    recordatorio_enviado = models.BooleanField(default=False, editable=False)

    objects = EventQuerySet.as_manager()

    class Meta:
        verbose_name = 'Evento'
        verbose_name_plural = 'Eventos'
        ordering = ['-date', '-pk']

    def __str__(self):
        return self.title or self.title_es or f'Evento {self.pk or "nuevo"}'

    def clean(self):
        if not (self.title or self.title_es or self.image):
            raise ValidationError('Sube al menos una imagen o escribe un título.')
        if self.venta_online_activa:
            if not self.precio_preventa:
                raise ValidationError({'precio_preventa': 'Pon el precio para activar la venta en línea.'})
            if not (self.title and self.date):
                raise ValidationError('Para vender boletos el evento necesita título y fecha.')

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title or self.title_es or 'event')[:90] or 'event'
            if self.date:
                base = f'{base}-{self.date:%Y-%m-%d}'
            slug, n = base, 1
            while Event.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                n += 1
                slug = f'{base}-{n}'
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('event_detail', args=[self.slug])

    @property
    def es_pasado(self):
        return bool(self.date and self.date < timezone.localdate())

    @property
    def indexable(self):
        """Un evento de solo imagen no tiene texto para Google: va con noindex y fuera del sitemap."""
        return bool(self.publicado and (self.title or self.title_es) and self.date)

    # ── Boletos ──
    def tickets_vendidos(self):
        total = self.ticket_purchases.filter(estado='pagado').aggregate(t=Sum('cantidad'))['t']
        return total or 0

    def tickets_apartados(self):
        """Compras en proceso de pago (30 min). Evita vender el último boleto dos veces."""
        limite = timezone.now() - EventTicketPurchase.TIEMPO_APARTADO
        total = self.ticket_purchases.filter(estado='pendiente', created_at__gte=limite).aggregate(t=Sum('cantidad'))['t']
        return total or 0

    def tickets_disponibles(self):
        """None = sin límite."""
        if self.limite_tickets is None:
            return None
        return max(self.limite_tickets - self.tickets_vendidos() - self.tickets_apartados(), 0)

    def hay_tickets_disponibles(self, cantidad=1):
        disponibles = self.tickets_disponibles()
        return disponibles is None or disponibles >= cantidad

    @property
    def venta_abierta(self):
        return bool(self.publicado and self.venta_online_activa and self.precio_preventa
                    and settings.STRIPE_SECRET_KEY and not self.es_pasado)

    # ── Correos ──
    def suscriptores_pendientes(self, modelo_log):
        """Activos que aún no lo reciben. Después de 3 fallos ya no se insiste con ese correo."""
        listos = modelo_log.objects.filter(event=self).filter(
            Q(enviado=True) | Q(intentos__gte=3)).values('subscriber_id')
        return Subscriber.objects.filter(activo=True).exclude(pk__in=listos).order_by('pk')

    def _enviar_a_suscriptores(self, modelo_log, tipo, batch_size):
        from django.core.mail import get_connection
        from .emails import correo_evento

        lote = list(self.suscriptores_pendientes(modelo_log)[:batch_size or None])
        enviados = fallidos = 0
        if lote:
            conexion = get_connection()
            for sub in lote:
                log, _ = modelo_log.objects.get_or_create(event=self, subscriber=sub)
                log.intentos += 1
                try:
                    conexion.open()                       # reutiliza la conexión; la reabre si se cayó
                    correo_evento(self, sub, tipo, conexion).send()
                    log.enviado, log.error = True, ''
                    enviados += 1
                except Exception as e:
                    log.error = str(e)[:1000]
                    fallidos += 1
                    try:
                        conexion.close()
                    except Exception:
                        pass
                log.save()
            conexion.close()

        if not self.suscriptores_pendientes(modelo_log).exists():
            campo = 'anuncio' if tipo == 'anuncio' else 'recordatorio'
            # update() en vez de save(): no vuelve a disparar los signals
            Event.objects.filter(pk=self.pk).update(**{f'{campo}_enviado': True, f'{campo}_en_cola': False})
        return enviados, fallidos

    def enviar_anuncio_a_suscriptores(self, batch_size=None):
        return self._enviar_a_suscriptores(EventAnnouncementSendLog, 'anuncio', batch_size)

    def enviar_recordatorio_a_suscriptores(self, batch_size=None):
        return self._enviar_a_suscriptores(EventReminderSendLog, 'recordatorio', batch_size)


class EventTicketPurchase(models.Model):
    # Stripe exige 30 min como mínimo para que caduque la página de pago
    TIEMPO_APARTADO = timedelta(minutes=35)
    ESTADOS = [('pendiente', 'Pendiente'), ('pagado', 'Pagado'), ('cancelado', 'Cancelado'), ('fallido', 'Fallido')]

    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name='ticket_purchases', verbose_name='Evento')
    codigo = models.UUIDField('Código', default=uuid.uuid4, unique=True, editable=False)
    nombre = models.CharField('Nombre', max_length=100)
    email = models.EmailField('Correo')
    telefono = models.CharField('Teléfono', max_length=30, blank=True)
    idioma = models.CharField('Idioma', max_length=2, default='en')
    cantidad = models.PositiveSmallIntegerField('Boletos', validators=[MinValueValidator(1)])
    precio_unitario = models.DecimalField('Precio unitario', max_digits=8, decimal_places=2)
    monto_total = models.DecimalField('Total', max_digits=10, decimal_places=2)
    estado = models.CharField('Estado', max_length=10, choices=ESTADOS, default='pendiente')
    stripe_checkout_session_id = models.CharField(max_length=255, blank=True, db_index=True)
    stripe_payment_intent_id = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField('Creado', auto_now_add=True)
    paid_at = models.DateTimeField('Pagado el', blank=True, null=True)
    confirmacion_enviada = models.BooleanField('Confirmación enviada', default=False)

    class Meta:
        verbose_name = 'Compra de boletos'
        verbose_name_plural = 'Compras de boletos'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.nombre} · {self.cantidad} · {self.event}'

    @property
    def folio(self):
        return str(self.codigo).split('-')[0].upper()


class SendLogBase(models.Model):
    subscriber = models.ForeignKey(Subscriber, on_delete=models.CASCADE, verbose_name='Suscriptor')
    enviado = models.BooleanField('Enviado', default=False)
    intentos = models.PositiveSmallIntegerField('Intentos', default=0)
    error = models.TextField('Error', blank=True)
    fecha = models.DateTimeField('Fecha', auto_now=True)

    class Meta:
        abstract = True
        ordering = ['-fecha']

    def __str__(self):
        return f'{self.event} → {self.subscriber}'


class EventAnnouncementSendLog(SendLogBase):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, verbose_name='Evento', related_name='logs_anuncio')

    class Meta(SendLogBase.Meta):
        verbose_name = 'Registro de anuncio'
        verbose_name_plural = 'Registros de anuncios'
        constraints = [models.UniqueConstraint(fields=['event', 'subscriber'], name='aura_anuncio_unico')]


class EventReminderSendLog(SendLogBase):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, verbose_name='Evento', related_name='logs_recordatorio')

    class Meta(SendLogBase.Meta):
        verbose_name = 'Registro de recordatorio'
        verbose_name_plural = 'Registros de recordatorios'
        constraints = [models.UniqueConstraint(fields=['event', 'subscriber'], name='aura_recordatorio_unico')]
