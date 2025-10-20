import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import requests
from sqlalchemy.orm import Session

from app.models.billing_event import BillingEvent
from app.models.plan import Plan
from app.models.subscription import Subscription, SubscriptionStatus
from app.models.user import User
from environments.config import settings

logger = logging.getLogger(__name__)


class SubscriptionManager:
    """Handles all subscription-related business logic"""

    def __init__(self, db: Session):
        self.db = db
        self.lago_api_url = settings.LAGO_API_URL
        self.lago_api_key = settings.LAGO_API_KEY

        if not self.lago_api_url or not self.lago_api_key:
            logger.warning("Lago API not configured in settings")
            self.lago_api_url = None
            self.lago_api_key = None

        self.lago_headers = (
            {
                "Authorization": f"Bearer {self.lago_api_key}",
                "Content-Type": "application/json",
            }
            if self.lago_api_key
            else {}
        )

    def get_user_subscription_summary(self, user_id: int) -> Dict:
        """Get comprehensive subscription summary for user"""
        try:
            user = self.db.query(User).filter(User.id == user_id).first()
            if not user:
                return {"error": "User not found"}

            subscription = (
                self.db.query(Subscription)
                .filter(
                    Subscription.user_id == user_id,
                    Subscription.status.in_(
                        [SubscriptionStatus.ACTIVE, SubscriptionStatus.PAUSED]
                    ),
                )
                .order_by(Subscription.start_date.desc())
                .first()
            )

            if not subscription:
                return {"error": "No active subscription found"}

            plan = self.db.query(Plan).filter(Plan.id == subscription.plan_id).first()
            if not plan:
                return {"error": "Plan not found"}

            # Get usage information (mock for now)
            usage = self._get_usage_summary(user_id, plan)
            available_plans = self._get_available_plans(plan)

            return {
                "current_subscription": {
                    "id": subscription.id,
                    "plan": {
                        "id": plan.id,
                        "name": plan.name,
                        "code": plan.code,
                        "plan_type": plan.plan_type,
                        "tokens_included": plan.tokens_included,
                        "operations_included": plan.operations_included,
                        "amount_cents": plan.amount_cents,
                        "interval": plan.interval,
                    },
                    "status": subscription.status.value,
                    "start_date": (
                        subscription.start_date.isoformat()
                        if subscription.start_date
                        else None
                    ),
                    "end_date": (
                        subscription.end_date.isoformat()
                        if subscription.end_date
                        else None
                    ),
                    "trial_ends_at": (
                        subscription.trial_ends_at.isoformat()
                        if subscription.trial_ends_at
                        else None
                    ),
                    "next_billing_date": (
                        subscription.next_billing_date.isoformat()
                        if subscription.next_billing_date
                        else None
                    ),
                    "cancelled_at": (
                        subscription.cancelled_at.isoformat()
                        if subscription.cancelled_at
                        else None
                    ),
                    "cancellation_reason": subscription.cancellation_reason,
                    "lago_subscription_id": subscription.lago_subscription_id,
                },
                "usage": usage,
                "available_plans": available_plans,
            }

        except Exception as e:
            logger.error(f"Error getting subscription summary: {str(e)}")
            return {"error": str(e)}

    def start_subscription(
        self, user_id: int, plan_id: int, start_immediately: bool = True
    ) -> Dict:
        """Start a new subscription for user"""
        try:
            user = self.db.query(User).filter(User.id == user_id).first()
            if not user:
                return {"error": "User not found"}

            plan = self.db.query(Plan).filter(Plan.id == plan_id).first()
            if not plan:
                return {"error": "Plan not found"}

            # If starting a paid plan, cancel any existing subscription (including free)
            existing_subscription = (
                self.db.query(Subscription)
                .filter(
                    Subscription.user_id == user_id,
                    Subscription.status == SubscriptionStatus.ACTIVE,
                )
                .order_by(Subscription.start_date.desc())
                .first()
            )

            # If starting a paid plan and user has existing subscription, cancel it first
            if existing_subscription and plan_id != 1 and plan.amount_cents > 0:
                if existing_subscription.plan_id != 1:
                    return {
                        "error": "User already has an active paid subscription. Use upgrade instead."
                    }
                else:
                    logger.info(
                        f"Cancelling free subscription before starting paid plan {plan_id}"
                    )
                    existing_subscription.status = SubscriptionStatus.CANCELLED
                    existing_subscription.cancelled_at = datetime.utcnow()
                    existing_subscription.cancellation_reason = (
                        f"Replaced by plan {plan.name}"
                    )
                    existing_subscription.end_date = datetime.utcnow()

                    if existing_subscription.lago_subscription_id:
                        try:
                            self._cancel_lago_subscription(
                                existing_subscription.lago_subscription_id,
                                immediate=True,
                            )
                        except Exception as e:
                            logger.warning(
                                f"Failed to cancel free subscription in Lago: {str(e)}"
                            )

                    self.db.add(existing_subscription)
                    self.db.flush()

            lago_subscription_id = None
            if self.lago_api_url and self.lago_api_key:
                lago_result = self._create_lago_subscription(
                    user.lago_customer_id,
                    plan.code,
                    plan.trial_period if plan.trial_period > 0 else 0,
                )

                if not lago_result["success"]:
                    error_msg = lago_result.get("error", "Unknown error")
                    logger.error(f"Lago subscription creation failed: {error_msg}")
                    return {"error": error_msg}

                lago_subscription_id = lago_result.get("lago_subscription_id")
                logger.info(f"Created Lago subscription: {lago_subscription_id}")

            trial_ends_at = None
            if plan.trial_period > 0:
                trial_ends_at = datetime.utcnow() + timedelta(days=plan.trial_period)

            next_billing_date = None
            if plan.amount_cents > 0:
                next_billing_date = datetime.utcnow() + timedelta(days=30)

            subscription = Subscription(
                user_id=user_id,
                plan_id=plan_id,
                lago_subscription_id=lago_subscription_id,
            )
            subscription.status = SubscriptionStatus.ACTIVE
            subscription.trial_ends_at = trial_ends_at
            subscription.next_billing_date = next_billing_date

            self.db.add(subscription)
            self.db.commit()
            self.db.refresh(subscription)

            if plan.plan_type in ["token_based", "hybrid"]:
                from app.models.token_balance import TokenBalance

                # Check if token balance already exists
                existing_balance = (
                    self.db.query(TokenBalance)
                    .filter(TokenBalance.user_id == user_id)
                    .first()
                )

                if existing_balance:

                    logger.info(f"Updating existing token balance for user {user_id}")
                    existing_balance.balance = plan.tokens_included
                    existing_balance.last_updated = datetime.utcnow()
                else:

                    logger.info(f"Creating new token balance for user {user_id}")
                    token_balance = TokenBalance(
                        user_id=user_id,
                        balance=plan.tokens_included,
                        total_consumed=0,
                        last_updated=datetime.utcnow(),
                    )
                    self.db.add(token_balance)
                self.db.commit()

            self._log_billing_event(
                user_id, subscription.id, "subscription_started", None, plan_id
            )

            return {
                "success": True,
                "subscription_id": subscription.id,
                "plan_name": plan.name,
                "trial_ends_at": trial_ends_at.isoformat() if trial_ends_at else None,
                "next_billing_date": (
                    next_billing_date.isoformat() if next_billing_date else None
                ),
            }

        except Exception as e:
            logger.error(f"Error starting subscription: {str(e)}")
            self.db.rollback()
            return {"error": str(e)}

    def upgrade_subscription(
        self, user_id: int, new_plan_id: int, effective_date: str = "immediate"
    ) -> Dict:
        """Upgrade/downgrade user's subscription"""
        try:
            user = self.db.query(User).filter(User.id == user_id).first()
            if not user:
                return {"error": "User not found"}

            new_plan = self.db.query(Plan).filter(Plan.id == new_plan_id).first()
            if not new_plan:
                return {"error": "New plan not found"}

            current_subscription = (
                self.db.query(Subscription)
                .filter(
                    Subscription.user_id == user_id,
                    Subscription.status == SubscriptionStatus.ACTIVE,
                )
                .order_by(Subscription.start_date.desc())
                .first()
            )

            if not current_subscription:
                return {"error": "No active subscription found"}

            old_plan = (
                self.db.query(Plan)
                .filter(Plan.id == current_subscription.plan_id)
                .first()
            )
            old_lago_subscription_id = current_subscription.lago_subscription_id
            now = datetime.utcnow()

            if old_lago_subscription_id:
                try:
                    logger.info(
                        f"Canceling current subscription in Lago before upgrade: {old_lago_subscription_id}"
                    )
                    lago_cancel = self._cancel_lago_subscription(
                        old_lago_subscription_id, immediate=True
                    )
                    if lago_cancel.get("success"):
                        logger.info(
                            f"Successfully cancelled Lago subscription: {old_lago_subscription_id}"
                        )
                    else:
                        error_msg = lago_cancel.get("error", "Unknown error")
                        logger.error(
                            f"Failed to cancel Lago subscription during upgrade: {error_msg}"
                        )
                except Exception as e:
                    logger.error(
                        f"Error canceling Lago subscription during upgrade: {str(e)}"
                    )

            current_subscription.status = SubscriptionStatus.CANCELLED
            current_subscription.cancelled_at = now
            current_subscription.cancellation_reason = (
                f"Upgraded to plan {new_plan.name}"
            )
            current_subscription.end_date = now
            self.db.add(current_subscription)
            self.db.flush()

            new_lago_subscription_id = None
            if user.lago_customer_id and not user.lago_customer_id.startswith("local_"):
                lago_result = self._create_lago_subscription(
                    user.lago_customer_id,
                    new_plan.code,
                    new_plan.trial_period if new_plan.trial_period > 0 else 0,
                )

                if not lago_result["success"]:
                    error_msg = f"Failed to create new Lago subscription: {lago_result.get('error')}"
                    logger.error(error_msg)
                    self.db.rollback()
                    return {"error": error_msg}

                new_lago_subscription_id = lago_result["lago_subscription_id"]
                logger.info(
                    f"Created new Lago subscription: {new_lago_subscription_id}"
                )

            new_subscription = Subscription(
                user_id=user_id,
                plan_id=new_plan_id,
                lago_subscription_id=new_lago_subscription_id,
            )
            new_subscription.status = SubscriptionStatus.ACTIVE
            new_subscription.start_date = now

            if new_plan.trial_period > 0:
                new_subscription.trial_ends_at = now + timedelta(
                    days=new_plan.trial_period
                )

            if new_plan.amount_cents > 0:
                new_subscription.next_billing_date = now + timedelta(days=30)

            if new_plan.plan_type in ["token_based", "hybrid"]:
                from app.models.token_balance import TokenBalance

                token_balance = (
                    self.db.query(TokenBalance)
                    .filter(TokenBalance.user_id == user_id)
                    .first()
                )

                if token_balance:
                    token_balance.balance = new_plan.tokens_included
                    token_balance.last_updated = datetime.utcnow()
                else:
                    token_balance = TokenBalance(
                        user_id=user_id,
                        balance=new_plan.tokens_included,
                        last_updated=datetime.utcnow(),
                    )
                    self.db.add(token_balance)

            self.db.add(new_subscription)
            self.db.commit()
            try:
                self.db.refresh(new_subscription)
            except Exception as refresh_err:
                logger.warning(
                    f"Refresh failed but subscription created: {refresh_err}"
                )

            self._log_billing_event(
                user_id,
                new_subscription.id,
                "subscription_upgraded",
                old_plan.id,
                new_plan_id,
            )

            logger.info(
                f"Successfully upgraded subscription from plan {current_subscription.plan_id} to {new_plan_id}"
            )
            return {
                "success": True,
                "subscription_id": new_subscription.id,
                "old_plan": old_plan.name,
                "new_plan": new_plan.name,
                "lago_subscription_id": new_lago_subscription_id,
                "trial_ends_at": (
                    new_subscription.trial_ends_at.isoformat()
                    if new_subscription.trial_ends_at
                    else None
                ),
                "next_billing_date": (
                    new_subscription.next_billing_date.isoformat()
                    if new_subscription.next_billing_date
                    else None
                ),
            }

        except Exception as e:
            self.db.rollback()
            error_msg = f"Failed to upgrade subscription: {str(e)}"
            logger.error(error_msg)
            import traceback

            logger.error(f"Full traceback: {traceback.format_exc()}")
            return {"error": error_msg}

    def cancel_subscription(
        self, user_id: int, immediate: bool = True, reason: str = None
    ) -> Dict:
        """Cancel user's subscription"""
        try:
            user = self.db.query(User).filter(User.id == user_id).first()
            if not user:
                return {"error": "User not found"}

            subscription = (
                self.db.query(Subscription)
                .filter(
                    Subscription.user_id == user_id,
                    Subscription.status == SubscriptionStatus.ACTIVE,
                )
                .order_by(Subscription.start_date.desc())
                .first()
            )

            if not subscription:
                return {"error": "No active subscription found"}

            if subscription.lago_subscription_id:
                lago_result = self._cancel_lago_subscription(
                    subscription.lago_subscription_id, immediate
                )

                if lago_result["success"]:
                    logger.info(
                        f"Cancelled Lago subscription: {subscription.lago_subscription_id}"
                    )
                else:
                    error_msg = lago_result.get("error", "Unknown error")
                    logger.warning(
                        f"Lago subscription cancellation failed: {error_msg}. Continuing with local cancellation."
                    )

            # Update local subscription
            subscription.status = SubscriptionStatus.CANCELLED
            subscription.cancelled_at = datetime.utcnow()
            subscription.cancellation_reason = reason
            subscription.end_date = datetime.utcnow()

            self.db.add(subscription)
            self.db.commit()

            self._log_billing_event(
                user_id,
                subscription.id,
                "subscription_cancelled",
                subscription.plan_id,
                None,
            )

            return {
                "success": True,
                "subscription_id": subscription.id,
                "cancelled_at": subscription.cancelled_at.isoformat(),
                "reason": reason,
            }

        except Exception as e:
            logger.error(f"Error cancelling subscription: {str(e)}")
            self.db.rollback()
            return {"error": str(e)}

    def _cancel_lago_subscription(
        self, subscription_id: str, immediate: bool = True
    ) -> Dict:
        """Cancel (terminate) a subscription in Lago using DELETE endpoint"""
        if not self.lago_api_url or not self.lago_api_key:
            return {"success": False, "error": "Lago API not configured"}

        try:
            is_uuid = len(subscription_id) == 36 and subscription_id.count("-") == 4
            external_id_to_use = subscription_id

            if is_uuid:
                logger.info(
                    f"Stored ID is UUID format, fetching subscription to get external_id: {subscription_id}"
                )
                get_url = f"{self.lago_api_url}/subscriptions/{subscription_id}"
                get_response = requests.get(
                    get_url, headers=self.lago_headers, timeout=10
                )

                if get_response.status_code == 200:
                    get_data = get_response.json()
                    sub_data = get_data.get("subscription", {})
                    external_id_to_use = sub_data.get("external_id")
                    if external_id_to_use:
                        logger.info(f"Found external_id: {external_id_to_use}")
                    else:
                        logger.warning(
                            f"No external_id found in response, using UUID: {subscription_id}"
                        )
                else:
                    logger.warning(
                        f"Could not fetch subscription (status {get_response.status_code}), trying DELETE with UUID"
                    )

            delete_url = f"{self.lago_api_url}/subscriptions/{external_id_to_use}"
            logger.info(f"Deleting Lago subscription (terminate): {delete_url}")

            response = requests.delete(
                delete_url, headers=self.lago_headers, timeout=10
            )
            logger.info(
                f"Lago DELETE response: {response.status_code} - {response.text}"
            )

            if response.status_code >= 400:
                try:
                    error_data = response.json()
                    error_msg = error_data.get("error", str(error_data))
                except Exception:
                    error_msg = response.text

                if response.status_code == 404:
                    logger.warning(
                        f"Subscription not found in Lago (404) - may already be cancelled or never existed. ID: {subscription_id}"
                    )
                    return {
                        "success": True,
                        "status": "terminated",
                        "lago_subscription_id": external_id_to_use,
                        "note": "Subscription not found in Lago (may already be cancelled)",
                    }

                logger.error(f"Lago DELETE failed: {error_msg}")
                return {"success": False, "error": error_msg}

            data = response.json()
            subscription_data = data.get("subscription", {})
            status = subscription_data.get("status", "terminated")

            logger.info(
                f"Lago subscription terminated successfully: {external_id_to_use}, status: {status}"
            )

            return {
                "success": True,
                "status": status,
                "lago_subscription_id": external_id_to_use,
            }

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to cancel Lago subscription: {str(e)}")
            return {"success": False, "error": str(e)}

    def _create_lago_subscription(
        self, customer_id: str, plan_code: str, trial_days: int = 0
    ) -> Dict:
        """Create a new subscription in Lago and return external_id"""
        if not self.lago_api_url or not self.lago_api_key:
            logger.warning("Lago API not configured")
            return {"success": False, "error": "Lago API not configured"}

        try:
            generated_external_id = (
                f"sub_{customer_id}_{plan_code}_{int(datetime.now().timestamp())}"
            )

            payload = {
                "subscription": {
                    "external_customer_id": customer_id,
                    "plan_code": plan_code,
                    "external_id": generated_external_id,
                    "trial_period": trial_days,
                }
            }

            logger.info(
                f"Creating Lago subscription for customer {customer_id} with plan {plan_code}"
            )
            url = f"{self.lago_api_url}/subscriptions"
            logger.info(f"Lago API URL: {url}")
            logger.info(f"Payload: {payload}")

            response = requests.post(
                url,
                json=payload,
                headers=self.lago_headers,
                timeout=5,
            )
            logger.info(f"Lago API response status: {response.status_code}")
            logger.info(f"Lago API response body: {response.text}")

            if response.status_code >= 400:
                error_data = (
                    response.json() if response.text else {"message": "Unknown error"}
                )
                error_msg = error_data.get("message", str(error_data))
                logger.error(f"Lago API error: {error_msg}")
                return {"success": False, "error": f"Lago API error: {error_msg}"}

            data = response.json()
            subscription_data = data.get("subscription", {})

            if subscription_data.get("external_id") != generated_external_id:
                logger.warning(
                    f"Lago returned different external_id: {subscription_data.get('external_id')}"
                )

            logger.info(
                f"Lago subscription created successfully: {generated_external_id}"
            )
            return {
                "success": True,
                "lago_subscription_id": generated_external_id,
                "status": subscription_data.get("status"),
                "trial_ends_at": subscription_data.get("trial_ends_at"),
            }

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to create Lago subscription: {str(e)}")
            return {"success": False, "error": str(e)}

    def _update_lago_subscription(
        self, subscription_id: str, new_plan_code: str, max_retries: int = 3
    ) -> Dict:
        """Update an existing subscription in Lago with retry mechanism"""
        if not self.lago_api_url or not self.lago_api_key:
            logger.error("Lago API not configured")
            return {"success": False, "error": "Lago API not configured"}

        retry_count = 0
        while retry_count < max_retries:
            try:
                payload = {"subscription": {"plan_code": new_plan_code}}

                logger.info(
                    f"Updating Lago subscription {subscription_id} to plan {new_plan_code} (attempt {retry_count + 1}/{max_retries})"
                )
                url = f"{self.lago_api_url}/subscriptions/{subscription_id}"
                logger.info(f"Lago API URL: {url}")

                response = requests.put(
                    url,
                    json=payload,
                    headers=self.lago_headers,
                    timeout=15,
                )
                logger.info(f"Lago API response status: {response.status_code}")

                if response.status_code >= 500:
                    raise requests.exceptions.RequestException(
                        f"Lago server error: {response.status_code}"
                    )

                response.raise_for_status()
                data = response.json()

                if "subscription" not in data or "lago_id" not in data["subscription"]:
                    raise ValueError("Invalid response format from Lago API")

                logger.info(
                    f"Lago subscription updated successfully: {data['subscription']['lago_id']}"
                )
                return {
                    "success": True,
                    "lago_subscription_id": data["subscription"]["lago_id"],
                    "status": data["subscription"]["status"],
                }

            except (requests.exceptions.RequestException, ValueError) as e:
                retry_count += 1
                logger.warning(f"Attempt {retry_count}/{max_retries} failed: {str(e)}")

                if retry_count < max_retries:
                    import time

                    time.sleep(2**retry_count)  # Exponential backoff
                    continue

                logger.error(
                    f"Failed to update Lago subscription after {max_retries} attempts: {str(e)}"
                )
                return {"success": False, "error": str(e)}
            return {"success": False, "error": str(e)}

    def _get_usage_summary(self, user_id: int, plan: Plan) -> Dict:
        """Get usage summary for user using UsageService"""
        try:
            from app.services.usage_service import UsageService

            usage_service = UsageService(self.db)
            usage_data = usage_service._get_usage_data_with_fallback(user_id, "current")

            return {
                "operations_used": usage_data.get("operations_used", 0),
                "operations_remaining": max(
                    0, plan.operations_included - usage_data.get("operations_used", 0)
                ),
                "tokens_used": usage_data.get("tokens_used", 0),
                "tokens_remaining": max(
                    0, plan.tokens_included - usage_data.get("tokens_used", 0)
                ),
            }
        except Exception as e:
            logger.error(f"Error getting usage summary: {str(e)}")

            return {
                "operations_used": 0,
                "operations_remaining": plan.operations_included,
                "tokens_used": 0,
                "tokens_remaining": plan.tokens_included,
            }

    def _get_available_plans(self, current_plan: Plan) -> List[Dict]:
        """Get available plans for upgrade/downgrade"""
        plans = self.db.query(Plan).filter(Plan.is_active == True).all()

        available_plans = []
        for plan in plans:
            if plan.id != current_plan.id:
                available_plans.append(
                    {
                        "id": plan.id,
                        "name": plan.name,
                        "code": plan.code,
                        "plan_type": plan.plan_type,
                        "amount_cents": plan.amount_cents,
                        "tokens_included": plan.tokens_included,
                        "operations_included": plan.operations_included,
                        "trial_period": plan.trial_period,
                    }
                )

        return available_plans

    def _log_billing_event(
        self,
        user_id: int,
        subscription_id: int,
        event_type: str,
        old_plan_id: Optional[int],
        new_plan_id: Optional[int],
    ):
        """Log billing event to database"""
        try:
            billing_event = BillingEvent(
                user_id=user_id,
                subscription_id=subscription_id,
                event_type=event_type,
                old_plan_id=old_plan_id,
                new_plan_id=new_plan_id,
            )

            self.db.add(billing_event)
            self.db.commit()

        except Exception as e:
            logger.error(f"Failed to log billing event: {str(e)}")
