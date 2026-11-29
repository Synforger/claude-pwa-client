"""What the backend reads from a linked page, and what it never reaches (`backend/link_preview/page_fetcher.py` with
`page_head_parser.py`), against a stand-in site (`stand_in_site.py`)."""
from __future__ import annotations

import datetime
import gzip
import ssl
import threading
import time

import pytest

from backend.link_preview import page_fetcher
from backend.link_preview.preview_failure import PreviewFailure
from backend.tests.link_preview.stand_in_site import PUBLIC, StandInSite, answer, drip, page


def fetched(site, url="http://news.example/story", **options):
    return site.fetcher(**options).fetch(url)


def refusal(site, url="http://news.example/story", **options) -> str:
    with pytest.raises(PreviewFailure) as failure:
        fetched(site, url, **options)
    return failure.value.reason


def to(location: str, status: str = "302 Found") -> bytes:
    return answer(status=status, headers=[("Location", location)])


def test_the_og_title_and_picture_are_taken(site):
    site.pages["/story"] = page('<title>the tab name</title><meta property="og:title" content=" Harbour &amp; sea ">'
                                '<meta property="og:image" content="https://pictures.example/harbour.png">'
                                '<meta name="twitter:image" content="https://pictures.example/other.png">')
    facts = fetched(site)
    assert (facts.title, facts.image) == ("Harbour & sea", "https://pictures.example/harbour.png")


@pytest.mark.parametrize("written, absolute", [
    ("/img/a.png", "http://news.example/img/a.png"),
    ("a.png", "http://news.example/dir/a.png"),
    ("//pictures.example/a.png", "http://pictures.example/a.png"),
])
def test_the_title_element_and_a_relative_twitter_picture_stand_in(site, written, absolute):
    site.pages["/dir/story"] = page(f'<title>\n  Plain\n  title </title><meta name="twitter:image" content="{written}">')
    facts = fetched(site, "http://news.example/dir/story")
    assert (facts.title, facts.image) == ("Plain title", absolute)


def test_a_page_that_names_neither_gives_neither(site):
    site.pages["/story"] = page("<meta charset='utf-8'>", "<title>in the body</title>"
                                '<meta property="og:image" content="/late.png">')
    facts = fetched(site)
    assert (facts.title, facts.image, facts.is_image_refused) == (None, None, False)


@pytest.mark.parametrize("content_type, meta, charset", [
    ("text/html; charset=Shift_JIS", "", "cp932"),
    ("text/html", '<meta charset="euc-jp">', "euc_jp"),
    ("text/html", '<meta http-equiv="Content-Type" content="text/html; charset=x-sjis">', "cp932"),
    ("text/html; charset=base64", "", "utf-8"),
])
def test_the_page_is_read_in_the_charset_it_names(site, content_type, meta, charset):
    html = f"<html><head>{meta}<title>港の写真</title></head></html>".encode(charset)
    site.pages["/story"] = answer(html, headers=[("Content-Type", content_type)])
    assert fetched(site).title == "港の写真"


def test_the_request_carries_a_general_name_and_nothing_about_the_one_who_asks(site):
    site.pages["/story?q=1"] = page("<title>t</title>")
    fetched(site, "http://news.example/story?q=1")
    [asked] = site.requests
    assert asked.split("\r\n")[:-2] == [
        "GET /story?q=1 HTTP/1.1", "Host: news.example", "User-Agent: Mozilla/5.0 (compatible; LinkPreview/1.0)",
        "Accept: text/html", "Accept-Encoding: identity", "Connection: close",
    ]


def test_the_connection_goes_to_the_address_that_was_checked_and_the_name_is_looked_up_once(site):
    answers = iter([[PUBLIC], ["127.0.0.1"]])
    site.pages["/story"] = page("<title>t</title>")
    fetcher = page_fetcher.PageFetcher(resolve=lambda host, port: next(answers), connect=site.connect, networks=list)
    assert fetcher.fetch("http://news.example/story").title == "t"
    assert site.connected == [(PUBLIC, 80)]


@pytest.mark.parametrize("inside", [
    "127.0.0.1", "192.168.1.10", "10.0.0.5", "169.254.169.254", "100.101.102.103", "0.0.0.0", "224.0.0.1",
    "::1", "fe80::1", "fd7a:115c:a1e0::53", "fd00::1",
])
def test_a_name_with_any_inside_address_is_not_connected_to(site, inside):
    site.names["news.example"] = [PUBLIC, inside]
    assert refusal(site) == "refused_address"
    assert site.connected == []


def test_a_name_with_an_address_of_this_machines_network_is_not_connected_to(site):
    networks = page_fetcher.local_networks()
    assert any(network.version == 4 and network.is_loopback for network in networks)
    site.names["news.example"] = ["93.184.215.200"]
    own = [page_fetcher.ipaddress.ip_network("93.184.215.0/24")]
    assert refusal(site, networks=lambda: own) == "refused_address"
    assert site.connected == []


@pytest.mark.parametrize("url", ["file:///etc/hosts", "http://127.0.0.1:8765/", "http://[::1]/", "http://localhost/",
                                 "http://mac.tail1.ts.net/", "http://192.168.0.1/admin"])
def test_a_url_that_leads_inside_is_never_connected_to(site, url):
    assert refusal(site, url) in {"refused_scheme", "refused_address", "refused_name"}
    assert site.connected == []


def test_a_redirect_is_followed_and_checked_again(site):
    site.pages["/story"] = to("/moved")
    site.pages["/moved"] = to("http://pictures.example/final", "301 Moved Permanently")
    site.pages["/final"] = page('<title>final</title><meta property="og:image" content="cover.png">')
    facts = fetched(site)
    assert (facts.title, facts.image) == ("final", "http://pictures.example/cover.png")
    assert site.looked_up == ["news.example", "news.example", "pictures.example", "pictures.example"]


@pytest.mark.parametrize("location, reason", [
    ("http://127.0.0.1:8765/sessions", "refused_address"),
    ("http://localhost/", "refused_name"),
    ("https://box.tail1.ts.net/", "refused_name"),
    ("http://router.example/", "refused_address"),
    ("file:///etc/passwd", "refused_scheme"),
])
def test_a_redirect_inside_is_not_followed(site, location, reason):
    site.names["router.example"] = ["192.168.0.1"]
    site.pages["/story"] = to(location)
    assert refusal(site) == reason
    assert site.connected == [(PUBLIC, 80)]


def test_redirects_end_after_a_few(site):
    site.pages["/story"] = to("/story")
    assert refusal(site) == "too_many_redirects"
    assert len(site.connected) == page_fetcher.MAX_REDIRECTS + 1


@pytest.mark.parametrize("picture", [
    "http://127.0.0.1/a.png", "http://192.168.0.1/a.png", "http://localhost:8765/a.png", "https://mac.t1.ts.net/a.png",
    "http://nas.local/a.png", "http://router.example/a.png", "file:///etc/passwd", "data:image/png;base64,AAAA",
    "http://0177.0.0.1/a.png", "http://no-such-name.example/a.png",
])
def test_a_picture_that_leads_inside_is_not_answered(site, picture):
    site.names["router.example"] = ["10.0.0.1"]
    site.pages["/story"] = page(f'<title>t</title><meta property="og:image" content="{picture}">')
    facts = fetched(site)
    assert (facts.title, facts.image, facts.is_image_refused) == ("t", None, True)
    assert len(site.connected) == 1


def test_no_more_than_the_limit_is_read_of_a_large_page(site):
    large = "<html><head><title>large</title><script>" + "x" * (3 * page_fetcher.MAX_PAGE_BYTES)
    site.pages["/story"] = answer(large + '</script><meta property="og:image" content="/late.png"></head></html>')
    facts = fetched(site)
    assert (facts.title, facts.image) == ("large", None)
    assert facts.bytes_read == page_fetcher.MAX_PAGE_BYTES


def test_reading_stops_when_the_head_is_over(site):
    site.pages["/story"] = page("<title>t</title>", "x" * page_fetcher.MAX_PAGE_BYTES)
    assert fetched(site).bytes_read <= page_fetcher.CHUNK_BYTES


def test_a_packed_page_is_unpacked_up_to_the_limit(site):
    html = b"<html><head><title>packed</title></head></html>"
    headers = [("Content-Type", "text/html"), ("Content-Encoding", "gzip")]
    site.pages["/story"] = answer(gzip.compress(html), headers=headers)
    assert fetched(site).title == "packed"
    bomb = gzip.compress(b"<html><head><script>" + b"x" * (64 * page_fetcher.MAX_PAGE_BYTES))
    parsed = []
    site.pages["/bomb"] = answer(bomb, headers=headers)
    original = page_fetcher.PageHeadParser.add
    page_fetcher.PageHeadParser.add = lambda self, chunk: (parsed.append(len(chunk)), original(self, chunk))
    try:
        fetched(site, "http://news.example/bomb")
    finally:
        page_fetcher.PageHeadParser.add = original
    assert sum(parsed) == page_fetcher.MAX_PAGE_BYTES
    site.pages["/br"] = answer(b"?", headers=[("Content-Type", "text/html"), ("Content-Encoding", "br")])
    assert refusal(site, "http://news.example/br") == "encoding"


@pytest.mark.parametrize("reply, reason", [
    (answer(b"%PDF", headers=[("Content-Type", "application/pdf")]), "not_html"),
    (answer(b"{}", headers=[("Content-Type", "application/json")]), "not_html"),
    (answer(b"<title>t</title>", headers=[]), "not_html"),
    (answer(status="404 Not Found"), "status_404"),
    (answer(status="503 Service Unavailable"), "status_503"),
    (answer(status="302 Found"), "status_302"),
    (b"not an answer\r\n\r\n", "read_failed"),
])
def test_an_answer_that_is_no_page_says_why(site, reply, reason):
    site.pages["/story"] = reply
    assert refusal(site) == reason


@pytest.mark.parametrize("reply", [
    drip(b"HTTP/1.1 200 OK\r\nX-Slow: "),
    drip(b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n<html><head>"),
    lambda connection: time.sleep(2),
], ids=["headers a byte at a time", "body a byte at a time", "no answer"])
def test_a_slow_page_is_given_up_at_the_deadline(site, reply):
    site.pages["/story"] = reply
    started = time.monotonic()
    assert refusal(site, timeout_sec=0.4) == "timeout"
    assert time.monotonic() - started < 1.5


def test_a_slow_name_lookup_is_given_up_at_the_deadline(site):
    release = threading.Event()
    fetcher = page_fetcher.PageFetcher(resolve=lambda host, port: release.wait(5) and [], networks=list, timeout_sec=0.3)
    started = time.monotonic()
    with pytest.raises(PreviewFailure) as failure:
        fetcher.fetch("http://news.example/")
    release.set()
    assert failure.value.reason == "timeout"
    assert time.monotonic() - started < 1.5


def test_a_picture_that_cannot_be_checked_in_time_makes_the_page_not_read(site):
    release = threading.Event()

    def resolve(host, port):
        if host == "pictures.example":
            release.wait(5)
        return site.resolve(host, port)

    site.pages["/story"] = page('<title>t</title><meta property="og:image" content="http://pictures.example/a.png">')
    fetcher = page_fetcher.PageFetcher(resolve=resolve, connect=site.connect, networks=list, timeout_sec=0.4)
    with pytest.raises(PreviewFailure) as failure:
        fetcher.fetch("http://news.example/story")
    release.set()
    assert failure.value.reason == "timeout"


def test_a_name_that_does_not_exist_and_an_address_that_does_not_answer_say_so(site):
    assert refusal(site, "http://no-such-name.example/") == "resolve_failed"

    def refused(address, port, timeout_sec):
        site.connected.append((address, port))
        raise ConnectionRefusedError

    site.names["news.example"] = [PUBLIC, "93.184.215.15"]
    fetcher = page_fetcher.PageFetcher(resolve=site.resolve, connect=refused, networks=list)
    with pytest.raises(PreviewFailure) as failure:
        fetcher.fetch("http://news.example/")
    assert failure.value.reason == "connect_failed"
    assert [address for address, _ in site.connected] == [PUBLIC, "93.184.215.15"]


def _certificate(tmp_path, name: str):
    """A certificate for `name` that signs itself, as a server context and a context that trusts it."""
    from cryptography import x509  # noqa: PLC0415
    from cryptography.hazmat.primitives import hashes, serialization  # noqa: PLC0415
    from cryptography.hazmat.primitives.asymmetric import ec  # noqa: PLC0415

    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, name)])
    now = datetime.datetime.now(datetime.timezone.utc)
    certificate = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
                   .serial_number(1).not_valid_before(now - datetime.timedelta(days=1))
                   .not_valid_after(now + datetime.timedelta(days=1))
                   .add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]), critical=False)
                   .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
                   .sign(key, hashes.SHA256()))
    pem = certificate.public_bytes(serialization.Encoding.PEM)
    (tmp_path / "cert.pem").write_bytes(pem)
    (tmp_path / "key.pem").write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                         serialization.NoEncryption()))
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(tmp_path / "cert.pem", tmp_path / "key.pem")
    return server, ssl.create_default_context(cadata=pem.decode())


def test_a_secure_page_is_asked_by_its_name_at_the_checked_address(tmp_path):
    server, trusting = _certificate(tmp_path, "news.example")
    site = StandInSite(server)
    try:
        site.names["news.example"] = site.names["other.example"] = [PUBLIC]
        site.pages["/story"] = page("<title>secure</title>")
        assert fetched(site, "https://news.example/story", tls_context=trusting).title == "secure"
        assert (site.connected, site.server_names) == ([(PUBLIC, 443)], ["news.example"])
        # a certificate for another name is not taken, nor one nothing vouches for
        assert refusal(site, "https://other.example/story", tls_context=trusting) == "tls_failed"
        assert refusal(site, "https://news.example/story") == "tls_failed"
    finally:
        site.close()
