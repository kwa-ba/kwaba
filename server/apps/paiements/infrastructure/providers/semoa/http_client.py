"""Minimal client of the CashPay API v3.0 of Semoa: https://documenter.getpostman.com/view/4377470/2sB3HgP2pG

Everything that belongs to the merchant account (paths, credentials) stays here. The address comes from the settings
only. The token, the credentials and the body of /auth are never logged.
"""
import logging
import time
from datetime import datetime, timezone
from urllib.parse import quote

import requests
from django.conf import settings

from apps.paiements.application.ports import ProviderError

logger = logging.getLogger('apps.paiements.semoa')

TIMEOUT = 20
TOKEN_MARGIN = 60  # seconds: a token about to expire is not used
REQUIRED_SETTINGS = ('API_URL', 'CLIENT_ID', 'CLIENT_SECRET', 'USERNAME', 'PASSWORD', 'API_KEY')


class SemoaError(ProviderError):
    pass


def missing_settings() -> list[str]:
    return [name for name in REQUIRED_SETTINGS if not settings.SEMOA[name]]


class Semoa:
    _token: tuple[str, float] | None = None  # shared per process: (token, expiry)

    def __init__(self, *, base_url: str, client_id: str, client_secret: str, username: str, password: str):
        self.base_url = base_url
        self.credentials = {'client_id': client_id, 'client_secret': client_secret, 'username': username,
                            'password': password}

    def create_order(self, *, amount: int, reference: str, description: str, client: dict, callback_url: str,
                     redirect_url: str, expires_at: datetime) -> tuple[str, str]:
        """Returns (order reference, address of the payment page)."""
        order = self._call('POST', '/orders', {
            'amount': amount,
            'currency': 'XOF',
            'merchant_reference': reference,
            'description': description,
            'client': client,
            'callback_url': callback_url,
            'redirect_url': redirect_url,
            # The documentation gives no time zone: UTC, which is also the time in Togo
            'date_expiration': expires_at.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S'),
        })
        order_reference, bill_url = order.get('order_reference'), order.get('bill_url')
        if not order_reference or not bill_url:
            raise SemoaError("Semoa n'a pas renvoyé de page de paiement.")
        return str(order_reference), str(bill_url)

    def read_order(self, order_reference: str) -> dict:
        """Here `amount` is what is left to pay, and `billed_amount` the total."""
        return self._call('GET', f"/orders/{quote(order_reference, safe='')}")

    def _call(self, method: str, path: str, body: dict | None = None) -> dict:
        response = self._send(method, path, body, token=self._access_token())
        if response.status_code == 401:
            # Token revoked before its expiry: a new one, once
            Semoa._token = None
            response = self._send(method, path, body, token=self._access_token())
        answer = self._json(response)
        if response.status_code >= 400:
            message = str(answer.get('error') or f'erreur {response.status_code}')[:300]
            logger.warning('Semoa %s %s → %s : %s', method, path, response.status_code, message)
            raise SemoaError(message)
        return answer

    def _access_token(self) -> str:
        if Semoa._token and Semoa._token[1] > time.time() + TOKEN_MARGIN:
            return Semoa._token[0]
        response = self._send('POST', '/auth', self.credentials)
        answer = self._json(response)
        if response.status_code >= 400 or not answer.get('access_token'):
            raise SemoaError('Identifiants Semoa refusés.')
        Semoa._token = (answer['access_token'], time.time() + int(answer.get('expires_in') or 300))
        return Semoa._token[0]

    def _send(self, method: str, path: str, body: dict | None, token: str = '') -> requests.Response:
        headers = {'Authorization': f'Bearer {token}'} if token else {}
        try:
            return requests.request(method, self.base_url + path, json=body, headers=headers, timeout=TIMEOUT)
        except requests.RequestException as error:
            raise SemoaError(f'Semoa injoignable : {type(error).__name__}') from error

    @staticmethod
    def _json(response: requests.Response) -> dict:
        try:
            answer = response.json()
        except ValueError:
            return {}
        return answer if isinstance(answer, dict) else {}


def client() -> Semoa:
    """Whatever the mode: a payment started before Semoa was switched off is still read."""
    if missing := missing_settings():
        raise SemoaError(f"Semoa n'est pas configuré : {', '.join(f'SEMOA_{name}' for name in missing)}.")
    config = settings.SEMOA
    return Semoa(base_url=config['API_URL'], client_id=config['CLIENT_ID'], client_secret=config['CLIENT_SECRET'],
                 username=config['USERNAME'], password=config['PASSWORD'])
