"""密码哈希与 JWT。优先 Argon2，未安装时回退到 scrypt。"""

import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt

from .config import settings

try:
    from argon2 import PasswordHasher
    from argon2.exceptions import VerifyMismatchError

    _ph = PasswordHasher()

    def hash_password(password: str) -> str:
        return _ph.hash(password)

    def verify_password(password: str, hashed: str) -> bool:
        try:
            return _ph.verify(hashed, password)
        except VerifyMismatchError:
            return False
        except Exception:
            return False

except ImportError:  # pragma: no cover

    def hash_password(password: str) -> str:
        salt = os.urandom(16)
        digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
        return f"scrypt${salt.hex()}${digest.hex()}"

    def verify_password(password: str, hashed: str) -> bool:
        try:
            _, salt, digest = hashed.split("$")
            calc = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1, dklen=32)
            return hmac.compare_bytes(calc.hex(), digest)
        except Exception:
            return False


def create_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(days=settings.jwt_expire_days)}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str) -> int | None:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        return int(payload["sub"])
    except Exception:
        return None
