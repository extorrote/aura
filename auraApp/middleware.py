from django.utils import translation


class AdminEnEspanolMiddleware:
    """El sitio público usa inglés por defecto, pero el panel siempre va en español."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith('/admin/'):
            translation.activate('es')
            request.LANGUAGE_CODE = 'es'
        return self.get_response(request)
