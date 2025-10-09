from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization

from app.database.connection import get_db
from app.models.user import User
from environments.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# RSA key pair for RS256 token signing (ChatGPT MCP OAuth requirement)
_private_key_obj = rsa.generate_private_key(
    public_exponent=65537,
    key_size=2048,
    backend=default_backend()
)
_public_key_obj = _private_key_obj.public_key()

# Convert to PEM format for python-jose compatibility
PRIVATE_KEY = _private_key_obj.private_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PrivateFormat.PKCS8,
    encryption_algorithm=serialization.NoEncryption()
).decode('utf-8')

PUBLIC_KEY = _public_key_obj.public_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PublicFormat.SubjectPublicKeyInfo
).decode('utf-8')

# Keep key objects for JWKS generation
PUBLIC_KEY_OBJ = _public_key_obj


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


# JWT config
SECRET_KEY = settings.SECRET_KEY
REFRESH_SECRET_KEY = settings.REFRESH_SECRET_KEY
ALGORITHM = "RS256"
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES
REFRESH_TOKEN_EXPIRE_DAYS = settings.REFRESH_TOKEN_EXPIRE_DAYS

# OAuth configuration for ChatGPT MCP integration
OAUTH_ISSUER = getattr(settings, 'OAUTH_ISSUER', 'https://dev-mcp-subscription-backend.cuddlynest.com')
OAUTH_AUDIENCE = getattr(settings, 'OAUTH_AUDIENCE', 'https://dev-cn-mcp.cuddlynest.com/mcp')


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Create RS256 JWT token for ChatGPT MCP OAuth compliance.
    
    Required claims for ChatGPT:
    - sub: Subject (user ID)
    - exp: Expiration
    - iss: Issuer (this auth server)
    - aud: Audience (MCP server endpoint)
    - scope: OAuth scope
    """
    to_encode = data.copy()
    expire = datetime.utcnow() + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    
    # Add required OAuth claims
    to_encode.update({
        "exp": expire,
        "iss": OAUTH_ISSUER,      # Issuer claim
        "aud": OAUTH_AUDIENCE,    # Audience claim
        "scope": "mcp.access"     # Scope claim
    })
    
    # Sign with RS256 using private key (ChatGPT requirement)
    token = jwt.encode(to_encode, PRIVATE_KEY, algorithm=ALGORITHM)
    return token


def create_refresh_token(data: dict) -> str:
    """
    Create refresh token with longer expiry (30 days).
    Note: Refresh tokens still use HS256 (not exposed to ChatGPT)
    """
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    # Refresh tokens use HS256 (internal only, not for ChatGPT)
    token = jwt.encode(to_encode, REFRESH_SECRET_KEY, algorithm="HS256")
    return token


def verify_access_token(token: str):
    """
    Verify RS256 JWT token using public key.
    Returns decoded payload if valid, else None.
    """
    try:
        # Verify using RS256 public key
        # Note: audience and issuer validation is optional for internal use
        payload = jwt.decode(
            token, 
            PUBLIC_KEY, 
            algorithms=[ALGORITHM],
            audience=OAUTH_AUDIENCE,  # Validate audience claim
            issuer=OAUTH_ISSUER  # Validate issuer claim
        )
        return payload
    except JWTError as e:
        # Token validation failed (expired, invalid signature, wrong audience, etc.)
        return None


def verify_refresh_token(token: str):
    """
    Verify refresh token (still uses HS256).
    Returns decoded payload if valid refresh token, else None.
    """
    try:
        # Refresh tokens still use HS256
        payload = jwt.decode(token, REFRESH_SECRET_KEY, algorithms=["HS256"])
        if payload.get("type") != "refresh":
            return None
        return payload
    except JWTError:
        return None


# Security scheme
security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> dict:
    """Get current authenticated user"""
    token = credentials.credentials
    payload = verify_access_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {"id": user.id, "email": user.email}
