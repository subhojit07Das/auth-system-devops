from app.core.config import settings

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHash, VerifyMismatchError
from datetime import datetime, timedelta, timezone

import jwt
import hashlib

ph = PasswordHasher()
ALGORITHM = "HS256"

VERIFY_TOKEN_EXPIRE_HOURS = 24
RESET_TOKEN_EXPIRE_MINUTES = 30

def hash_password(password: str) -> str:
  return ph.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
  try:
    return ph.verify(hashed_password, plain_password)
  except (VerifyMismatchError, InvalidHash):
    return False

def _create_token(
    subject: str, token_type: str, expires: timedelta, extra: dict | None = None
) -> str:
    expire = datetime.now(timezone.utc) + expires
    payload = {"sub": subject, "exp": expire, "type": token_type}
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)
      
def _decode_token(token: str, token_type: str) -> dict:
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    if payload.get("type") != token_type:
        raise jwt.InvalidTokenError("Wrong token type")
    
    return payload

def create_access_token(subject: str) -> str:
    return _create_token(
        subject, "access", timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )

def decode_access_token(token: str) -> dict:
    return _decode_token(token, "access")

def create_verification_token(subject: str) -> str:
    return _create_token(
        subject, "verify", timedelta(hours=VERIFY_TOKEN_EXPIRE_HOURS)
    )

def decode_verification_token(token: str) -> dict:
    return _decode_token(token, "verify")

def password_fingerprint(hashed_password: str) -> str:
   return hashlib.sha256(hashed_password.encode()).hexdigest()[:16]

def create_reset_token(subject: str, hashed_password: str) -> str:
   return _create_token(
      subject,
      "reset",
      timedelta(minutes=RESET_TOKEN_EXPIRE_MINUTES),
      {"pwd": password_fingerprint(hashed_password)},
   )

def decode_reset_token(token: str) -> dict:
    return _decode_token(token, "reset")
