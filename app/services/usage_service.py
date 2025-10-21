import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import requests
from sqlalchemy import func, extract
from sqlalchemy.orm import Session

from app.models.plan import Plan
from app.models.subscription import Subscription, SubscriptionStatus
from app.models.token_balance import TokenBalance
from app.models.user import User
from app.models.usage_event import UsageEvent, EventType
from environments.config import settings

logger = logging.getLogger(__name__)

logger = logging.getLogger(__name__)


class UsageService:
    """Handles all usage-related business logic with Lago integration and local fallback"""

    def __init__(self, db: Session):
        self.db = db
        self.lago_api_url = settings.LAGO_API_URL
        self.lago_api_key = settings.LAGO_API_KEY

        if not self.lago_api_url or not self.lago_api_key:
            logger.warning("⚠️ Lago API not configured — using local DB only")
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

        self.cache = {}
        self.cache_ttl = 60  # seconds

    def get_usage_summary(self, user_id: int, period: str = "current") -> Dict:
        """Get usage summary — tries Lago first, falls back to local DB."""
        try:
            cache_key = f"usage_summary_{user_id}_{period}"
            cached = self._get_from_cache(cache_key)
            if cached:
                return cached

            user, plan = self._get_user_plan(user_id)
            if not user or not plan:
                return {"error": "User or plan not found"}

            usage_data = self._get_usage_data_with_fallback(user_id, period)

            token_balance = (
                self.db.query(TokenBalance)
                .filter(TokenBalance.user_id == user_id)
                .first()
            )
            current_token_balance = (
                float(token_balance.balance) if token_balance else 0.0
            )

            summary = {
                "period": period,
                "plan": {
                    "id": plan.id,
                    "name": plan.name,
                    "plan_type": plan.plan_type,
                    "tokens_included": plan.tokens_included,
                    "operations_included": plan.operations_included,
                },
                "usage": usage_data,
                "limits": {
                    "tokens_used": usage_data.get("tokens_used", 0),
                    "tokens_remaining": current_token_balance,
                    "operations_used": usage_data.get("operations_used", 0),
                    "operations_remaining": max(
                        0,
                        plan.operations_included - usage_data.get("operations_used", 0),
                    ),
                },
                "exceeded": {
                    "tokens": current_token_balance <= 0,
                    "operations": usage_data.get("operations_used", 0)
                    > plan.operations_included,
                },
            }

            self._set_cache(cache_key, summary)
            return summary

        except Exception as e:
            logger.error(f"Error fetching usage summary: {str(e)}")
            return {"error": str(e)}

    def get_usage_limits(self, user_id: int) -> Dict:
        """Get current plan limits"""
        try:
            cache_key = f"usage_limits_{user_id}"
            cached = self._get_from_cache(cache_key)
            if cached:
                return cached

            user, plan = self._get_user_plan(user_id)
            if not user or not plan:
                return {"error": "User or plan not found"}

            usage_data = self._get_usage_data_with_fallback(user_id, "current")

            token_balance = (
                self.db.query(TokenBalance)
                .filter(TokenBalance.user_id == user_id)
                .first()
            )

            limits = {
                "plan": {"id": plan.id, "name": plan.name, "plan_type": plan.plan_type},
                "metrics": {
                    "operations": {
                        "included": plan.operations_included,
                        "used": usage_data.get("operations_used", 0),
                        "remaining": max(
                            0,
                            plan.operations_included
                            - usage_data.get("operations_used", 0),
                        ),
                    },
                    "tokens": {
                        "included": plan.tokens_included,
                        "used": usage_data.get("tokens_used", 0),
                        "remaining": (
                            float(token_balance.balance) if token_balance else 0.0
                        ),
                    },
                },
            }
            if token_balance:
                limits["token_balance"] = {
                    "current_balance": float(token_balance.balance),
                    "total_purchased": float(token_balance.total_purchased),
                    "total_consumed": float(token_balance.total_consumed),
                }
            else:
                limits["token_balance"] = {
                    "current_balance": 0.0,
                    "total_purchased": 0.0,
                    "total_consumed": 0.0,
                }

            self._set_cache(cache_key, limits)
            return limits

        except Exception as e:
            logger.error(f"Error fetching usage limits: {str(e)}")
            return {"error": str(e)}

    def get_usage_timeseries(self, user_id: int, metric: str, period: str) -> Dict:
        """Get time series usage data for the given metric"""
        try:
            cache_key = f"usage_timeseries_{user_id}_{metric}_{period}"
            cached = self._get_from_cache(cache_key)
            if cached:
                return cached

            user, plan = self._get_user_plan(user_id)
            if not user or not plan:
                return {"error": "User or plan not found"}

            now = datetime.utcnow()
            if period == "7d":
                start_date = now - timedelta(days=7)
            elif period == "30d":
                start_date = now - timedelta(days=30)
            elif period == "90d":
                start_date = now - timedelta(days=90)
            else:
                return {"error": "Invalid period"}

            # fallback to local DB
            lago_data = self._get_lago_timeseries(user_id, metric, start_date, now)
            if lago_data:
                self._set_cache(cache_key, lago_data)
                return lago_data

            # Fallback to local DB
            local_data = self._get_local_timeseries(user_id, metric, start_date, now)
            self._set_cache(cache_key, local_data)
            return local_data

        except Exception as e:
            logger.error(f"Error fetching usage timeseries: {str(e)}")
            return {"error": str(e)}

    def _get_usage_data_with_fallback(self, user_id: int, period: str) -> Dict:
        """Try Lago first, then fallback to DB"""
        try:
            lago_data = self._get_lago_usage_summary(user_id, period)
            if lago_data:
                self._set_cache(f"lago_usage_{user_id}_{period}", lago_data)
                self._sync_lago_to_local(user_id, period, lago_data)
                return lago_data

            cached = self._get_from_cache(f"lago_usage_{user_id}_{period}")
            if cached:
                return cached

            logger.warning(f"Lago unavailable → using local DB for user {user_id}")
            return self._get_local_usage_summary(user_id, period)

        except Exception as e:
            logger.error(f"Usage fallback failed: {str(e)}")
            return self._get_local_usage_summary(user_id, period)

    def _get_user_plan(self, user_id: int):
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            return None, None

        subscription = (
            self.db.query(Subscription)
            .filter(
                Subscription.user_id == user_id,
                Subscription.status.in_(
                    [SubscriptionStatus.ACTIVE, SubscriptionStatus.PAUSED]
                ),
            )
            .first()
        )
        if not subscription:
            return user, None

        plan = self.db.query(Plan).filter(Plan.id == subscription.plan_id).first()
        return user, plan

    def _get_lago_usage_summary(self, user_id: int, period: str) -> Optional[Dict]:
        """Fetch usage summary from Lago API with improved error handling"""
        try:
            user = self.db.query(User).filter(User.id == user_id).first()
            if not user or not user.lago_customer_id:
                logger.debug(
                    f"User {user_id} has no lago_customer_id - skipping Lago API call"
                )
                return None

            if not self.lago_api_url or not self.lago_api_key:
                logger.debug("Lago API not configured - skipping Lago API call")
                return None

            cache_key = f"lago_failed_{user_id}"
            if self._get_from_cache(cache_key):
                logger.debug(
                    f"Skipping Lago API call for user {user_id} - recent failure cached"
                )
                return None

            # Try to get usage data from Lago
            url = f"{self.lago_api_url}/customers/{user.lago_customer_id}/usage"

            now = datetime.utcnow()
            month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

            params = {
                "from_date": month_start.strftime("%Y-%m-%d"),
                "to_date": now.strftime("%Y-%m-%d"),
            }

            resp = requests.get(
                url, headers=self.lago_headers, params=params, timeout=5
            )

            if resp.status_code == 200:
                data = resp.json()
                logger.info(f"Lago API success for user {user_id}")

                usage_data = data.get("usage", [])
                tokens_used = 0
                operations_used = 0

                for usage_item in usage_data:
                    if usage_item.get("code") == "tokens_consumed":
                        tokens_used += usage_item.get("quantity", 0)
                    elif usage_item.get("code") == "mcp_operation":
                        operations_used += usage_item.get("quantity", 0)

                result = {
                    "tokens_used": float(tokens_used),
                    "operations_used": float(operations_used),
                }
                logger.info(f"Parsed Lago usage for user {user_id}: {result}")
                return result
            elif resp.status_code == 404:

                self._set_cache(cache_key, True, ttl=300)
                logger.debug(
                    f"Lago API 404 for user {user_id} - customer not found in Lago"
                )
                return None
            else:
                logger.warning(f"Lago API responded {resp.status_code}: {resp.text}")
                return None

        except requests.exceptions.Timeout:
            logger.warning(f"Lago API timeout for user {user_id}")
            return None
        except requests.exceptions.ConnectionError:
            logger.warning(f"Lago API connection error for user {user_id}")
            return None
        except Exception as e:
            logger.error(f"Lago usage fetch failed for user {user_id}: {str(e)}")
            return None

    def _get_local_usage_summary(self, user_id: int, period: str) -> Dict:
        """Fallback: compute usage summary from local DB using correct event types"""
        try:

            current_month = datetime.utcnow().month
            current_year = datetime.utcnow().year

            tokens_used = (
                self.db.query(func.sum(UsageEvent.quantity))
                .filter(
                    UsageEvent.user_id == user_id,
                    UsageEvent.event_type == EventType.TOKENS_CONSUMED,
                )
                .scalar()
                or 0
            )

            operations_used = (
                self.db.query(func.sum(UsageEvent.quantity))
                .filter(
                    UsageEvent.user_id == user_id,
                    UsageEvent.event_type == EventType.MCP_OPERATION,
                    extract("month", UsageEvent.created_at) == current_month,
                    extract("year", UsageEvent.created_at) == current_year,
                )
                .scalar()
                or 0
            )

            logger.info(
                f"Local usage for user {user_id}: tokens={tokens_used}, operations={operations_used}"
            )
            return {
                "tokens_used": float(tokens_used),
                "operations_used": float(operations_used),
            }

        except Exception as e:
            logger.error(f"Error calculating local usage: {str(e)}")
            return {"tokens_used": 0, "operations_used": 0}

    def _get_from_cache(self, key: str) -> Optional[Dict]:
        if key in self.cache:
            cache_entry = self.cache[key]
            if len(cache_entry) == 3:  # New format with TTL
                data, timestamp, ttl = cache_entry
            else:  # Old format without TTL
                data, timestamp = cache_entry
                ttl = self.cache_ttl

            if datetime.utcnow().timestamp() - timestamp < ttl:
                return data
            del self.cache[key]
        return None

    def _set_cache(self, key: str, data: Dict, ttl: int = None):
        ttl = ttl or self.cache_ttl
        self.cache[key] = (data, datetime.utcnow().timestamp(), ttl)

    def _get_lago_timeseries(
        self, user_id: int, metric: str, start_date: datetime, end_date: datetime
    ) -> Optional[List[Dict]]:
        """Get time series data from Lago API"""
        try:
            user = self.db.query(User).filter(User.id == user_id).first()
            if not user or not user.lago_customer_id:
                logger.warning(f"User {user_id} has no lago_customer_id")
                return None

            if not self.lago_api_url or not self.lago_api_key:
                logger.warning("Lago API not configured")
                return None

            metric_map = {
                "tokens_consumed": "tokens_consumed",
                "mcp_operations": "mcp_operation",
            }

            lago_metric = metric_map.get(metric, metric)

            params = {
                "external_customer_id": user.lago_customer_id,
                "from_date": start_date.strftime("%Y-%m-%d"),
                "to_date": end_date.strftime("%Y-%m-%d"),
                "metric_code": lago_metric,
            }

            response = requests.get(
                f"{self.lago_api_url}/customers/{user.lago_customer_id}/usage",
                params=params,
                headers=self.lago_headers,
                timeout=10,
            )

            if response.status_code == 200:
                data = response.json()
                logger.info(f"Lago timeseries response for user {user_id}: {data}")

                # Parse Lago time series response
                timeseries = []
                for usage_item in data.get("usage", []):
                    if usage_item.get("code") == lago_metric:
                        timeseries.append(
                            {
                                "date": usage_item.get("date"),
                                "quantity": usage_item.get("quantity", 0),
                                "source": "lago",
                            }
                        )

                return timeseries
            else:
                logger.warning(
                    f"Lago API responded {response.status_code}: {response.text}"
                )
                return None

        except Exception as e:
            logger.error(f"Lago timeseries fetch failed for user {user_id}: {str(e)}")
            return None

    def _get_local_timeseries(
        self, user_id: int, metric: str, start_date: datetime, end_date: datetime
    ) -> List[Dict]:
        """Get time series data from local database"""
        try:
            metric_map = {
                "tokens_consumed": EventType.TOKENS_CONSUMED,
                "mcp_operations": EventType.MCP_OPERATION,
            }

            event_type = metric_map.get(metric)
            if not event_type:
                return []

            events = (
                self.db.query(UsageEvent)
                .filter(
                    UsageEvent.user_id == user_id,
                    UsageEvent.event_type == event_type,
                    UsageEvent.created_at >= start_date,
                    UsageEvent.created_at <= end_date,
                )
                .order_by(UsageEvent.created_at)
                .all()
            )

            daily_usage = {}
            for event in events:
                date_key = event.created_at.date().isoformat()
                if date_key not in daily_usage:
                    daily_usage[date_key] = 0
                daily_usage[date_key] += event.quantity

            timeseries = []
            for date_str, quantity in sorted(daily_usage.items()):
                timeseries.append(
                    {
                        "date": date_str,
                        "quantity": float(quantity),
                        "source": "local_db",
                    }
                )

            logger.info(
                f"Local timeseries for user {user_id}, metric {metric}: {len(timeseries)} data points"
            )
            return timeseries

        except Exception as e:
            logger.error(f"Error getting local timeseries: {str(e)}")
            return []

    def _sync_lago_to_local(self, user_id: int, period: str, lago_data: Dict):
        """Sync Lago → Local (placeholder for now)"""
        logger.info(f"Synced Lago data for user {user_id} ({period})")
