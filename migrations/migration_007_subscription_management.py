#!/usr/bin/env python3

import logging
import os
import sys

from sqlalchemy import create_engine, text

from environments.config import settings

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logger = logging.getLogger(__name__)


def run_migration_007_subscription_management():
    """Add subscription management fields and billing events table"""
    logger.info("Running Migration 007: Subscription Management")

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
                logger.info("Adding subscription management fields...")

                subscription_migrations = [
                    "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS trial_ends_at TIMESTAMP",
                    "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS next_billing_date TIMESTAMP",
                    "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS cancelled_at TIMESTAMP",
                    "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS cancellation_reason TEXT",
                ]

                for migration in subscription_migrations:
                    conn.execute(text(migration))

                logger.info("Creating billing_events table...")

                billing_events_table = """
                CREATE TABLE IF NOT EXISTS billing_events (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    subscription_id INTEGER REFERENCES subscriptions(id),
                    event_type VARCHAR(50) NOT NULL,
                    old_plan_id INTEGER REFERENCES plans(id),
                    new_plan_id INTEGER REFERENCES plans(id),
                    lago_event_id VARCHAR(255),
                    event_metadata TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """

                conn.execute(text(billing_events_table))

                trans.commit()
                logger.info("Migration 007 completed successfully")

            except Exception as e:
                trans.rollback()
                logger.error(f"Migration 007 failed: {str(e)}")
                raise e

    except Exception as e:
        logger.error(f"Database connection failed: {str(e)}")
        raise e


if __name__ == "__main__":
    run_migration_007_subscription_management()
