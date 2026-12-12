from starlette.requests import Request

from app.core.network import get_client_ip


def _make_request(peer_host: str | None, forwarded_for: str | None = None) -> Request:
    headers: list[tuple[bytes, bytes]] = []
    if forwarded_for is not None:
        headers.append((b"x-forwarded-for", forwarded_for.encode("latin-1")))
    scope: dict[str, object] = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/auth/resend-verification",
        "headers": headers,
    }
    if peer_host is not None:
        scope["client"] = (peer_host, 12345)
    return Request(scope)


def test_get_client_ip_ignores_spoofed_xff_when_proxy_untrusted() -> None:
    req = _make_request("198.51.100.10", forwarded_for="1.2.3.4")
    assert get_client_ip(req, []) == "198.51.100.10"
    assert get_client_ip(req, ["10.0.0.0/8"]) == "198.51.100.10"


def test_get_client_ip_uses_rightmost_untrusted_hop_for_trusted_proxy() -> None:
    req = _make_request(
        "10.0.0.5",
        forwarded_for="9.9.9.9, 203.0.113.44, 10.0.0.2",
    )
    assert get_client_ip(req, ["10.0.0.0/8"]) == "203.0.113.44"


def test_get_client_ip_normalizes_equivalent_ipv6_representations() -> None:
    trusted = ["fd00::/8"]
    variants = [
        "2001:0db8:0000:0000:0000:0000:0000:0001",
        "2001:DB8::0:1",
        "2001:db8::1",
    ]
    forwarded_results = {
        get_client_ip(_make_request("fd00::10", forwarded_for=f"{variant}, fd00::20"), trusted)
        for variant in variants
    }
    direct_results = {get_client_ip(_make_request(variant), []) for variant in variants}
    assert forwarded_results == {"2001:db8::1"}
    assert direct_results == {"2001:db8::1"}


def test_get_client_ip_handles_ipv4_ipv6_cidrs_missing_client_and_malformed_hops() -> None:
    # Missing request client fails safely
    assert get_client_ip(_make_request(None, forwarded_for="1.2.3.4"), ["0.0.0.0/0"]) == "unknown"

    # Malformed hops inside XFF are skipped; rightmost valid untrusted hop wins
    req = _make_request(
        "10.0.0.5",
        forwarded_for="bad-ip, 198.51.100.77, not-an-ip, 10.0.0.9",
    )
    assert get_client_ip(req, ["10.0.0.0/8"]) == "198.51.100.77"

    # All hops malformed or trusted -> falls back to normalized peer IP
    all_bad = _make_request("fd00:0000::0005", forwarded_for="bad, fd00::9")
    assert get_client_ip(all_bad, ["fd00::/8"]) == "fd00::5"

