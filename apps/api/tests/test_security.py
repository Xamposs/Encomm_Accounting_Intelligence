from __future__ import annotations

from app.core.security import hash_password, verify_password


def test_hash_verify_roundtrip() -> None:
    hashed = hash_password("synthetic-pass-123")
    assert verify_password("synthetic-pass-123", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_hashes_are_argon2id_and_salted() -> None:
    first = hash_password("same-password")
    second = hash_password("same-password")
    assert first.startswith("$argon2id$")
    assert second.startswith("$argon2id$")
    # Random salt means identical plaintexts produce different hashes.
    assert first != second


def test_plaintext_is_never_returned_by_build() -> None:
    assert "super-secret" not in hash_password("super-secret")