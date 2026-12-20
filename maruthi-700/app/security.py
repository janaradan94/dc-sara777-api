"""Password hashing and signed login tokens (Python standard library only)."""
import base64
import hashlib
import hmac
import os
import secrets
import time

SECRET_KEY = os.environ.get("SECRET_KEY", "")
TOKEN_TTL_SECONDS = 12 * 60 * 60  # 12 hours

if len(SECRET_KEY) < 32:
    raise RuntimeError("Set SECRET_KEY (32+ random characters) in the .env file - run setup.bat")


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_b64, digest_b64 = stored.split("$")
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
    except ValueError:
        return False
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return hmac.compare_digest(digest, expected)


def make_token(subject: str) -> str:
    """subject is 'u<user id>' for a user or 'admin-<fingerprint>' for the admin."""
    expires = str(int(time.time()) + TOKEN_TTL_SECONDS)
    payload = f"{subject}.{expires}"
    sig = hmac.new(SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def read_token(token: str) -> str | None:
    """Return the subject if the token is valid and not expired, else None."""
    try:
        subject, expires, sig = token.rsplit(".", 2)
        exp = int(expires)
    except ValueError:
        return None
    expected = hmac.new(SECRET_KEY.encode(), f"{subject}.{expires}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected) or exp < time.time():
        return None
    return subject
