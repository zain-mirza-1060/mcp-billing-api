#!/usr/bin/env python3

import logging
import os
import sys

from sqlalchemy import create_engine, text

from environments.config import settings

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logger = logging.getLogger(__name__)


def run_migration_001_model_changes():
    """Add new fields to users and subscriptions tables"""
    logger.info("Running Migration 001: Model Changes")

    db_user = settings.DB_USER
    db_password = settings.DB_PASSWORD
    db_host = settings.DB_HOST
    db_port = str(settings.DB_PORT)
    db_name = settings.DB_NAME

    database_url = f"postgresql://{db_user}:<DATABASE_PASSWORD_2>@{db_host}:{db_port}/{db_name}"
    engine = create_engine(database_url)

    try:
        with engine.connect() as conn:
            trans = conn.begin()

            try:
                logger.info("Adding new columns to users table...")

                user_migrations = [
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS status VARCHAR DEFAULT 'pending'",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS refresh_token VARCHAR",
                ]

                for migration in user_migrations:
                    conn.execute(text(migration))

                logger.info("Users table migration completed")

                logger.info("Adding new columns to subscriptions table...")

                subscription_migrations = [
                    "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS status VARCHAR DEFAULT 'active'",
                    "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS start_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
                    "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS end_date TIMESTAMP",
                ]

                for migration in subscription_migrations:
                    conn.execute(text(migration))

                logger.info("Subscriptions table migration completed")

                trans.commit()
                logger.info("Migration 001 completed successfully")

            except Exception as e:
                trans.rollback()
                logger.error(f"Migration 001 failed: {str(e)}")
                raise e

    except Exception as e:
        logger.error(f"Database connection failed: {str(e)}")
        raise e


if __name__ == "__main__":
    run_migration_001_model_changes()
