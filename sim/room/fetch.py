"""The safe, GET-only fetcher (contracts 7.10 and I16).

``LiveFetcher`` resolves a host once, checks every returned address against
the I16 address rules, and connects to the checked IP rather than to the name.
The only injectable outside pieces are the resolver, the socket factory and
the clock, so the unit tests never touch the network.
"""

from __future__ import annotations

import http.client
import ipaddress
import re
import socket
import ssl
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence
from urllib.parse import quote, unquote, urljoin, urlsplit

from sim.room import settings
from sim.room.extract import extract

SHARED_NETWORK = ipaddress.ip_network("100.64.0.0/10")
CHARSET_RE = re.compile(r"charset\s*=\s*\"?([^\";\s]+)", re.IGNORECASE)

Connector = Callable[[str, int, str, str, float], Any]


class FetchRefused(Exception):
    """A fetch was refused before or while reading, with a stable reason slug."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"fetch refused: {reason}")


@dataclass
class Page:
    """A fetched page, or one served by a fake fetcher."""

    url: str
    final_url: str
    status: int = 200
    content_type: str = ""
    title: str = ""
    text: str = ""
    links: list[str] = field(default_factory=list)
    published: str | None = None


def _allowed_address(value: str) -> bool:
    """True only for an I16-allowed global unicast address."""
    try:
        address = ipaddress.ip_address(value.split("%", 1)[0])
    except ValueError:
        return False
    if getattr(address, "ipv4_mapped", None) is not None:
        return _allowed_address(str(address.ipv4_mapped))
    if address.is_multicast:
        return False
    if address.version == 4 and address in SHARED_NETWORK:
        return False
    return bool(address.is_global)


def _default_connect(ip: str, port: int, host: str, scheme: str,
                     timeout: float) -> Any:
    """Open a TCP connection to ``ip``; ``host`` names the TLS peer only."""
    del host, scheme
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    try:
        sock.settimeout(timeout)
        if family == socket.AF_INET6:
            sock.connect((ip, port, 0, 0))
        else:
            sock.connect((ip, port))
    except BaseException:
        sock.close()
        raise
    return sock


_TLS_CONTEXT: ssl.SSLContext | None = None


def tls_context() -> ssl.SSLContext:
    """The system's trust roots minus expired ones, built once.

    Some Windows stores still hold a root that has expired (an ISRG Root X2
    copy that ended in September 2025). OpenSSL may pick it as the anchor and
    then fail with "certificate has expired" although a valid path exists.
    Loading only unexpired roots into a fresh client context avoids that and
    keeps full verification (CERT_REQUIRED, hostname check).
    """
    global _TLS_CONTEXT
    if _TLS_CONTEXT is not None:
        return _TLS_CONTEXT
    base = ssl.create_default_context()
    ders = base.get_ca_certs(binary_form=True)
    infos = base.get_ca_certs()
    context = base
    if ders and len(ders) == len(infos):
        fresh = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        fresh.minimum_version = ssl.TLSVersion.TLSv1_2
        now = time.time()
        kept = 0
        for der, info in zip(ders, infos):
            try:
                expired = ssl.cert_time_to_seconds(info["notAfter"]) < now
            except (KeyError, ValueError):
                expired = False
            if not expired:
                fresh.load_verify_locations(cadata=der)
                kept += 1
        if kept:
            context = fresh
    _TLS_CONTEXT = context
    return context


def _split_media_type(content_type: str | None) -> str:
    if not content_type:
        return ""
    return content_type.split(";", 1)[0].strip().lower()


def _charset(content_type: str | None) -> str | None:
    if not content_type:
        return None
    match = CHARSET_RE.search(content_type)
    return match.group(1).strip() if match else None


def _decode(body: bytes, content_type: str | None) -> str:
    charset = _charset(content_type) or "utf-8"
    try:
        return body.decode(charset, "replace")
    except LookupError:
        return body.decode("utf-8", "replace")


def _last_path_part(url: str) -> str:
    path = unquote(urlsplit(url).path)
    part = path.rstrip("/").rsplit("/", 1)[-1]
    return part or urlsplit(url).hostname or ""


def _request_target(split: Any) -> str:
    """Return an origin-form request target with unsafe characters quoted."""
    path = split.path or "/"
    if not path.startswith("/"):
        path = "/" + path
    target = quote(path, safe="/%:@!$&'()*+,;=-._~")
    if split.query:
        target += "?" + quote(split.query, safe="=&?/:;+,%@!$'()*-._~")
    return target


def _host_header(host: str, explicit_port: int | None, port: int) -> str:
    display = f"[{host}]" if ":" in host else host
    if explicit_port is not None:
        return f"{display}:{port}"
    return display


class LiveFetcher:
    """A constrained live HTTP fetcher; see contracts 7.10 and I16."""

    def __init__(
        self,
        resolver: Callable[..., Sequence[Any]] = socket.getaddrinfo,
        connect: Connector | None = None,
        clock: Callable[[], float] = time.monotonic,
        config: Mapping[str, Any] | None = None,
    ) -> None:
        self.resolver = resolver
        self.connect = connect or _default_connect
        self.clock = clock
        self.config = settings(config)

    def _remaining(self, deadline: float) -> float:
        remaining = deadline - float(self.clock())
        if remaining <= 0:
            raise FetchRefused("timeout")
        return remaining

    def _checked_url(self, url: str) -> tuple[Any, str, str, int, str, str]:
        """Validate scheme, port and host shape; return split and details."""
        try:
            split = urlsplit(url)
        except ValueError as exc:
            raise FetchRefused("scheme") from exc
        scheme = split.scheme.lower()
        if scheme not in {"http", "https"}:
            raise FetchRefused("scheme")
        host = split.hostname
        if not host:
            raise FetchRefused("dns")
        try:
            explicit_port = split.port
        except ValueError as exc:
            raise FetchRefused("port") from exc
        port = explicit_port if explicit_port is not None else (
            443 if scheme == "https" else 80
        )
        allowed_ports = {int(value) for value in self.config["allowed_ports"]}
        if port not in allowed_ports:
            raise FetchRefused("port")
        target = _request_target(split)
        header = _host_header(host, explicit_port, port)
        return split, scheme, host, port, target, header

    def _resolve(self, host: str, port: int) -> str:
        """Resolve once and refuse if any returned address is not allowed."""
        try:
            infos = self.resolver(host, port)
        except (OSError, UnicodeError) as exc:
            raise FetchRefused("dns") from exc
        addresses: list[str] = []
        for info in infos:
            try:
                address = str(info[4][0])
            except (IndexError, TypeError):
                raise FetchRefused("dns")
            if not _allowed_address(address):
                raise FetchRefused("address")
            addresses.append(address)
        if not addresses:
            raise FetchRefused("dns")
        return addresses[0]

    def _read_body(self, response: Any, sock: Any, deadline: float) -> bytes:
        chunk_size = int(self.config["read_chunk_bytes"])
        maximum = int(self.config["max_bytes"])
        chunks: list[bytes] = []
        total = 0
        while True:
            sock.settimeout(self._remaining(deadline))
            chunk = response.read(chunk_size)
            if float(self.clock()) > deadline:
                raise FetchRefused("timeout")
            if not chunk:
                break
            total += len(chunk)
            if total > maximum:
                raise FetchRefused("size")
            chunks.append(chunk)
        return b"".join(chunks)

    def fetch(
        self,
        url: str,
        method: str = "GET",
        accept: Sequence[str] = ("text/html", "text/plain"),
    ) -> Page:
        """Fetch one URL, following at most three redirects."""
        if method != "GET":
            raise FetchRefused("method")
        accepts = tuple(str(item).strip().lower() for item in accept)
        timeout = float(self.config["timeout_seconds"])
        deadline = float(self.clock()) + timeout
        max_redirects = int(self.config["max_redirects"])
        redirect_codes = {int(code) for code in self.config["redirect_codes"]}
        current = url
        redirects = 0

        while True:
            split, scheme, host, port, target, host_header = self._checked_url(current)
            remaining = self._remaining(deadline)
            ip = self._resolve(host, port)
            remaining = self._remaining(deadline)

            sock: Any = None
            conn: Any = None
            try:
                sock = self.connect(ip, port, host, scheme, remaining)
                if sock is None:
                    raise OSError("connector returned no socket")
                sock.settimeout(self._remaining(deadline))
                if scheme == "https":
                    sock = tls_context().wrap_socket(sock, server_hostname=host)
                    sock.settimeout(self._remaining(deadline))

                connection_class = (
                    http.client.HTTPSConnection
                    if scheme == "https"
                    else http.client.HTTPConnection
                )
                conn = connection_class(host, port, timeout=self._remaining(deadline))
                conn.sock = sock
                headers = {
                    "Host": host_header,
                    "User-Agent": str(self.config["user_agent"]),
                    "Accept": ", ".join(accepts),
                }
                conn.request("GET", target, headers=headers)
                response = conn.getresponse()
                status = int(response.status)

                if status in redirect_codes:
                    redirects += 1
                    if redirects > max_redirects:
                        raise FetchRefused("redirects")
                    location = response.getheader("Location")
                    if not location:
                        raise FetchRefused("status")
                    current = urljoin(current, location)
                    continue

                if status != 200:
                    raise FetchRefused("status")

                content_type = response.getheader("Content-Type")
                media_type = _split_media_type(content_type)
                if media_type not in accepts:
                    raise FetchRefused("content_type")

                body = self._read_body(response, sock, deadline)
                text = _decode(body, content_type)
                if media_type == "text/html":
                    extracted = extract(text, current)
                    return Page(
                        url=url,
                        final_url=current,
                        status=status,
                        content_type=content_type or "",
                        title=extracted.title,
                        text=extracted.text,
                        links=extracted.links,
                        published=extracted.published,
                    )
                return Page(
                    url=url,
                    final_url=current,
                    status=status,
                    content_type=content_type or "",
                    title=_last_path_part(current),
                    text=text,
                    links=[],
                    published=None,
                )
            except FetchRefused:
                raise
            except (TimeoutError, socket.timeout) as exc:
                raise FetchRefused("timeout") from exc
            except (ssl.SSLError, OSError, http.client.HTTPException) as exc:
                # A refused connection, a TLS failure or a broken response.
                raise FetchRefused("connect") from exc
            finally:
                if conn is not None:
                    conn.close()
                elif sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass


class FakeFetcher:
    """Return recorded pages; a missing page is refused like a live 404."""

    def __init__(self, pages: Mapping[str, Page]) -> None:
        self.pages = dict(pages)

    def fetch(
        self,
        url: str,
        method: str = "GET",
        accept: Sequence[str] = ("text/html", "text/plain"),
    ) -> Page:
        del accept
        if method != "GET":
            raise FetchRefused("method")
        try:
            return self.pages[url]
        except KeyError as exc:
            raise FetchRefused("status") from exc


class NoNetwork:
    """A fetcher and searcher that make a replay's accidental call visible."""

    def fetch(
        self,
        url: str,
        method: str = "GET",
        accept: Sequence[str] = ("text/html", "text/plain"),
    ) -> Page:
        del url, method, accept
        raise AssertionError("network call in replay")

    def search(self, query: str) -> list[Any]:
        del query
        raise AssertionError("network call in replay")


__all__ = [
    "FakeFetcher",
    "FetchRefused",
    "LiveFetcher",
    "NoNetwork",
    "Page",
]
