"""Official Gmail API adapter for a pre-authorized, explicitly injected service.

No service, token, or sign-in is created at import time. The caller supplies the
official google-api-python-client Gmail v1 service and a fixed account identity.
"""
from datetime import datetime, timezone
import base64
import hashlib
import secrets
from urllib.parse import urlencode, urlsplit
from .gmail_triage import _id

SCOPE = "https://www.googleapis.com/auth/gmail.modify"
MAX_JSON = 128 * 1024


def prepare_desktop_oauth(client_id, redirect_uri):
    """Prepare an exact-scope PKCE request; caller must store state/verifier securely.

    This function only builds data. It never opens a browser or exchanges a code.
    """
    if not isinstance(client_id, str) or not client_id.endswith(".apps.googleusercontent.com") or len(client_id) > 256:
        raise ValueError("Google Desktop client ID required")
    parts = urlsplit(redirect_uri)
    if parts.scheme != "http" or parts.hostname != "127.0.0.1" or not parts.port or parts.path != "/oauth/google/callback" or parts.query or parts.fragment or parts.username:
        raise ValueError("Exact app loopback callback required")
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    query = urlencode({"client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
                       "scope": SCOPE, "state": state, "code_challenge": challenge,
                       "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent select_account"})
    return {"authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?" + query,
            "state": state, "verifier": verifier, "scope": SCOPE}


class GmailApiTransport:
    def __init__(self, service, account, cancel=None):
        if not isinstance(account, str) or "@" not in account or len(account) > 254:
            raise ValueError("Exact Google account identity required")
        self.service = service
        self.account = account.lower()
        self.cancel = cancel

    def _run(self, request):
        if self.cancel is not None and self.cancel.is_set():
            raise ValueError("Gmail request cancelled")
        # The production factory must configure a fixed per-request HTTP timeout.
        value = request.execute(num_retries=0)
        if self.cancel is not None and self.cancel.is_set():
            raise ValueError("Gmail request cancelled")
        if not isinstance(value, dict) or len(str(value)) > MAX_JSON:
            raise ValueError("Gmail response exceeded bounds")
        return value

    def identity(self):
        value = self._run(self.service.users().getProfile(userId="me"))
        if value.get("emailAddress", "").lower() != self.account:
            raise ValueError("Google account changed")
        return self.account

    def list_recent(self, limit):
        value = self._run(self.service.users().messages().list(userId="me", maxResults=limit,
                                                                 includeSpamTrash=True, q="-in:trash"))
        refs = value.get("messages", [])
        if not isinstance(refs, list) or len(refs) > limit:
            raise ValueError("Unexpected Gmail message list")
        return [self.get(_id(ref["id"])) for ref in refs]

    def get(self, ident):
        value = self._run(self.service.users().messages().get(userId="me", id=_id(ident),
                                                               format="metadata", metadataHeaders=["From", "Subject"]))
        if value.get("id") != ident:
            raise ValueError("Gmail returned a different message")
        headers = value.get("payload", {}).get("headers", [])
        if not isinstance(headers, list) or len(headers) > 100:
            raise ValueError("Unexpected Gmail headers")
        by_name = {h.get("name", "").lower(): h.get("value", "") for h in headers if isinstance(h, dict)}
        millis = value.get("internalDate")
        if not isinstance(millis, str) or not millis.isdigit():
            raise ValueError("Gmail received time unavailable")
        received = datetime.fromtimestamp(int(millis) / 1000, timezone.utc).isoformat()
        return {"id": ident, "sender": by_name.get("from", ""), "subject": by_name.get("subject", ""),
                "received": received, "labels": value.get("labelIds", [])}

    def trash(self, ident):
        value = self._run(self.service.users().messages().trash(userId="me", id=_id(ident)))
        if value.get("id") != ident or "TRASH" not in value.get("labelIds", []):
            raise ValueError("Gmail Trash outcome unconfirmed")

    def untrash(self, ident):
        value = self._run(self.service.users().messages().untrash(userId="me", id=_id(ident)))
        if value.get("id") != ident or "TRASH" in value.get("labelIds", []):
            raise ValueError("Gmail untrash outcome unconfirmed")

    def modify(self, ident, add=(), remove=()):
        add, remove = [str(x) for x in add][:10], [str(x) for x in remove][:10]
        if not add and not remove:
            raise ValueError("Gmail label change needs at least one label")
        value = self._run(self.service.users().messages().modify(
            userId="me", id=_id(ident), body={"addLabelIds": add, "removeLabelIds": remove}))
        if value.get("id") != ident:
            raise ValueError("Gmail label change unconfirmed")
        labels = value.get("labelIds", [])
        return labels if isinstance(labels, list) else []

    def list_labels(self):
        value = self._run(self.service.users().labels().list(userId="me"))
        labels = value.get("labels", [])
        if not isinstance(labels, list) or len(labels) > 200:
            raise ValueError("Unexpected Gmail label list")
        return [{"id": row["id"][:128], "name": row["name"][:200], "type": str(row.get("type", ""))[:16]}
                for row in labels if isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("name"), str)]

    def create_label(self, name):
        if not isinstance(name, str) or not 1 <= len(name) <= 100:
            raise ValueError("Gmail label name is invalid")
        value = self._run(self.service.users().labels().create(
            userId="me", body={"name": name, "labelListVisibility": "labelShow", "messageListVisibility": "show"}))
        if not isinstance(value.get("id"), str):
            raise ValueError("Gmail label creation unconfirmed")
        return {"id": value["id"], "name": value.get("name", name)}


def build_official_service(credentials, timeout_seconds=10):
    """Disabled until an authorized caller supplies credentials with exact modify scope.

    This is the only network-capable factory. Its fixed host and API name come
    from the pinned official client. OAuth sign-in is deliberately elsewhere.
    """
    if timeout_seconds != 10 or set(getattr(credentials, "scopes", ()) or ()) != {SCOPE}:
        raise ValueError("Exact Gmail modify scope and timeout required")
    import httplib2
    import google_auth_httplib2
    from googleapiclient.discovery import build
    http = google_auth_httplib2.AuthorizedHttp(credentials, http=httplib2.Http(timeout=10))
    return build("gmail", "v1", http=http, cache_discovery=False)
