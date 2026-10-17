"""Stop users pointing the server at internal network addresses (SSRF).

The API makes requests to whatever endpoint a user configures, so in production
we refuse endpoints that resolve to private, loopback or link-local addresses.
Tests against a local S3 emulator can set ALLOW_PRIVATE_STORAGE_ENDPOINTS=true.
"""

import ipaddress
import socket
from urllib.parse import urlparse

from app.storage.base import StorageError


def check_endpoint(url: str, *, allow_private: bool) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise StorageError("Endpoint must be a full http(s) URL, e.g. https://s3.example.com")
    if not allow_private and parsed.scheme != "https":
        raise StorageError("Endpoint must use https")
    if allow_private:
        return url.rstrip("/")

    try:
        infos = socket.getaddrinfo(parsed.hostname, parsed.port or 443)
    except socket.gaierror as exc:
        raise StorageError(f"Could not resolve {parsed.hostname}") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise StorageError("Endpoint resolves to a private network address")
    return url.rstrip("/")
