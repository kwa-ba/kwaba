"""The download of a host's calendar always ends, whatever its server does (real local server)."""
import socket
import threading
import time

import pytest

from apps.hebergements import calendar_download

HEADERS = b'HTTP/1.1 200 OK\r\nContent-Type: text/calendar\r\n'


@pytest.fixture
def serve():
    """Starts a server that answers with `send(connection)`; gives its address."""
    listeners = []

    def start(send):
        listener = socket.create_server(('127.0.0.1', 0))
        listeners.append(listener)

        def run():
            connection, _ = listener.accept()
            with connection:
                if not connection.recv(4096):
                    return  # the client left without asking anything
                try:
                    send(connection)
                except OSError:
                    pass  # the client left

        threading.Thread(target=run, daemon=True).start()
        return f'http://127.0.0.1:{listener.getsockname()[1]}/a.ics'

    yield start
    for listener in listeners:
        listener.close()


@pytest.fixture
def local_allowed(monkeypatch):
    monkeypatch.setattr(calendar_download, 'is_public', lambda address: True)


def drip(connection, data=b'x' * 200):
    for byte in data:
        connection.sendall(bytes([byte]))
        time.sleep(0.05)


def fetch(url, max_bytes=1000):
    return calendar_download.fetch(url, max_bytes=max_bytes, headers={})


def test_the_content_is_read(serve, local_allowed):
    assert fetch(serve(lambda c: c.sendall(HEADERS + b'Content-Length: 5\r\n\r\nhello'))) == b'hello'


@pytest.mark.parametrize('start', [HEADERS + b'\r\n', HEADERS + b'Content-Length: 200\r\n\r\n', b''],
                         ids=['body', 'body with a length', 'headers'])
def test_a_server_that_sends_byte_after_byte_is_cut_at_the_deadline(serve, local_allowed, monkeypatch, start):
    monkeypatch.setattr(calendar_download, 'TOTAL_SECONDS', 0.5)
    began = time.monotonic()
    with pytest.raises(calendar_download.DownloadRefused):
        fetch(serve(lambda c: (c.sendall(start), drip(c))))
    assert time.monotonic() - began < 3


def test_too_large_or_refused(serve, local_allowed):
    with pytest.raises(calendar_download.TooLarge):
        fetch(serve(lambda c: c.sendall(HEADERS + b'\r\n' + b'x' * 2000)))
    with pytest.raises(calendar_download.DownloadRefused, match='302'):
        fetch(serve(lambda c: c.sendall(b'HTTP/1.1 302 Found\r\nLocation: http://127.0.0.1/\r\nContent-Length: 0\r\n\r\n')))


def test_an_address_that_became_private_is_never_asked(serve):
    """DNS rebinding: public when checked, private when connecting."""
    asked = []
    with pytest.raises(calendar_download.DownloadRefused):
        fetch(serve(asked.append))
    assert asked == []
