#!/usr/bin/env python3

import logging
import os
import sys

from sqlalchemy import create_engine, text

from environments.config import settings

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logger = logging.getLogger(__name__)


def run_migration_008_fix_metadata_column():
    """Fix metadata column name in billing_events table"""
    logger.info("Running Migration 008: Fix Metadata Column")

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
                logger.info("Renaming metadata column to event_metadata...")

                # Check if metadata column exists
                result = conn.execute(
                    text(
                        """
                    SELECT column_name 
                    FROM information_schema.columns 
                    WHERE table_name = 'billing_events' 
                    AND column_name = 'metadata'
                """
                    )
                ).fetchone()

                if result:
                    # Rename the column
                    conn.execute(
                        text(
                            "ALTER TABLE billing_events RENAME COLUMN metadata TO event_metadata"
                        )
                    )
                    logger.info("Column renamed successfully")
                else:
                    logger.info("Metadata column not found, skipping rename")

                trans.commit()
                logger.info("Migration 008 completed successfully")

            except Exception as e:
                trans.rollback()
                logger.error(f"Migration 008 failed: {str(e)}")
                raise e

    except Exception as e:
        logger.error(f"Database connection failed: {str(e)}")
        raise e


if __name__ == "__main__":
    run_migration_008_fix_metadata_column()
