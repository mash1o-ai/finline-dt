import json
from unittest.mock import patch

import pytest

from app.document_ai import ProviderRequest, provider_json
from app.provider_urls import PublicHTTPS, normalize


@pytest.mark.parametrize("url", [
    "http://example.com", "https://user:pass@example.com", "https://example.com?q=1",
    "https://localhost", "https://127.0.0.1", "https://example.com/../secret",
    "https://example.com/v1/messages", "https://example.com:8080",
])
def test_invalid_base(url):
    with pytest.raises(ValueError):
        normalize("openai", url)


@pytest.mark.parametrize("provider,route,header", [
    ("openai", "/chat/completions", "Authorization"),
    ("claude", "/messages", "x-api-key"),
])
def test_gateway(provider, route, header):
    base = "https://gateway.example/model/v1"
    assert normalize(provider, base + "/") == base
    body = ProviderRequest(provider=provider, base_url=base + route, model="test",
                           api_key="simulated-key", allow_once=True)
    with patch("app.document_ai.PublicHTTPS") as connection:
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({
            "choices": [{"message": {"content": "{}"}}], "content": [{"type": "text", "text": "{}"}]
        }).encode()
        assert provider_json(body, "system", "message") == {}
        connection.assert_called_once_with("gateway.example", timeout=25)
        method, path, _, headers = connection.return_value.request.call_args.args
        assert (method, path) == ("POST", "/model/v1" + route)
        assert "simulated-key" in headers[header]


@pytest.mark.parametrize("ip", ["127.0.0.1", "169.254.169.254", "10.0.0.1", "::1", "fc00::1"])
def test_mixed_dns_rejected_before_connect(ip):
    conn = PublicHTTPS("gateway.example", timeout=25)
    with patch("socket.getaddrinfo", return_value=[
        (2, 1, 6, "", ("8.8.8.8", 443)), (2, 1, 6, "", (ip, 443))
    ]), patch("socket.socket") as sock, pytest.raises(ValueError):
        conn.connect()
    sock.assert_not_called()
