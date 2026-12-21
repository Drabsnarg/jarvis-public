"""Credential-backed API keys for providers, with nonsecret labels kept in engine_state."""
import json
import re
import uuid

from . import availability, secretscan

_PROVIDER = re.compile(r"^[A-Za-z][A-Za-z0-9 ._-]{0,63}$")
_LABEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._@+-]{0,79}$")


class ProviderVault:
    def __init__(self, backend):
        self.backend = backend

    @staticmethod
    def target(ident):
        if not isinstance(ident, str) or not re.fullmatch(r"[a-f0-9]{32}", ident):
            raise ValueError("Credential identity is invalid")
        return "Jarvis/provider/" + ident


def _rows(conn):
    raw = availability._get(conn, "provider_credentials")
    value = json.loads(raw) if raw else []
    if not isinstance(value, list) or len(value) > 100:
        raise ValueError("Credential list is invalid")
    return value


def listing(conn, vault):
    result = []
    for item in _rows(conn):
        present = bool(vault.backend.read(vault.target(item["id"])))
        result.append({"id": item["id"], "provider": item["provider"], "label": item["label"],
                       "configured": present, "masked": "••••••••" if present else ""})
    return result


def save(conn, log, values, actor, vault):
    availability._cj(actor)
    if not isinstance(values, dict) or set(values) != {"id", "provider", "label", "secret"}:
        raise ValueError("Exact credential fields required")
    if not isinstance(values["provider"], str) or not _PROVIDER.fullmatch(values["provider"]):
        raise ValueError("Provider name is invalid")
    if not isinstance(values["label"], str) or not _LABEL.fullmatch(values["label"]):
        raise ValueError("Account label is invalid")
    if secretscan.find(values["provider"] + " " + values["label"]):
        raise ValueError("No API keys or tokens in provider names or account labels")
    ident = values["id"] or uuid.uuid4().hex
    if not re.fullmatch(r"[a-f0-9]{32}", ident):
        raise ValueError("Credential identity is invalid")
    if values["secret"]:
        if not isinstance(values["secret"], str) or not 1 <= len(values["secret"]) <= 2560:
            raise ValueError("Credential value is invalid")
        vault.backend.write_application(vault.target(ident), values["secret"].encode("utf-8"))
    elif not any(row["id"] == ident for row in _rows(conn)):
        raise ValueError("Enter a key or token before saving")
    rows = [row for row in _rows(conn) if row["id"] != ident]
    rows.append({"id": ident, "provider": values["provider"], "label": values["label"]})
    availability._put(conn, "provider_credentials", json.dumps(rows, sort_keys=True))
    log.write("setting", "jarvis", actor, code="provider_credential_saved", detail="metadata_only")
    return ident


def test(conn, ident, vault):
    if not re.fullmatch(r"[a-f0-9]{32}", str(ident)) or not any(row["id"] == ident for row in _rows(conn)):
        raise ValueError("Saved credential was not found")
    return bool(vault.backend.read(vault.target(ident)))


def remove(conn, log, ident, actor, vault):
    availability._cj(actor)
    if not re.fullmatch(r"[a-f0-9]{32}", str(ident)):
        raise ValueError("Credential identity is invalid")
    rows = _rows(conn)
    if not any(row["id"] == ident for row in rows):
        raise ValueError("Credential was not found")
    vault.backend.delete_application(vault.target(ident))
    availability._put(conn, "provider_credentials", json.dumps([row for row in rows if row["id"] != ident], sort_keys=True))
    log.write("setting", "jarvis", actor, code="provider_credential_removed", detail="metadata_only")
