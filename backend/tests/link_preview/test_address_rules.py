"""Which URLs and addresses the backend reads for a link card (`backend/link_preview/address_rules.py`)."""
from __future__ import annotations

import ipaddress

import pytest

from backend.link_preview import address_rules
from backend.link_preview.preview_failure import PreviewFailure


@pytest.mark.parametrize("address", [
    # this machine
    "127.0.0.1", "127.8.9.10", "::1",
    # the home network
    "10.0.0.1", "172.16.0.1", "172.31.255.255", "192.168.1.1",
    # link-local
    "169.254.169.254", "fe80::1", "fe80::1%en0",
    # CGNAT and the tailnet
    "100.64.0.1", "100.100.100.100", "100.127.255.254", "fd7a:115c:a1e0::1",
    # unique local
    "fc00::1", "fd12:3456:789a::1",
    # unspecified
    "0.0.0.0", "0.1.2.3", "::",
    # multicast
    "224.0.0.1", "233.252.0.1", "239.255.255.250", "ff02::1", "ff0e::1",
    # an inside IPv4 address written as IPv6
    "::ffff:127.0.0.1", "::ffff:192.168.0.1", "64:ff9b::7f00:1", "64:ff9b::a00:1", "64:ff9b:1::1", "::7f00:1",
    "2002:7f00:1::", "2001:0:1::1",
    # other special ranges
    "255.255.255.255", "240.0.0.1", "192.0.2.1", "198.18.0.1", "fec0::1", "100::1", "2001:db8::1", "5f00::1",
    # no address
    "news.example", "",
])
def test_an_address_that_is_not_of_the_open_internet_does_not_pass(address):
    assert not address_rules.is_open_address(address)


@pytest.mark.parametrize("address", [
    "8.8.8.8", "93.184.215.14", "100.63.255.255", "100.128.0.1", "172.32.0.1", "2606:2800:21f:cb07::1",
    "2400:cb00::1", "::ffff:8.8.8.8", "64:ff9b::808:808",
])
def test_an_address_of_the_open_internet_passes(address):
    assert address_rules.is_open_address(address)


def test_an_address_of_a_network_this_machine_is_on_does_not_pass():
    own = [ipaddress.ip_network("2400:4050:1234:5600::/64"), ipaddress.ip_network("93.184.215.0/24")]
    assert not address_rules.is_open_address("2400:4050:1234:5600::1", own)
    assert not address_rules.is_open_address("93.184.215.14", own)
    assert address_rules.is_open_address("2400:4050:1234:5700::1", own)


@pytest.mark.parametrize("url, reason", [
    ("file:///etc/passwd", "refused_scheme"),
    ("ftp://news.example/a", "refused_scheme"),
    ("data:text/html,<p>x</p>", "refused_scheme"),
    ("javascript:alert(1)", "refused_scheme"),
    ("//news.example/a", "refused_scheme"),
    ("http://localhost/", "refused_name"),
    ("http://LocalHost.:8765/", "refused_name"),
    ("http://app.localhost/", "refused_name"),
    ("http://printer.local/", "refused_name"),
    ("https://mac.tail1234.ts.net/page", "refused_name"),
    ("https://mac.tail1234.TS.NET./page", "refused_name"),
    ("https://ts.net/", "refused_name"),
    ("http://ｌｏｃａｌｈｏｓｔ/", "refused_name"),
    ("http:///nowhere", "bad_url"),
    ("http://someone:secret@news.example/", "bad_url"),
    ("http://127.0.0.1\\@news.example/", "bad_url"),
    ("http://news.example:99999/", "bad_url"),
    ("http://news.example:0/", "bad_url"),
    ("http://news example/", "bad_url"),
    ("http://%31%32%37.0.0.1/", "bad_url"),
    ("http://[::1/", "bad_url"),
    # numbers a browser reads as another IPv4 address than they look like
    ("http://2130706433/", "bad_url"),
    ("http://0177.0.0.1/", "bad_url"),
    ("http://0x7f.0.0.1/", "bad_url"),
    ("http://127.1/", "bad_url"),
    ("https://news.example/" + "a" * 2048, "bad_url"),
])
def test_a_url_that_is_not_read_says_why(url, reason):
    with pytest.raises(PreviewFailure) as refusal:
        address_rules.parse_link(url)
    assert refusal.value.reason == reason


def test_a_url_is_taken_apart_ready_to_be_asked():
    target = address_rules.parse_link("https://News.Example:8443/a b/%E6%B8%AF/港?q=1 2&r=%20#part")
    assert target == ("https", "news.example", 8443, "/a%20b/%E6%B8%AF/%E6%B8%AF?q=1%202&r=%20")
    assert target.host_header == "news.example:8443"
    plain = address_rules.parse_link("http://例え.example")
    assert (plain.host, plain.port, plain.path, plain.host_header) == ("xn--r8jz45g.example", 80, "/", "xn--r8jz45g.example")
    assert address_rules.parse_link("http://[2606:2800:21f::1]:8080/").host_header == "[2606:2800:21f::1]:8080"
