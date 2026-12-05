"""Password hashing with scrypt, which is built into Python."""

import base64
import hashlib
import hmac
import secrets

# Work factors recommended by OWASP for scrypt (16 MB of memory per check).
N, R, P = 2**14, 8, 5


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=32)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)  # different for every user
    digest = _scrypt(password, salt, N, R, P)
    return "$".join(
        ["scrypt", str(N), str(R), str(P), *(base64.b64encode(x).decode() for x in (salt, digest))]
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        actual = _scrypt(password, base64.b64decode(salt), int(n), int(r), int(p))
        return hmac.compare_digest(actual, base64.b64decode(digest))
    except ValueError:
        return False
