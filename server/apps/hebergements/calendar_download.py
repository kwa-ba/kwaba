"""Download of an address given by a host, bounded in time and size.

The timeout of requests only bounds the wait between two reads: a server that sends one byte at a time would hold the
payments worker, which reads the calendars, for hours. Here a timer closes the connection at the deadline.
"""
import ipaddress
import socket
import threading

import requests
from requests.adapters import HTTPAdapter
from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool
from urllib3.exceptions import NewConnectionError

TIMEOUT = (5, 10)         # connection, then wait between two reads
TOTAL_SECONDS = 20        # connection to last byte
CHUNK = 64 * 1024


class DownloadRefused(Exception):
    """No usable answer: unreachable, wrong status, or too slow."""


class TooLarge(DownloadRefused):
    pass


def is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.split('%')[0])
    return ip.is_global and not ip.is_multicast


class _Deadline:
    """Shuts the connection down after `seconds`, whatever it is waiting for."""

    def __init__(self, seconds: float):
        self.expired = False
        self._lock = threading.Lock()
        self._socket: socket.socket | None = None
        self._timer = threading.Timer(seconds, self._expire)
        self._timer.daemon = True

    def __enter__(self):
        self._timer.start()
        return self

    def __exit__(self, *exc):
        self._timer.cancel()

    def watch(self, connected: socket.socket) -> None:
        with self._lock:
            self._socket = connected
            if self.expired:
                self._shut_down()

    def _expire(self) -> None:
        with self._lock:
            self.expired = True
            self._shut_down()

    def _shut_down(self) -> None:
        if self._socket is None:
            return
        try:
            # The plain shutdown, also for TLS: it wakes up the read under way in the other thread
            socket.socket.shutdown(self._socket, socket.SHUT_RDWR)
        except OSError:
            pass  # already closed


def _adapter(deadline: _Deadline) -> HTTPAdapter:
    class Guarded:
        def _new_conn(self):
            connected = super()._new_conn()
            # The name may have changed of address since it was checked (DNS rebinding)
            if not is_public(connected.getpeername()[0]):
                connected.close()
                raise NewConnectionError(self, 'private address')
            return connected

        def connect(self):
            super().connect()
            deadline.watch(self.sock)

    class GuardedHTTP(Guarded, HTTPConnection):
        pass

    class GuardedHTTPS(Guarded, HTTPSConnection):
        pass

    class HTTPPool(HTTPConnectionPool):
        ConnectionCls = GuardedHTTP

    class HTTPSPool(HTTPSConnectionPool):
        ConnectionCls = GuardedHTTPS

    adapter = HTTPAdapter(max_retries=0)
    adapter.poolmanager.pool_classes_by_scheme = {'http': HTTPPool, 'https': HTTPSPool}
    return adapter


def fetch(url: str, *, max_bytes: int, headers: dict[str, str]) -> bytes:
    """Content of the address, without following redirects. Raises DownloadRefused or TooLarge."""
    content = bytearray()
    with _Deadline(TOTAL_SECONDS) as deadline, requests.Session() as session:
        session.trust_env = False  # straight to the address: a proxy would hide the one really reached
        adapter = _adapter(deadline)
        session.mount('https://', adapter)
        # Without it, plain HTTP would use the default adapter, which checks no address
        session.mount('http://', adapter)  # nosemgrep
        try:
            with session.get(url, timeout=TIMEOUT, allow_redirects=False, stream=True, headers=headers) as answer:
                if answer.status_code != 200:
                    raise DownloadRefused(f'status {answer.status_code}')
                for chunk in answer.iter_content(CHUNK):
                    content += chunk
                    if len(content) > max_bytes:
                        raise TooLarge
        except requests.RequestException as exc:
            raise DownloadRefused(str(exc)) from exc
        # A connection cut at the deadline can look like a normal end of the content
        if deadline.expired:
            raise DownloadRefused('too slow')
    return bytes(content)
