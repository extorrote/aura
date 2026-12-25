import re

from django import forms
from django.conf import settings
from django.utils import timezone
from django_recaptcha.fields import ReCaptchaField
from django_recaptcha.widgets import ReCaptchaV3

from .models import ContactMessage, EventTicketPurchase, Subscriber
from .utils import es_espanol

# ─── APAGADOR ─────────────────────────────────────────────────────────────────
# False = sin reCAPTCHA en todo el sitio. Con DEBUG = True (localhost) ya está apagado solo.
RECAPTCHA_ENABLED = False


def recaptcha_activo():
    """La misma regla para el servidor (forms) y la página (context_processors)."""
    return RECAPTCHA_ENABLED and not settings.DEBUG


def _(en, es):
    return es if es_espanol() else en


# ─── FILTROS DE SPAM ──────────────────────────────────────────────────────────
# Todos con \b (palabra completa): sin eso, "seo" bloquea "deseo", "paseo" y "museo".

LINKS = [
    r'https?://',
    r'\bwww\.',
    r'<[a-z][^>]*>',
    r'\b[\w-]+\.(com|net|org|io|pro|mx|co|info|biz|us|tv|club|xyz|online|site|shop)\b',
]

# Una sola de estas bloquea el mensaje
SPAM_DIRECTO = [
    r'\b(seo|search engines?|search index|backlinks?|keyword ranking|google ranking|organic traffic)\b',
    r'\b(online visibility|rank higher|top of google|first page of google|visible in search|online search results)\b',
    r'\b(digital marketing|marketing agency|backend analysis|add ?your ?website|addwebsite|web design services)\b',
    r'\b(viagra|cialis|casino|crypto|bitcoin|forex)\b',
    r'\b(posicionamiento (web|en google)|primera p[aá]gina de google|marketing digital|tr[aá]fico org[aá]nico)\b',
]

# Estas también las usa un cliente real, así que hacen falta 2 distintas para bloquear
SPAM_DUDOSO = [
    r'\bour (service|services|company|agency)\b', r'\bwe can help\b', r'\bwe recently\b', r'\bfree offer\b',
    r'\bclick here\b', r'\bvisit us\b', r'\bpromo\b', r'\binvestment\b', r'\bloans?\b', r'\bwinner\b', r'\bcheap\b',
    r'\byour (website|site|business)\b', r'\bquick call\b',
    r'\bnuestros servicios\b', r'\bnuestra (agencia|empresa)\b', r'\btu (sitio|p[aá]gina) web\b', r'\bpr[eé]stamos?\b',
]

DOMINIOS_SPAM = r'(^|[.-])((seo|casino|crypto)\b|backlinks?|addwebsite|submitsite|indexing)|webtraffic|searchindex|search-'

EMAIL = r'[\w.+-]+@[\w-]+(\.[\w-]+)+'


def _coincide(patrones, texto):
    return sum(bool(re.search(p, texto)) for p in patrones)


def es_nombre_spam(texto):
    return bool(_coincide(LINKS + SPAM_DIRECTO, (texto or '').lower()))


def es_mensaje_spam(texto):
    # Quita los correos antes de buscar links, para que "gmail.com" no cuente como link
    texto = re.sub(EMAIL, ' ', (texto or '').lower())
    return bool(_coincide(LINKS + SPAM_DIRECTO, texto)) or _coincide(SPAM_DUDOSO, texto) >= 2


# ─── MIXINS ───────────────────────────────────────────────────────────────────

class HoneypotMixin:
    """
    El campo trampa "website" está escrito a mano en _trampa.html; un humano nunca lo ve.
    Si viene lleno, la view responde "gracias" sin guardar nada: así el bot no aprende.
    """

    @property
    def es_bot(self):
        return bool((self.data.get('website') or '').strip())


class RecaptchaMixin(HoneypotMixin):
    """
    Agrega el campo captcha en producción. La action debe ser igual a data-form en la template.
    action y required_score van en el constructor de ReCaptchaV3, no en attrs.
    """
    recaptcha_action = 'submit'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if recaptcha_activo():
            self.fields['captcha'] = ReCaptchaField(widget=ReCaptchaV3(
                action=self.recaptcha_action,
                required_score=getattr(settings, 'RECAPTCHA_REQUIRED_SCORE', 0.5)))

    def clean_nombre(self):
        nombre = self.cleaned_data.get('nombre', '')
        if es_nombre_spam(nombre):
            raise forms.ValidationError(_('Enter only your name.', 'Escribe solo tu nombre.'))
        return nombre

    def clean_email(self):
        email = self.cleaned_data.get('email', '')
        if re.search(DOMINIOS_SPAM, email.rpartition('@')[2].lower()):
            raise forms.ValidationError(_('We cannot accept this email. Use another one.',
                                          'No podemos aceptar este correo. Usa otro.'))
        return email


def _mensajes(form):
    """Errores en el idioma de la página, con instrucciones claras."""
    for campo in form.fields.values():
        campo.error_messages['required'] = _('Please fill in this field.', 'Llena este campo.')
        if 'invalid' in campo.error_messages:
            campo.error_messages['invalid'] = _('Check this value.', 'Revisa este dato.')
    form.fields['email'].error_messages['invalid'] = _(
        'Enter an email like name@example.com.', 'Escribe un correo como nombre@ejemplo.com.')


# ─── FORMULARIOS ──────────────────────────────────────────────────────────────

class ContactForm(RecaptchaMixin, forms.ModelForm):
    recaptcha_action = 'contact'

    class Meta:
        model = ContactMessage
        fields = ['motivo', 'nombre', 'email', 'telefono', 'fecha', 'hora', 'personas', 'mensaje']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _mensajes(self)
        self.fields['mensaje'].max_length = 3000

    @property
    def motivos(self):
        """Opciones con su texto en el idioma de la página."""
        return [('reservation', _('Table reservation', 'Reservar mesa')),
                ('group', _('Group or celebration', 'Grupo o celebración')),
                ('general', _('General question', 'Información'))]

    def clean_mensaje(self):
        mensaje = self.cleaned_data.get('mensaje', '')
        if es_mensaje_spam(mensaje):
            raise forms.ValidationError(_('Links and promotional messages are not allowed.',
                                          'No se permiten links ni mensajes promocionales.'))
        return mensaje

    def clean_personas(self):
        personas = self.cleaned_data.get('personas')
        if personas is not None and not 1 <= personas <= 500:
            raise forms.ValidationError(_('Enter between 1 and 500 guests.', 'Escribe entre 1 y 500 personas.'))
        return personas

    def clean_fecha(self):
        fecha = self.cleaned_data.get('fecha')
        if fecha and fecha < timezone.localdate():
            raise forms.ValidationError(_('Choose today or a later date.', 'Elige hoy o una fecha posterior.'))
        return fecha

    def clean(self):
        datos = super().clean()
        if datos.get('motivo') == 'reservation':
            for campo in ('fecha', 'personas'):
                if not datos.get(campo) and campo not in self.errors:
                    self.add_error(campo, _('We need this to book your table.', 'Lo necesitamos para apartar tu mesa.'))
        elif (datos.get('motivo') == 'general' and 'mensaje' not in self.errors
              and len(datos.get('mensaje', '').strip()) < 10):
            self.add_error('mensaje', _('Tell us how we can help.', 'Cuéntanos en qué te ayudamos.'))
        return datos


class SubscribeForm(RecaptchaMixin, forms.Form):
    recaptcha_action = 'subscribe'

    nombre = forms.CharField(max_length=100, required=False)
    email = forms.EmailField(max_length=254)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _mensajes(self)

    def guardar(self, idioma):
        email = self.cleaned_data['email'].lower()
        sub = Subscriber.objects.filter(email__iexact=email).first()
        if sub is None:
            return Subscriber.objects.create(email=email, nombre=self.cleaned_data['nombre'], idioma=idioma)
        if not sub.activo:
            sub.activo, sub.idioma = True, idioma
            sub.save(update_fields=['activo', 'idioma'])
        return sub


class TicketForm(HoneypotMixin, forms.ModelForm):
    class Meta:
        model = EventTicketPurchase
        fields = ['nombre', 'email', 'telefono', 'cantidad']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _mensajes(self)

    def clean_cantidad(self):
        cantidad = self.cleaned_data['cantidad']
        if not 1 <= cantidad <= 20:
            raise forms.ValidationError(_('Choose between 1 and 20 tickets.', 'Elige entre 1 y 20 boletos.'))
        return cantidad
