"""Reads the head of a linked page from outside. Called by `link_preview_reader.py`, in a thread.

Every address the host's name stands for is checked (`address_rules.py`), and the connection goes to one of those
addresses as checked: the name is not looked up a second time, so it cannot be moved to an inside address in between.
Each redirect is checked the same way. One deadline covers the whole read, and no more than the head and a fixed amount
of bytes are taken. No cookie, no Referer and nothing about this machine or its user is sent.
"""
from __future__ import annotations

import contextlib
import http.client
import ipaddress
import socket
import ssl
import threading
import time
import zlib
from collections.abc import Callable
from typing import NamedTuple, TypeVar
from urllib.parse import quote, urljoin

import psutil

from backend.link_preview import address_rules
from backend.link_preview.page_head_parser import PageHeadParser
from backend.link_preview.preview_failure import PreviewFailure

READ_TIMEOUT_SEC = 5.0
#: One address that does not answer leaves time for the next one.
CONNECT_TIMEOUT_SEC = 2.0
#: At most this many bytes of a page are read, and unpacked. The reading stops where the head ends, which on most
#: pages is within a few tens of kilobytes; some large sites write more than 800 KB before their picture.
MAX_PAGE_BYTES = 1024 * 1024
CHUNK_BYTES = 16 * 1024
MAX_REDIRECTS = 4
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
HTML_TYPE = "text/html"
USER_AGENT = "Mozilla/5.0 (compatible; LinkPreview/1.0)"
REQUEST_HEADERS = {"User-Agent": USER_AGENT, "Accept": HTML_TYPE, "Accept-Encoding": "identity", "Connection": "close"}
# zlib's window sizes: a gzip stream, a zlib stream
_UNPACKERS = {"gzip": 16 + zlib.MAX_WBITS, "x-gzip": 16 + zlib.MAX_WBITS, "deflate": zlib.MAX_WBITS}
# The ASCII a redirect's address is left with as sent; the bytes outside ASCII are percent-encoded.
_LOCATION_SAFE = "".join(map(chr, range(0x21, 0x7F)))
# A prefix shorter than this is no network of its own (a tunnel that takes every address): the address alone counts.
_SHORTEST_PREFIX = {4: 8, 6: 16}

Network = ipaddress.IPv4Network | ipaddress.IPv6Network
_Result = TypeVar("_Result")


class PageFacts(NamedTuple):
    """What a page says of itself. `image` is an absolute URL that passed the address rules."""

    title: str | None
    image: str | None
    is_image_refused: bool
    bytes_read: int


def resolve_host(host: str, port: int) -> list[str]:
    """Every address the name `host` stands for, in the order the system prefers them."""
    found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(entry[4][0] for entry in found))


def connect_address(address: str, port: int, timeout_sec: float) -> socket.socket:
    """A connection to `address`, which is an address and no name."""
    return socket.create_connection((address, port), timeout=timeout_sec)


def local_networks() -> list[Network]:
    """The networks this machine is on."""
    found: list[Network] = []
    for entries in psutil.net_if_addrs().values():
        for entry in entries:
            if entry.family not in (socket.AF_INET, socket.AF_INET6):
                continue
            address = ipaddress.ip_address(entry.address.partition("%")[0])
            prefix = address.max_prefixlen
            if entry.netmask:
                prefix = bin(int(ipaddress.ip_address(entry.netmask.partition("%")[0]))).count("1")
            if prefix < _SHORTEST_PREFIX[address.version]:
                prefix = address.max_prefixlen
            found.append(ipaddress.ip_network(f"{address}/{prefix}", strict=False))
    return found


class PageFetcher:
    """Reads what a page says of itself."""

    def __init__(self, *, resolve: Callable[[str, int], list[str]] | None = None,
                 connect: Callable[[str, int, float], socket.socket] | None = None,
                 networks: Callable[[], list[Network]] | None = None,
                 tls_context: ssl.SSLContext | None = None,
                 timeout_sec: float = READ_TIMEOUT_SEC):
        """resolve, connect, networks: how a name is looked up, an address connected to and this machine's networks
        listed (tests give stand-ins)"""
        self._resolve = resolve or resolve_host
        self._connect = connect or connect_address
        self._networks = networks or local_networks
        self._tls_context = tls_context
        self._timeout_sec = timeout_sec

    def fetch(self, url: str) -> PageFacts:
        """The title and the picture of the page at `url`. Raises `PreviewFailure` when there is none to give."""
        deadline = time.monotonic() + self._timeout_sec
        try:
            return self._follow(url, deadline)
        except PreviewFailure:
            raise
        except (OSError, http.client.HTTPException, zlib.error, ValueError) as error:
            # a cut at the deadline shows as whatever the read happened to be doing
            if isinstance(error, TimeoutError) or time.monotonic() >= deadline:
                raise PreviewFailure("timeout") from None
            raise PreviewFailure("tls_failed" if isinstance(error, ssl.SSLError) else "read_failed") from None

    def _follow(self, url: str, deadline: float) -> PageFacts:
        for _ in range(MAX_REDIRECTS + 1):
            target = address_rules.parse_link(url)
            addresses = self._open_addresses(target, deadline)
            with self._connected(target, addresses, deadline) as connection:
                connection.putrequest("GET", target.path, skip_host=True, skip_accept_encoding=True)
                connection.putheader("Host", target.host_header)
                for name, value in REQUEST_HEADERS.items():
                    connection.putheader(name, value)
                connection.endheaders()
                with connection.getresponse() as response:
                    # headers cut at the deadline read as headers that ended
                    _seconds_left(deadline)
                    location = response.headers.get("Location")
                    if response.status in REDIRECT_STATUSES and location:
                        # headers arrive as Latin-1: the bytes as sent are encoded again
                        url = urljoin(url, quote(location.encode("latin-1"), safe=_LOCATION_SAFE))
                        continue
                    if response.status != 200:
                        raise PreviewFailure(f"status_{response.status}")
                    if response.headers.get_content_type() != HTML_TYPE:
                        raise PreviewFailure("not_html")
                    parser, bytes_read = self._read_head(response, deadline)
            return self._facts(url, parser, bytes_read, deadline)
        raise PreviewFailure("too_many_redirects")

    def _open_addresses(self, target: address_rules.LinkTarget, deadline: float) -> list[str]:
        """The addresses of `target`, all of them on the open internet."""
        try:
            addresses = _within(deadline, lambda: self._resolve(target.host, target.port))
        except (OSError, UnicodeError):
            raise PreviewFailure("resolve_failed") from None
        if not addresses:
            raise PreviewFailure("resolve_failed")
        own = self._networks()
        if not all(address_rules.is_open_address(address, own) for address in addresses):
            raise PreviewFailure("refused_address")
        return addresses

    @contextlib.contextmanager
    def _connected(self, target: address_rules.LinkTarget, addresses: list[str], deadline: float):
        """An HTTP connection over a socket to one of `addresses`, cut when the deadline passes."""
        sock = None
        for index, address in enumerate(addresses):
            try:
                sock = self._connect(address, target.port, min(_seconds_left(deadline), CONNECT_TIMEOUT_SEC))
                break
            except OSError:
                if index == len(addresses) - 1:
                    if time.monotonic() >= deadline:
                        raise PreviewFailure("timeout") from None
                    raise PreviewFailure("connect_failed") from None
        # A socket timeout starts over with every read, so a page sent a byte at a time would never end: at the deadline
        # the connection itself is shut (through a second handle, which TLS does not replace).
        handle = sock.dup()
        cut = threading.Timer(max(deadline - time.monotonic(), 0), _shut, [handle])
        cut.daemon = True
        try:
            cut.start()
            sock.settimeout(_seconds_left(deadline))
            if target.scheme == "https":
                context = self._tls_context or ssl.create_default_context()
                sock = context.wrap_socket(sock, server_hostname=target.host)
            connection = http.client.HTTPConnection(target.host, target.port)
            connection.sock = sock
            try:
                yield connection
            finally:
                connection.close()
        finally:
            cut.cancel()
            sock.close()
            handle.close()

    def _read_head(self, response: http.client.HTTPResponse, deadline: float) -> tuple[PageHeadParser, int]:
        """Read until the head is over, the page ends or the limit is reached. → the parser and the bytes read"""
        encoding = (response.headers.get("Content-Encoding") or "identity").strip().lower()
        if encoding != "identity" and encoding not in _UNPACKERS:
            raise PreviewFailure("encoding")
        unpacker = zlib.decompressobj(_UNPACKERS[encoding]) if encoding in _UNPACKERS else None
        parser = PageHeadParser(response.headers.get_content_charset())
        bytes_read = bytes_parsed = 0
        while not parser.is_done and bytes_read < MAX_PAGE_BYTES and bytes_parsed < MAX_PAGE_BYTES:
            chunk = response.read1(min(CHUNK_BYTES, MAX_PAGE_BYTES - bytes_read))
            if time.monotonic() >= deadline:
                raise PreviewFailure("timeout")
            if not chunk:
                break
            bytes_read += len(chunk)
            if unpacker is not None:
                chunk = unpacker.decompress(chunk, MAX_PAGE_BYTES - bytes_parsed)
            bytes_parsed += len(chunk)
            parser.add(chunk)
        parser.finish()
        return parser, bytes_read

    def _facts(self, page_url: str, parser: PageHeadParser, bytes_read: int, deadline: float) -> PageFacts:
        image = None
        if parser.image:
            try:
                image = urljoin(page_url, parser.image)
                self._open_addresses(address_rules.parse_link(image), deadline)
            except PreviewFailure as failure:
                # not knowing in time is no refusal: the page counts as not read, and is tried again sooner
                if failure.reason == "timeout":
                    raise
                image = None
            except ValueError:
                image = None
        return PageFacts(parser.title, image, bool(parser.image) and image is None, bytes_read)


def _seconds_left(deadline: float) -> float:
    left = deadline - time.monotonic()
    if left <= 0:
        raise PreviewFailure("timeout")
    return left


def _within(deadline: float, call: Callable[[], _Result]) -> _Result:
    """What `call` returns, waited for until the deadline only (a name lookup has no time limit of its own; one that
    is given up on ends in its thread when the system gives up too)."""
    done: list[tuple[bool, object]] = []

    def work() -> None:
        try:
            done.append((True, call()))
        except Exception as error:  # handed to the caller below
            done.append((False, error))

    thread = threading.Thread(target=work, daemon=True, name="link-preview-resolve")
    thread.start()
    thread.join(_seconds_left(deadline))
    if not done:
        raise PreviewFailure("timeout")
    succeeded, value = done[0]
    if not succeeded:
        raise value
    return value


def _shut(handle: socket.socket) -> None:
    with contextlib.suppress(OSError):  # benign: the other side closed first
        handle.shutdown(socket.SHUT_RDWR)
