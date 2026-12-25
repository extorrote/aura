from django.apps import AppConfig


class AuraappConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'auraApp'
    verbose_name = 'Aura Beach Club'

    def ready(self):
        # Fotos .HEIC de iPhone (si pillow-heif está instalado)
        try:
            from pillow_heif import register_heif_opener
            register_heif_opener()
        except ImportError:
            pass

        from . import signals
        signals.conectar_signals()
