"""A ticket for Apple Wallet or Google Wallet (ADR-081)."""
from django.http import HttpResponse, HttpResponseRedirect
from django.utils import timezone

from apps.billetterie.domain import entry
from apps.billetterie.infrastructure import wallets
from apps.billetterie.infrastructure.container import entry_service
from shared.backoffice_kit.views import introuvable
from shared.language.api import DEFAULT, in_language, supported

from .entry_views import EntryView


class TicketWalletView(EntryView):
    """GET ?lang=: the .pkpass file (`apple`), or the page of Google (`google`). Opened as a plain link by the phone."""

    def get(self, request, token, wallet):
        found = entry_service().ticket(token) if wallet in wallets.offered() else None
        if found is None:
            return introuvable('Billet')
        ticket, event = found
        moment = entry.find_moment(event, ticket.moment_id)
        if not wallets.can_hold(ticket, event, moment, timezone.now()):
            return introuvable('Billet')
        with in_language(supported(request.query_params.get('lang')) or DEFAULT):
            if wallet == wallets.GOOGLE:
                response = HttpResponseRedirect(wallets.google_link(ticket, event, moment))
            else:
                response = HttpResponse(wallets.apple_pass(ticket, event, moment), content_type='application/vnd.apple.pkpass')
                response['Content-Disposition'] = f'attachment; filename="{ticket.number}.pkpass"'
        response['Cache-Control'] = 'private, no-store'
        # The link of the ticket stays between the buyer and us
        response['Referrer-Policy'] = 'no-referrer'
        return response
