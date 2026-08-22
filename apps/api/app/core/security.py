"""Authentication primitives — Phase 1 skeleton only.

Passwords are only ever handled as secure hashes (argon2id via pwdlib).
The full authentication workflow (sessions/tokens, login flow, RBAC wiring)
is intentionally not built yet; the API endpoints declare their boundaries in
app/api/v1/auth.py.
"""

from __future__ import annotations

from pwdlib import PasswordHash

_security: PasswordHash = PasswordHash.recommended()  # argon2id


def hash_password(plaintext: str) -> str:
    """Hash a plaintext password into an argon2id string. Never reversible."""
    return _security.hash(plaintext)


def verify_password(plaintext: str, password_hash: str) -> bool:
    """Constant-time verification of a plaintext against a stored hash."""
    return _security.verify(plaintext, password_hash)