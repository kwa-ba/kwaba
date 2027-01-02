import secrets
from datetime import timedelta
from django.conf import settings
from django.contrib.auth.hashers import make_password, check_password
from django.core.cache import cache
from django.db import IntegrityError
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework_simplejwt.views import TokenRefreshView

from shared.securite import captcha
from shared.activity import api as activity
from shared.securite.limites import Tentatives, incrementer, ip_client, limite_ip
from apps.legal import api as legal
from apps.users.api import revoquer_jetons
from apps.users.application.dto.dto import GoogleAuthDTO, RegisterDTO, UserRole
from apps.users.application.service.UserService import UserService
from apps.users.application.events.UserRegistered import UserRegistered
from apps.users.application.events.PasswordResetRequested import PasswordResetRequested
from apps.users.infrastructure.persistence.DjangoUserRepository import DjangoUserRepository
from apps.users.infrastructure.messaging.FallbackEventBus import FallbackEventBus
from apps.users.infrastructure.http.account_language import remember_language
from apps.users.infrastructure.http.device import device_of
from apps.users.infrastructure.http.login_attempts import LoginAttempts
from apps.users.infrastructure.known_devices import recognise_device
from apps.users.infrastructure.http.session_tokens import asks_long_session, tokens_for
from apps.users.infrastructure.http.serializers.auth_serializers import (
    RegisterSerializer, LoginSerializer, PasswordResetConfirmSerializer, RefreshWithGracePeriodSerializer,
)
from apps.users.domain.exceptions import AccountAlreadyVerified, UserAlreadyExistsException, UserNotFoundException
from apps.users.infrastructure.persistence.models import UserModel, VerificationCode
from apps.users.infrastructure.external.GoogleAPITokenVerifier import GoogleAPITokenVerifier
from shared.language.api import t

RESEND_COOLDOWN = timedelta(seconds=60)
# Code attempts (email verification and reset): a code is invalidated after MAX_ESSAIS_PAR_CODE failures,
# and an address is allowed MAX_ESSAIS_PAR_HEURE attempts per hour, new codes included. That is at most 240
# attempts per day out of 900,000 possible codes.
MAX_ESSAIS_PAR_CODE = 5
MAX_ESSAIS_PAR_HEURE = 10

# Fingerprint computed once: checking the password even when the account does not exist evens out the response
# time (otherwise the duration reveals which addresses have an account)
_EMPREINTE_FACTICE = make_password('kwaba-compte-inexistant')

# Limits per IP address. These routes are reached through the Next.js server, which forwards the visitor's address.
LimiteInscription = limite_ip('inscription', 10, 3600)
LimiteCodes = limite_ip('codes', 30, 3600)
LimiteEnvoiCodes = limite_ip('envoi_codes', 10, 3600)
LimiteGoogle = limite_ip('google', 30, 60)
# Generous: mobile operators share one address between many customers, and each account already has its own limit
LimiteConnexion = limite_ip('connexion', 60, 900)


def _service() -> UserService:
    return UserService(DjangoUserRepository())


def _new_code() -> str:
    return f"{secrets.randbelow(900000) + 100000}"


def _user_payload(user) -> dict:
    role = user.role.value if isinstance(user.role, UserRole) else user.role
    return {
        'id': str(user.id),
        'email': str(user.email),
        'first_name': user.first_name,
        'last_name': user.last_name,
        'role': role,
        'phone': str(user.phone) if user.phone else None,
        'avatar_url': user.avatar_url,
        'is_verified': user.is_verified,
        'is_active': user.is_active,
    }


def _tokens_for(user_id, request) -> dict:
    """Opens a session on the requesting device (ADR-054). A sign-in from the mobile app gets a long session
    (ADR-043), and its language becomes the account's (ADR-046)."""
    remember_language(user_id)
    return tokens_for(UserModel.objects.get(id=user_id), device_of(request),
                      long_session=asks_long_session(request))


def _signed_in(user_id, request, *, alert: bool = True) -> dict:
    """Tokens of a new session, and the device token the client keeps (ADR-055), when it keeps one. `alert=False`:
    no "new sign-in" email (the code that follows the sign-up)."""
    payload = _tokens_for(user_id, request)
    device_token = recognise_device(UserModel.objects.get(id=user_id), request, alert=alert)
    return {**payload, 'device_token': device_token} if device_token else payload


def _cle(email: str) -> str:
    """Address in the counters of attempts: the same for every spelling that finds the same account. The database
    compares addresses in upper case (iexact), which also turns "ı" and "ſ" into "I" and "S"."""
    return email.strip().lower().upper()


def _essais_code(email: str) -> Tentatives:
    return Tentatives(f"code:{_cle(email)}", MAX_ESSAIS_PAR_HEURE, 3600)


def _trop_d_essais(attente: int, **extra) -> Response:
    minutes = attente // 60 + 1
    reponse = Response(
        {'detail': t('users.too_many_attempts_minutes', minutes=minutes), 'retry_after': attente, **extra},
        status=status.HTTP_429_TOO_MANY_REQUESTS,
    )
    reponse['Retry-After'] = str(attente)
    return reponse


def _echec_code(email: str, vc: VerificationCode | None) -> None:
    """Counts the failure on the current code: beyond MAX_ESSAIS_PAR_CODE, it is invalidated."""
    if vc is None:
        return
    echecs, _ = incrementer(f"code_courant:{vc.pk}", 15 * 60)
    if echecs >= MAX_ESSAIS_PAR_CODE:
        vc.delete()
        activity.record('code_bloque', actor=vc.user_id, email=email)


def _captcha_refuse() -> Response:
    return Response({'detail': captcha.MESSAGE, 'code': 'captcha'}, status=status.HTTP_400_BAD_REQUEST)


def _identifiants_incorrects(attempts: LoginAttempts) -> Response:
    """Wrong email or password. `captcha_required`: the client shows the captcha for the next attempt (ADR-053)."""
    attempts.failed()
    return Response({'detail': t('users.invalid_credentials'), 'code': 'invalid_credentials',
                     'captcha_required': attempts.captcha_required_next()}, status=status.HTTP_401_UNAUTHORIZED)


class CaptchaView(APIView):
    """Public captcha key for the widget (empty: captcha disabled). Read on load, without rebuilding the frontend."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'site_key': settings.TURNSTILE_SITE_KEY if captcha.actif() else ''})


class RegisterView(APIView):
    authentication_classes = []
    throttle_classes = [LimiteInscription]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        if not captcha.valide(request.data.get('captcha')):
            return _captcha_refuse()

        data = serializer.validated_data
        dto = RegisterDTO(
            email=data['email'],
            first_name=data['first_name'],
            last_name=data['last_name'],
            password_hash=make_password(data['password']),
            role=UserRole.VOYAGEUR,  # every account starts as a traveller: see CandidatureHoteView for hosts
            phone=data.get('phone'),
            # The sign-up form requires ticking "I accept the terms of use"
            terms_of_use_version_id=legal.version_in_force_id(legal.TERMS_OF_USE),
        )

        try:
            result = _service().register(dto, FallbackEventBus(), _new_code())
        except UserAlreadyExistsException:
            if UserModel.objects.filter(email__iexact=data['email']).exists():
                return Response({'email': [t('users.email_taken')]}, status=status.HTTP_409_CONFLICT)
            return Response({'phone': [t('users.phone_taken')]}, status=status.HTTP_409_CONFLICT)
        except IntegrityError:
            return Response({'email': [t('users.account_exists')]}, status=status.HTTP_409_CONFLICT)

        remember_language(result.id)
        activity.record('inscription', request, actor=result.id, email=str(result.email))
        return Response(_user_payload(result), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    authentication_classes = []
    throttle_classes = [LimiteConnexion]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        attempts = LoginAttempts(_cle(data['email']), ip_client(request))
        if not attempts.start():
            activity.record('connexion_bloquee', request, email=data['email'])
            return _trop_d_essais(attempts.wait_seconds, code='too_many_attempts')

        if attempts.captcha_required() and not captcha.valide(request.data.get('captcha')):
            return Response({'detail': captcha.MESSAGE, 'code': 'captcha', 'captcha_required': True},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            user = _service().find_for_authentication(data['email'])
        except UserNotFoundException:
            check_password(data['password'], _EMPREINTE_FACTICE)
            activity.record('connexion_echec', request, email=data['email'])
            return _identifiants_incorrects(attempts)

        if not check_password(data['password'], str(user.password_hash)):
            activity.record('connexion_echec', request, actor=user.id, email=data['email'])
            return _identifiants_incorrects(attempts)

        if not user.is_active:
            return Response({'detail': t('users.account_disabled'), 'code': 'inactive'}, status=status.HTTP_403_FORBIDDEN)

        if not user.is_verified:
            return Response(
                {'detail': t('users.email_not_verified'), 'code': 'unverified_email'},
                status=status.HTTP_403_FORBIDDEN,
            )

        attempts.succeeded()
        activity.record('connexion', request, actor=user.id, email=data['email'])
        return Response({**_signed_in(user.id, request), 'user': _user_payload(user)}, status=status.HTTP_200_OK)


class GoogleAuthView(APIView):
    authentication_classes = []
    throttle_classes = [LimiteGoogle]

    def post(self, request):
        id_token = request.data.get('id_token')
        if not id_token:
            return Response({'detail': t('users.id_token_required')}, status=status.HTTP_400_BAD_REQUEST)

        try:
            dto = GoogleAuthDTO(id_token=id_token, nonce=str(request.data.get('nonce') or ''))
            result = _service().google_authenticate(dto, GoogleAPITokenVerifier())
        except ValueError as e:
            return Response({'detail': str(e)}, status=status.HTTP_401_UNAUTHORIZED)

        if not result.is_active:
            return Response({'detail': t('users.account_disabled'), 'code': 'inactive'}, status=status.HTTP_403_FORBIDDEN)

        activity.record('connexion_google', request, actor=result.id, email=str(result.email))
        return Response({**_signed_in(result.id, request), 'user': _user_payload(result)}, status=status.HTTP_200_OK)


class VerifyEmailView(APIView):
    authentication_classes = []
    throttle_classes = [LimiteCodes]

    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        code = str(request.data.get("code", "")).strip()

        if not email or not code:
            return Response({"detail": t('users.email_and_code_required')}, status=status.HTTP_400_BAD_REQUEST)

        essais = _essais_code(email)
        if not essais.essayer():
            return _trop_d_essais(essais.attente, code='too_many_attempts')

        vc = VerificationCode.objects.filter(
            user__email__iexact=email, expires_at__gt=timezone.now(),
        ).order_by('-expires_at').first()
        try:
            user_id = _service().verify_email(email, code, FallbackEventBus())
        except UserNotFoundException:
            # Same response as a wrong code: which addresses have an account is not revealed
            return Response({"detail": t('users.invalid_code'), "code": "invalid_code"}, status=status.HTTP_400_BAD_REQUEST)
        except AccountAlreadyVerified:
            return Response({"detail": t('users.already_verified'), "code": "already_verified"},
                            status=status.HTTP_400_BAD_REQUEST)
        except ValueError:
            _echec_code(email, vc)
            return Response({"detail": t('users.invalid_code'), "code": "invalid_code"}, status=status.HTTP_400_BAD_REQUEST)

        essais.reussite()
        activity.record('email_verifie', request, actor=user_id, email=email)
        # The code proves ownership of the email: the session is opened directly
        user = _service().get_by_id(user_id)
        return Response({
            "detail": t('users.account_verified'),
            **_signed_in(user_id, request, alert=False),
            "user": _user_payload(user),
        }, status=status.HTTP_200_OK)


class ResendCodeView(APIView):
    authentication_classes = []
    throttle_classes = [LimiteEnvoiCodes]

    def post(self, request):
        email = str(request.data.get('email', '')).strip().lower()

        if not email:
            return Response({'detail': t('users.email_required')}, status=status.HTTP_400_BAD_REQUEST)

        envoye = Response({'detail': t('users.code_resent')}, status=status.HTTP_200_OK)
        user_model = UserModel.objects.filter(email__iexact=email).first()
        if not user_model:
            # Same response as a successful sending: which addresses have an account is not revealed
            return envoye

        if user_model.is_verified:
            return Response({'detail': t('users.already_verified'), 'code': 'already_verified'}, status=status.HTTP_400_BAD_REQUEST)

        last = VerificationCode.objects.filter(user=user_model).order_by('-expires_at').first()
        if last:
            sent_at = last.expires_at - timedelta(minutes=10)
            wait = (sent_at + RESEND_COOLDOWN - timezone.now()).total_seconds()
            if wait > 0:
                return Response(
                    {'detail': t('users.wait_before_new_code', seconds=int(wait) + 1), 'retry_after': int(wait) + 1},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

        # The attempt counter is NOT reset: asking for a new code does not give new attempts
        code = _new_code()
        _service().store_verification_code(user_model.id, code)
        FallbackEventBus().publish(UserRegistered(
            event='users.email_verification_requested',
            user_id=str(user_model.id),
            email=user_model.email,
            first_name=user_model.first_name,
            code=code,
        ))

        return envoye


class PasswordResetRequestView(APIView):
    authentication_classes = []
    throttle_classes = [LimiteEnvoiCodes]

    def post(self, request):
        email = str(request.data.get('email', '')).strip().lower()
        if not email:
            return Response({'email': [t('users.email_required')]}, status=status.HTTP_400_BAD_REQUEST)

        # Same response whether the account exists or not (no email enumeration)
        generic = Response(
            {'detail': t('users.reset_code_sent')},
            status=status.HTTP_200_OK,
        )

        user_model = UserModel.objects.filter(email__iexact=email, is_active=True).first()
        if not user_model:
            return generic

        cooldown_key = f"reset_cooldown:{_cle(email)}"
        if cache.get(cooldown_key):
            return generic
        cache.set(cooldown_key, True, timeout=int(RESEND_COOLDOWN.total_seconds()))

        code = _new_code()
        _service().store_verification_code(user_model.id, code)
        FallbackEventBus().publish(PasswordResetRequested(
            event='users.password_reset_requested',
            user_id=str(user_model.id),
            email=user_model.email,
            first_name=user_model.first_name,
            code=code,
        ))
        return generic


class PasswordResetConfirmView(APIView):
    authentication_classes = []
    throttle_classes = [LimiteCodes]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        data = serializer.validated_data
        email = data['email']

        essais = _essais_code(email)
        if not essais.essayer():
            return _trop_d_essais(essais.attente)

        user_model = UserModel.objects.filter(email__iexact=email, is_active=True).first()
        vc = None
        if user_model:
            vc = VerificationCode.objects.filter(
                user=user_model, expires_at__gt=timezone.now(),
            ).order_by('-expires_at').first()
        if not vc or not vc.correspond(data['code']):
            _echec_code(email, vc)
            return Response({'code': [t('users.invalid_code')]}, status=status.HTTP_400_BAD_REQUEST)

        user_model.set_password(data['password'])
        user_model.is_verified = True  # the code proves ownership of the email
        user_model.save(update_fields=['password', 'is_verified'])
        VerificationCode.objects.filter(user=user_model).delete()
        # All open sessions (maybe by the person who had the password) are closed
        revoquer_jetons(user_model.id)
        essais.reussite()
        activity.record('mdp_reinitialise', request, actor=user_model, email=email)
        return Response({'detail': t('users.password_reset_done')}, status=status.HTTP_200_OK)


class RefreshView(TokenRefreshView):
    serializer_class = RefreshWithGracePeriodSerializer
