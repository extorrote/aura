"""Límite de envíos y pagos con Stripe. El reCAPTCHA está en forms.py."""
import json
import logging

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from .models import Event, EventTicketPurchase
from .utils import traducir

logger = logging.getLogger(__name__)


# ============================================================
# ANTI-SPAM
# ============================================================
def ip_cliente(request):
    # Detrás de Cloudflare la IP real llega en CF-Connecting-IP
    return (request.META.get('HTTP_CF_CONNECTING_IP') or request.META.get('HTTP_X_REAL_IP')
            or request.META.get('REMOTE_ADDR') or 'x')


def demasiados_envios(request, accion, limite=5, segundos=3600):
    clave = f'aura:{accion}:{ip_cliente(request)}'
    cache.add(clave, 0, segundos)
    try:
        return cache.incr(clave) > limite
    except ValueError:
        return False


# ============================================================
# STRIPE CHECKOUT
# ============================================================
class SinBoletos(Exception):
    pass


def crear_checkout(evento, datos, idioma):
    """Aparta los boletos y devuelve la URL de pago de Stripe."""
    import stripe

    with transaction.atomic():
        # Bloquea el evento: dos personas no pueden apartar el último boleto a la vez
        ev = Event.objects.select_for_update().get(pk=evento.pk)
        if not ev.venta_abierta or not ev.hay_tickets_disponibles(datos['cantidad']):
            raise SinBoletos
        compra = EventTicketPurchase.objects.create(
            event=ev, nombre=datos['nombre'], email=datos['email'], telefono=datos['telefono'], idioma=idioma,
            cantidad=datos['cantidad'], precio_unitario=ev.precio_preventa,
            monto_total=ev.precio_preventa * datos['cantidad'])

    titulo = traducir(ev, 'title')
    try:
        sesion = stripe.checkout.Session.create(
            api_key=settings.STRIPE_SECRET_KEY,
            mode='payment',
            payment_method_types=['card'],
            line_items=[{
                'quantity': compra.cantidad,
                'price_data': {
                    'currency': 'mxn', 'unit_amount': int(compra.precio_unitario * 100),
                    'product_data': {'name': titulo, 'description': f'{ev.date:%Y-%m-%d} · Aura Beach Club'},
                },
            }],
            customer_email=compra.email,
            locale='es' if idioma == 'es' else 'en',
            client_reference_id=str(compra.codigo),
            metadata={'codigo': str(compra.codigo)},
            expires_at=int(timezone.now().timestamp()) + 31 * 60,
            success_url=settings.SITE_URL + reverse('ticket_success', args=[compra.codigo]),
            cancel_url=settings.SITE_URL + ev.get_absolute_url() + '#tickets',
        )
    except Exception:
        compra.estado = 'fallido'
        compra.save(update_fields=['estado'])
        raise
    compra.stripe_checkout_session_id = sesion.id
    compra.save(update_fields=['stripe_checkout_session_id'])
    return sesion.url


def procesar_webhook(cuerpo, firma):
    """Valida la firma de Stripe y actualiza la compra. Se puede recibir repetido sin problema."""
    import stripe

    stripe.WebhookSignature.verify_header(cuerpo.decode('utf-8'), firma, settings.STRIPE_WEBHOOK_SECRET, tolerance=300)
    aviso = json.loads(cuerpo)
    sesion = aviso['data']['object']
    codigo = (sesion.get('metadata') or {}).get('codigo')
    if not codigo or not aviso['type'].startswith('checkout.session.'):
        return      # la cuenta de Stripe puede tener ventas de otros proyectos

    enviar = False
    with transaction.atomic():
        compra = EventTicketPurchase.objects.select_for_update().filter(codigo=codigo).first()
        if compra is None:
            return
        if sesion.get('payment_status') == 'paid' and aviso['type'] != 'checkout.session.expired':
            if compra.estado != 'pagado':
                compra.estado, compra.paid_at = 'pagado', timezone.now()
                compra.stripe_payment_intent_id = sesion.get('payment_intent') or ''
                compra.save()
            enviar = not compra.confirmacion_enviada
        elif aviso['type'] == 'checkout.session.expired' and compra.estado == 'pendiente':
            compra.estado = 'cancelado'
            compra.save(update_fields=['estado'])

    if enviar:
        from .emails import confirmar_compra
        if confirmar_compra(compra):
            EventTicketPurchase.objects.filter(pk=compra.pk).update(confirmacion_enviada=True)
