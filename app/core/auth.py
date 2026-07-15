"""
Supabase JWT validation.

Validates the bearer tokens issued by Supabase Auth that the frontend
sends with every request. Uses python-jose to verify the HS256 signature
against SUPABASE_JWT_SECRET from config.
"""
from jose import JWTError, jwt

from app.core.config import settings


def verify_supabase_jwt(token: str) -> dict:
    """
    Decode and verify a Supabase JWT.

    Returns the decoded payload on success.
    Raises ValueError with a descriptive message on failure.
    """
    if not settings.supabase_jwt_secret:
        raise ValueError("SUPABASE_JWT_SECRET is not configured.")
    try:
        payload = jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            options={"verify_aud": False},
        )
        return payload
    except JWTError as exc:
        raise ValueError(f"Invalid or expired token: {exc}") from exc


def decode_unverified_claims(token: str) -> dict:
    """
    Decode a JWT WITHOUT verifying its signature.

    Development-only convenience for local testing when SUPABASE_JWT_SECRET is
    not configured. Never use the result for authorization decisions in a
    production environment.
    """
    try:
        return jwt.get_unverified_claims(token)
    except JWTError as exc:
        raise ValueError(f"Malformed token: {exc}") from exc
