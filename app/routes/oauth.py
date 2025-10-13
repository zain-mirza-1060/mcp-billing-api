"""OAuth endpoints for ChatGPT MCP integration"""
import logging
from fastapi import APIRouter
from cryptography.hazmat.primitives import serialization
import base64
import hashlib

from app.utils.auth import PUBLIC_KEY_OBJ

logger = logging.getLogger(__name__)
router = APIRouter()


def _public_key_to_jwk(public_key) -> dict:
    """
    Convert RSA public key to JWK (JSON Web Key) format.
    Required by ChatGPT to validate RS256 tokens.
    """
    # Get public key numbers
    public_numbers = public_key.public_numbers()
    
    # Convert to base64url encoding (RFC 7518)
    def int_to_base64url(num):
        # Convert integer to bytes
        num_bytes = num.to_bytes((num.bit_length() + 7) // 8, byteorder='big')
        # Base64url encode without padding
        return base64.urlsafe_b64encode(num_bytes).decode('utf-8').rstrip('=')
    
    # Generate key ID from public key
    pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    kid = hashlib.sha256(pem).hexdigest()[:16]
    
    return {
        "kty": "RSA",
        "use": "sig",
        "kid": kid,
        "alg": "RS256",
        "n": int_to_base64url(public_numbers.n),  # Modulus
        "e": int_to_base64url(public_numbers.e)   # Exponent
    }


@router.get("/.well-known/jwks.json")
def get_jwks():
    """
    JSON Web Key Set (JWKS) Endpoint
    
    Exposes RSA public key for RS256 token validation.
    Required by ChatGPT MCP OAuth flow.
    
    ChatGPT downloads this to verify token signatures without needing our private key.
    """
    try:
        jwk = _public_key_to_jwk(PUBLIC_KEY_OBJ)
        return {"keys": [jwk]}
    except Exception as e:
        logger.error(f"Failed to generate JWKS: {e}")
        return {"keys": []}

