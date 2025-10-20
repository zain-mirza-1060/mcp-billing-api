#!/usr/bin/env python3

import json
import logging
import os
import sys

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from environments.config import settings

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.models.plan import Plan

logger = logging.getLogger(__name__)


def run_migration_003_db_seeding():
    """Create plans in database using Lago data"""
    logger.info("Running Migration 003: Database Seeding")

    try:
        try:
            with open("/tmp/lago_data.json", "r") as f:
                lago_data = json.load(f)
            logger.info("LAGO DATA DEBUG START")
            logger.info(f"Loaded lago_data type: {type(lago_data)}")
            logger.info(f"Lago raw data: {json.dumps(lago_data)}")
            logger.info(
                f"Lago data keys: {list(lago_data.keys()) if isinstance(lago_data, dict) else 'Not a dict'}"
            )
            logger.info(f"Plan keys: {list(lago_data.get('plans', {}).keys())}")
            logger.info("LAGO DATA DEBUG END")

        except FileNotFoundError:
            logger.error("Lago data not found. Run migration 002 first.")
            raise Exception("Lago data not found. Run migration 002 first.")

        db_user = settings.DB_USER
        db_password = settings.DB_PASSWORD
        db_host = settings.DB_HOST
        db_port = str(settings.DB_PORT)
        db_name = settings.DB_NAME

        database_url = (
            f"postgresql://{db_user}:<DATABASE_PASSWORD_2>@{db_host}:{db_port}/{db_name}"
        )
        engine = create_engine(database_url)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

        db = SessionLocal()

        try:
            logger.info("Step 1: Processing plans...")
            created_count = 0
            updated_count = 0

            plans_config = [
                {
                    "name": "Free Plan",
                    "code": "free_plan",
                    "description": "Perfect for getting started - 2000 tokens + 100 operations",
                    "lago_id": lago_data["plans"]["free_plan"],
                    "interval": "monthly",
                    "amount_cents": 0,
                    "amount_currency": "USD",
                    "pay_in_advance": False,
                    "trial_period": 0,
                    "plan_type": "hybrid",
                    "tokens_included": 2000,
                    "operations_included": 100,
                    "mcp_operations_metric_id": lago_data["metrics"]["mcp_operations"],
                    "tokens_consumed_metric_id": lago_data["metrics"][
                        "tokens_consumed"
                    ],
                    "is_active": True,
                },
                {
                    "name": "Starter Operation",
                    "code": "starter_op",
                    "description": "For small projects with 1000 monthly operations - $10/month",
                    "lago_id": lago_data["plans"]["starter_op"],
                    "interval": "monthly",
                    "amount_cents": 1000,
                    "amount_currency": "USD",
                    "pay_in_advance": False,
                    "trial_period": 7,
                    "plan_type": "usage_based",
                    "tokens_included": 0,
                    "operations_included": 1000,
                    "mcp_operations_metric_id": lago_data["metrics"]["mcp_operations"],
                    "tokens_consumed_metric_id": None,
                    "is_active": True,
                },
                {
                    "name": "Pro Operation",
                    "code": "pro_op",
                    "description": "For professional use with 5000 monthly operations - $25/month",
                    "lago_id": lago_data["plans"]["pro_op"],
                    "interval": "monthly",
                    "amount_cents": 2500,
                    "amount_currency": "USD",
                    "pay_in_advance": False,
                    "trial_period": 14,
                    "plan_type": "usage_based",
                    "tokens_included": 0,
                    "operations_included": 5000,
                    "mcp_operations_metric_id": lago_data["metrics"]["mcp_operations"],
                    "tokens_consumed_metric_id": None,
                    "is_active": True,
                },
                {
                    "name": "Starter Token",
                    "code": "starter_tokken",
                    "description": "10000 tokens for $10 (prepaid)",
                    "lago_id": lago_data["plans"]["starter_tokken"],
                    "interval": "monthly",
                    "amount_cents": 1000,
                    "amount_currency": "USD",
                    "pay_in_advance": True,
                    "trial_period": 0,
                    "plan_type": "token_based",
                    "tokens_included": 10000,
                    "operations_included": 0,
                    "mcp_operations_metric_id": None,
                    "tokens_consumed_metric_id": lago_data["metrics"][
                        "tokens_consumed"
                    ],
                    "is_active": True,
                },
                {
                    "name": "Pro Token",
                    "code": "pro_tokken",
                    "description": "50000 tokens for $25 (prepaid)",
                    "lago_id": lago_data["plans"]["pro_tokken"],
                    "interval": "monthly",
                    "amount_cents": 2500,
                    "amount_currency": "USD",
                    "pay_in_advance": True,
                    "trial_period": 0,
                    "plan_type": "token_based",
                    "tokens_included": 50000,
                    "operations_included": 0,
                    "mcp_operations_metric_id": None,
                    "tokens_consumed_metric_id": lago_data["metrics"][
                        "tokens_consumed"
                    ],
                    "is_active": True,
                },
                {
                    "name": "Starter Hybrid",
                    "code": "starter_hybrid",
                    "description": "Hybrid plan with 10000 tokens + 1000 operations - $15/month",
                    "lago_id": lago_data["plans"]["starter_hybrid"],
                    "interval": "monthly",
                    "amount_cents": 1500,
                    "amount_currency": "USD",
                    "pay_in_advance": False,
                    "trial_period": 7,
                    "plan_type": "hybrid",
                    "tokens_included": 10000,
                    "operations_included": 1000,
                    "mcp_operations_metric_id": lago_data["metrics"]["mcp_operations"],
                    "tokens_consumed_metric_id": lago_data["metrics"][
                        "tokens_consumed"
                    ],
                    "is_active": True,
                },
                {
                    "name": "Pro Hybrid",
                    "code": "pro_hybrid",
                    "description": "Hybrid plan with 50000 tokens + 5000 operations - $40/month",
                    "lago_id": lago_data["plans"]["pro_hybrid"],
                    "interval": "monthly",
                    "amount_cents": 4000,
                    "amount_currency": "USD",
                    "pay_in_advance": False,
                    "trial_period": 14,
                    "plan_type": "hybrid",
                    "tokens_included": 50000,
                    "operations_included": 5000,
                    "mcp_operations_metric_id": lago_data["metrics"]["mcp_operations"],
                    "tokens_consumed_metric_id": lago_data["metrics"][
                        "tokens_consumed"
                    ],
                    "is_active": True,
                },
            ]

            for plan_config in plans_config:
                plan_code = plan_config["code"]
                logger.info(f"  Processing plan: {plan_code}")

                # Check if plan already exists
                existing_plan = (
                    db.query(Plan)
                    .filter(
                        (Plan.code == plan_code)
                        | (Plan.lago_id == plan_config["lago_id"])
                    )
                    .first()
                )

                if existing_plan:
                    # Update existing plan
                    for key, value in plan_config.items():
                        if hasattr(existing_plan, key):
                            setattr(existing_plan, key, value)

                    db.commit()
                    updated_count += 1
                    logger.info(
                        f"   Updated: {plan_config['name']} ({plan_config['plan_type']})"
                    )
                else:
                    # Create new plan
                    new_plan = Plan(**plan_config)
                    db.add(new_plan)
                    db.commit()
                    created_count += 1
                    logger.info(
                        f"   Created: {plan_config['name']} ({plan_config['plan_type']})"
                    )

                # Log plan details
                logger.info(f"    Price: ${plan_config['amount_cents'] / 100}")
                logger.info(f"    Type: {plan_config['plan_type']}")
                if plan_config["tokens_included"] > 0:
                    logger.info(f"    Tokens: {plan_config['tokens_included']}")
                if plan_config["operations_included"] > 0:
                    logger.info(f"    Operations: {plan_config['operations_included']}")
                logger.info(f"    Lago ID: {plan_config['lago_id']}")
                logger.info("")

            # Final verification
            logger.info("Step 2: Final verification...")
            final_plans = db.query(Plan).all()

            usage_based = [p for p in final_plans if p.plan_type == "usage_based"]
            token_based = [p for p in final_plans if p.plan_type == "token_based"]

            logger.info(f" Database seeding completed successfully!")
            logger.info(f"  Total plans: {len(final_plans)}")
            logger.info(f"  Created: {created_count}")
            logger.info(f"  Updated: {updated_count}")
            logger.info(f"  Usage-based plans: {len(usage_based)}")
            logger.info(f"  Token-based plans: {len(token_based)}")

            logger.info("\n📋 All plans in database:")
            for plan in final_plans:
                logger.info(f"  📋 {plan.name}")
                logger.info(f"     Code: {plan.code}")
                logger.info(f"     Type: {plan.plan_type}")
                logger.info(f"     Price: ${plan.amount_cents / 100}")
                logger.info(f"     Lago ID: {plan.lago_id}")
                if plan.tokens_included > 0:
                    logger.info(f"     Tokens: {plan.tokens_included}")
                if plan.operations_included > 0:
                    logger.info(f"     Operations: {plan.operations_included}")
                logger.info("")

        except Exception as e:
            db.rollback()
            logger.error(f" Database seeding failed: {str(e)}")
            raise e
        finally:
            db.close()

        # Clean up temporary file
        try:
            os.remove("/tmp/lago_data.json")
        except:
            pass

        logger.info(" Migration 003 completed successfully!")

    except Exception as e:
        logger.error(f" Migration 003 failed: {str(e)}")
        raise e


if __name__ == "__main__":
    run_migration_003_db_seeding()
