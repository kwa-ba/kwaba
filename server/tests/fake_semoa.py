"""CashPay without the network: answers the HTTP calls of the Semoa client, so the client itself is tested too."""
import jwt

API_KEY = 'semoa-test-key-of-at-least-32-bytes'
SETTINGS = {'MODE': 'sandbox', 'API_URL': 'https://api.semoa.test/sandbox-v3', 'CLIENT_ID': 'id',
            'CLIENT_SECRET': 'secret', 'USERNAME': 'user', 'PASSWORD': 'password', 'API_KEY': API_KEY}


class Response:
    def __init__(self, status_code, body):
        self.status_code, self.body = status_code, body

    def json(self):
        if self.body is None:
            raise ValueError('not JSON')
        return self.body


class FakeSemoa:
    def __init__(self):
        self.state = 'Pending'
        self.gateway = 'FloozTG-Ecom-Semoa'
        self.changes = {}  # fields of the order that differ from what was asked
        self.orders = {}
        self.tokens = 0
        self.refused_tokens = 0  # next calls answered by a 401
        self.answer = None  # answer to the next creation, instead of the usual one

    def request(self, method, url, *, json, headers, timeout):
        path = url.removeprefix(SETTINGS['API_URL'])
        if path == '/auth':
            self.tokens += 1
            return Response(200, {'access_token': f'token-{self.tokens}', 'expires_in': 3600})
        if self.refused_tokens:
            self.refused_tokens -= 1
            return Response(401, {'error': 'Unauthorized'})
        assert headers['Authorization'] == f'Bearer token-{self.tokens}'
        return self._create(json) if method == 'POST' else self._read(path.rsplit('/', 1)[1])

    def _create(self, body):
        if self.answer is not None:
            return self.answer
        reference = f'ORDER-{len(self.orders) + 1}'
        self.orders[reference] = body
        return Response(201, {'order_reference': reference, 'bill_url': f'https://lk.semoa.tg/{reference}'})

    def _read(self, reference):
        asked = self.orders[reference]
        paid = self.state == 'Paid'
        return Response(200, {
            'order_reference': reference, 'state': self.state, 'currency': 'XOF', 'billed_amount': asked['amount'],
            'amount': 0 if paid else asked['amount'], 'payments': [{'gateway': {'libelle': self.gateway}}],
            **self.changes})


def signed(reference, *, key=API_KEY, **claims) -> str:
    return jwt.encode({'order_reference': reference, 'state': 'Paid', **claims}, key, algorithm='HS256')
