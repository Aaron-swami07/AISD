import ipaddress

from fastapi import Request


def _parse_ip(ip_str: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    cleaned = ip_str.strip()
    if not cleaned:
        return None
    try:
        return ipaddress.ip_address(cleaned)
    except ValueError:
        return None


def _parse_trusted_networks(
    trusted_proxies: list[str],
) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
    for entry in trusted_proxies:
        cleaned = entry.strip()
        if not cleaned:
            continue
        try:
            networks.append(ipaddress.ip_network(cleaned, strict=False))
        except ValueError:
            continue
    return networks


def _is_trusted_ip(
    ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address | None,
    trusted_networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network],
) -> bool:
    if ip_obj is None or not trusted_networks:
        return False
    return any(ip_obj in network for network in trusted_networks)


def get_client_ip(request: Request, trusted_proxies: list[str]) -> str:
    """Extract and normalize client IP, honoring X-Forwarded-For only from trusted proxies."""
    raw_peer = request.client.host.strip() if request.client and request.client.host else ""
    if not raw_peer:
        return "unknown"

    peer_ip_obj = _parse_ip(raw_peer)
    normalized_peer = str(peer_ip_obj) if peer_ip_obj is not None else raw_peer

    trusted_networks = _parse_trusted_networks(trusted_proxies)
    if not _is_trusted_ip(peer_ip_obj, trusted_networks):
        return normalized_peer

    forwarded_for = request.headers.get("x-forwarded-for", "")
    if not forwarded_for:
        return normalized_peer

    # Walk right-to-left skipping trusted proxy hops so client-injected leftmost entries cannot spoof IP.
    hops = [part.strip() for part in forwarded_for.split(",") if part.strip()]
    for hop in reversed(hops):
        hop_ip_obj = _parse_ip(hop)
        if hop_ip_obj is None:
            continue
        if not _is_trusted_ip(hop_ip_obj, trusted_networks):
            return str(hop_ip_obj)
    return normalized_peer

