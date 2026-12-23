"""Download a web page for a user without letting them reach the private network."""

from __future__ import annotations

import ipaddress
import socket
import ssl
import time
from typing import IO
from urllib.parse import urljoin, urlsplit

import httpcore

_REDIRECTS = 5
_SECONDS = 30
_HEADERS = [(b"User-Agent", b"Mozilla/5.0 (compatible; ArchiveBot/0.1)"), (b"Accept", b"*/*")]


class FetchError(Exception):
    """The message is safe and useful to show."""


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    mapped = getattr(ip, "ipv4_mapped", None) or getattr(ip, "sixtofour", None)
    if mapped:
        ip = mapped
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


def resolve(host: str, port: int) -> str:
    try:
        found = {entry[4][0] for entry in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError) as error:
        raise FetchError("This address could not be found.") from error
    addresses = sorted(str(address) for address in found)
    if not addresses or not all(_is_public(address) for address in addresses):
        raise FetchError("This address is not on the public internet.")
    return addresses[0]


class _PublicOnly(httpcore.SyncBackend):
    """Connects to the exact address that was checked, so DNS cannot change in between."""

    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        return super().connect_tcp(
            resolve(host, port), port, timeout, local_address, socket_options
        )


def check(url: str) -> str:
    """A normalised http or https address, or FetchError."""
    parts = urlsplit(url.strip())
    try:
        port = parts.port
    except ValueError as error:
        raise FetchError("This is not a valid web address.") from error
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise FetchError("Use an address that starts with http:// or https://.")
    if parts.username or parts.password:
        raise FetchError("Addresses with a user name or password are not accepted.")
    if port not in (None, 80, 443):
        raise FetchError("Only the usual web ports are accepted.")
    return parts._replace(fragment="").geturl()


def download(url: str, target: IO[bytes], limit: int) -> tuple[str, str]:
    """Write the body to target. Returns the final address and the content type."""
    deadline = time.monotonic() + _SECONDS
    timeout = {"connect": 10, "read": 15, "write": 10, "pool": 5}
    pool = httpcore.ConnectionPool(
        ssl_context=ssl.create_default_context(), network_backend=_PublicOnly()
    )
    with pool:
        for _ in range(_REDIRECTS + 1):
            url = check(url)
            try:
                with pool.stream(
                    "GET", url, headers=_HEADERS, extensions={"timeout": timeout}
                ) as reply:
                    headers = {
                        k.lower().decode("latin-1"): v.decode("latin-1") for k, v in reply.headers
                    }
                    if reply.status in (301, 302, 303, 307, 308) and "location" in headers:
                        url = urljoin(url, headers["location"])
                        continue
                    if reply.status != 200:
                        raise FetchError(f"The site answered with error {reply.status}.")
                    size = 0
                    for chunk in reply.iter_stream():
                        size += len(chunk)
                        if size > limit:
                            raise FetchError(
                                f"This page is larger than {limit // 1024 // 1024} MB."
                            )
                        if time.monotonic() > deadline:
                            raise FetchError("The site took too long to answer.")
                        target.write(chunk)
                    return url, headers.get("content-type", "")
            except (
                httpcore.NetworkError,
                httpcore.TimeoutException,
                httpcore.ProtocolError,
                OSError,
            ) as error:
                raise FetchError("The site could not be reached.") from error
    raise FetchError("This address redirects too many times.")
