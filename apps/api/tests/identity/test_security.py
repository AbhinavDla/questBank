from questbank.identity.security import (
    hash_password,
    hash_token,
    new_session_token,
    verify_password,
)


def test_password_hash_is_argon2id_and_not_the_password() -> None:
    stored = hash_password("correct horse battery")

    assert stored.startswith("$argon2id$")
    assert "correct horse battery" not in stored


def test_same_password_gets_a_different_hash_each_time() -> None:
    assert hash_password("correct horse battery") != hash_password(
        "correct horse battery"
    )


def test_verify_accepts_the_right_password_only() -> None:
    stored = hash_password("correct horse battery")

    assert verify_password("correct horse battery", stored)
    assert not verify_password("wrong horse battery", stored)


def test_verify_with_no_hash_is_false() -> None:
    assert not verify_password("anything", None)


def test_session_tokens_are_random_and_stored_hashed() -> None:
    a, b = new_session_token(), new_session_token()

    assert a != b
    assert len(a) >= 43  # 32 random bytes
    assert hash_token(a) != a
    assert hash_token(a) == hash_token(a)
