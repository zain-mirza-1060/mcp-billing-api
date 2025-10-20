#!/usr/bin/env python3
"""
Migration 005: Update Plan Limits
Updates Starter and Pro plans with specific request limits
"""

import logging
import os
import sys

from sqlalchemy import create_engine, text

from environments.config import settings

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logger = logging.getLogger(__name__)


def run_migration_005_update_plan_limits():
    """Update Starter and Pro plans with request limits"""
    logger.info("Running Migration 005: Update Plan Limits")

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
                logger.info("Step 1: Updating Starter Operation plan with limits...")

                # Update Starter Operation plan with operations limit
                conn.execute(
                    text(
                        """
                    UPDATE plans 
                    SET 
                        operations_included = 1000,
                        description = 'For small projects with 1000 monthly operations - $10/month'
                    WHERE code = 'starter_op'
                """
                    )
                )

                logger.info(" Starter Operation plan updated!")

                logger.info("Step 2: Updating Pro Operation plan with limits...")

                conn.execute(
                    text(
                        """
                    UPDATE plans 
                    SET 
                        operations_included = 5000,
                        description = 'For professional use with 5000 monthly operations - $25/month'
                    WHERE code = 'pro_op'
                """
                    )
                )

                logger.info(" Pro Plan updated with 500 operations!")

                trans.commit()
                logger.info(" Migration 005 completed successfully!")

            except Exception as e:
                trans.rollback()
                logger.error(f" Migration 005 failed: {str(e)}")
                raise e

    except Exception as e:
        logger.error(f" Database connection failed: {str(e)}")
        raise e


if __name__ == "__main__":
    run_migration_005_update_plan_limits()
