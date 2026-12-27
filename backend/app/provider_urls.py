"""HTTPS API bases. Pin the checked address while keeping TLS hostname verification."""
from http.client import HTTPSConnection
from ipaddress import ip_address
import re
import socket
from urllib.parse import urlsplit

DEFAULTS = {"openai": "https://api.openai.com/v1", "claude": "https://api.anthropic.com/v1"}
ROUTES = {"openai": "/chat/completions", "claude": "/messages"}


def normalize(provider, value):
    if not value:
        return None
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::443)?(?:/[a-zA-Z0-9._~-]+)*/?", value):
        raise ValueError("Use a public HTTPS API base without credentials, query or fragment")
    url = urlsplit(value)
    host = url.hostname
    if (not host or "." not in host or len(host) > 253 or not host.split(".")[-1].isalpha()
            or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
                   for part in host.split("."))
            or any(part in (".", "..") for part in url.path.split("/"))):
        raise ValueError("Invalid provider hostname or path")
    path = url.path.rstrip("/")
    for name, suffix in ROUTES.items():
        if path.endswith(suffix):
            if name != provider:
                raise ValueError("Wrong API format")
            path = path[:-len(suffix)]
            break
    base = "https://" + host + (path or "/v1")
    return None if base == DEFAULTS[provider] else base


class PublicHTTPS(HTTPSConnection):
    def connect(self):
        addresses = socket.getaddrinfo(self.host, 443, type=socket.SOCK_STREAM)
        for _, _, _, _, address in addresses:
            ip = ip_address(address[0])
            if (not ip.is_global or ip.is_multicast or ip.is_reserved or
                    getattr(ip, "ipv4_mapped", None) or getattr(ip, "sixtofour", None)):
                raise ValueError("Provider must use public addresses")
        # Connect directly to the validated numeric address without another DNS lookup.
        for family, kind, proto, _, address in addresses:
            sock = socket.socket(family, kind, proto)
            try:
                sock.settimeout(self.timeout)
                sock.connect(address)
            except OSError:
                sock.close()
                continue
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
            return
        raise OSError("Provider unavailable")
