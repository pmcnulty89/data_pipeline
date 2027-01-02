import hashlib
import hmac

MAX_AGE_SECONDS = 300


def sign(body: bytes, secret: str, timestamp: int) -> str:
    message = str(timestamp).encode() + b"." + body
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def verify(body: bytes, secret: str, timestamp: int, signature: str, now: int) -> bool:
    # abs() covers both directions: too old, or too far in the future.
    if abs(now - timestamp) > MAX_AGE_SECONDS:
        return False
    expected = sign(body, secret, timestamp)
    # Encoded because compare_digest raises TypeError on non-ASCII strings,
    # and the signature comes from an untrusted sender.
    return hmac.compare_digest(expected.encode(), signature.encode())
