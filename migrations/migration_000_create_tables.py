#!/usr/bin/env python3

import logging
import os
import sys

from sqlalchemy import create_engine

from environments.config import settings

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logger = logging.getLogger(__name__)


def run_migration_000_create_tables():
    """Create all base tables"""
    logger.info("Running Migration 000: Create Base Tables")

    db_user = settings.DB_USER
    db_password = settings.DB_PASSWORD
    db_host = settings.DB_HOST
    db_port = str(settings.DB_PORT)
    db_name = settings.DB_NAME

    database_url = f"postgresql://{db_user}:<DATABASE_PASSWORD_2>@{db_host}:{db_port}/{db_name}"
    engine = create_engine(database_url)

    try:
        from app.database.base import Base
        from app.models.plan import Plan
        from app.models.subscription import Subscription
        from app.models.token_balance import TokenBalance
        from app.models.usage_event import UsageEvent
        from app.models.user import User

        logger.info("Creating all tables...")
        Base.metadata.create_all(bind=engine)
        logger.info("All base tables created successfully")

    except Exception as e:
        logger.error(f"Migration 000 failed: {str(e)}")
        raise e


if __name__ == "__main__":
    run_migration_000_create_tables()
