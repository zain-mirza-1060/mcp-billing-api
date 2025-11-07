from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database.connection import init_db
from app.middleware.jwt_auth import jwt_middleware
from app.routes import admin, billing, plans, subscriptions, usage, users, verification, oauth
from environments.config import settings

app = FastAPI(title="MCP Subscription Backend")

app.middleware("http")(jwt_middleware)

init_db()

# Configure CORS from settings
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(users.router, prefix="/users", tags=["Users"])
app.include_router(plans.router, tags=["Plans"])
app.include_router(subscriptions.router, tags=["Subscriptions"])
app.include_router(usage.router, tags=["Usage"])
app.include_router(admin.router, tags=["Admin"])
app.include_router(verification.router, prefix="/verification", tags=["Verification"])
app.include_router(billing.router, prefix="/billing", tags=["Billing"])
app.include_router(oauth.router, tags=["OAuth"])  # JWKS endpoint for ChatGPT MCP


@app.get("/")
def root():
    return {"message": "MCP Subscription Backend is running"}


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "MCP Subscription Backend"}
