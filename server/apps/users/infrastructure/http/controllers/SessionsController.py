"""Connected devices (ADR-054): the account's open sessions, closed one by one or all but the current one.

GET users/me/sessions/, DELETE users/me/sessions/<id>/, POST users/me/sessions/revoke-others/, and the sign-out
(POST auth/logout/), which closes the current session too.
"""
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.views import TokenBlacklistView

from apps.users.infrastructure import user_sessions
from apps.users.infrastructure.http.session_tokens import SESSION_CLAIM, SessionRefreshToken
from apps.users.infrastructure.persistence.session_models import UserSessionModel
from shared.activity import api as activity
from shared.language.api import t


def _current_session_id(request) -> str | None:
    session_id = request.auth.get(SESSION_CLAIM) if request.auth is not None else None
    return str(session_id) if session_id else None


class SessionSerializer(serializers.ModelSerializer):
    current = serializers.SerializerMethodField()

    class Meta:
        model = UserSessionModel
        fields = ['id', 'client', 'browser', 'operating_system', 'device_name', 'created_at', 'last_seen_at',
                  'current']

    def get_current(self, session) -> bool:
        return str(session.id) == self.context['current_session_id']


class SessionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        sessions = user_sessions.open_sessions(request.user.pk)
        context = {'current_session_id': _current_session_id(request)}
        return Response(SessionSerializer(sessions, many=True, context=context).data)


class SessionView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, session_id):
        if not user_sessions.close(request.user.pk, session_id):
            return Response({'detail': t('users.session_not_found')}, status=status.HTTP_404_NOT_FOUND)
        activity.record('session_closed', request, actor=request.user, session=str(session_id))
        return Response(status=status.HTTP_204_NO_CONTENT)


class OtherSessionsView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        closed = user_sessions.close_others(request.user.pk, _current_session_id(request))
        activity.record('other_sessions_closed', request, actor=request.user, count=closed)
        return Response({'closed': closed})


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(write_only=True)

    def validate(self, attrs):
        refresh = SessionRefreshToken(attrs['refresh'])
        refresh.blacklist()
        if refresh.get(SESSION_CLAIM):
            user_sessions.close(refresh[api_settings.USER_ID_CLAIM], refresh[SESSION_CLAIM])
        return {}


class LogoutView(TokenBlacklistView):
    """Sign-out: the refresh token is blacklisted and its session leaves the list of devices."""
    serializer_class = LogoutSerializer
