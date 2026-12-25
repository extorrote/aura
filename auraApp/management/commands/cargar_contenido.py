"""
Llena el sitio con contenido inicial: textos en 2 idiomas, menú, preguntas, horario, fotos y videos de stock.

    py manage.py cargar_contenido

Se puede correr varias veces: nunca cambia lo que ya editaste en el admin, solo agrega lo que falta.
Las fotos son de Unsplash (licencia gratuita para uso comercial) y se guardan en media/ ya optimizadas.
"""
import datetime
import urllib.request

from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from auraApp.models import (
    FAQ, Event, GalleryImage, MenuCategory, MenuItem, OpeningHour, Section, SectionImage, SiteSettings, Space,
)

from ._menu_inicial import DESTACADOS, MENU

MAPA = ('https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d3730.19176633934!2d-105.50553532471034'
        '!3d20.783528396156335!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x8421134e09939071%3A0x11a3612854d6517b'
        '!2sAURA%20BEACH%20CLUB!5e0!3m2!1ses!2smx!4v1798127841725!5m2!1ses!2smx')

AJUSTES = {
    'instagram': 'https://www.instagram.com/aurapuntamita/',
    'facebook': 'https://www.facebook.com/aurapuntamita',
    # De ejemplo: confirma con el cliente que existan antes de publicar
    'youtube': 'https://www.youtube.com/@aurapuntamita',
    'x_twitter': 'https://x.com/aurapuntamita',
    'google_perfil': 'https://www.google.com/maps/search/?api=1&query=AURA+BEACH+CLUB+Punta+Negra+Nayarit',
    'maps_embed_url': MAPA,
    'hero_video_url': 'https://assets.mixkit.co/videos/31728/31728-720.mp4',
    'video_2_url': 'https://assets.mixkit.co/videos/25458/25458-720.mp4',
    'seo_title': 'Aura Beach Club | Beachfront Dining & DJs in Punta Mita',
    'seo_title_es': 'Aura Beach Club | Restaurante frente al mar en Punta Mita',
    'seo_description': 'Beachfront seafood, signature cocktails and live DJ sets on Playa Careyeros, near Punta Mita, Nayarit. '
                       'Open Thursday to Monday. Book your table.',
    'seo_description_es': 'Mariscos frente al mar, coctelería de autor y DJs en vivo en Playa Careyeros, cerca de Punta Mita, '
                          'Nayarit. Abierto de jueves a lunes. Reserva tu mesa.',
    'como_llegar': 'We are on Rinconada Careyeros in Punta Negra, on the beach between Punta de Mita and Higuera Blanca. '
                   'The last stretch is an unpaved road, so take it slowly.',
    'como_llegar_es': 'Estamos en Rinconada Careyeros, en Punta Negra, sobre la playa entre Punta de Mita e Higuera Blanca. '
                      'El último tramo es de terracería: maneja despacio.',
}

# clave: (título en, título es, texto en, texto es, botón en, botón es, foto, alt en, alt es)
SECCIONES = {
    'home_intro': ('Aura Beach Club, on the sand near Punta Mita', 'Aura Beach Club, sobre la arena cerca de Punta Mita',
        'Lunch that turns into sunset, and sunset that turns into music. Aura sits right on Playa Careyeros, a quiet beach on the Riviera Nayarit, with a seafood kitchen, signature cocktails and live DJ sets.',
        'Una comida que se vuelve atardecer, y un atardecer que se vuelve música. Aura está sobre Playa Careyeros, una playa tranquila de la Riviera Nayarit, con cocina de mar, coctelería de autor y DJs en vivo.',
        'Upcoming events', 'Próximos eventos', None, '', ''),
    'home_events': ('Upcoming events', 'Próximos eventos',
        'See who is playing by the ocean and save your spot.', 'Mira quién toca frente al mar y aparta tu lugar.', 'All events', 'Todos los eventos', None, '', ''),
    'home_spaces': ('Spaces', 'Espacios',
        'Stay by the water, take a table for dinner, or sit close to the DJ.', 'Quédate junto al mar, toma una mesa para cenar o siéntate cerca del DJ.', 'Reserve', 'Reservar', None, '', ''),
    'home_wide': ('', '', '', '', '', '', '1689825199899-c57cc46c2a9a', 'Aerial view of a sandy beach lined with palm trees', 'Vista aérea de una playa de arena con palmeras'),
    'home_dining': ('Lunch and dinner by the ocean', 'Comida y cena frente al mar',
        'The kitchen starts with what the Pacific gives: aguachiles, ceviche, oysters from the bay, and zarandeado fish cooked over embers in the style of Nayarit.\n\nThere is also sushi, prime cuts and handmade desserts, so everyone at the table finds something.',
        'La cocina empieza con lo que da el Pacífico: aguachiles, ceviche, ostiones de la bahía y pescado zarandeado a las brasas, al estilo de Nayarit.\n\nTambién hay sushi, cortes y postres hechos en casa, para que todos en la mesa encuentren algo.',
        'See the menu', 'Ver el menú', '1535980156496-87fc2cfcb832', 'Grilled octopus with potatoes on a light blue plate', 'Pulpo a la parrilla con papas en un plato azul claro'),
    'home_banner': ('Celebrate at Aura', 'Celebra en Aura',
        'Birthdays, groups and special dates. Tell us your plan and we will reply with options.', 'Cumpleaños, grupos y fechas especiales. Cuéntanos tu plan y te respondemos con opciones.',
        'Plan a celebration', 'Planear una celebración', '1760994654781-e762b08cc92d', 'Beach with palm trees and thatched palapas', 'Playa con palmeras y palapas'),
    'home_music': ('Live sets until the sun is gone', 'Sets en vivo hasta que se va el sol',
        'Music at Aura follows the day: easy at lunch, warmer at sunset, and up when the night starts. Guest DJs are announced on our events page and on Instagram.',
        'La música en Aura sigue el ritmo del día: tranquila en la comida, más cálida al atardecer y arriba cuando empieza la noche. Los DJs invitados se anuncian en eventos y en Instagram.',
        'See events', 'Ver eventos', None, '', ''),
    'home_visit': ('Plan your visit', 'Planea tu visita', '', '', 'Reserve a table', 'Reservar mesa', None, '', ''),
    'about_hero': ('About Aura Beach Club', 'Sobre Aura Beach Club', '', '', '', '', '1778659924442-3680bb072b30', 'Daybeds under palm trees on white sand', 'Camastros bajo palmeras sobre arena blanca'),
    'about_story': ('A new definition of luxury by the sea', 'Una nueva definición de lujo frente al mar',
        'Aura brings together three things: dining, mixology and live DJ sets, a few steps from the Pacific.\n\nThe kitchen serves lunch and dinner. The bar has its own list of signature cocktails, such as the Aura Tropical with passion fruit and mango, and mocktails made with the same care.',
        'Aura reúne tres cosas: cocina, mixología y DJs en vivo, a unos pasos del Pacífico.\n\nLa cocina sirve comida y cena. La barra tiene su propia carta de autor, como el Aura Tropical con maracuyá y mango, y mocktails hechos con el mismo cuidado.',
        'See the menu', 'Ver el menú', '1688207858730-c8e5d6431c97', 'Mint cocktail with a green umbrella in front of the sea', 'Cóctel con menta y sombrilla verde frente al mar'),
    'about_place': ('Playa Careyeros', 'Playa Careyeros',
        'Careyeros is a long beach of soft, light sand between Punta de Mita and Higuera Blanca, about 45 minutes north of Puerto Vallarta. The water is often calm, and sunset is the best hour of the day.',
        'Careyeros es una playa larga de arena suave y clara entre Punta de Mita e Higuera Blanca, a unos 45 minutos al norte de Puerto Vallarta. El mar suele estar tranquilo y el atardecer es la mejor hora del día.',
        'How to get here', 'Cómo llegar', '1785144353324-7f5684bcace2', 'Sunset over a beach', 'Atardecer sobre una playa'),
    'menu_hero': ('Menu', 'Menú', 'Seafood, grill, sushi and signature cocktails. Prices in Mexican pesos.', 'Mariscos, grill, sushi y coctelería de autor. Precios en pesos mexicanos.', '', '', '1769830644804-0ede2ee32a62', 'Tuna tartare with mango and avocado', 'Tartar de atún con mango y aguacate'),
    'events_hero': ('Events', 'Eventos', 'Live DJ sets and special nights by the ocean.', 'DJs en vivo y noches especiales frente al mar.', '', '', '1790511637969-5864152f9e38', 'Beach party with purple lights at dusk', 'Fiesta en la playa con luces moradas al anochecer'),
    'gallery_hero': ('Gallery', 'Galería', '', '', '', '', '1662950267280-0cdf5f7139b4', 'People at a beach club at sunset with palm trees', 'Personas en un club de playa al atardecer, entre palmeras'),
    'contact_hero': ('Contact and reservations', 'Contacto y reservaciones', '', '', '', '', '1639244132045-94c307ff4bfc', 'Wine glasses on a table facing the sunset', 'Copas de vino en una mesa frente al atardecer'),
    'newsletter': ('Hear about events first', 'Entérate primero de los eventos', 'One email when a new event is published, and a reminder two days before.', 'Un correo cuando publicamos un evento y un recordatorio dos días antes.', 'Subscribe', 'Suscribirme', None, '', ''),
}
TRIO = [
    ('1505444832382-8ae9fc20b274', 'Hand holding a drink in front of the beach', 'Mano sosteniendo una bebida frente a la playa'),
    ('1764397576344-d273f4835f83', 'Guests dining under a palapa at sunset', 'Personas cenando bajo una palapa al atardecer'),
    ('1781455442841-1efc4877daa9', 'DJ playing records under a palapa by the sea', 'DJ tocando discos bajo una palapa junto al mar'),
]
ESPACIOS = [
    ('Beach', 'Playa', 'Daybeds and shade on the sand.', 'Camastros y sombra sobre la arena.', '1778659924442-3680bb072b30'),
    ('Restaurant', 'Restaurante', 'Tables for lunch and dinner facing the ocean.', 'Mesas para comida y cena frente al mar.', '1794407322908-79d417fd4e49'),
    ('Bar', 'Bar', 'Signature cocktails, mezcal and mocktails.', 'Coctelería de autor, mezcal y mocktails.', '1784230940881-cfd75990ad1a'),
    ('DJ booth', 'Cabina de DJ', 'Live sets from afternoon into the night.', 'Sets en vivo desde la tarde hasta la noche.', '1541126274323-dbac58d14741'),
]
GALERIA = [
    ('1782714024679-c006e10cd0ae', 'spaces', 'Outdoor lounge chairs facing the water', 'Sillones exteriores frente al agua'),
    ('1764397514323-e2fbf55e3091', 'food', 'Octopus tentacle on the grill', 'Tentáculo de pulpo en la parrilla'),
    ('1662950267280-0cdf5f7139b4', 'music', 'People at a beach club at sunset', 'Personas en un club de playa al atardecer'),
    ('1749836025995-7df372955b27', 'food', 'Cocktail served in a pineapple', 'Cóctel servido en una piña'),
    ('1531160699578-7edab6cc258e', 'beach', 'Beach umbrellas in rows seen from above', 'Sombrillas de playa en filas vistas desde arriba'),
    ('1769830644804-0ede2ee32a62', 'food', 'Tuna tartare with mango', 'Tartar de atún con mango'),
    ('1790511637969-5864152f9e38', 'music', 'Beach party with purple lights at dusk', 'Fiesta en la playa con luces moradas'),
    ('1797322595249-e16a7da4f6bb', 'food', 'Lobster tails on the grill', 'Colas de langosta a la parrilla'),
    ('1761592741858-8ace7f5dc5b3', 'food', 'Tropical cocktail in front of the sea', 'Cóctel tropical frente al mar'),
    ('1639244132045-94c307ff4bfc', 'spaces', 'Table for two at sunset', 'Mesa para dos al atardecer'),
]
PREGUNTAS = [
    ('What days and hours is Aura open?', '¿Qué días y a qué hora abre Aura?',
     'Thursday to Monday, from 1:00 PM to 9:00 PM. We close on Tuesday and Wednesday. On event nights we may close later.',
     'De jueves a lunes, de 1:00 PM a 9:00 PM. Cerramos martes y miércoles. En noches de evento podemos cerrar más tarde.'),
    ('Do you sell a day pass?', '¿Manejan day pass?',
     'No. You visit Aura for lunch or dinner, and order from the menu.', 'No. A Aura se viene a comer o a cenar, y se ordena de la carta.'),
    ('Do you serve breakfast?', '¿Sirven desayunos?', 'No, we serve lunch and dinner only.', 'No, solo servimos comida y cena.'),
    ('Is there a happy hour or a local discount?', '¿Hay happy hour o descuento para locales?',
     'No, our prices are the same all day and for everyone.', 'No, los precios son los mismos todo el día y para todos.'),
    ('How do I book a table?', '¿Cómo reservo una mesa?',
     'Send the form on our contact page, write to us on WhatsApp or call +52 322 369 3075.',
     'Envía el formulario de contacto, escríbenos por WhatsApp o llama al +52 322 369 3075.'),
]


class Command(BaseCommand):
    help = 'Carga contenido inicial (textos, menú, fotos y videos de stock). No cambia lo que ya editaste.'

    def add_arguments(self, parser):
        parser.add_argument('--sin-fotos', action='store_true', help='No descarga fotos de internet.')

    # ── Fotos ──
    def bajar(self, foto_id):
        if foto_id in self.cache:
            return self.cache[foto_id]
        url = f'https://images.unsplash.com/photo-{foto_id}?fm=jpg&w=2000&q=80&fit=max'
        try:
            peticion = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(peticion, timeout=40) as r:
                datos = r.read()
            self.stdout.write(f'  foto {foto_id[:13]} ({len(datos) // 1024} KB)')
        except OSError as e:
            self.stderr.write(f'  No se pudo bajar {foto_id}: {e}')
            datos = None
        self.cache[foto_id] = datos
        return datos

    def poner_foto(self, obj, campo, foto_id):
        """Guarda la foto si el campo está vacío. Los signals la convierten a WebP."""
        if not foto_id or self.sin_fotos or getattr(obj, campo):
            return False
        datos = self.bajar(foto_id)
        if datos:
            setattr(obj, campo, ContentFile(datos, name=f'{foto_id[:13]}.jpg'))
            obj.save()
        return bool(datos)

    def crear_con_foto(self, modelo, foto_id, **datos):
        """Para modelos donde la foto es obligatoria: sin foto no se crea."""
        contenido = None if self.sin_fotos else self.bajar(foto_id)
        if contenido:
            modelo.objects.create(image=ContentFile(contenido, name=f'{foto_id[:13]}.jpg'), **datos)

    def handle(self, *args, **options):
        self.sin_fotos, self.cache = options['sin_fotos'], {}

        self.stdout.write('Configuración y horario')
        nuevo = not SiteSettings.objects.exists()
        sitio = SiteSettings.load()
        if nuevo:
            for campo, valor in AJUSTES.items():
                setattr(sitio, campo, valor)
            sitio.save()
        self.poner_foto(sitio, 'hero_poster', '1689825199899-c57cc46c2a9a')
        self.poner_foto(sitio, 'video_2_poster', '1688207858730-c8e5d6431c97')
        for d in range(7):
            cerrado = d in (1, 2)
            OpeningHour.objects.get_or_create(dia=d, defaults={
                'sitio': sitio, 'cerrado': cerrado,
                'abre': None if cerrado else datetime.time(13), 'cierra': None if cerrado else datetime.time(21)})

        self.stdout.write('Secciones')
        for clave, (t, te, b, be, bo, boe, foto, a, ae) in SECCIONES.items():
            sec, _ = Section.objects.get_or_create(clave=clave, defaults={
                'title': t, 'title_es': te, 'body': b, 'body_es': be, 'button': bo, 'button_es': boe,
                'image_alt': a, 'image_alt_es': ae})
            self.poner_foto(sec, 'image', foto)
        intro = Section.objects.get(clave='home_intro')
        if not intro.imagenes.exists():
            for i, (foto, a, ae) in enumerate(TRIO):
                self.crear_con_foto(SectionImage, foto, section=intro, orden=i, image_alt=a, image_alt_es=ae)

        self.stdout.write('Espacios y galería')
        if not Space.objects.exists():
            for i, (n, ne, d, de, foto) in enumerate(ESPACIOS):
                self.crear_con_foto(Space, foto, name=n, name_es=ne, description=d, description_es=de, orden=i)
        if not GalleryImage.objects.exists():
            for i, (foto, cat, a, ae) in enumerate(GALERIA):
                self.crear_con_foto(GalleryImage, foto, categoria=cat, image_alt=a, image_alt_es=ae, orden=i, en_inicio=True)

        self.stdout.write('Menú')
        if not MenuCategory.objects.exists():
            with transaction.atomic():
                for i, (tipo, n, ne, platillos) in enumerate(MENU):
                    cat = MenuCategory.objects.create(tipo=tipo, name=n, name_es=ne, orden=i)
                    MenuItem.objects.bulk_create([
                        MenuItem(categoria=cat, name=pn, name_es=pe, precio=precio, description=d, description_es=de,
                                 orden=j, destacado=pe in DESTACADOS)
                        for j, (pn, pe, precio, d, de) in enumerate(platillos)])

        self.stdout.write('Preguntas frecuentes')
        if not FAQ.objects.exists():
            FAQ.objects.bulk_create([FAQ(question=q, question_es=qe, answer=a, answer_es=ae, orden=i)
                                     for i, (q, qe, a, ae) in enumerate(PREGUNTAS)])

        # Evento real publicado en el Facebook de Aura el 23 de diciembre de 2026
        fin_de_ano = datetime.date(2026, 12, 31)
        if not Event.objects.exists() and timezone.localdate() <= fin_de_ano:
            self.stdout.write('Evento de Año Nuevo')
            ev = Event(title="New Year's Eve with Miguel Rechy", title_es='Año Nuevo con Miguel Rechy', lineup='Miguel Rechy',
                       date=fin_de_ano, avisar_suscriptores=False,
                       description='Miguel Rechy takes over Aura on December 31 to welcome 2027 by the ocean.',
                       description_es='Miguel Rechy llega a Aura el 31 de diciembre para recibir el 2027 frente al mar.')
            ev.save()
            self.poner_foto(ev, 'image', '1541126274323-dbac58d14741')

        fallas = [k for k, v in self.cache.items() if v is None]
        if fallas:
            self.stderr.write(f'Faltaron {len(fallas)} fotos. Corre el comando otra vez cuando tengas buena conexión.')
        if not self.sin_fotos:
            self.stdout.write('Generando miniaturas')
            call_command('generar_miniaturas', stdout=self.stdout)
        self.stdout.write(self.style.SUCCESS('Listo.'))
