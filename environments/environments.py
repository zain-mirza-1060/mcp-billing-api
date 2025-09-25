import os
from typing import Any, Dict

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


def get_environment_config(env: str = None) -> Dict[str, Any]:
    """
    Get environment-specific configuration based on the ENV variable.
    Falls back to 'local' if no environment is specified.
    """
    if env is None:
        env = os.getenv("ENV", "local")

    configs = {
        "local": {
            "APP_NAME": "MCP Subscription Backend",
            "ENV": "local",
            "DEBUG": True,
            "LOG_LEVEL": "INFO",
            "VERSION": "0.1.0",
            # Database (PostgreSQL)
            "DB_USER": "mcp_user",
            "DB_PASSWORD": "strong_password",
            "DB_HOST": "db",
            "DB_PORT": 5432,
            "DB_NAME": "mcp_subscription_db",
            # Lago billing
            "LAGO_API_URL": "http://10.0.133.178:3000/api/v1",
            "LAGO_API_KEY": os.environ.get("LAGO_API_KEY", ""),
            # Auth/JWT
            "SECRET_KEY": os.getenv("SECRET_KEY", "dev-secret-change-this"),
            "REFRESH_SECRET_KEY": os.getenv(
                "REFRESH_SECRET_KEY", "dev-refresh-secret-change-this"
            ),
            "ACCESS_TOKEN_EXPIRE_MINUTES": 30,
            "REFRESH_TOKEN_EXPIRE_DAYS": 1,
            # CORS
            "ALLOWED_CORS_ORIGINS": [
                "http://local.cuddlynest.com",
                "http://localhost:3000",
                "http://localhost:3001",
                "http://localhost:8000",
            ],
            # Email/SendGrid Configuration
            "SENDGRID_API_KEY": os.getenv(
                "SENDGRID_API_KEY", "xxxx-xxxx-xxxx-xxxx-xxxx"
            ),
            "SENDER_EMAIL": os.getenv("SENDER_EMAIL", "noreply@cuddlynest.com"),
            "SENDER_NAME": os.getenv("SENDER_NAME", "CuddlyNest"),
            "MONITORING_EMAIL": os.getenv("MONITORING_EMAIL", ""),
            # Verification Configuration
            "VERIFICATION_BASE_URL": os.getenv(
                "VERIFICATION_BASE_URL", "https://cuddlynest.com"
            ),
            "MCP_SERVER_API_KEY": os.environ.get("MCP_SERVER_API_KEY_2", ""),
            # OAuth Configuration (for ChatGPT MCP integration)
            "OAUTH_ISSUER": os.getenv(
                "OAUTH_ISSUER", "http://localhost:8000"
            ),
            "OAUTH_AUDIENCE": os.getenv(
                "OAUTH_AUDIENCE", "http://localhost:8000/mcp"
            ),
        },
        "dev": {
            "APP_NAME": "MCP Subscription Backend",
            "ENV": "dev",
            "DEBUG": False,
            "LOG_LEVEL": "INFO",
            "VERSION": "0.1.0",
            # Database (PostgreSQL)
            "DB_USER": os.getenv("DB_USER", "dev_flights"),
            "DB_PASSWORD": os.getenv(
                "DB_PASSWORD", ""
            ),  # to be overridden via Parameter Store
            "DB_HOST": "dev-flights-db.chidhuntrsz6.eu-central-1.rds.amazonaws.com",
            "DB_PORT": 5432,
            "DB_NAME": "ai_team",
            # Lago billing (URL may vary per env)
            "LAGO_API_URL": os.getenv(
                "LAGO_API_URL", "http://10.0.133.178:3000/api/v1"
            ),
            "LAGO_API_KEY": os.getenv(
                "LAGO_API_KEY", ""
            ),  # to be overridden via Parameter Store
            # Auth/JWT
            "SECRET_KEY": os.getenv(
                "SECRET_KEY", "dev-secret-change-this"
            ),  # to be overridden via Parameter Store
            "REFRESH_SECRET_KEY": os.getenv(
                "REFRESH_SECRET_KEY", "dev-refresh-secret-change-this"
            ),  # to be overridden via Parameter Store
            "ACCESS_TOKEN_EXPIRE_MINUTES": int(
                os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
            ),
            "REFRESH_TOKEN_EXPIRE_DAYS": int(
                os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "1")
            ),
            # CORS
            "ALLOWED_CORS_ORIGINS": [
                "http://local.cuddlynest.com",
                "http://localhost:3000",
                "http://localhost:3001",
                "https://dev.cuddlynest.com",
                "https://staging.cuddlynest.com",
                "https://front.cuddlynest.com",
                "https://feature.cuddlynest.com",
                "http://localhost:8000",
            ],
            # Email/SendGrid Configuration
            "SENDGRID_API_KEY": os.getenv(
                "SENDGRID_API_KEY", ""
            ),  # to be overridden via Parameter Store
            "SENDER_EMAIL": os.getenv("SENDER_EMAIL", "noreply@cuddlynest.com"),
            "SENDER_NAME": os.getenv("SENDER_NAME", "CuddlyNest"),
            "MONITORING_EMAIL": os.getenv("MONITORING_EMAIL", ""),
            # Verification Configuration
            "VERIFICATION_BASE_URL": os.getenv(
                "VERIFICATION_BASE_URL", "https://dev.cuddlynest.com"
            ),
            "MCP_SERVER_API_KEY": os.getenv(
                "MCP_SERVER_API_KEY", ""
            ),  # to be overridden via Parameter Store
            # OAuth Configuration (for ChatGPT MCP integration)
            "OAUTH_ISSUER": os.getenv(
                "OAUTH_ISSUER", "https://dev-mcp-subscription-backend.cuddlynest.com"
            ),
            "OAUTH_AUDIENCE": os.getenv(
                "OAUTH_AUDIENCE", "https://dev-cn-mcp.cuddlynest.com/mcp"
            ),
        },
        "staging": {
            "APP_NAME": "MCP Subscription Backend",
            "ENV": "staging",
            "DEBUG": False,
            "LOG_LEVEL": "INFO",
            "VERSION": "0.1.0",
            # Database (PostgreSQL)
            "DB_USER": "mcp_user",  # Update with actual staging DB user
            "DB_PASSWORD": os.getenv(
                "DB_PASSWORD", ""
            ),  # to be overridden via Parameter Store
            "DB_HOST": "staging-db-host.rds.amazonaws.com",  # Update with actual staging DB host
            "DB_PORT": 5432,
            "DB_NAME": "mcp_subscription_db",  # Update with actual staging DB name
            # Lago billing
            "LAGO_API_URL": os.getenv(
                "LAGO_API_URL", "http://10.0.133.178:3000/api/v1"
            ),
            "LAGO_API_KEY": os.getenv(
                "LAGO_API_KEY", ""
            ),  # to be overridden via Parameter Store
            # Auth/JWT
            "SECRET_KEY": os.getenv(
                "SECRET_KEY", ""
            ),  # to be overridden via Parameter Store
            "REFRESH_SECRET_KEY": os.getenv(
                "REFRESH_SECRET_KEY", ""
            ),  # to be overridden via Parameter Store
            "ACCESS_TOKEN_EXPIRE_MINUTES": int(
                os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
            ),
            "REFRESH_TOKEN_EXPIRE_DAYS": int(
                os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "1")
            ),
            # CORS
            "ALLOWED_CORS_ORIGINS": [
                "http://local.cuddlynest.com",
                "http://localhost:3000",
                "http://localhost:3001",
                "https://staging.cuddlynest.com",
                "https://front.cuddlynest.com",
                "https://feature.cuddlynest.com",
            ],
            # Email/SendGrid Configuration
            "SENDGRID_API_KEY": os.getenv(
                "SENDGRID_API_KEY", ""
            ),  # to be overridden via Parameter Store
            "SENDER_EMAIL": os.getenv("SENDER_EMAIL", "noreply@cuddlynest.com"),
            "SENDER_NAME": os.getenv("SENDER_NAME", "CuddlyNest"),
            "MONITORING_EMAIL": os.getenv("MONITORING_EMAIL", ""),
            # Verification Configuration
            "VERIFICATION_BASE_URL": os.getenv(
                "VERIFICATION_BASE_URL", "https://dev.cuddlynest.com"
            ),
            "MCP_SERVER_API_KEY": os.getenv(
                "MCP_SERVER_API_KEY", ""
            ),  # to be overridden via Parameter Store
            # OAuth Configuration (for ChatGPT MCP integration)
            "OAUTH_ISSUER": os.getenv(
                "OAUTH_ISSUER", "https://staging-mcp-subscription-backend.cuddlynest.com"
            ),
            "OAUTH_AUDIENCE": os.getenv(
                "OAUTH_AUDIENCE", "https://staging-cn-mcp.cuddlynest.com/mcp"
            ),
        },
        "production": {
            "APP_NAME": "MCP Subscription Backend",
            "ENV": "production",
            "DEBUG": False,
            "LOG_LEVEL": "WARNING",
            "VERSION": "1.0.0",
            # Database (PostgreSQL)
            "DB_USER": "mcp_user",  # Update with actual production DB user
            "DB_PASSWORD": os.getenv(
                "DB_PASSWORD", ""
            ),  # to be overridden via Parameter Store
            "DB_HOST": "production-db-host.rds.amazonaws.com",  # Update with actual production DB host
            "DB_PORT": 5432,
            "DB_NAME": "mcp_subscription_db",  # Update with actual production DB name
            # Lago billing
            "LAGO_API_URL": os.getenv(
                "LAGO_API_URL", "http://10.0.133.178:3000/api/v1"
            ),
            "LAGO_API_KEY": os.getenv(
                "LAGO_API_KEY", ""
            ),  # to be overridden via Parameter Store
            # Auth/JWT
            "SECRET_KEY": os.getenv(
                "SECRET_KEY", ""
            ),  # to be overridden via Parameter Store
            "REFRESH_SECRET_KEY": os.getenv(
                "REFRESH_SECRET_KEY", ""
            ),  # to be overridden via Parameter Store
            "ACCESS_TOKEN_EXPIRE_MINUTES": int(
                os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
            ),
            "REFRESH_TOKEN_EXPIRE_DAYS": int(
                os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "1")
            ),
            # CORS
            "ALLOWED_CORS_ORIGINS": [
                "https://cuddlynest.com",
                "https://www.cuddlynest.com",
                "https://front.cuddlynest.com",
                "https://flights.cuddlynest.com",
            ],
            # Email/SendGrid Configuration
            "SENDGRID_API_KEY": os.getenv(
                "SENDGRID_API_KEY", ""
            ),  # to be overridden via Parameter Store
            "SENDER_EMAIL": os.getenv("SENDER_EMAIL", "noreply@cuddlynest.com"),
            "SENDER_NAME": os.getenv("SENDER_NAME", "CuddlyNest"),
            "MONITORING_EMAIL": os.getenv("MONITORING_EMAIL", ""),
            # Verification Configuration
            "VERIFICATION_BASE_URL": os.getenv(
                "VERIFICATION_BASE_URL", "https://dev.cuddlynest.com"
            ),
            "MCP_SERVER_API_KEY": os.getenv(
                "MCP_SERVER_API_KEY", ""
            ),  # to be overridden via Parameter Store
            # OAuth Configuration (for ChatGPT MCP integration)
            "OAUTH_ISSUER": os.getenv(
                "OAUTH_ISSUER", "https://mcp-subscription-backend.cuddlynest.com"
            ),
            "OAUTH_AUDIENCE": os.getenv(
                "OAUTH_AUDIENCE", "https://cn-mcp.cuddlynest.com/mcp"
            ),
        },
    }

    return configs.get(env, configs["local"])
