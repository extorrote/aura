from django import forms
from django.contrib import admin, messages
from django.contrib.auth.models import Group
from django.db import models
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import path, reverse
from django.utils.html import format_html

from .models import (
    FAQ, ContactMessage, Event, EventAnnouncementSendLog, EventReminderSendLog, EventTicketPurchase, GalleryImage,
    MenuCategory, MenuItem, OpeningHour, Section, SectionImage, SiteSettings, Space, Subscriber,
)
from .utils import contraste

admin.site.site_header = 'Aura Beach Club'
admin.site.site_title = 'Aura Beach Club'
admin.site.index_title = 'Panel de administración'
admin.site.unregister(Group)


def miniatura(imagen, alto=60):
    if not imagen:
        return '-'
    try:
        from sorl.thumbnail import get_thumbnail
        url = get_thumbnail(imagen, f'x{alto * 2}').url
    except Exception:
        url = imagen.url
    return format_html('<img src="{}" height="{}" alt="">', url, alto)


class ConFoto(admin.ModelAdmin):
    """Muestra la foto en la lista y dentro del registro."""
    readonly_fields = ('vista_previa',)

    @admin.display(description='Foto')
    def foto_mini(self, obj):
        return miniatura(obj.image)

    @admin.display(description='Vista previa')
    def vista_previa(self, obj):
        return miniatura(obj.image, 180) if obj.pk else 'Guarda para ver la foto.'


# ============================================================
# CONFIGURACIÓN DEL SITIO
# ============================================================
class OpeningHourInline(admin.TabularInline):
    model = OpeningHour
    extra = 0
    max_num = 7


class SiteSettingsForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = '__all__'
        widgets = {c: forms.TextInput(attrs={'type': 'color'}) for c in ('color_texto', 'color_arena', 'color_dorado')}


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    form = SiteSettingsForm
    inlines = [OpeningHourInline]
    fieldsets = (
        ('Negocio', {'fields': ('nombre', 'lugar', 'logo', 'rango_precios')}),
        ('Contacto y reservaciones', {'fields': ('telefono', 'whatsapp', 'email', 'email_reservas', 'url_reservas')}),
        ('Portada y videos', {'fields': ('hero_video', 'hero_video_url', 'hero_poster',
                                         'video_2', 'video_2_url', 'video_2_poster')}),
        ('Menús en PDF', {
            'description': 'Si subes un PDF aquí, reemplaza al que está en static/menus/.',
            'fields': (('menu_en_pdf', 'menu_es_pdf'), ('drinks_en_pdf', 'drinks_es_pdf'))}),
        ('Redes sociales', {'description': 'Las que dejes vacías no se muestran.',
                            'fields': ('instagram', 'facebook', 'youtube', 'x_twitter', 'tiktok', 'google_perfil')}),
        ('Ubicación', {'fields': ('direccion', 'colonia', 'estado', 'codigo_postal', ('latitud', 'longitud'),
                                  'maps_embed_url', 'como_llegar', 'como_llegar_es')}),
        ('Nota del horario', {'description': 'Los días y horas se editan hasta abajo.',
                              'fields': ('nota_horario', 'nota_horario_es')}),
        ('Colores', {'classes': ('collapse',), 'fields': ('color_texto', 'color_arena', 'color_dorado')}),
        ('Google y redes (SEO)', {'classes': ('collapse',), 'fields': (
            'seo_title', 'seo_title_es', 'seo_description', 'seo_description_es', 'og_image',
            'google_verification', 'bing_verification')}),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        # Un solo registro: entra directo a editarlo
        return HttpResponseRedirect(reverse('admin:auraApp_sitesettings_change', args=[SiteSettings.load().pk]))

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        pares = [('texto sobre blanco', obj.color_texto, '#ffffff'), ('texto sobre arena', obj.color_texto, obj.color_arena),
                 ('texto sobre dorado', obj.color_texto, obj.color_dorado)]
        for nombre, a, b in pares:
            if contraste(a, b) < 4.5:
                messages.warning(request, f'Poco contraste en {nombre} ({contraste(a, b):.1f}:1, mínimo 4.5:1). '
                                          'Se guardó, pero cuesta leerlo.')


# ============================================================
# CONTENIDO
# ============================================================
class SectionImageInline(admin.TabularInline):
    model = SectionImage
    extra = 0


@admin.register(Section)
class SectionAdmin(ConFoto):
    list_display = ('__str__', 'title_es', 'foto_mini', 'visible')
    list_editable = ('visible',)
    search_fields = ('title', 'title_es', 'body', 'body_es')
    fieldsets = (
        (None, {'fields': ('clave', 'visible')}),
        ('Inglés', {'fields': ('title', 'body', 'button')}),
        ('Español', {'fields': ('title_es', 'body_es', 'button_es')}),
        ('Botón e imagen', {'fields': ('button_url', 'image', 'vista_previa', 'image_alt', 'image_alt_es')}),
    )

    def get_inlines(self, request, obj):
        return [SectionImageInline] if obj and obj.clave == 'home_intro' else []

    def get_readonly_fields(self, request, obj=None):
        return ('vista_previa', 'clave') if obj else ('vista_previa',)


@admin.register(Space)
class SpaceAdmin(ConFoto):
    list_display = ('__str__', 'foto_mini', 'orden', 'activo')
    list_editable = ('orden', 'activo')


class VariosArchivosInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class VariasFotosField(forms.ImageField):
    def clean(self, data, initial=None):
        archivos = data if isinstance(data, (list, tuple)) else [data]
        return [super(VariasFotosField, self).clean(a, initial) for a in archivos]


class SubirVariasForm(forms.Form):
    fotos = VariasFotosField(widget=VariosArchivosInput(attrs={'multiple': True, 'accept': 'image/*'}), label='Fotos')
    categoria = forms.ChoiceField(choices=GalleryImage.CATEGORIAS, label='Categoría')
    en_inicio = forms.BooleanField(required=False, label='Mostrarlas también en inicio')


@admin.register(GalleryImage)
class GalleryImageAdmin(ConFoto):
    list_display = ('__str__', 'foto_mini', 'categoria', 'en_inicio', 'orden', 'activo')
    list_editable = ('categoria', 'en_inicio', 'orden', 'activo')
    list_filter = ('categoria', 'en_inicio', 'activo')
    change_list_template = 'admin/auraApp/galleryimage/change_list.html'

    def get_urls(self):
        return [path('subir-varias/', self.admin_site.admin_view(self.subir_varias),
                     name='auraApp_galleryimage_varias')] + super().get_urls()

    def subir_varias(self, request):
        if not self.has_add_permission(request):
            return HttpResponseRedirect(reverse('admin:index'))
        form = SubirVariasForm(request.POST or None, request.FILES or None)
        if request.method == 'POST' and form.is_valid():
            for foto in form.cleaned_data['fotos']:
                GalleryImage.objects.create(image=foto, categoria=form.cleaned_data['categoria'],
                                            en_inicio=form.cleaned_data['en_inicio'])
            messages.success(request, f'Se subieron {len(form.cleaned_data["fotos"])} fotos ya optimizadas.')
            return HttpResponseRedirect(reverse('admin:auraApp_galleryimage_changelist'))
        return render(request, 'admin/auraApp/galleryimage/subir_varias.html', {
            **self.admin_site.each_context(request), 'form': form, 'opts': self.model._meta,
            'title': 'Subir varias fotos'})


class MenuItemInline(admin.StackedInline):
    model = MenuItem
    extra = 0
    show_change_link = True
    fields = (('name', 'name_es', 'precio'), ('description', 'description_es'), ('image', 'orden', 'destacado', 'activo'))
    formfield_overrides = {models.TextField: {'widget': forms.Textarea(attrs={'rows': 2, 'cols': 50})}}


@admin.register(MenuCategory)
class MenuCategoryAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'name', 'tipo', 'orden', 'activo')
    list_editable = ('orden', 'activo')
    list_filter = ('tipo',)
    inlines = [MenuItemInline]


@admin.register(MenuItem)
class MenuItemAdmin(ConFoto):
    """Lista rápida para cambiar precios sin entrar a cada platillo."""
    list_display = ('__str__', 'categoria', 'precio', 'destacado', 'activo', 'foto_mini')
    list_editable = ('precio', 'destacado', 'activo')
    list_filter = ('categoria', 'destacado', 'activo')
    list_select_related = ('categoria',)
    search_fields = ('name', 'name_es', 'description', 'description_es')
    list_per_page = 100


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'orden', 'activo')
    list_editable = ('orden', 'activo')


# ============================================================
# EVENTOS
# ============================================================
@admin.register(Event)
class EventAdmin(ConFoto):
    list_display = ('__str__', 'foto_mini', 'date', 'time', 'publicado', 'tickets_status', 'estado_correos')
    list_editable = ('publicado',)
    search_fields = ('title', 'title_es', 'lineup')
    list_filter = ('publicado', 'date', 'venta_online_activa')
    date_hierarchy = 'date'
    readonly_fields = ('vista_previa', 'estado_correos')
    actions = ['enviar_prueba']
    fieldsets = (
        ('Imagen y fecha', {
            'description': 'Con esto basta para publicar. El título y la fecha ayudan a que el evento salga en Google.',
            'fields': ('image', 'vista_previa', 'title', 'title_es', 'date', 'time', 'lineup', 'publicado')}),
        ('Detalles (opcional)', {'fields': ('description', 'description_es', 'duration', 'address',
                                            'special_notes', 'special_notes_es', 'slug')}),
        ('Correo a suscriptores', {'fields': ('avisar_suscriptores', 'estado_correos')}),
        ('Link externo de boletos (opcional)', {
            'classes': ('collapse',), 'fields': ('ticket_link',),
            'description': 'Usa esto SOLO si vendes en otro sitio (por ejemplo un Stripe Payment Link).'}),
        ('Venta de boletos en el sitio (Stripe)', {
            'classes': ('collapse',), 'fields': ('venta_online_activa', 'precio_preventa', 'precio_puerta', 'limite_tickets')}),
    )

    @admin.display(description='Boletos')
    def tickets_status(self, obj):
        if not obj.venta_online_activa:
            return '-'
        limite = 'sin límite' if obj.limite_tickets is None else f'de {obj.limite_tickets}'
        return f'{obj.tickets_vendidos()} vendidos, {limite}'

    @admin.display(description='Correos')
    def estado_correos(self, obj):
        if not obj.pk or not obj.avisar_suscriptores:
            return '-'
        anuncio = 'enviado' if obj.anuncio_enviado else ('en cola' if obj.anuncio_en_cola else 'pendiente')
        recordatorio = 'enviado' if obj.recordatorio_enviado else 'pendiente'
        return f'Anuncio: {anuncio}. Recordatorio: {recordatorio}.'

    @admin.action(description='Enviarme una prueba del anuncio y del recordatorio')
    def enviar_prueba(self, request, queryset):
        from .emails import correo_evento
        if not request.user.email:
            messages.error(request, 'Tu usuario no tiene correo. Agrégalo en Usuarios y vuelve a intentar.')
            return
        for idioma in ('en', 'es'):
            yo = Subscriber(nombre=request.user.first_name, email=request.user.email, idioma=idioma)
            for ev in queryset[:3]:
                try:
                    correo_evento(ev, yo, 'anuncio').send()
                    if ev.date:
                        correo_evento(ev, yo, 'recordatorio').send()
                except Exception as e:
                    messages.error(request, f'No se pudo enviar: {e}')
                    return
        messages.success(request, f'Prueba enviada a {request.user.email} en inglés y español.')


class SoloLectura(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(EventTicketPurchase)
class EventTicketPurchaseAdmin(SoloLectura):
    list_display = ('folio', 'nombre', 'email', 'event', 'cantidad', 'monto_total', 'estado', 'created_at')
    list_filter = ('estado', 'event')
    list_select_related = ('event',)
    search_fields = ('nombre', 'email', 'codigo')

    def has_delete_permission(self, request, obj=None):
        return False


class SendLogAdmin(SoloLectura):
    list_display = ('event', 'subscriber', 'enviado', 'intentos', 'error', 'fecha')
    list_filter = ('enviado', 'event')
    list_select_related = ('event', 'subscriber')
    search_fields = ('subscriber__email', 'subscriber__nombre')


admin.site.register(EventAnnouncementSendLog, SendLogAdmin)
admin.site.register(EventReminderSendLog, SendLogAdmin)


# ============================================================
# PERSONAS
# ============================================================
@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'motivo', 'fecha', 'hora', 'personas', 'telefono', 'email', 'atendido', 'created_at')
    list_editable = ('atendido',)
    list_filter = ('atendido', 'motivo', 'fecha')
    search_fields = ('nombre', 'email', 'telefono', 'mensaje')
    readonly_fields = ('motivo', 'nombre', 'email', 'telefono', 'fecha', 'hora', 'personas', 'mensaje', 'idioma', 'created_at')

    def has_add_permission(self, request):
        return False


@admin.register(Subscriber)
class SubscriberAdmin(admin.ModelAdmin):
    list_display = ('email', 'nombre', 'idioma', 'activo', 'fecha_suscripcion')
    list_editable = ('activo',)
    list_filter = ('activo', 'idioma')
    search_fields = ('email', 'nombre')


# ============================================================
# También se editan dentro de Configuración y Secciones; aquí quedan como acceso directo
# ============================================================
@admin.register(OpeningHour)
class OpeningHourAdmin(admin.ModelAdmin):
    list_display = ('dia', 'cerrado', 'abre', 'cierra')
    list_editable = ('cerrado', 'abre', 'cierra')


@admin.register(SectionImage)
class SectionImageAdmin(ConFoto):
    list_display = ('__str__', 'section', 'foto_mini', 'orden')
    list_editable = ('orden',)
    list_select_related = ('section',)