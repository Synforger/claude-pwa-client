"""Which links the backend reads: the form of the URL, the name of its host and the addresses that name stands for.
Only computes (`page_fetcher.py` looks the name up and connects).

Only the open internet is read. An address passes when it is a global unicast address; this machine, the home network,
link-local, CGNAT and the tailnet, unique local, unspecified, multicast and the other special ranges do not. An address
of a network this machine is on does not pass either: the devices of a home network can have global IPv6 addresses.
"""
from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterable
from typing import NamedTuple
from urllib.parse import quote, urlsplit

from backend.link_preview.preview_failure import PreviewFailure

#: A longer URL is not read.
MAX_URL_LENGTH = 2048
DEFAULT_PORTS = {"http": 80, "https": 443}
#: Names that stand for this machine, the home network or the tailnet: the name itself and everything under it.
REFUSED_NAMES = ("localhost", "local", "ts.net")
#: The only IPv6 space with public addresses.
IPV6_GLOBAL_UNICAST = ipaddress.ip_network("2000::/3")
#: The prefix under which an IPv6-only network writes an IPv4 address (= NAT64); the IPv4 address in it is judged.
IPV6_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_HOST_RE = re.compile(r"[a-z0-9._\-]+|[0-9a-f:.]*:[0-9a-f:.]*")
# A browser reads a host whose last label is a number as an IPv4 address, in octal and hexadecimal too.
_NUMBER_LABEL_RE = re.compile(r"[0-9]+|0x[0-9a-f]*")
# What a URL may hold as written; the rest (spaces, letters outside ASCII) is percent-encoded.
_URL_SAFE = "!#$%&'()*+,/:;=?@[]-._~"


class LinkTarget(NamedTuple):
    """Where a link leads, ready to be asked."""

    scheme: str
    host: str          # ASCII, lower case, an IPv6 address without brackets
    port: int
    path: str          # the path and the query, percent-encoded

    @property
    def host_header(self) -> str:
        name = f"[{self.host}]" if ":" in self.host else self.host
        return name if self.port == DEFAULT_PORTS[self.scheme] else f"{name}:{self.port}"


def parse_link(url: str) -> LinkTarget:
    """`url` taken apart. Raises `PreviewFailure` for a URL that is not read (`bad_url`, `refused_scheme`,
    `refused_name`)."""
    if len(url) > MAX_URL_LENGTH:
        raise PreviewFailure("bad_url")
    try:
        parts = urlsplit(url.strip())
        port = parts.port
        has_user = parts.username is not None or parts.password is not None
    except ValueError:   # a port that is no number, brackets that do not close
        raise PreviewFailure("bad_url") from None
    scheme = parts.scheme.lower()
    if scheme not in DEFAULT_PORTS:
        raise PreviewFailure("refused_scheme")
    host = host_of(url)
    if host is None or has_user or port == 0:
        raise PreviewFailure("bad_url")
    if is_refused_name(host):
        raise PreviewFailure("refused_name")
    path = quote(parts.path or "/", safe=_URL_SAFE)
    if parts.query:
        path += "?" + quote(parts.query, safe=_URL_SAFE)
    return LinkTarget(scheme, host, port or DEFAULT_PORTS[scheme], path)


def host_of(url: str) -> str | None:
    """The host of `url` as it is asked for (ASCII, lower case, no brackets); None when it has none that is well
    formed. It holds no other part of the URL."""
    try:
        host = urlsplit(url.strip()).hostname or ""
        if not host.isascii():
            host = host.encode("idna").decode("ascii").lower()
    except ValueError:   # brackets that do not close, a name IDNA refuses
        return None
    if not _HOST_RE.fullmatch(host):
        return None
    if ":" not in host and _NUMBER_LABEL_RE.fullmatch(host.rstrip(".").rpartition(".")[2]):
        # only the usual form of an IPv4 address is read, so that a browser and this machine read the same address
        try:
            ipaddress.IPv4Address(host)
        except ValueError:
            return None
    return host


def is_refused_name(host: str) -> bool:
    """Whether `host` says by itself that it is not on the open internet."""
    name = host.rstrip(".")
    return not name or any(name == refused or name.endswith("." + refused) for refused in REFUSED_NAMES)


def is_open_address(text: str, own_networks: Iterable[ipaddress.IPv4Network | ipaddress.IPv6Network] = ()) -> bool:
    """Whether `text` is an address of the open internet.

    own_networks: the networks this machine is on
    """
    try:
        address = ipaddress.ip_address(text)
    except ValueError:
        return False
    if address.version == 6:
        if address.scope_id is not None:
            return False
        if address.ipv4_mapped is not None:
            address = address.ipv4_mapped
        elif address in IPV6_NAT64:
            address = ipaddress.IPv4Address(int(address) & 0xFFFFFFFF)
        elif address not in IPV6_GLOBAL_UNICAST:
            return False
    if not address.is_global or address.is_multicast:
        return False
    return not any(address in network for network in own_networks)
