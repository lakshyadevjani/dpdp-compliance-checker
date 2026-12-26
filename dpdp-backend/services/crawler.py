"""Bounded HTTP(S) policy retrieval with DNS pinning and redirect validation."""
import http.client
import ipaddress
import socket
import ssl
import time
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_REDIRECTS = 3
TIMEOUT_SECONDS = 15
MAX_POLICY_CHARS = 200_000


class PolicyFetchError(ValueError):
    pass


def validate_target(url: str):
    if not isinstance(url, str) or len(url) > 2048 or any(c.isspace() or ord(c) < 32 for c in url):
        raise PolicyFetchError("Enter a valid public HTTP(S) URL.")
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        if port != (443 if parsed.scheme == "https" else 80):
            raise ValueError
        host = parsed.hostname.encode("idna").decode("ascii")
        if host.endswith("."):
            host = host[:-1]
        if not host or "%" in host:
            raise ValueError
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        if not addresses:
            raise ValueError
        candidates = list(dict.fromkeys(item[4][0] for item in addresses))
        for candidate in candidates:
            ip = ipaddress.ip_address(candidate)
            if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
                ip = ip.ipv4_mapped
            if not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_unspecified or ip.is_loopback or ip.is_link_local:
                raise ValueError
    except (ValueError, UnicodeError, OSError):
        raise PolicyFetchError("Only public HTTP(S) destinations on standard ports are allowed.") from None
    target = parsed.path or "/"
    if parsed.query:
        target += "?" + parsed.query
    return parsed.scheme, host, port, candidates[0], target


class PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host, port, ip, timeout):
        super().__init__(host, port, timeout=timeout)
        self._ip = ip

    def connect(self):
        self.sock = socket.create_connection((self._ip, self.port), self.timeout)


class PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host, port, ip, timeout):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        self._ip = ip

    def connect(self):
        raw = socket.create_connection((self._ip, self.port), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise


def fetch_privacy_policy(url: str) -> str:
    current = url
    deadline = time.monotonic() + TIMEOUT_SECONDS
    try:
        for hop in range(MAX_REDIRECTS + 1):
            scheme, host, port, ip, target = validate_target(current)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise PolicyFetchError("Policy request timed out.")
            cls = PinnedHTTPSConnection if scheme == "https" else PinnedHTTPConnection
            connection = cls(host, port, ip, remaining)
            try:
                connection.request("GET", target, headers={
                    "User-Agent": "DPDP-Policy-Review/1.0",
                    "Accept": "text/html,application/xhtml+xml,text/plain",
                    "Accept-Encoding": "identity",
                })
                response = connection.getresponse()
                if response.status in (301, 302, 303, 307, 308):
                    destination = response.getheader("Location")
                    if not destination or hop == MAX_REDIRECTS:
                        raise PolicyFetchError("Too many redirects or invalid redirect.")
                    current = urljoin(current, destination)
                    continue
                if response.status != 200:
                    raise PolicyFetchError("The policy website did not return a successful response.")
                kind = response.getheader("Content-Type", "").split(";")[0].lower().strip()
                if kind not in ("text/html", "application/xhtml+xml", "text/plain"):
                    raise PolicyFetchError("The URL must return HTML or plain text.")
                if response.getheader("Content-Encoding", "identity").lower() != "identity":
                    raise PolicyFetchError("Compressed policy responses are not supported.")
                length = response.getheader("Content-Length")
                if length and (not length.isdecimal() or int(length) > MAX_RESPONSE_BYTES):
                    raise PolicyFetchError("The policy response is too large.")
                data = bytearray()
                while True:
                    if deadline <= time.monotonic():
                        raise PolicyFetchError("Policy request timed out.")
                    chunk = response.read1(min(64 * 1024, MAX_RESPONSE_BYTES + 1 - len(data)))
                    data.extend(chunk)
                    if len(data) > MAX_RESPONSE_BYTES:
                        raise PolicyFetchError("The policy response is too large.")
                    if not chunk:
                        break
                if kind == "text/plain":
                    text = bytes(data).decode("utf-8", errors="replace")
                else:
                    soup = BeautifulSoup(bytes(data), "html.parser")
                    for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
                        tag.decompose()
                    text = (soup.find("main") or soup.find("article") or soup).get_text(" ", strip=True)
                text = " ".join(text.split())
                if len(text) < 40:
                    raise PolicyFetchError("No substantial policy text was found.")
                if len(text) > MAX_POLICY_CHARS:
                    raise PolicyFetchError("Extracted policy text exceeds the analysis limit.")
                return text
            finally:
                connection.close()
    except PolicyFetchError:
        raise
    except (OSError, http.client.HTTPException, ValueError, UnicodeError):
        raise PolicyFetchError("Unable to retrieve the public policy safely.") from None
    raise PolicyFetchError("Too many redirects.")
