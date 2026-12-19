"""Хеширование паролей и сессионные токены."""

import hashlib
import hmac
import secrets

#: Параметры scrypt: ~16 МиБ памяти на вызов, устойчиво к перебору на GPU.
_SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}


def _derive(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, **_SCRYPT)


def hash_password(password: str) -> str:
    """Формат хранения: <соль>$<ключ>, оба в hex."""
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_derive(password, salt).hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt_hex, key_hex = stored.split("$")
    actual = _derive(password, bytes.fromhex(salt_hex))
    return hmac.compare_digest(actual, bytes.fromhex(key_hex))


#: Хеш, который «проверяется» при входе с неизвестной почтой: время ответа не выдаёт,
#: существует ли аккаунт.
DUMMY_HASH = hash_password(secrets.token_urlsafe(32))


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def token_digest(token: str) -> str:
    """В памяти хранится только хеш токена, сам токен живёт лишь в cookie."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
