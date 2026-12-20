"""A site outside, standing in on this machine, and a name lookup that knows only the names a test gives it. Used by the
tests of `backend/link_preview/`: nothing is asked outside.

`StandInSite.fetcher()` is a `PageFetcher` whose connections all reach the stand-in, whatever address was asked for; the
addresses asked for are kept, so a test sees where the fetcher meant to go.
"""
from __future__ import annotations

import socket
import ssl
import threading
import time
from collections.abc import Callable, Iterable

from backend.link_preview.page_fetcher import PageFetcher

#: A public address for the names of a test (nothing is sent to it: the connection goes to the stand-in).
PUBLIC = "93.184.215.14"


def answer(body: bytes | str = b"", *, status: str = "200 OK", headers: Iterable[tuple[str, str]] | None = None) -> bytes:
    """The bytes of one HTTP answer."""
    data = body.encode() if isinstance(body, str) else body
    given = list(headers) if headers is not None else [("Content-Type", "text/html; charset=utf-8")]
    lines = [f"HTTP/1.1 {status}", *(f"{name}: {value}" for name, value in given),
             f"Content-Length: {len(data)}", "Connection: close"]
    return "\r\n".join(lines).encode("latin-1") + b"\r\n\r\n" + data


def page(head: str, body: str = "<p>page</p>") -> bytes:
    return answer(f"<!doctype html><html><head>{head}</head><body>{body}</body></html>")


class StandInSite:
    """Answers each connection by the path asked: `pages[path]` is the bytes of the answer, or a function that sends
    them to the socket. `requests` grows by the head of each request."""

    def __init__(self, tls_context: ssl.SSLContext | None = None):
        self.pages: dict[str, bytes | Callable[[socket.socket], None]] = {}
        self.names: dict[str, list[str]] = {}
        self.requests: list[str] = []
        self.looked_up: list[str] = []
        self.connected: list[tuple[str, int]] = []
        self.server_names: list[str] = []
        self._tls_context = tls_context
        if tls_context is not None:
            tls_context.sni_callback = lambda _sock, name, _context: self.server_names.append(name)
        self._listener = socket.create_server(("127.0.0.1", 0))
        self.port = self._listener.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def fetcher(self, **options) -> PageFetcher:
        options.setdefault("networks", lambda: [])
        return PageFetcher(resolve=self.resolve, connect=self.connect, **options)

    def resolve(self, host: str, port: int) -> list[str]:
        self.looked_up.append(host)
        if host in self.names:
            return self.names[host]
        if host.replace(".", "").isdigit() or ":" in host:
            return [host]   # an address stands for itself
        raise socket.gaierror(f"no such name: {host}")

    def connect(self, address: str, port: int, timeout_sec: float) -> socket.socket:
        self.connected.append((address, port))
        return socket.create_connection(("127.0.0.1", self.port), timeout=timeout_sec)

    def close(self) -> None:
        self._listener.close()

    def _accept(self) -> None:
        while True:
            try:
                connection, _ = self._listener.accept()
            except OSError:   # benign: the listener was closed
                return
            threading.Thread(target=self._serve, args=(connection,), daemon=True).start()

    def _serve(self, connection: socket.socket) -> None:
        try:
            if self._tls_context is not None:
                connection = self._tls_context.wrap_socket(connection, server_side=True)
            asked = b""
            while b"\r\n\r\n" not in asked:
                chunk = connection.recv(4096)
                if not chunk:
                    return
                asked += chunk
            head = asked.decode("latin-1")
            self.requests.append(head)
            reply = self.pages.get(head.split(" ")[1], answer(status="404 Not Found"))
            if callable(reply):
                reply(connection)
            else:
                connection.sendall(reply)
        except OSError:   # benign: the fetcher hung up first, as the tests of the limits make it
            pass
        finally:
            connection.close()


def drip(first: bytes, rest: bytes = b"x", *, every_sec: float = 0.05) -> Callable[[socket.socket], None]:
    """An answer that sends `first` and then `rest` again and again, never ending."""
    def send(connection: socket.socket) -> None:
        connection.sendall(first)
        while True:
            time.sleep(every_sec)
            connection.sendall(rest)
    return send
