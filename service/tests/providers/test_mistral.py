import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest

from tokengrill.core.config import new_provider, normalize_provider
from tokengrill.core.errors import ServiceError
from tokengrill.core.paths import provider_paths
from tokengrill.core.topbar import limit_key, shown_limits
from tokengrill.core.types import AccountApp, ProviderSnapshot, empty_snapshot
from tokengrill.net.http import USER_AGENT, HttpClient
from tokengrill.providers.base import CollectorContext
from tokengrill.providers.credential_state import credential_state
from tokengrill.providers.discovery import find_all_candidates, find_candidates
from tokengrill.providers.mistral.auth import load_mistral_key, vibe_api_key
from tokengrill.providers.mistral.collector import MistralCollector
from tokengrill.providers.mistral.normalize import normalize_mistral_usage
from tokengrill.providers.registry import create_collectors
from tokengrill.storage.aggregate import AggregateStore
from tokengrill.storage.balances import BalanceStore
from tokengrill.storage.checkpoints import CheckpointStore

MONTH_RESET = "2027-01-01T00:00:00Z"
WEEK_RESET = "2026-12-28T00:00:00Z"


def budget() -> dict[str, object]:
    # Field names verified against billing/budget; amounts and dates are synthetic.
    return {
        "vibe_budget": {
            "included": True,
            "initial_budget": 100,
            "usage_percentage": 25.0,
            "reset_at": MONTH_RESET,
            "windows": [
                {"name": "month", "usage_percentage": 25.0, "resets_at": MONTH_RESET, "included": True},
                {"name": "week", "usage_percentage": 60.0, "resets_at": WEEK_RESET, "included": True},
            ],
        },
        "api_budget": {
            "included": True,
            "initial_budget": 50,
            "usage_percentage": 10.0,
            "reset_at": MONTH_RESET,
            "windows": [{"name": "month", "usage_percentage": 10.0, "resets_at": MONTH_RESET, "included": True}],
        },
        "usage_percentage": 10.0,
        "reset_at": MONTH_RESET,
    }


@pytest.mark.parametrize(
    "text, expected",
    [
        ("MISTRAL_API_KEY=sample-key", "sample-key"),
        ("MISTRAL_API_KEY='sample-key'\n", "sample-key"),
        (' export MISTRAL_API_KEY = "sample-key" # saved by Vibe\r\n', "sample-key"),
        ("OTHER_KEY=other\nMISTRAL_API_KEY=first\nMISTRAL_API_KEY=second", "second"),
        ("# MISTRAL_API_KEY=commented", None),
        ("OTHER_KEY=sample-key", None),
        ("MISTRAL_API_KEY=''", None),
        ("MISTRAL_API_KEY=first\nMISTRAL_API_KEY=", None),
        ("MISTRAL_API_KEY='unterminated", None),
        ("MISTRAL_API_KEY='two words'", None),
        ("MISTRAL_API_KEY=${OTHER_KEY}", None),
        ("MISTRAL_API_KEY=$(command)", None),
    ],
)
def test_vibe_reads_only_literal_key_assignments(text: str, expected: str | None) -> None:
    assert vibe_api_key(text) == expected


async def test_each_account_reads_its_own_file_and_rereads_replaced_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MISTRAL_API_KEY", "environment-key")
    instance = new_provider("mistral", "vibe", str(tmp_path))
    assert normalize_provider(instance) == [instance]
    assert provider_paths(instance) == {"authFile": str(tmp_path / ".env"), "historyDirectories": []}
    assert await credential_state(instance) == "login-required"
    path = tmp_path / ".env"
    path.write_text("MISTRAL_API_KEY='first'")
    stamp = path.stat().st_mtime_ns
    assert await load_mistral_key(instance) == "first"
    assert await credential_state(instance) == "authenticated"
    assert path.stat().st_mtime_ns == stamp
    path.write_text('MISTRAL_API_KEY="second"')
    assert await load_mistral_key(instance) == "second"
    other = tmp_path / "other.env"
    other.write_text("MISTRAL_API_KEY=other-account")
    instance["authFileOverride"] = str(other)
    assert await load_mistral_key(instance) == "other-account"
    other.write_text("OTHER_KEY=unrelated")
    with pytest.raises(ServiceError) as error:
        await load_mistral_key(instance)
    assert error.value.message_id == "mistral.key-missing"


async def test_vibe_follows_a_key_moved_from_dotenv_to_keyring(tmp_path: Path, mistral_keyring: AsyncMock) -> None:
    mistral_keyring.return_value = "keyring-key"
    instance = new_provider("mistral", "vibe", str(tmp_path))
    path = tmp_path / ".env"
    path.write_text("MISTRAL_API_KEY=file-key")
    assert await load_mistral_key(instance) == "file-key"
    mistral_keyring.assert_not_awaited()
    path.write_text("OTHER_SETTING=kept")
    assert await load_mistral_key(instance) == "keyring-key"
    mistral_keyring.assert_awaited_once_with(
        "org.freedesktop.Secret.Generic",
        {"service": "ai.mistral.vibe", "username": "MISTRAL_API_KEY"},
        "mistral.keyring-unavailable",
    )
    assert path.read_text() == "OTHER_SETTING=kept"
    path.unlink()
    assert await load_mistral_key(instance) == "keyring-key"
    assert await credential_state(instance) == "authenticated"
    mistral_keyring.return_value = "replacement-key"
    assert await load_mistral_key(instance) == "replacement-key"
    assert not path.exists()


async def test_unavailable_vibe_keyring_is_not_a_missing_sign_in(tmp_path: Path, mistral_keyring: AsyncMock) -> None:
    mistral_keyring.side_effect = ServiceError("dependency", "mistral.keyring-unavailable")
    instance = new_provider("mistral", "vibe", str(tmp_path))
    with pytest.raises(ServiceError) as error:
        await load_mistral_key(instance)
    assert error.value.message_id == "mistral.keyring-unavailable"
    assert await credential_state(instance) == "keyring-unavailable"


async def test_unreadable_vibe_file_does_not_silently_switch_to_another_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mistral_keyring: AsyncMock
) -> None:
    read = AsyncMock(side_effect=ServiceError("permission", "config.not-allowed", path="test.env"))
    monkeypatch.setattr("tokengrill.providers.mistral.auth.read_credential_text", read)
    with pytest.raises(ServiceError) as error:
        await load_mistral_key(new_provider("mistral", "vibe", str(tmp_path)))
    assert error.value.code == "permission"
    mistral_keyring.assert_not_awaited()


async def test_opencode_mistral_keys_are_discovered_and_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    auth = tmp_path / "opencode" / "auth.json"
    auth.parent.mkdir()
    auth.write_text(json.dumps({"mistral": {"type": "api", "key": "open-code-key"}}))
    instance = new_provider("mistral", "opencode", str(auth.parent))
    assert await load_mistral_key(instance) == "open-code-key"
    found = await find_candidates("opencode", [])
    assert [(item["kind"], item["status"]) for item in found] == [("mistral", "ready")]
    assert (await find_candidates("opencode", [instance]))[0]["status"] == "already-added"
    auth.write_text(json.dumps({"mistral": {"type": "oauth", "access": "not-an-api-key"}}))
    assert (await find_candidates("opencode", []))[0]["status"] == "nothing-to-track"
    with pytest.raises(ServiceError) as error:
        await load_mistral_key(instance)
    assert error.value.message_id == "mistral.opencode-key-missing"


async def test_vibe_discovery_checks_default_and_explicit_homes_without_leaking_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("VIBE_HOME", str(tmp_path / "work"))

    async def no_copilot() -> str:
        raise ServiceError("auth-missing", "copilot.cli-missing")

    monkeypatch.setattr("tokengrill.providers.discovery.copilot_cli_token", no_copilot)
    for folder in (".vibe", "work"):
        home = tmp_path / folder
        home.mkdir()
        (home / ".env").write_text("MISTRAL_API_KEY=private-key")
    configured = [new_provider("mistral", "vibe", "~/.vibe")]
    before = {path: path.stat().st_mtime_ns for path in tmp_path.rglob("*")}
    candidates = await find_candidates("vibe", configured)
    assert [(item["accountHome"], item["status"]) for item in candidates] == [
        (str(tmp_path / "work"), "ready"),
        (str(tmp_path / ".vibe"), "already-added"),
    ]
    assert "private-key" not in json.dumps(candidates)
    assert len([item for item in await find_all_candidates(configured) if item["app"] == "vibe"]) == 2
    assert {path: path.stat().st_mtime_ns for path in tmp_path.rglob("*")} == before
    monkeypatch.setenv("VIBE_HOME", "~/.vibe")
    assert len(await find_candidates("vibe", [])) == 1
    (tmp_path / ".vibe/.env").write_text("OTHER_KEY=unrelated")
    assert await find_candidates("vibe", []) == []


def test_live_shape_keeps_vibe_and_api_limits_separate_with_reported_periods() -> None:
    windows = normalize_mistral_usage(budget())
    assert [(w["id"], w["canonicalWindow"], w["percent"], w["durationSeconds"]) for w in windows] == [
        ("mistral-vibe-week", "weekly", 0.6, 7 * 86400),
        ("mistral-vibe-month", "monthly", 0.25, 31 * 86400),
        ("mistral-api-month", "other", 0.1, 31 * 86400),
    ]
    assert windows[0]["resetAt"] == int(datetime.fromisoformat(WEEK_RESET).timestamp() * 1000)
    assert windows[1]["resetAt"] == int(datetime.fromisoformat(MONTH_RESET).timestamp() * 1000)
    assert all(w["used"] is None and w["limit"] is None and w["unit"] is None for w in windows)
    assert [limit_key(w) for w in windows] == ["weekly", "monthly", "mistral-api-month"]
    instance = new_provider("mistral", "vibe", "~/.vibe")
    assert shown_limits(instance, windows) == [windows[0]]


@pytest.mark.parametrize("reset", [None, "2026-12-28T15:00:00Z"])
def test_five_hour_window_has_its_own_selection_and_reported_duration(reset: str | None) -> None:
    # The billing API documents 5h alongside week; these values are synthetic.
    payload = {
        "vibe_budget": {
            "included": True,
            "usage_percentage": 25,
            "reset_at": MONTH_RESET,
            "windows": [
                {"name": "week", "usage_percentage": 60, "resets_at": WEEK_RESET},
                {"name": "5h", "usage_percentage": 80, "resets_at": reset},
            ],
        }
    }
    windows = normalize_mistral_usage(payload)
    assert [(w["id"], w["canonicalWindow"], w["durationSeconds"]) for w in windows] == [
        ("mistral-vibe-5h", "five-hour", 5 * 3600),
        ("mistral-vibe-week", "weekly", 7 * 86400),
        ("mistral-vibe-month", "monthly", 31 * 86400),
    ]
    assert windows[0]["percent"] == 0.8
    assert windows[0]["resetAt"] == (int(datetime.fromisoformat(reset).timestamp() * 1000) if reset else None)
    assert [limit_key(w) for w in windows] == ["five-hour", "weekly", "monthly"]
    instance = new_provider("mistral", "vibe", "~/.vibe")
    assert shown_limits(instance, windows) == [windows[0]]


def test_legacy_monthly_budget_and_included_without_deprecated_amount() -> None:
    legacy = {"usage_percentage": 35, "initial_budget": 100, "reset_at": "2028-03-01T00:00:00Z"}
    windows = normalize_mistral_usage({"vibe_budget": legacy})
    assert windows[0]["percent"] == 0.35
    assert windows[0]["durationSeconds"] == 29 * 86400
    current = {"included": True, "usage_percentage": 0, "reset_at": None}
    windows = normalize_mistral_usage({"vibe_budget": current})
    assert windows[0]["percent"] == 0
    assert windows[0]["resetAt"] is None
    assert windows[0]["durationSeconds"] is None


@pytest.mark.parametrize("value", [None, {}, [], {"vibe_budget": None}, {"usage_percentage": 25}])
def test_missing_budgets_are_not_zero_usage(value: object) -> None:
    assert normalize_mistral_usage(value) == []


@pytest.mark.parametrize("percentage", [None, True, "bad", float("inf"), float("nan")])
def test_bad_percentages_are_not_zero_usage(percentage: object) -> None:
    assert normalize_mistral_usage({"vibe_budget": {"included": True, "usage_percentage": percentage}}) == []


@pytest.mark.parametrize("percentage, expected", [(-10, 0), (150, 1), ("0.5", 0.005)])
def test_percentages_are_scaled_once_and_clamped(percentage: object, expected: float) -> None:
    windows = normalize_mistral_usage({"vibe_budget": {"included": True, "usage_percentage": percentage}})
    assert windows[0]["percent"] == expected


def test_a_malformed_week_does_not_hide_the_month_and_duplicates_are_not_counted() -> None:
    detail = {
        "included": True,
        "usage_percentage": 25,
        "reset_at": MONTH_RESET,
        "windows": [
            None,
            {"name": "week", "usage_percentage": "bad"},
            {"name": "week", "usage_percentage": 60, "resets_at": None},
            {"name": "week", "usage_percentage": 70},
            {"name": "unknown", "usage_percentage": 50},
        ],
    }
    windows = normalize_mistral_usage({"vibe_budget": detail})
    assert [w["percent"] for w in windows] == [0.6, 0.25]
    assert windows[0]["resetAt"] is None
    assert windows[0]["durationSeconds"] == 7 * 86400
    assert normalize_mistral_usage({"vibe_budget": {**detail, "included": False, "initial_budget": 100}}) == []
    assert normalize_mistral_usage({"vibe_budget": {"initial_budget": 0, "usage_percentage": 0}}) == []


async def collect(
    home: Path,
    tmp_path: Path,
    transport: httpx.MockTransport | None,
    start: ProviderSnapshot | None = None,
    live: bool = True,
    app: AccountApp = "vibe",
) -> ProviderSnapshot:
    instance = new_provider("mistral", app, str(home))
    instance["liveUsageEnabled"] = live
    async with HttpClient(transport=transport) as http:
        ctx = CollectorContext(
            http=http,
            pricing={},
            aggregates=AggregateStore(tmp_path / "agg.json"),
            checkpoints=CheckpointStore(tmp_path / "cp.json"),
            balances=BalanceStore(tmp_path / "balances.json"),
        )
        return await MistralCollector().collect(instance, start or empty_snapshot(instance["id"]), ctx)


@pytest.mark.parametrize("app", ["vibe", "opencode"])
async def test_collection_uses_only_billing_routes_and_x_api_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, app: AccountApp, mistral_keyring: AsyncMock
) -> None:
    assert isinstance(create_collectors()["mistral"], MistralCollector)
    (tmp_path / ".env").write_text("MISTRAL_API_KEY=vibe-key")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    auth = tmp_path / "opencode" / "auth.json"
    auth.parent.mkdir()
    auth.write_text(json.dumps({"mistral": {"type": "api", "key": "opencode-key"}}))
    paths: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.host == "api.mistral.ai"
        assert request.headers["x-api-key"] == f"{app}-key"
        assert request.headers["user-agent"] == USER_AGENT
        assert "authorization" not in request.headers
        paths.append(request.url.path)
        if request.url.path == "/v1/billing/budget":
            return httpx.Response(200, json=budget())
        assert request.url.path == "/v1/billing/subscription"
        return httpx.Response(200, json={"plan_name": "Test plan"})

    snapshot = await collect(tmp_path, tmp_path, httpx.MockTransport(respond), app=app)
    assert snapshot["state"] == "ready"
    assert snapshot["plan"] == "Test plan"
    assert len(snapshot["windows"]) == 3
    assert paths == ["/v1/billing/budget", "/v1/billing/subscription"]
    assert f"{app}-key" not in json.dumps(snapshot)
    mistral_keyring.assert_not_awaited()


@pytest.mark.parametrize("status", [401, 403, 429, 500, 503, 200, "timeout", "network"])
@pytest.mark.parametrize("previous", [False, True])
async def test_subscription_failure_keeps_fresh_limits(tmp_path: Path, status: int | str, previous: bool) -> None:
    (tmp_path / ".env").write_text("MISTRAL_API_KEY=sample-key")
    start = empty_snapshot("saved-account")
    if previous:
        start.update(state="stale", lastUpdated=123, quotaFetchedAt=123, plan="Old plan")
        start["errorInfo"] = ServiceError("http", "net.http-status-short", status="503").info()

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/billing/budget":
            return httpx.Response(200, json=budget())
        if status == "timeout":
            raise httpx.ReadTimeout("subscription timeout", request=request)
        if status == "network":
            raise httpx.ConnectError("subscription unavailable", request=request)
        assert isinstance(status, int)
        # A malformed response is optional too, not only an HTTP failure.
        return httpx.Response(status, content=b"not JSON")

    snapshot = await collect(tmp_path, tmp_path, httpx.MockTransport(respond), start)
    assert snapshot["state"] == "ready"
    assert snapshot["windows"] == normalize_mistral_usage(budget())
    assert snapshot["plan"] is None
    assert snapshot["errorInfo"] is None
    assert snapshot["quotaFetchedAt"] > 123
    assert snapshot["lastUpdated"] > 123


@pytest.mark.parametrize("error", [asyncio.CancelledError(), RuntimeError("bug")])
async def test_optional_plan_does_not_swallow_cancellation_or_bugs(tmp_path: Path, error: BaseException) -> None:
    (tmp_path / ".env").write_text("MISTRAL_API_KEY=sample-key")

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/billing/budget":
            return httpx.Response(200, json=budget())
        raise error

    with pytest.raises(type(error)):
        await collect(tmp_path, tmp_path, httpx.MockTransport(respond))


@pytest.mark.parametrize(
    "status, code", [(401, "auth-invalid"), (403, "permission"), (429, "rate-limited"), (500, "http")]
)
async def test_failed_collection_keeps_the_last_reading_stale(tmp_path: Path, status: int, code: str) -> None:
    (tmp_path / ".env").write_text("MISTRAL_API_KEY=sample-key")
    start = empty_snapshot("saved-account")
    start.update(state="ready", lastUpdated=123, windows=normalize_mistral_usage(budget()))
    transport = httpx.MockTransport(lambda request: httpx.Response(status, json={}))
    snapshot = await collect(tmp_path, tmp_path, transport, start)
    assert snapshot["state"] == "stale"
    assert snapshot["lastUpdated"] == 123
    assert snapshot["windows"] == start["windows"]
    assert snapshot["errorInfo"]["code"] == code
    if status == 403:
        assert snapshot["errorInfo"]["messageId"] == "mistral.usage-forbidden"


async def test_no_usage_is_reported_as_an_error(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("MISTRAL_API_KEY=sample-key")
    snapshot = await collect(tmp_path, tmp_path, httpx.MockTransport(lambda request: httpx.Response(200, json={})))
    assert snapshot["state"] == "error"
    assert snapshot["errorInfo"]["messageId"] == "net.no-usage"


async def test_live_usage_off_does_not_read_credentials_or_request_the_network(tmp_path: Path) -> None:
    start = empty_snapshot("saved-account")
    transport = httpx.MockTransport(lambda request: pytest.fail("No network expected"))
    assert await collect(tmp_path, tmp_path, transport, start, live=False) == start


@pytest.mark.integration
async def test_live_mistral_usage(tmp_path: Path) -> None:
    home = os.environ.get("TOKENGRILL_LIVE_VIBE_HOME")
    if not home:
        pytest.skip("set TOKENGRILL_LIVE_VIBE_HOME to test a real Vibe API key")
    credential_file = Path(home) / ".env"
    before = credential_file.stat().st_mtime_ns if credential_file.exists() else None
    snapshot = await collect(Path(home), tmp_path, None)
    assert snapshot["state"] == "ready", "Live Mistral collection failed"
    assert len(snapshot["windows"]) > 0, "No Mistral allowances returned"
    after = credential_file.stat().st_mtime_ns if credential_file.exists() else None
    assert after == before
