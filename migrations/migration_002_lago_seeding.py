#!/usr/bin/env python3

import json
import logging
import os
import sys

import requests

from environments.config import settings

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logger = logging.getLogger(__name__)

# Load Lago config from centralized settings (environments/config.py)
LAGO_API_URL = settings.LAGO_API_URL
LAGO_API_KEY = settings.LAGO_API_KEY

headers = {
    "Authorization": f"Bearer {LAGO_API_KEY}",
    "Content-Type": "application/json",
}


def run_migration_002_lago_seeding():
    """Ensure all required plans exist in Lago"""
    logger.info("Running Migration 002: Lago Seeding")

    try:
        # Check if Lago API is accessible
        try:
            response = requests.get(
                f"{LAGO_API_URL}/billable_metrics", headers=headers, timeout=5
            )
            response.raise_for_status()
            logger.info("Lago API is accessible")
        except Exception as e:
            logger.warning(f"Lago API not accessible: {str(e)}")
            return

        logger.info("Step 1: Creating/verifying billable metrics...")

        metrics_data = [
            {
                "name": "MCP Operations",
                "code": "mcp_operations",
                "description": "Number of MCP translation operations performed",
                "field_name": "operation_count",
                "aggregation_type": "count_agg",
                "recurring": False,
            },
            {
                "name": "Tokens Consumed",
                "code": "tokens_consumed",
                "description": "Number of tokens consumed for translations",
                "field_name": "token_count",
                "aggregation_type": "sum_agg",
                "recurring": False,
            },
        ]

        metric_ids = {}

        for metric_data in metrics_data:
            metric_code = metric_data["code"]
            logger.info(f"  Processing metric: {metric_code}")

            # Check if metric exists
            response = requests.get(f"{LAGO_API_URL}/billable_metrics", headers=headers)
            if response.status_code == 200:
                existing_metrics = response.json().get("billable_metrics", [])
                existing_metric = next(
                    (m for m in existing_metrics if m.get("code") == metric_code), None
                )

                if existing_metric:
                    metric_ids[metric_code] = existing_metric.get("lago_id")
                    logger.info(
                        f"   Found existing metric: {metric_code} ({metric_ids[metric_code]})"
                    )
                else:
                    # Create metric
                    payload = {"billable_metric": metric_data}
                    response = requests.post(
                        f"{LAGO_API_URL}/billable_metrics",
                        json=payload,
                        headers=headers,
                    )

                    if response.status_code in [200, 201]:
                        metric_id = (
                            response.json().get("billable_metric", {}).get("lago_id")
                        )
                        metric_ids[metric_code] = metric_id
                        logger.info(f"   Created metric: {metric_code} ({metric_id})")
                    else:
                        logger.error(
                            f"   Failed to create metric {metric_code}: {response.text}"
                        )
                        raise Exception(f"Failed to create metric {metric_code}")
            else:
                logger.error(f"   Failed to fetch metrics: {response.text}")
                raise Exception("Failed to fetch metrics from Lago")

        # Step 2: Create/Verify Plans
        logger.info("Step 2: Creating/verifying plans...")

        plans_data = [
            {
                "name": "Free Plan",
                "code": "free_plan",
                "description": "Perfect for getting started with MCP translations - 2000 tokens + 100 operations",
                "interval": "monthly",
                "amount_cents": 0,
                "amount_currency": "USD",
                "pay_in_advance": False,
                "trial_period": 0,
                "charges": (
                    [
                        {
                            "billable_metric_id": metric_ids["mcp_operations"],
                            "charge_model": "standard",
                            "properties": {"amount": "0"},
                        }
                    ]
                    if metric_ids.get("mcp_operations")
                    else []
                ),
            },
            {
                "name": "Starter Operation",
                "code": "starter_op",
                "description": "For small projects with 1000 monthly operations",
                "interval": "monthly",
                "amount_cents": 1000,
                "amount_currency": "USD",
                "pay_in_advance": False,
                "trial_period": 7,
                "charges": (
                    [
                        {
                            "billable_metric_id": metric_ids["mcp_operations"],
                            "charge_model": "standard",
                            "properties": {"amount": "0"},
                        }
                    ]
                    if metric_ids.get("mcp_operations")
                    else []
                ),
            },
            {
                "name": "Pro Operation",
                "code": "pro_op",
                "description": "For professional use with 5000 monthly operations",
                "interval": "monthly",
                "amount_cents": 2500,
                "amount_currency": "USD",
                "pay_in_advance": False,
                "trial_period": 14,
                "charges": (
                    [
                        {
                            "billable_metric_id": metric_ids["mcp_operations"],
                            "charge_model": "standard",
                            "properties": {"amount": "0"},
                        }
                    ]
                    if metric_ids.get("mcp_operations")
                    else []
                ),
            },
            {
                "name": "Starter Token",
                "code": "starter_tokken",
                "description": "10000 tokens for $10 (prepaid)",
                "interval": "monthly",
                "amount_cents": 1000,
                "amount_currency": "USD",
                "pay_in_advance": True,
                "trial_period": 0,
                "charges": [],
            },
            {
                "name": "Pro Token",
                "code": "pro_tokken",
                "description": "50000 tokens for $25 (prepaid)",
                "interval": "monthly",
                "amount_cents": 2500,
                "amount_currency": "USD",
                "pay_in_advance": True,
                "trial_period": 0,
                "charges": [],
            },
            {
                "name": "Starter Hybrid",
                "code": "starter_hybrid",
                "description": "Hybrid plan with 10000 tokens + 1000 operations",
                "interval": "monthly",
                "amount_cents": 1500,
                "amount_currency": "USD",
                "pay_in_advance": False,
                "trial_period": 7,
                "charges": (
                    [
                        {
                            "billable_metric_id": metric_ids["mcp_operations"],
                            "charge_model": "standard",
                            "properties": {"amount": "0"},
                        }
                    ]
                    if metric_ids.get("mcp_operations")
                    else []
                ),
            },
            {
                "name": "Pro Hybrid",
                "code": "pro_hybrid",
                "description": "Hybrid plan with 50000 tokens + 5000 operations",
                "interval": "monthly",
                "amount_cents": 4000,
                "amount_currency": "USD",
                "pay_in_advance": False,
                "trial_period": 14,
                "charges": (
                    [
                        {
                            "billable_metric_id": metric_ids["mcp_operations"],
                            "charge_model": "standard",
                            "properties": {"amount": "0"},
                        }
                    ]
                    if metric_ids.get("mcp_operations")
                    else []
                ),
            },
        ]

        plan_ids = {}

        for plan_data in plans_data:
            plan_code = plan_data["code"]
            logger.info(f"  Processing plan: {plan_code}")

            # Check if plan exists
            response = requests.get(f"{LAGO_API_URL}/plans", headers=headers)
            if response.status_code == 200:
                existing_plans = response.json().get("plans", [])
                existing_plan = next(
                    (p for p in existing_plans if p.get("code") == plan_code), None
                )

                if existing_plan:
                    plan_ids[plan_code] = existing_plan.get("lago_id")
                    logger.info(
                        f"   Found existing plan: {plan_code} ({plan_ids[plan_code]})"
                    )
                else:
                    # Create plan
                    payload = {"plan": plan_data}
                    response = requests.post(
                        f"{LAGO_API_URL}/plans", json=payload, headers=headers
                    )

                    if response.status_code in [200, 201]:
                        plan_id = response.json().get("plan", {}).get("lago_id")
                        plan_ids[plan_code] = plan_id
                        logger.info(f"   Created plan: {plan_code} ({plan_id})")
                    else:
                        logger.error(
                            f"   Failed to create plan {plan_code}: {response.text}"
                        )
                        raise Exception(f"Failed to create plan {plan_code}")
            else:
                logger.error(f"   Failed to fetch plans: {response.text}")
                raise Exception("Failed to fetch plans from Lago")

        # Store IDs for next migration
        lago_data = {"metrics": metric_ids, "plans": plan_ids}

        # Save to a temporary file for the next migration
        with open("/tmp/lago_data.json", "w") as f:
            json.dump(lago_data, f)

        logger.info(" Migration 002 completed successfully!")
        logger.info(f"  Created/found {len(metric_ids)} metrics")
        logger.info(f"  Created/found {len(plan_ids)} plans")

    except Exception as e:
        logger.error(f" Migration 002 failed: {str(e)}")
        raise e


if __name__ == "__main__":
    run_migration_002_lago_seeding()
