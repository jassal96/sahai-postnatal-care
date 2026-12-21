from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.database import ApiUsage
from app.models.schemas import UsageResponse
from app.utils.time import utcnow


class BudgetExceeded(Exception):
    def __init__(self, reason: str, usage: UsageResponse):
        super().__init__(reason)
        self.reason = reason
        self.usage = usage


def month_start(now: datetime) -> datetime:
    return datetime(now.year, now.month, 1)


def summarize_usage(db: Session) -> UsageResponse:
    settings = get_settings()
    now = utcnow()
    start = month_start(now)
    today = datetime(now.year, now.month, now.day)
    rows = db.execute(select(ApiUsage).where(ApiUsage.ts >= start)).scalars().all()
    spend = sum(r.estimated_cost_inr for r in rows if not r.blocked)
    requests_today = sum(r.requests for r in rows if r.ts >= today and not r.blocked)
    remaining = max(0.0, settings.monthly_api_budget_inr - spend)
    ratio = spend / settings.monthly_api_budget_inr if settings.monthly_api_budget_inr else 1
    circuit = ratio >= settings.budget_hard_threshold or requests_today >= settings.daily_api_request_limit
    if circuit:
        status = "circuit_open"
    elif ratio >= settings.budget_soft_threshold:
        status = "throttled"
    else:
        status = "healthy"
    return UsageResponse(
        monthly_budget_inr=settings.monthly_api_budget_inr,
        estimated_spend_inr=round(spend, 2),
        remaining_inr=round(remaining, 2),
        requests_today=int(requests_today),
        status=status,
        circuit_open=circuit,
        last_reset=start.date().isoformat(),
    )


def estimate_cost(input_tokens: int, output_tokens: int) -> float:
    s = get_settings()
    return (input_tokens / 1000.0) * s.gemini_input_cost_per_1k_inr + (
        output_tokens / 1000.0
    ) * s.gemini_output_cost_per_1k_inr


def guard_and_meter(
    db: Session,
    *,
    input_tokens: int,
    output_tokens: int,
    allow: bool,
    reason: str | None = None,
) -> UsageResponse:
    usage = summarize_usage(db)
    settings = get_settings()
    cost = estimate_cost(input_tokens, output_tokens) if allow else 0.0
    projected = usage.estimated_spend_inr + cost
    would_exceed = projected / settings.monthly_api_budget_inr >= settings.budget_hard_threshold
    daily_exceeded = usage.requests_today >= settings.daily_api_request_limit
    blocked = (not allow) or would_exceed or daily_exceeded or usage.circuit_open
    db.add(
        ApiUsage(
            ts=utcnow(),
            requests=0 if blocked else 1,
            input_tokens=input_tokens if not blocked else 0,
            output_tokens=output_tokens if not blocked else 0,
            estimated_cost_inr=0.0 if blocked else cost,
            blocked=blocked,
            reason=reason if blocked else None,
        )
    )
    db.flush()
    if blocked and allow:
        raise BudgetExceeded(reason or "API budget circuit open", summarize_usage(db))
    return summarize_usage(db)
