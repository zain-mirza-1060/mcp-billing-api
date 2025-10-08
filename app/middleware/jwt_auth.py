from typing import List

from fastapi import Request
from fastapi.responses import JSONResponse

from app.utils.auth import verify_access_token

EXEMPT_PATHS: List[str] = [
    "/users/signup",
    "/users/signin",
    "/users/refresh",
    "/users/all",
    "/openapi.json",
    "/docs",
    "/docs/",
    "/redoc",
    "/",
    "/health",
    "/plans",
    "/subscriptions/all",
    "/billing-events/all",
    "/verification/verify",
    "/verification/status",
    "/verification/resend",
    "/verification/generate",
    "/.well-known/jwks.json",  # Public JWKS endpoint for ChatGPT OAuth
]


async def jwt_middleware(request: Request, call_next):
    if request.method == "OPTIONS":
        return await call_next(request)

    path = request.url.path

    if (
        path in EXEMPT_PATHS
        or path.startswith("/plans")
        or path.startswith("/verification")
    ):
        return await call_next(request)

    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return JSONResponse(
            status_code=401, content={"detail": "Missing or invalid token"}
        )

    token = auth_header.split(" ", 1)[1].strip()
    payload = verify_access_token(token)
    if not payload:
        return JSONResponse(
            status_code=401, content={"detail": "Invalid or expired token"}
        )

    request.state.user = payload.get("sub")

    return await call_next(request)
