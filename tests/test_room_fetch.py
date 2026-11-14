from __future__ import annotations

import io
import socket
import unittest

from sim.room.fetch import (
    FakeFetcher,
    FetchRefused,
    LiveFetcher as _LiveFetcher,
    NoNetwork,
    Page,
)
from tests.support import web_config

WEB = web_config()


def LiveFetcher(*args, **kwargs):
    """Every test fetcher gets the full run config (B5b settings rule)."""
    kwargs.setdefault("config", WEB)
    return _LiveFetcher(*args, **kwargs)

PUBLIC = "93.184.216.34"
PUBLIC_OTHER = "1.1.1.1"


class HookedReader(io.BytesIO):
    """A socket file that can move a fake clock when the body is read."""

    def __init__(self, data: bytes, on_read=None) -> None:
        super().__init__(data)
        self.on_read = on_read

    def read(self, size: int = -1) -> bytes:
        chunk = super().read(size)
        if chunk and self.on_read is not None:
            self.on_read()
        return chunk


class FakeSocket:
    def __init__(self, data: bytes, on_read=None) -> None:
        self._reader = HookedReader(data, on_read)
        self.sent = b""
        self.timeouts: list[float] = []
        self.closed = False

    def sendall(self, data: bytes) -> None:
        self.sent += data

    def makefile(self, mode: str, buffering: int = -1):
        del mode, buffering
        return self._reader

    def settimeout(self, timeout: float) -> None:
        self.timeouts.append(timeout)

    def close(self) -> None:
        self.closed = True


class FakeConnect:
    def __init__(self, responses: list[bytes], on_read=None) -> None:
        self.responses = list(responses)
        self.on_read = on_read
        self.calls: list[tuple[str, int, str, str, float]] = []
        self.sockets: list[FakeSocket] = []

    def __call__(self, ip: str, port: int, host: str, scheme: str,
                 timeout: float) -> FakeSocket:
        self.calls.append((ip, port, host, scheme, timeout))
        if not self.responses:
            raise AssertionError("the fetcher opened an unexpected connection")
        sock = FakeSocket(self.responses.pop(0), self.on_read)
        self.sockets.append(sock)
        return sock


def http_response(
    status: int = 200,
    body: bytes = b"",
    content_type: str | None = "text/html; charset=utf-8",
    headers: dict[str, str] | None = None,
    content_length: bool = True,
) -> bytes:
    reasons = {200: "OK", 301: "Moved Permanently", 404: "Not Found"}
    lines = [f"HTTP/1.1 {status} {reasons.get(status, 'Test')}"]
    if content_type is not None:
        lines.append(f"Content-Type: {content_type}")
    if content_length:
        lines.append(f"Content-Length: {len(body)}")
    for name, value in (headers or {}).items():
        lines.append(f"{name}: {value}")
    lines.append("Connection: close")
    return ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1") + body


def _info(address: str, port: int):
    if ":" in address:
        return (
            socket.AF_INET6,
            socket.SOCK_STREAM,
            socket.IPPROTO_TCP,
            "",
            (address, port, 0, 0),
        )
    return (
        socket.AF_INET,
        socket.SOCK_STREAM,
        socket.IPPROTO_TCP,
        "",
        (address, port),
    )


def resolver_for(*addresses: str):
    def resolve(host: str, port: int):
        del host
        return [_info(address, port) for address in addresses]

    return resolve


def routing_resolver(routes: dict[str, tuple[str, ...]]):
    def resolve(host: str, port: int):
        return [_info(address, port) for address in routes[host]]

    return resolve


def refused(addresses: tuple[str, ...], url: str = "http://example.org/") -> FetchRefused:
    connect = FakeConnect([])
    fetcher = LiveFetcher(
        resolver=resolver_for(*addresses),
        connect=connect,
        clock=lambda: 0.0,
    )
    try:
        fetcher.fetch(url)
    except FetchRefused as exc:
        return exc
    raise AssertionError("the fetch was not refused")


ADDRESSES = [
    ("ipv4_loopback", "127.0.0.1"),
    ("ipv6_loopback", "::1"),
    ("private_10", "10.0.0.1"),
    ("private_172_16", "172.16.0.1"),
    ("private_192_168", "192.168.1.1"),
    ("link_local_ipv4", "169.254.1.1"),
    ("shared_100_64", "100.64.0.1"),
    ("unspecified", "0.0.0.0"),
    ("unique_local", "fc00::1"),
    ("link_local_ipv6", "fe80::1"),
    ("mapped_loopback", "::ffff:127.0.0.1"),
    ("multicast", "224.0.0.1"),
]


class AddressRefusalTests(unittest.TestCase):
    pass


def _address_test(label: str, address: str):
    def test(self: unittest.TestCase) -> None:
        exc = refused((address,))
        self.assertEqual(exc.reason, "address", label)

    test.__name__ = f"test_refuses_{label}"
    return test


for _label, _address in ADDRESSES:
    setattr(AddressRefusalTests, f"test_refuses_{_label}", _address_test(_label, _address))


class FetchRefusalTests(unittest.TestCase):
    def test_refuses_if_any_resolved_address_is_private(self) -> None:
        connect = FakeConnect([])
        fetcher = LiveFetcher(
            resolver=resolver_for(PUBLIC, "10.0.0.1"),
            connect=connect,
            clock=lambda: 0.0,
        )
        with self.assertRaises(FetchRefused) as caught:
            fetcher.fetch("http://example.org/")
        self.assertEqual(caught.exception.reason, "address")
        self.assertEqual(connect.calls, [])

    def test_refuses_redirect_to_a_private_host(self) -> None:
        connect = FakeConnect(
            [http_response(301, headers={"Location": "http://private.test/secret"})]
        )
        fetcher = LiveFetcher(
            resolver=routing_resolver(
                {"example.org": (PUBLIC,), "private.test": ("192.168.1.2",)}
            ),
            connect=connect,
            clock=lambda: 0.0,
        )
        with self.assertRaises(FetchRefused) as caught:
            fetcher.fetch("http://example.org/start")
        self.assertEqual(caught.exception.reason, "address")
        self.assertEqual(len(connect.calls), 1)

    def test_refuses_a_fourth_redirect(self) -> None:
        redirect = http_response(301, headers={"Location": "/again"})
        connect = FakeConnect([redirect, redirect, redirect, redirect])
        fetcher = LiveFetcher(
            resolver=resolver_for(PUBLIC),
            connect=connect,
            clock=lambda: 0.0,
        )
        with self.assertRaises(FetchRefused) as caught:
            fetcher.fetch("http://example.org/start")
        self.assertEqual(caught.exception.reason, "redirects")
        self.assertEqual(len(connect.calls), 4)

    def test_three_redirects_are_allowed(self) -> None:
        connect = FakeConnect(
            [
                http_response(301, headers={"Location": "/one"}),
                http_response(302, headers={"Location": "/two"}),
                http_response(307, headers={"Location": "/three"}),
                http_response(200, body=b"<main><p>Arrived.</p></main>"),
            ]
        )
        fetcher = LiveFetcher(
            resolver=resolver_for(PUBLIC),
            connect=connect,
            clock=lambda: 0.0,
        )
        page = fetcher.fetch("http://example.org/start")
        self.assertEqual(page.url, "http://example.org/start")
        self.assertEqual(page.final_url, "http://example.org/three")
        self.assertEqual(page.text, "Arrived.")

    def test_refuses_a_method_other_than_get_before_resolving(self) -> None:
        calls: list[tuple[str, int]] = []

        def resolver(host: str, port: int):
            calls.append((host, port))
            return []

        fetcher = LiveFetcher(resolver=resolver, connect=FakeConnect([]), clock=lambda: 0.0)
        with self.assertRaises(FetchRefused) as caught:
            fetcher.fetch("http://example.org/", method="POST")
        self.assertEqual(caught.exception.reason, "method")
        self.assertEqual(calls, [])

    def test_refuses_an_http_port_other_than_80_or_443(self) -> None:
        calls: list[tuple[str, int]] = []

        def resolver(host: str, port: int):
            calls.append((host, port))
            return []

        fetcher = LiveFetcher(resolver=resolver, connect=FakeConnect([]), clock=lambda: 0.0)
        with self.assertRaises(FetchRefused) as caught:
            fetcher.fetch("http://example.org:8080/")
        self.assertEqual(caught.exception.reason, "port")
        self.assertEqual(calls, [])

    def test_refuses_a_non_http_scheme(self) -> None:
        fetcher = LiveFetcher(
            resolver=lambda host, port: [], connect=FakeConnect([]), clock=lambda: 0.0
        )
        with self.assertRaises(FetchRefused) as caught:
            fetcher.fetch("ftp://example.org/file")
        self.assertEqual(caught.exception.reason, "scheme")

    def test_refuses_a_body_over_two_megabytes_without_content_length(self) -> None:
        body = b"x" * (2_000_001)
        connect = FakeConnect(
            [http_response(200, body=body, content_type="text/plain", content_length=False)]
        )
        fetcher = LiveFetcher(
            resolver=resolver_for(PUBLIC),
            connect=connect,
            clock=lambda: 0.0,
        )
        with self.assertRaises(FetchRefused) as caught:
            fetcher.fetch("http://example.org/big.txt")
        self.assertEqual(caught.exception.reason, "size")

    def test_refuses_when_the_reads_pass_the_deadline(self) -> None:
        clock = {"now": 0.0}

        def on_read() -> None:
            clock["now"] = 11.0

        connect = FakeConnect(
            [http_response(200, body=b"<main><p>Late.</p></main>")],
            on_read=on_read,
        )
        fetcher = LiveFetcher(
            resolver=resolver_for(PUBLIC),
            connect=connect,
            clock=lambda: clock["now"],
        )
        with self.assertRaises(FetchRefused) as caught:
            fetcher.fetch("http://example.org/slow")
        self.assertEqual(caught.exception.reason, "timeout")

    def test_refuses_an_unaccepted_content_type(self) -> None:
        connect = FakeConnect(
            [http_response(200, body=b"%PDF-1.4", content_type="application/pdf")]
        )
        fetcher = LiveFetcher(
            resolver=resolver_for(PUBLIC),
            connect=connect,
            clock=lambda: 0.0,
        )
        with self.assertRaises(FetchRefused) as caught:
            fetcher.fetch("http://example.org/file")
        self.assertEqual(caught.exception.reason, "content_type")

    def test_refuses_a_non_200_status(self) -> None:
        connect = FakeConnect([http_response(404, body=b"missing", content_type="text/plain")])
        fetcher = LiveFetcher(
            resolver=resolver_for(PUBLIC),
            connect=connect,
            clock=lambda: 0.0,
        )
        with self.assertRaises(FetchRefused) as caught:
            fetcher.fetch("http://example.org/missing")
        self.assertEqual(caught.exception.reason, "status")

    def test_refuses_a_dns_failure(self) -> None:
        def resolver(host: str, port: int):
            del host, port
            raise socket.gaierror("no such host")

        fetcher = LiveFetcher(
            resolver=resolver, connect=FakeConnect([]), clock=lambda: 0.0
        )
        with self.assertRaises(FetchRefused) as caught:
            fetcher.fetch("http://missing.test/")
        self.assertEqual(caught.exception.reason, "dns")

    def test_a_refused_connection_is_a_fetch_refusal(self) -> None:
        def connect(ip, port, host, scheme, timeout):
            del ip, port, host, scheme, timeout
            raise ConnectionRefusedError("refused")

        fetcher = LiveFetcher(
            resolver=lambda host, port: [(2, 1, 6, "", ("93.184.216.34", port))],
            connect=connect,
            clock=lambda: 0.0,
        )
        with self.assertRaises(FetchRefused) as caught:
            fetcher.fetch("http://example.test/")
        self.assertEqual(caught.exception.reason, "connect")


class TlsContextTests(unittest.TestCase):
    def test_context_verifies_and_holds_no_expired_root(self) -> None:
        import ssl

        from sim.room.fetch import tls_context

        context = tls_context()
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        import time as _time

        # Loose by a day: the context is built once per process.
        now = _time.time() - 86400
        for info in context.get_ca_certs():
            self.assertGreaterEqual(ssl.cert_time_to_seconds(info["notAfter"]), now)


class AllowedFetchTests(unittest.TestCase):
    def test_fetches_and_extracts_a_small_html_page(self) -> None:
        body = (
            b"<html><head><title>Example - Wikipedia</title>"
            b"<meta property=\"article:published_time\" content=\"2018-03-04T05:06:07Z\">"
            b"</head><body><main><p>One <a href=\"/two#part\">link</a>.</p>"
            b"<p>Two.</p><p>Three.</p></main></body></html>"
        )
        connect = FakeConnect([http_response(200, body=body)])
        fetcher = LiveFetcher(
            resolver=resolver_for(PUBLIC),
            connect=connect,
            clock=lambda: 0.0,
        )
        page = fetcher.fetch("http://example.org/one")
        self.assertEqual(page.url, "http://example.org/one")
        self.assertEqual(page.final_url, "http://example.org/one")
        self.assertEqual(page.status, 200)
        self.assertEqual(page.content_type, "text/html; charset=utf-8")
        self.assertEqual(page.title, "Example")
        self.assertEqual(page.text, "One link.\n\nTwo.\n\nThree.")
        self.assertEqual(page.links, ["http://example.org/two"])
        self.assertEqual(page.published, "2018-03-04")

        sent = connect.sockets[0].sent
        self.assertIn(b"GET /one HTTP/1.1", sent)
        self.assertIn(b"Host: example.org", sent)
        self.assertIn(
            b"User-Agent: sulmierz-sim/0.1 (research simulation)", sent
        )
        self.assertIn(b"Accept: text/html, text/plain", sent)

    def test_connects_to_the_checked_ip_not_the_host_name(self) -> None:
        connect = FakeConnect([http_response(200, body=b"<main><p>ok</p></main>")])
        fetcher = LiveFetcher(
            resolver=resolver_for(PUBLIC),
            connect=connect,
            clock=lambda: 0.0,
        )
        fetcher.fetch("http://example.org/")
        self.assertEqual(len(connect.calls), 1)
        ip, port, host, scheme, timeout = connect.calls[0]
        self.assertEqual(ip, PUBLIC)
        self.assertNotEqual(ip, host)
        self.assertEqual((port, host, scheme), (80, "example.org", "http"))
        self.assertGreater(timeout, 0)

    def test_text_plain_uses_its_charset_and_last_path_part(self) -> None:
        connect = FakeConnect(
            [
                http_response(
                    200,
                    body="caf\u00e9".encode("iso-8859-1"),
                    content_type="text/plain; charset=iso-8859-1",
                )
            ]
        )
        fetcher = LiveFetcher(
            resolver=resolver_for(PUBLIC),
            connect=connect,
            clock=lambda: 0.0,
        )
        page = fetcher.fetch("http://example.org/notes.txt")
        self.assertEqual(page.title, "notes.txt")
        self.assertEqual(page.text, "caf\u00e9")
        self.assertEqual(page.links, [])
        self.assertIsNone(page.published)

    def test_invalid_utf8_is_replaced(self) -> None:
        connect = FakeConnect(
            [
                http_response(
                    200,
                    body=b"bad \xff byte",
                    content_type="text/plain; charset=utf-8",
                )
            ]
        )
        fetcher = LiveFetcher(
            resolver=resolver_for(PUBLIC),
            connect=connect,
            clock=lambda: 0.0,
        )
        self.assertIn("\ufffd", fetcher.fetch("http://example.org/x").text)


class FakePortTests(unittest.TestCase):
    def test_fake_fetcher_returns_mapped_pages_and_refuses_missing(self) -> None:
        page = Page(
            url="shelf://sh-1",
            final_url="shelf://sh-1",
            title="A shelf item",
            text="Some text.",
        )
        fetcher = FakeFetcher({"shelf://sh-1": page})
        self.assertIs(fetcher.fetch("shelf://sh-1"), page)
        with self.assertRaises(FetchRefused) as caught:
            fetcher.fetch("shelf://missing")
        self.assertEqual(caught.exception.reason, "status")

    def test_no_network_names_the_replay_failure(self) -> None:
        with self.assertRaisesRegex(AssertionError, "network call in replay"):
            NoNetwork().fetch("https://example.org/")
        with self.assertRaisesRegex(AssertionError, "network call in replay"):
            NoNetwork().search("query")

    def test_default_constants_are_the_contract_values(self) -> None:
        web = WEB["web"]
        self.assertEqual(web["timeout_seconds"], 10.0)
        self.assertEqual(web["max_bytes"], 2_000_000)
        self.assertEqual(web["max_redirects"], 3)
        self.assertIn("onet.pl", web["news_domains"])


if __name__ == "__main__":
    unittest.main()
