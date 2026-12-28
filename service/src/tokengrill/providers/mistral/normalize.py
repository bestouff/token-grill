"""The billing API reports separate API and Vibe allowances, in percent from 0 to 100."""

from typing import Any

from tokengrill.core.json_util import clamp_fraction, is_record, record_at, string_at, to_epoch_ms, to_number
from tokengrill.core.limits import MAX_LISTED
from tokengrill.core.types import CanonicalQuotaWindow, UsageWindow
from tokengrill.providers.windows import month_before, named_length, window_seconds

_PERIODS: dict[str, tuple[CanonicalQuotaWindow, str]] = {
    "5h": ("five-hour", "Five-hour"),
    "week": ("weekly", "Weekly"),
    "month": ("monthly", "Monthly"),
}


def _included(budget: dict[str, Any]) -> bool:
    included = budget.get("included")
    if isinstance(included, bool):
        return included
    amount = to_number(budget.get("initial_budget"))
    return amount is not None and amount > 0


def _window(pool: str, name: str, percent: object, reset: object) -> UsageWindow | None:
    ratio = to_number(percent)
    if ratio is None or name not in _PERIODS:
        return None
    canonical, period = _PERIODS[name]
    reset_at = to_epoch_ms(reset)
    seconds = window_seconds(month_before(reset_at)) if name == "month" else named_length(canonical)
    label = "Vibe Code" if pool == "vibe" else "API"
    return {
        "id": f"mistral-{pool}-{name}",
        "canonicalWindow": canonical if pool == "vibe" else "other",
        "label": f"{label} - {period}",
        "used": None,
        "limit": None,
        "percent": clamp_fraction(ratio / 100),
        "resetAt": int(reset_at) if reset_at is not None else None,
        "durationSeconds": seconds,
        "unit": None,
        "pace": None,
    }


def normalize_mistral_usage(payload: object) -> list[UsageWindow]:
    if not is_record(payload):
        return []
    windows: list[UsageWindow] = []
    for pool in ("vibe", "api"):
        budget = record_at(payload, f"{pool}_budget")
        if budget is None or not _included(budget):
            continue
        periods: dict[str, UsageWindow] = {}
        reported = budget.get("windows")
        for item in (reported if isinstance(reported, list) else [])[:MAX_LISTED]:
            if not is_record(item) or item.get("included") is False:
                continue
            name = string_at(item, "name") or ""
            window = _window(pool, name, item.get("usage_percentage"), item.get("resets_at"))
            if window is not None and name not in periods:
                periods[name] = window
        # Older billing responses give the monthly allowance directly, without a windows list.
        if "month" not in periods:
            monthly = _window(pool, "month", budget.get("usage_percentage"), budget.get("reset_at"))
            if monthly is not None:
                periods["month"] = monthly
        windows.extend(periods[name] for name in _PERIODS if name in periods)
    return windows
