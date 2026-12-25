"""
Una sola pasada: anuncios de eventos nuevos y recordatorios 2 días antes.
Prográmalo en PythonAnywhere > Tasks (diario o cada hora):

/home/ProyectoDigital/.virtualenvs/venv/bin/python -u /home/ProyectoDigital/aura/manage.py send_pending_all --batch-size=400
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from auraApp.models import Event


class Command(BaseCommand):
    help = 'Envía anuncios de eventos en cola y recordatorios de los eventos que son en 2 días o menos.'

    def add_arguments(self, parser):
        parser.add_argument('--batch-size', type=int, default=400,
                            help='Máximo de correos en TODA la pasada (Gmail permite unos 500 al día).')

    def handle(self, *args, **options):
        restante = options['batch_size']
        hoy = timezone.localdate()
        vigentes = Event.objects.publicados().filter(avisar_suscriptores=True)

        # Si un evento ya pasó, su anuncio pendiente se cancela
        Event.objects.filter(anuncio_en_cola=True, date__lt=hoy).update(anuncio_en_cola=False)

        # "2 días o menos" en vez de "exactamente 2": si la tarea falla un día, el recordatorio sale al siguiente.
        # Se salta si el evento se creó hace menos de 24 h: ese suscriptor acaba de recibir el anuncio.
        vigentes.filter(
            date__gt=hoy, date__lte=hoy + timedelta(days=2), recordatorio_enviado=False,
            created_at__lte=timezone.now() - timedelta(hours=24),
        ).update(recordatorio_en_cola=True)

        # Primero los recordatorios: son los que tienen prisa
        recordatorios = vigentes.filter(recordatorio_en_cola=True, recordatorio_enviado=False, date__gt=hoy).order_by('date')
        # Si ya le toca recordatorio, el anuncio sobra: nadie recibe dos correos del mismo evento el mismo día
        anuncios = vigentes.filter(
            anuncio_en_cola=True, anuncio_enviado=False, recordatorio_en_cola=False, recordatorio_enviado=False,
        ).filter(Q(date__gte=hoy) | Q(date__isnull=True)).order_by('date')

        algo = False
        for tipo, eventos in (('Recordatorio', recordatorios), ('Anuncio', anuncios)):
            for evento in list(eventos):
                if restante <= 0:
                    self.stdout.write('Se llegó al límite de esta pasada; el resto sale en la siguiente.')
                    return
                funcion = (evento.enviar_recordatorio_a_suscriptores if tipo == 'Recordatorio'
                           else evento.enviar_anuncio_a_suscriptores)
                enviados, fallidos = funcion(batch_size=restante)
                restante -= enviados + fallidos
                algo = True
                self.stdout.write(f'{tipo} #{evento.pk} "{evento}": {enviados} enviados, {fallidos} fallidos.')
        if not algo:
            self.stdout.write('Nada pendiente.')
