"""Acceso web con JWT sin guardar tokens en localStorage."""
from django.contrib.auth import authenticate, get_user_model, logout, login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError, InvalidToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .authentication import CookieJWTAuthentication, cookie_name, set_tokens, clear_tokens


def usuario_data(user):
    if not user or not user.is_authenticated:
        return None
    return {'id': user.pk, 'nombre': user.first_name or user.username,
            'email': user.email, 'equipo': user.is_staff}


class CuentaSerializer(serializers.Serializer):
    modo = serializers.ChoiceField(choices=['login', 'registro', 'logout'], default='login')
    email = serializers.CharField(max_length=150, required=False)
    password = serializers.CharField(write_only=True, max_length=256, required=False)
    nombre = serializers.CharField(min_length=2, max_length=100, required=False)


@method_decorator(csrf_protect, name='dispatch')
class CuentaJWTView(APIView):
    # Un access expirado no debe impedir iniciar sesión con credenciales válidas.
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'

    def get_throttles(self):
        return [] if self.request.method == 'GET' else super().get_throttles()

    def get(self, request):
        try:
            authenticated = CookieJWTAuthentication().authenticate(request)
        except AuthenticationFailed:
            return Response({'detail': 'Renueva la sesión.'}, status=401)
        user = authenticated[0] if authenticated else None
        if not user and request.COOKIES.get(cookie_name(request, 'refresh')):
            return Response({'detail': 'Renueva la sesión.'}, status=401)
        response = Response({'usuario': usuario_data(user), 'csrfToken': get_token(request)})
        response['Cache-Control'] = 'no-store'
        return response

    def post(self, request):
        serializer = CuentaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data['modo'] == 'logout':
            logout(request)
            refresh = request.COOKIES.get(cookie_name(request, 'refresh'))
            if refresh:
                try:
                    RefreshToken(refresh).blacklist()
                except TokenError:
                    pass  # Ya expirado o revocado: eliminar igualmente las cookies.
            response = Response({'usuario': None})
            clear_tokens(response, request)
            return response
        email = data.get('email', '').strip().lower()
        password = data.get('password', '')
        if not email or not password:
            raise serializers.ValidationError('Escribe correo y contraseña.')
        team = request.headers.get('X-Dulce-Rol') == 'equipo'
        User = get_user_model()
        if data['modo'] == 'registro':
            if team:
                return Response({'detail': 'El equipo requiere una cuenta autorizada.'}, status=403)
            try:
                validate_email(email)
                user = User(username=email, email=email, first_name=data.get('nombre', ''))
                if not user.first_name:
                    raise DjangoValidationError('Escribe tu nombre.')
                validate_password(password, user)
                if User.objects.filter(email__iexact=email).exists():
                    raise DjangoValidationError('Ese correo ya tiene una cuenta.')
                with transaction.atomic():
                    user.set_password(password)
                    user.save()
            except (DjangoValidationError, IntegrityError) as exc:
                message = exc.messages if isinstance(exc, DjangoValidationError) else ['Ese correo ya tiene una cuenta.']
                raise serializers.ValidationError({'detail': message}) from exc
        else:
            account = User.objects.filter(email__iexact=email).order_by('pk').first()
            if account is None:
                account = User.objects.filter(username__iexact=email).first()
            user = authenticate(request, username=account.username if account else email, password=password)
            if not user:
                return Response({'detail': 'Correo o contraseña incorrectos.'}, status=status.HTTP_401_UNAUTHORIZED)
            if bool(user.is_staff) != team:
                return Response({'detail': 'Selecciona el tipo de cuenta correcto.'}, status=403)
        refresh = RefreshToken.for_user(user)
        # Compatibilidad con las plantillas Django al desarrollar localmente.
        # La API de producción autentica exclusivamente con JWT.
        login(request, user)
        response = Response({'usuario': usuario_data(user)})
        response['Cache-Control'] = 'no-store'
        set_tokens(response, request, refresh.access_token, refresh)
        return response


@method_decorator(csrf_protect, name='dispatch')
class RenovarCookieView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = 'refresh'

    def get_authenticate_header(self, request):
        return 'Bearer realm="api"'

    def post(self, request):
        raw = request.COOKIES.get(cookie_name(request, 'refresh'))
        serializer = TokenRefreshSerializer(data={'refresh': raw or ''})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise InvalidToken() from exc
        data = serializer.validated_data
        response = Response({'detail': 'Sesión renovada.'})
        response['Cache-Control'] = 'no-store'
        set_tokens(response, request, data['access'], data.get('refresh', raw))
        return response


class ObtenerTokenView(TokenObtainPairView):
    throttle_scope = 'auth'


class RenovarTokenView(TokenRefreshView):
    throttle_scope = 'refresh'


class CsrfView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        response = Response({'csrfToken': get_token(request)})
        response['Cache-Control'] = 'no-store'
        return response
