"""Mistral's included API and Vibe usage, read through the public billing API."""

from tokengrill.core.errors import ServiceError
from tokengrill.core.json_util import is_record, string_at
from tokengrill.core.types import ProviderInstance, ProviderSnapshot
from tokengrill.providers.base import CollectorContext, LimitsUpdate, collect_limits
from tokengrill.providers.mistral.auth import load_mistral_key
from tokengrill.providers.mistral.normalize import normalize_mistral_usage

_BILLING_URL = "https://api.mistral.ai/v1/billing"


class MistralCollector:
    async def collect(
        self, instance: ProviderInstance, snapshot: ProviderSnapshot, ctx: CollectorContext
    ) -> ProviderSnapshot:
        if not instance["liveUsageEnabled"]:
            return snapshot
        return await collect_limits(ctx, snapshot, lambda: self._fetch_limits(instance, ctx))

    async def _fetch_limits(self, instance: ProviderInstance, ctx: CollectorContext) -> LimitsUpdate:
        key = await load_mistral_key(instance)
        headers = {"Accept": "application/json", "x-api-key": key}
        try:
            budget = await ctx.http.request_json("GET", f"{_BILLING_URL}/budget", headers)
        except ServiceError as error:
            if error.params.get("status") == "403":
                raise ServiceError("permission", "mistral.usage-forbidden") from None
            raise
        windows = normalize_mistral_usage(budget)
        if not windows:
            raise ServiceError("response-shape", "net.no-usage")
        try:
            subscription = await ctx.http.request_json("GET", f"{_BILLING_URL}/subscription", headers)
        except ServiceError:
            # The plan is optional; a failed lookup must not discard a fresh budget.
            return {"windows": windows, "plan": None}
        plan = string_at(subscription, "plan_name") if is_record(subscription) else None
        return {"windows": windows, "plan": plan}
