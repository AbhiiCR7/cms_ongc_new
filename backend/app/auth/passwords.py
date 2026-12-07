"""Password hashing with Argon2id.

Hashes made before Day 5 used scrypt. They still work, and are replaced by an
Argon2id hash the next time that person signs in (see needs_upgrade).
"""

import base64
import hashlib
import hmac

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# argon2-cffi defaults follow RFC 9106 "low memory" (64 MiB, 3 passes).
_hasher = PasswordHasher()

# Work factors of the old scrypt hashes, kept only to check them.
_LEGACY = "scrypt"


def hash_password(password: str) -> str:
    return _hasher.hash(password)  # random salt, parameters stored in the result


def _verify_legacy(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != _LEGACY:
            return False
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=base64.b64decode(salt),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=32,
        )
        return hmac.compare_digest(actual, base64.b64decode(digest))
    except ValueError:
        return False


def verify_password(password: str, stored: str) -> bool:
    if stored.startswith("$argon2id$"):
        try:
            return _hasher.verify(stored, password)
        except (VerificationError, InvalidHashError):
            return False
    return _verify_legacy(password, stored)


def needs_upgrade(stored: str) -> bool:
    """True for old scrypt hashes and for Argon2id hashes with outdated settings."""
    if not stored.startswith("$argon2id$"):
        return True
    try:
        return _hasher.check_needs_rehash(stored)
    except InvalidHashError:
        return True
