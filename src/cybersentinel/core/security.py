import hashlib
import hmac
import secrets


def hash_ip(ip: str, salt: str = "") -> str:
    """One-way pseudonymisation of an IP address (SHA-256 + salt)."""
    key = (salt or secrets.token_hex(8)).encode()
    return hmac.new(key, ip.encode(), hashlib.sha256).hexdigest()[:16]


def generate_secret(length: int = 32) -> str:
    return secrets.token_urlsafe(length)
