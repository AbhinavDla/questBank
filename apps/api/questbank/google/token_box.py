"""Google's refresh token opens somebody's calendar, so we store it encrypted.

A password is hashed, because we never need it back. This token we do need back, so
it's encrypted instead, with a key that isn't in the database.
"""

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from questbank.google.client import GoogleSaidNo
from questbank.settings import get_settings


def _box() -> MultiFernet:
    """The first key locks, every key opens. So a new key goes in front."""
    key = get_settings().token_key
    assert key is not None
    return MultiFernet([Fernet(k.strip()) for k in key.get_secret_value().split(",")])


def lock(token: str) -> str:
    return _box().encrypt(token.encode()).decode()


def unlock(locked: str) -> str:
    try:
        return _box().decrypt(locked.encode()).decode()
    except InvalidToken as error:  # the key is gone: the person connects again
        raise GoogleSaidNo() from error
