from django.urls import path
from apps.users.infrastructure.http.controllers.AuthController import (
    CaptchaView, RegisterView, LoginView, GoogleAuthView, VerifyEmailView, ResendCodeView,
    PasswordResetRequestView, PasswordResetConfirmView, RefreshView,
)
from apps.users.infrastructure.http.controllers.TwoFactorController import (
    TwoFactorConfirmView, TwoFactorSetupView, TwoFactorStatusView, TwoFactorVerifyView,
)
from apps.users.infrastructure.http.controllers.AccountDeletionController import AccountDeletionCodeView
from apps.users.infrastructure.http.controllers.AppleAuthController import AppleAuthView
from apps.users.infrastructure.http.controllers.ConfirmationCodeController import ConfirmationCodeView
from apps.users.infrastructure.http.controllers.NotMeController import NotMeView
from apps.users.infrastructure.http.controllers.PasswordChangeController import PasswordChangeView
from apps.users.infrastructure.http.controllers.SessionsController import (
    LogoutView, OtherSessionsView, SessionsView, SessionView,
)
from apps.users.infrastructure.http.controllers.UserController import CandidatureHoteView, MeView

urlpatterns = [
    path('auth/register/',    RegisterView.as_view(),    name='auth-register'),
    path('auth/captcha/',     CaptchaView.as_view(),     name='auth-captcha'),
    path('auth/login/',       LoginView.as_view(),       name='auth-login'),
    path('auth/refresh/',     RefreshView.as_view(),     name='token-refresh'),
    path('auth/logout/',      LogoutView.as_view(),       name='auth-logout'),
    path('auth/verify/',      VerifyEmailView.as_view(), name='auth-verify'),
    path('auth/resend-code/', ResendCodeView.as_view(),  name='auth-resend-code'),
    path('users/me/',         MeView.as_view(),          name='user-me'),
    path('users/me/candidature/', CandidatureHoteView.as_view(), name='user-candidature'),
    # Connected devices (ADR-054)
    path('users/me/sessions/', SessionsView.as_view(), name='user-sessions'),
    path('users/me/sessions/revoke-others/', OtherSessionsView.as_view(), name='user-sessions-revoke-others'),
    path('users/me/sessions/<uuid:session_id>/', SessionView.as_view(), name='user-session'),
    path('users/me/confirmation-code/', ConfirmationCodeView.as_view(), name='user-confirmation-code'),
    path('users/me/deletion-code/', AccountDeletionCodeView.as_view(), name='user-deletion-code'),
    path('auth/google/',      GoogleAuthView.as_view(),  name='auth-google'),
    path('auth/apple/',       AppleAuthView.as_view(),   name='auth-apple'),
    path('auth/password-reset/',         PasswordResetRequestView.as_view(), name='auth-password-reset'),
    path('auth/password-reset/confirm/', PasswordResetConfirmView.as_view(), name='auth-password-reset-confirm'),
    path('auth/not-me/', NotMeView.as_view(), name='auth-not-me'),
    path('auth/password-change/', PasswordChangeView.as_view(), name='auth-password-change'),
    # Back-office second factor (ADR-028)
    path('auth/two-factor/',          TwoFactorStatusView.as_view(),  name='two-factor-status'),
    path('auth/two-factor/setup/',    TwoFactorSetupView.as_view(),   name='two-factor-setup'),
    path('auth/two-factor/confirm/',  TwoFactorConfirmView.as_view(), name='two-factor-confirm'),
    path('auth/two-factor/verify/',   TwoFactorVerifyView.as_view(),  name='two-factor-verify'),
]



