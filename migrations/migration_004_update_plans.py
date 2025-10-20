#!/usr/bin/env python3

import logging
import os
import sys

from sqlalchemy import create_engine, text

from environments.config import settings

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logger = logging.getLogger(__name__)


def run_migration_004_update_plans():
    """Update plan types and pricing"""
    logger.info("Running Migration 004: Update Plans")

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
                logger.info("Step 1: Updating Free Plan to Hybrid...")

                # Update Free Plan to hybrid with 20 tokens and 20 operations
                conn.execute(
                    text(
                        """
                    UPDATE plans 
                    SET 
                        plan_type = 'hybrid',
                        tokens_included = 20,
                        operations_included = 20,
                        description = 'Perfect for getting started - includes both inventory operations and translation tokens'
                    WHERE code = 'free_plan'
                """
                    )
                )

                logger.info(" Free Plan updated to hybrid!")

                logger.info("Step 2: Fixing Starter Operation plan code and pricing...")

                conn.execute(
                    text(
                        """
                    UPDATE plans 
                    SET 
                        code = 'starter_op',
                        amount_cents = 1000,
                        description = 'For small projects with pay-as-you-go pricing - $10/month'
                    WHERE code = 'starter_op' OR code = 'starter_plan'
                """
                    )
                )

                logger.info(" Starter Operation plan updated!")

                logger.info("Step 3: Fixing Pro Operation plan code and pricing...")

                conn.execute(
                    text(
                        """
                    UPDATE plans 
                    SET 
                        code = 'pro_op',
                        amount_cents = 2500,
                        description = 'For professional use with better rates - $25/month'
                    WHERE code = 'pro_op' OR code = 'pro_plan'
                """
                    )
                )

                logger.info(" Pro Operation plan updated!")

                logger.info("Step 4: Fixing Token Pack codes and pricing...")

                conn.execute(
                    text(
                        """
                    UPDATE plans 
                    SET 
                        code = 'starter_tokken',
                        amount_cents = 1000,
                        description = '10000 tokens for $10 (prepaid)'
                    WHERE code = 'starter_tokken' OR code = 'token_100'
                """
                    )
                )

                conn.execute(
                    text(
                        """
                    UPDATE plans 
                    SET 
                        code = 'pro_tokken',
                        amount_cents = 2500,
                        description = '50000 tokens for $25 (prepaid)'
                    WHERE code = 'pro_tokken' OR code = 'token_500'
                """
                    )
                )

                logger.info(" Token Pack pricing updated!")

                trans.commit()
                logger.info(" Migration 004 completed successfully!")

            except Exception as e:
                trans.rollback()
                logger.error(f" Migration 004 failed: {str(e)}")
                raise e

    except Exception as e:
        logger.error(f" Database connection failed: {str(e)}")
        raise e


if __name__ == "__main__":
    run_migration_004_update_plans()
