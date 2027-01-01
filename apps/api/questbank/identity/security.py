# questbank/identity/security.py
import hashlib
import secrets
from threading import BoundedSemaphore

from pwdlib import PasswordHash

_hasher = PasswordHash.recommended()  # Argon2id with a random salt per hash

# Checked against when the email doesn't exist, so a login for an unknown email
# takes as long as one with a wrong password and timing can't reveal accounts.
_DUMMY_HASH = _hasher.hash("not-a-real-password-just-for-timing")

# One hash takes 64 MB and every core, on purpose. Two at a time is as fast as
# forty, and forty would need more memory than our container has.
_turns = BoundedSemaphore(2)


def hash_password(password: str) -> str:
    with _turns:
        return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    with _turns:
        matches = _hasher.verify(password, password_hash or _DUMMY_HASH)
    return matches and password_hash is not None


def new_session_token() -> str:
    """A random 256-bit token. Only the browser ever sees it."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """What the database stores. A stolen sessions table can't log anyone in.

    SHA-256 is fine here (unlike for passwords): the token is random and
    256 bits long, so there's nothing to guess.
    """
    return hashlib.sha256(token.encode()).hexdigest()
