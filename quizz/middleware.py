from .models import UserSettings
from django.utils import translation
from django.utils.deprecation import MiddlewareMixin
import json
from .models import RequestLog, Language

class CustomLocaleMiddleware(MiddlewareMixin):
    def process_request(self, request):
        if request.user.is_authenticated:
            try:
                user_settings = UserSettings.objects.get(user=request.user)
                if user_settings.language:
                    translation.activate(user_settings.language.code)
                    request.LANGUAGE_CODE = user_settings.language.code
            except UserSettings.DoesNotExist:
                pass  # fallback Django normal

class UserSettingsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            user_settings, created = UserSettings.objects.get_or_create(
                user=request.user,
                defaults={
                    "language": Language.objects.filter(code=translation.get_language()).first(),
                }
            )

            # Mode sombre
            request.dark_mode = user_settings.dark_mode

            # Appliquer la langue utilisateur
            if user_settings.language:
                translation.activate(user_settings.language.code)
                request.LANGUAGE_CODE = user_settings.language.code

                # Synchroniser la session
                request.session['django_language'] = user_settings.language.code
        else:
            request.dark_mode = True
        response = self.get_response(request)
        return response
    
EXCLUDED_PATHS = ["/admin/", "/static/", "/media/"]
    
class RequestLoggingMiddleware(MiddlewareMixin):

    def process_request(self, request):
        if any(request.path.startswith(p) for p in EXCLUDED_PATHS):
            return
        if request.user.is_authenticated and request.user.is_staff:
            return

        request._start_log = RequestLog.objects.create(
            method=request.method,
            path=request.path,
            query_params=request.GET.dict(),
            user=request.user if request.user.is_authenticated else None,
            visitor_id = request.session.session_key if not request.user.is_authenticated else None
        )

    def process_response(self, request, response):
        if hasattr(request, "_start_log"):
            request._start_log.status_code = response.status_code
            try:
                request._start_log.save()
            except Exception as e:
                print(f"Error saving request log: {e}")
        return response