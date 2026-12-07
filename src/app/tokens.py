"""Signs this service's access tokens and publishes the matching public key.

Tokens are RS256 JWTs with ``typ: at+jwt`` (RFC 9068), so the framework's
``JWTAuth`` validates them here and in any other service that trusts this
service's JWKS (``GET /api/v1/auth/jwks.json``).
"""

import base64
import hashlib
import json
import time
import uuid
from collections.abc import Iterable
from typing import Any, cast

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Request
from jwt.algorithms import RSAAlgorithm

ALGORITHM = "RS256"
TOKEN_TYPE = "at+jwt"  # noqa: S105 - a JWT "typ" value, not a secret


def _thumbprint(jwk: dict[str, Any]) -> str:
    """RFC 7638 JWK thumbprint: a stable key ID derived from the public key."""
    canonical = json.dumps({k: jwk[k] for k in ("e", "kty", "n")}, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


class TokenSigner:
    def __init__(
        self,
        private_key: rsa.RSAPrivateKey,
        *,
        issuer: str,
        audience: str,
        ttl_seconds: int,
    ) -> None:
        if private_key.key_size < 2048:
            raise ValueError("The signing key must be RSA with at least 2048 bits")
        public = RSAAlgorithm.to_jwk(private_key.public_key(), as_dict=True)
        self.kid = _thumbprint(public)
        self._public_jwk = {
            "kty": public["kty"],
            "n": public["n"],
            "e": public["e"],
            "kid": self.kid,
            "use": "sig",
            "alg": ALGORITHM,
        }
        self._private_key = private_key
        self.issuer = issuer
        self.audience = audience
        self.ttl_seconds = ttl_seconds

    @classmethod
    def from_pem(cls, pem: bytes, **kwargs: Any) -> "TokenSigner":
        key = serialization.load_pem_private_key(pem, password=None)
        if not isinstance(key, rsa.RSAPrivateKey):
            raise ValueError("The signing key must be an RSA private key")
        return cls(key, **kwargs)

    @property
    def jwks(self) -> dict[str, Any]:
        """The public JWKS document. It never contains private key material."""
        return {"keys": [dict(self._public_jwk)]}

    @property
    def jwks_json(self) -> str:
        return json.dumps(self.jwks)

    def issue(self, subject: str, roles: Iterable[str]) -> str:
        now = int(time.time())
        claims: dict[str, Any] = {
            "iss": self.issuer,
            "aud": self.audience,
            "sub": subject,
            "iat": now,
            "nbf": now,
            "exp": now + self.ttl_seconds,
            "jti": uuid.uuid4().hex,
            "principal_type": "user",
            "roles": sorted(roles),
        }
        headers = {"kid": self.kid, "typ": TOKEN_TYPE}
        return jwt.encode(claims, self._private_key, algorithm=ALGORITHM, headers=headers)


def get_token_signer(request: Request) -> TokenSigner:
    """FastAPI dependency: the signer created in ``create_server``."""
    return cast(TokenSigner, request.app.state.token_signer)
