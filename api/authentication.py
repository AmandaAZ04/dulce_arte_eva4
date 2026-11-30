"""JWT en Bearer o cookies HttpOnly; las cookies requieren CSRF al escribir."""
from django.conf import settings
from rest_framework.authentication import SessionAuthentication
from rest_framework_simplejwt.authentication import JWTAuthentication


def cookie_name(request, kind):
    team = (
        request.headers.get('X-Dulce-Rol') == 'equipo'
        or request.method == 'GET' and request.GET.get('equipo') == '1'
    )
    return f'dulce_{kind}' + ('_equipo' if team else '')


class CookieJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        if self.get_header(request) is not None:
            return super().authenticate(request)
        raw = request.COOKIES.get(cookie_name(request, 'access'))
        if not raw:
            return None
        token = self.get_validated_token(raw)
        SessionAuthentication().enforce_csrf(request)
        return self.get_user(token), token


def set_tokens(response, request, access, refresh):
    for kind, value, lifetime in (
        ('access', access, settings.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME']),
        ('refresh', refresh, settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME']),
    ):
        response.set_cookie(
            cookie_name(request, kind), str(value),
            max_age=int(lifetime.total_seconds()), path='/api/',
            secure=settings.SESSION_COOKIE_SECURE, httponly=True, samesite='Lax',
        )


def clear_tokens(response, request):
    for kind in ('access', 'refresh'):
        response.delete_cookie(cookie_name(request, kind), path='/api/', samesite='Lax')
