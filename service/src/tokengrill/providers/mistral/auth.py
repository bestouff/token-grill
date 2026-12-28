"""Mistral API keys stored by Vibe or OpenCode, read without changing either app."""

import re

from tokengrill.core.errors import ServiceError
from tokengrill.core.paths import provider_paths
from tokengrill.core.types import ProviderInstance
from tokengrill.providers.credentials import read_credential_text
from tokengrill.providers.keyring import GENERIC_SCHEMA, lookup_secret
from tokengrill.providers.opencode.auth_file import read_open_code_entries

_ASSIGNMENT = re.compile(r"^[ \t]*(?:export[ \t]+)?MISTRAL_API_KEY[ \t]*=[ \t]*(.*)$")
_VALUE = re.compile(r"""(?:'([^']*)'|"([^"]*)"|([^\s#'"]*))[ \t]*(?:\#.*)?""")
KEYRING_UNAVAILABLE = "mistral.keyring-unavailable"


def vibe_api_key(text: str) -> str | None:
    """Vibe writes a literal dotenv assignment; never evaluate shell code or expand variables."""
    key = None
    for line in text.splitlines():
        assignment = _ASSIGNMENT.fullmatch(line)
        if assignment is None:
            continue
        value = _VALUE.fullmatch(assignment[1])
        key = next((part for part in value.groups() if part is not None), None) if value else None
    if not key or any(char.isspace() or ord(char) < 32 or ord(char) > 126 or char in "$\\" for char in key):
        return None
    return key


async def load_mistral_key(instance: ProviderInstance) -> str:
    if instance["app"] == "opencode":
        entry = (await read_open_code_entries()).get("mistral")
        if entry is None or entry["type"] != "api":
            raise ServiceError("auth-missing", "mistral.opencode-key-missing")
        return entry["key"]
    try:
        key = vibe_api_key(await read_credential_text(provider_paths(instance)["authFile"]))
    except ServiceError as error:
        if error.code != "auth-missing":
            raise
        key = None
    if key:
        return key
    # Vibe's API-key item is shared across homes; each home's .env takes precedence.
    key = await lookup_secret(
        GENERIC_SCHEMA, {"service": "ai.mistral.vibe", "username": "MISTRAL_API_KEY"}, KEYRING_UNAVAILABLE
    )
    if not key:
        raise ServiceError("auth-missing", "mistral.key-missing")
    return key
