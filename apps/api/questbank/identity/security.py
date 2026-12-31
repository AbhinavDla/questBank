# questbank/identity/security.py
import hashlib
import secrets

from pwdlib import PasswordHash

_hasher = PasswordHash.recommended()  # Argon2id with a random salt per hash

# Checked against when the email doesn't exist, so a login for an unknown email
# takes as long as one with a wrong password and timing can't reveal accounts.
_DUMMY_HASH = _hasher.hash("not-a-real-password-just-for-timing")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        _hasher.verify(password, _DUMMY_HASH)
        return False
    return _hasher.verify(password, password_hash)


def new_session_token() -> str:
    """A random 256-bit token. Only the browser ever sees it."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """What the database stores. A stolen sessions table can't log anyone in.

    SHA-256 is fine here (unlike for passwords): the token is random and
    256 bits long, so there's nothing to guess.
    """
    return hashlib.sha256(token.encode()).hexdigest()
