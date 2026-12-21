"""Production Gmail OAuth helpers. Secrets stay behind an injected credential vault.

This module has no import-time network, browser, or credential-store effects. OAuth requests
are limited to Google's token endpoint and Gmail triage uses gmail.modify only.
"""
import base64
import json
import datetime
import hashlib
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

from .gmail_api_transport import SCOPE
from .gmail_triage import MessageGone
from socketserver import ThreadingMixIn

TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
MAX_TOKEN_BYTES = 16 * 1024
MAX_OPERATION_SECONDS = 45
CALLBACK_HEADER_TIMEOUT = 10


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def google_request(url, data=None, headers=None, method="GET"):
    """Build one Request for a fixed-origin Google call (the Calendar adapter imports this so it
    needs no network module of its own; every open still goes through google_urlopen)."""
    return urllib.request.Request(url, data=data, headers=headers or {}, method=method)


def google_urlopen(request, timeout=10):
    """Fixed-origin Google calls use pre-connect aborts and reject every HTTP redirect."""
    from . import channels, outbound
    opener = urllib.request.build_opener(
        _RejectRedirects(),
        channels._ResolvedHTTPSHandler(context=outbound.client_context()))
    return opener.open(request, timeout=timeout)


def _bounded_response(opener, request, timeout, limit):
    """Read a provider response under a wall-clock deadline, closing its socket on expiry."""
    from . import outbound

    def read():
        response = opener(request, timeout=timeout)
        sock = _response_socket(response)
        close = getattr(response, "close", None)
        if sock is not None:
            outbound.on_abort(lambda: outbound.shut(sock))
        elif close:
            # Fixtures/file-like adapters have no owned socket to abort.
            outbound.on_abort(close)
        try:
            return response.read(limit + 1)
        finally:
            if close:
                close()

    return outbound.bounded(read, deadline_s=timeout, dns_s=min(timeout, 5))


def _response_socket(response):
    """Find urllib's underlying socket without closing its buffered reader on the abort thread."""
    pending, seen = [response], set()
    for _ in range(12):
        if not pending:
            break
        value = pending.pop()
        if id(value) in seen:
            continue
        seen.add(id(value))
        if isinstance(value, socket.socket):
            return value
        for name in ("fp", "raw", "_sock", "sock", "_fp"):
            try:
                child = getattr(value, name, None)
            except Exception:
                child = None
            if child is not None:
                pending.append(child)
    return None


class OAuthRefused(ValueError):
    """A safe, user-displayable OAuth failure without provider response contents."""


class OAuthMessageGone(OAuthRefused, MessageGone):
    """v1.1.26 r2 (audit finding 2): Gmail answered HTTP 404 (the message no longer exists, e.g. Gmail emptied Spam
    after about 30 days). Still an OAuthRefused with the same text for every existing caller; the undo reads it as
    "gone", never as a success."""


class OAuthAuthFailed(OAuthRefused):
    """v1.1.25 item 1 (D126): Google refused the saved authorization itself (the refresh token expired or was revoked:
    HTTP 400/401 or an error answer at the token endpoint, no refresh token saved, or a Gmail API 401). Network trouble
    and server errors stay plain OAuthRefused. `fp` is the refused refresh token's fingerprint (never the token)."""

    def __init__(self, message, fp="", why=""):
        super().__init__(message)
        self.fp = fp
        self.why = why  # v1.1.26 item 1: "api_401" when the Gmail API itself refused the access token


def token_fingerprint(token):
    """16 hex characters naming a refresh token without revealing it (to remember which token Google refused)."""
    return hashlib.sha256(str(token or "").encode("utf-8")).hexdigest()[:16]


class GmailVault:
    """Credential Manager facade; backend implements read/write_application/delete_application."""
    def __init__(self, backend):
        self.backend = backend

    @staticmethod
    def _target(account_id, kind):
        import re
        if not isinstance(account_id, str) or not re.fullmatch(r"[a-f0-9]{32}", account_id):
            raise OAuthRefused("Invalid Gmail account")
        if kind not in ("client", "tokens", "calendar"):  # calendar tokens live apart from Gmail's
            raise OAuthRefused("Invalid credential type")
        return "Jarvis/gmail/%s/%s" % (account_id, kind)

    @staticmethod
    def _verifier_target(state_hash):
        import re
        if not isinstance(state_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", state_hash):
            raise OAuthRefused("Invalid Gmail authorization state")
        return "Jarvis/gmail/oauth/" + state_hash

    def put_verifier(self, state_hash, verifier):
        if not isinstance(verifier, str) or not 32 <= len(verifier) <= 128:
            raise OAuthRefused("Gmail authorization verifier is invalid")
        self.backend.write_application(self._verifier_target(state_hash), verifier.encode("ascii"))

    def take_verifier(self, state_hash):
        target = self._verifier_target(state_hash)
        raw = self.backend.read(target)
        if not raw:
            raise OAuthRefused("Gmail authorization expired. Reconnect Gmail in Settings.")
        self.backend.delete_application(target)
        try:
            return bytes(raw).decode("ascii")
        except UnicodeDecodeError:
            raise OAuthRefused("Gmail authorization verifier could not be read") from None

    def remove_verifier(self, state_hash):
        return self.backend.delete_application(self._verifier_target(state_hash))

    def put(self, account_id, tokens, kind="tokens"):
        if kind not in ("tokens", "calendar") or not isinstance(tokens, dict) or len(json.dumps(tokens)) > MAX_TOKEN_BYTES:
            raise OAuthRefused("Google token response was invalid")
        self.backend.write_application(self._target(account_id, kind), json.dumps(tokens).encode("utf-8"))
        return "credential-manager:%s:%s" % ("gmail" if kind == "tokens" else "calendar", account_id)

    def read(self, account_id, kind):
        raw = self.backend.read(self._target(account_id, kind))
        if not raw:
            return None
        if kind == "client":
            return bytes(raw).decode("utf-8")
        try:
            value = json.loads(bytes(raw).decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise OAuthRefused("Saved Gmail credentials could not be read") from None
        if not isinstance(value, dict) or len(bytes(raw)) > MAX_TOKEN_BYTES:
            raise OAuthRefused("Saved Gmail credentials could not be read")
        return value

    def remove(self, account_id, kind):
        return self.backend.delete_application(self._target(account_id, kind))

    def set_client_secret(self, account_id, secret):
        if not isinstance(secret, str) or not 1 <= len(secret) <= 2048 or "\x00" in secret:
            raise OAuthRefused("Google Desktop client secret is required")
        self.backend.write_application(self._target(account_id, "client"), secret.encode("utf-8"))


def _post_form(values, opener=google_urlopen, timeout=10):
    """POST to one fixed Google endpoint; never return or include response text in errors."""
    request = urllib.request.Request(TOKEN_URL, data=urllib.parse.urlencode(values).encode("ascii"),
                                     headers={"Content-Type": "application/x-www-form-urlencoded"}, method="POST")
    try:
        data = _bounded_response(opener, request, timeout, MAX_TOKEN_BYTES)
        if len(data) > MAX_TOKEN_BYTES:
            raise OAuthRefused("Google returned an oversized token response")
        result = json.loads(data.decode("utf-8"))
        if not isinstance(result, dict):
            raise OAuthRefused("Google returned an invalid token response")
        if "error" in result:
            raise OAuthAuthFailed("Google authorization was denied or expired")
        return result
    except OAuthRefused:
        raise
    except urllib.error.HTTPError as ex:
        if ex.code in (400, 401):  # invalid_grant / invalid_client: Google refused this authorization
            raise OAuthAuthFailed("Google authorization was denied or expired") from None
        raise OAuthRefused("Google authorization could not be completed (HTTPError)") from None
    except Exception as ex:
        # Do not surface exception strings: HTTP libraries may include request URLs or bodies.
        raise OAuthRefused("Google authorization could not be completed (%s)" % type(ex).__name__) from None


def revoke_google_token(token, opener=google_urlopen):
    if not isinstance(token, str) or not token:
        return False
    request = urllib.request.Request(REVOKE_URL, data=urllib.parse.urlencode({"token": token}).encode("ascii"),
        headers={"Content-Type": "application/x-www-form-urlencoded"}, method="POST")
    try:
        _bounded_response(opener, request, 10, 1024)
        return True
    except Exception:
        return False


def exchange_code(*, code, client_id, client_secret, redirect_uri, code_verifier, opener=google_urlopen,
                  scope=SCOPE):
    result = _post_form({"code": code, "client_id": client_id, "client_secret": client_secret,
                         "redirect_uri": redirect_uri, "code_verifier": code_verifier,
                         "grant_type": "authorization_code"}, opener=opener)
    if result.get("scope", "").split() != [scope] or not isinstance(result.get("access_token"), str):
        raise OAuthRefused("Google granted unexpected permissions")
    if not isinstance(result.get("refresh_token"), str) or not result["refresh_token"]:
        raise OAuthRefused("Google did not return offline access. Reconnect Gmail and approve access.")
    result["expires_at"] = time.time() + min(max(int(result.get("expires_in", 0)), 0), 86400)
    return result


def refreshed_token(vault, account_id, client_id, refresh=None, *, now=time.time, opener=google_urlopen,
                    generation_check=None, kind="tokens", scope=SCOPE, what="Gmail", blocked=None):
    """Return a usable access token, refreshing and persisting before expiry when needed.
    `kind`/`scope`/`what` let the Calendar connection use its own vault entry and exact scope.
    v1.1.25 item 1: `blocked(fp)` -> True means Google already refused this refresh token; it is not sent again
    (no retries that hammer Google) until CJ reconnects and a new token is saved."""
    saved = vault.read(account_id, kind)
    client_secret = vault.read(account_id, "client")
    if not saved or not client_secret:
        raise OAuthRefused("%s is not connected. Connect %s in Settings." % (what, what))
    if saved.get("scope", "").split() != [scope] or not isinstance(saved.get("access_token"), str):
        raise OAuthRefused("Saved %s permissions are invalid. Reconnect %s in Settings." % (what, what))
    if float(saved.get("expires_at", 0)) > now() + 60:
        return saved["access_token"]
    refresh_token = saved.get("refresh_token")
    if not isinstance(refresh_token, str) or not refresh_token:
        raise OAuthAuthFailed("%s authorization expired. Reconnect %s in Settings." % (what, what))
    fp = token_fingerprint(refresh_token)
    refused = ("Google refused %s's saved authorization (it expired or was revoked). Reconnect %s in Settings."
               % (what, what))
    if blocked is not None and blocked(fp):
        raise OAuthAuthFailed(refused, fp)
    try:
        result = _post_form({"client_id": client_id, "client_secret": client_secret,
                             "refresh_token": refresh_token, "grant_type": "refresh_token"}, opener=opener)
    except OAuthAuthFailed:
        raise OAuthAuthFailed(refused, fp) from None
    access = result.get("access_token")
    if not isinstance(access, str) or result.get("scope", scope).split() != [scope]:
        raise OAuthRefused("Google returned invalid refreshed permissions")
    saved.update(result)
    saved["refresh_token"] = result.get("refresh_token") or refresh_token
    saved["expires_at"] = now() + min(max(int(result.get("expires_in", 0)), 0), 86400)
    if generation_check is not None and not generation_check():
        raise OAuthRefused("%s was disconnected while its authorization refreshed" % what)
    vault.put(account_id, saved, kind=kind)
    return access


class GmailRestTransport:
    """Fixed-host Gmail REST adapter: bounded metadata, search, thread, label, draft, send,
    and Trash operations, all inside the one gmail.modify scope. Every request is bounded and
    no provider response text ever reaches an error message."""
    ROOT = "https://gmail.googleapis.com/gmail/v1/users/me"
    DETAIL_HEADERS = ["From", "To", "Cc", "Subject", "Date", "Message-ID", "References", "List-Unsubscribe"]
    SEARCH_MAX = 25
    LABEL_MAX = 200
    BODY_JSON_MAX = 512 * 1024
    BODY_TEXT_MAX = 32 * 1024

    def __init__(self, account_id, client_id, vault, opener=google_urlopen, request_timeout=10):
        self.account_id, self.client_id, self.vault, self.opener = account_id, client_id, vault, opener
        self.request_timeout = request_timeout
        self.deadline = None
        self.account_lock = None
        self.generation_check = None
        # v1.1.25 item 1: an observer (gmail_auth.Watch) told about authorization failures and the first success
        self.auth_watch = None
        self._auth_ok_told = False

    def begin_operation(self):
        self.deadline = time.monotonic() + MAX_OPERATION_SECONDS

    def check_timeout(self):
        if self.deadline is not None and self.deadline <= time.monotonic():
            raise OAuthRefused("Gmail operation exceeded its 45-second time limit")

    def _request(self, method, path, query=None, body=None, limit=128 * 1024):
        if self.account_lock is not None:
            with self.account_lock:
                return self._request_observed(method, path, query, body, limit)
        return self._request_observed(method, path, query, body, limit)

    def _request_observed(self, method, path, query=None, body=None, limit=128 * 1024):
        try:
            result = self._request_locked(method, path, query, body, limit)
        except OAuthAuthFailed as ex:
            self._tell("failed", ex)
            raise
        self._tell("worked")
        return result

    def _tell(self, what, ex=None):
        """Tell the auth observer; an observer fault never changes the Gmail outcome."""
        watch = self.auth_watch
        if watch is None or (what == "worked" and self._auth_ok_told):
            return
        try:
            if what == "worked":
                self._auth_ok_told = True
                watch.worked()
            else:
                watch.failed(ex.fp or "", "token_refused" if ex.fp else (getattr(ex, "why", "") or "authorization_refused"))
        except Exception:
            pass

    def _blocked(self, fp):
        try:
            return bool(self.auth_watch is not None and self.auth_watch.blocked(fp))
        except Exception:
            return False

    def _request_locked(self, method, path, query=None, body=None, limit=128 * 1024):
        token = refreshed_token(self.vault, self.account_id, self.client_id, opener=self.opener,
                                generation_check=self.generation_check, blocked=self._blocked)
        url = self.ROOT + path
        if query:
            # Gmail's metadataHeaders is a repeated query parameter; preserve each value.
            url += "?" + urllib.parse.urlencode(query, doseq=True)
        headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        attempts = 2 if method == "GET" else 1
        for attempt in range(attempts):
            try:
                self.check_timeout()
                timeout = self.request_timeout if self.deadline is None else min(self.request_timeout, max(0.05, self.deadline-time.monotonic()))
                raw = _bounded_response(self.opener, req, timeout, limit)
                if len(raw) > limit:
                    raise OAuthRefused("Gmail returned an oversized response")
                if not raw and method == "DELETE":
                    return {}  # draft discard answers 204 with an empty body
                result = json.loads(raw.decode("utf-8"))
                if not isinstance(result, dict):
                    raise OAuthRefused("Gmail returned an invalid response")
                return result
            except OAuthRefused:
                raise
            except Exception as ex:
                if isinstance(ex, urllib.error.HTTPError) and ex.code == 401:
                    raise OAuthAuthFailed("Gmail refused Jarvis's authorization. Reconnect Gmail in Settings.",
                                          why="api_401") from None
                if isinstance(ex, urllib.error.HTTPError) and ex.code == 404:
                    raise OAuthMessageGone("Gmail request failed (%s)" % type(ex).__name__) from None
                retryable =isinstance(ex, (TimeoutError, urllib.error.URLError)) and not isinstance(ex, urllib.error.HTTPError)
                if attempt + 1 == attempts or not retryable:
                    raise OAuthRefused("Gmail request failed (%s)" % type(ex).__name__) from None

    def identity(self):
        result = self._request("GET", "/profile")
        email_address = result.get("emailAddress")
        if not isinstance(email_address, str) or "@" not in email_address:
            raise OAuthRefused("Gmail did not return an account address")
        return email_address

    def list_recent(self, limit):
        return self.list_recent_with_progress(limit, lambda *_: None, lambda: None)

    def list_recent_with_progress(self, limit, progress, check):
        result = self._request("GET", "/messages", {"maxResults": limit,
                                "includeSpamTrash": "true", "q": "-in:trash"})
        messages = result.get("messages", [])
        if not isinstance(messages, list) or len(messages) > limit:
            raise OAuthRefused("Gmail exceeded the requested scan limit")
        ids=[m.get("id") for m in messages if isinstance(m,dict) and isinstance(m.get("id"),str)]
        rows=[]
        progress("fetching",0,len(ids))
        for index,ident in enumerate(ids,1):
            check(); rows.append(self.get(ident)); check(); progress("fetching",index,len(ids))
        return rows

    def get(self, ident):
        from .gmail_triage import _id
        result = self._request("GET", "/messages/" + urllib.parse.quote(_id(ident), safe=""),
                               {"format": "metadata", "metadataHeaders": ["From", "Subject", "List-Unsubscribe"]})
        headers = result.get("payload", {}).get("headers", [])
        by_name = {h.get("name", "").lower(): h.get("value", "") for h in headers if isinstance(h, dict)}
        try:
            received = datetime.datetime.fromtimestamp(int(result["internalDate"]) / 1000,
                                                       datetime.timezone.utc).isoformat()
        except (KeyError, TypeError, ValueError, OverflowError):
            raise OAuthRefused("Gmail message metadata was incomplete") from None
        return {"id": ident, "sender": by_name.get("from", ""), "subject": by_name.get("subject", ""),
                "received": received, "labels": result.get("labelIds", []),
                "thread_id": result.get("threadId", ident),
                "unsubscribe": by_name.get("list-unsubscribe", "")}

    def trash(self, ident):
        from .gmail_triage import _id
        result = self._request("POST", "/messages/" + urllib.parse.quote(_id(ident), safe="") + "/trash")
        if result.get("id") != ident or "TRASH" not in result.get("labelIds", []):
            raise OAuthRefused("Gmail Trash outcome was not confirmed")

    def untrash(self, ident):
        from .gmail_triage import _id
        result = self._request("POST", "/messages/" + urllib.parse.quote(_id(ident), safe="") + "/untrash")
        if result.get("id") != ident or "TRASH" in result.get("labelIds", []):
            raise OAuthRefused("Gmail Undo outcome was not confirmed")

    # ------------------------------------------------- bounded read, label, draft and send operations
    @staticmethod
    def _headers_of(result):
        headers = result.get("payload", {}).get("headers", [])
        if not isinstance(headers, list) or len(headers) > 100:
            raise OAuthRefused("Gmail returned unexpected message headers")
        return {h.get("name", "").lower(): h.get("value", "") for h in headers if isinstance(h, dict)}

    def _detail_row(self, result, ident=None):
        from .gmail_triage import _id
        got = result.get("id")
        if ident is not None and got != ident:
            raise OAuthRefused("Gmail returned a different message")
        by_name = self._headers_of(result)
        try:
            received = datetime.datetime.fromtimestamp(int(result["internalDate"]) / 1000,
                                                       datetime.timezone.utc).isoformat()
        except (KeyError, TypeError, ValueError, OverflowError):
            raise OAuthRefused("Gmail message metadata was incomplete") from None
        labels = result.get("labelIds", [])
        snippet = result.get("snippet", "")
        return {"id": _id(got), "thread_id": _id(result.get("threadId", got)),
                "sender": by_name.get("from", ""), "to": by_name.get("to", ""), "cc": by_name.get("cc", ""),
                "subject": by_name.get("subject", ""), "received": received,
                "labels": labels if isinstance(labels, list) else [],
                "snippet": snippet if isinstance(snippet, str) else "",
                "message_id_header": by_name.get("message-id", ""), "references": by_name.get("references", ""),
                "unread": "UNREAD" in (labels if isinstance(labels, list) else []),
                "unsubscribe": by_name.get("list-unsubscribe", "")}

    def search_ids(self, q, limit):
        if not isinstance(q, str) or len(q) > 1024:
            raise OAuthRefused("Gmail search query is invalid")
        limit = limit if isinstance(limit, int) and 1 <= limit <= self.SEARCH_MAX else self.SEARCH_MAX
        result = self._request("GET", "/messages", {"maxResults": limit, "q": q})
        messages = result.get("messages", [])
        if not isinstance(messages, list) or len(messages) > limit:
            raise OAuthRefused("Gmail exceeded the requested search limit")
        from .gmail_triage import _id
        ids = [_id(m.get("id")) for m in messages if isinstance(m, dict)]
        estimate = result.get("resultSizeEstimate")
        return {"ids": ids, "estimate": estimate if isinstance(estimate, int) and estimate >= 0 else len(ids)}

    def get_detail(self, ident):
        from .gmail_triage import _id
        result = self._request("GET", "/messages/" + urllib.parse.quote(_id(ident), safe=""),
                               {"format": "metadata", "metadataHeaders": self.DETAIL_HEADERS})
        return self._detail_row(result, ident)

    def get_body_text(self, ident):
        """The plain-text body, bounded. Oversized or unreadable bodies raise OAuthRefused; the
        caller may fall back to the snippet."""
        from .gmail_triage import _id
        result = self._request("GET", "/messages/" + urllib.parse.quote(_id(ident), safe=""),
                               {"format": "full"}, limit=self.BODY_JSON_MAX)
        if result.get("id") != ident:
            raise OAuthRefused("Gmail returned a different message")
        texts, pending = [], [result.get("payload")]
        for _ in range(64):
            if not pending or sum(len(t) for t in texts) >= self.BODY_TEXT_MAX:
                break
            part = pending.pop(0)
            if not isinstance(part, dict):
                continue
            mime = part.get("mimeType", "")
            data = (part.get("body") or {}).get("data")
            if mime == "text/plain" and isinstance(data, str):
                try:
                    texts.append(base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", "replace"))
                except (ValueError, TypeError):
                    pass
            parts = part.get("parts")
            if isinstance(parts, list):
                pending.extend(parts[:16])
        return "\n".join(texts)[:self.BODY_TEXT_MAX]

    def get_thread(self, ident):
        from .gmail_triage import _id
        result = self._request("GET", "/threads/" + urllib.parse.quote(_id(ident), safe=""),
                               {"format": "metadata", "metadataHeaders": self.DETAIL_HEADERS},
                               limit=self.BODY_JSON_MAX)
        if result.get("id") != ident:
            raise OAuthRefused("Gmail returned a different thread")
        messages = result.get("messages", [])
        if not isinstance(messages, list) or len(messages) > 100:
            raise OAuthRefused("Gmail returned an unexpected thread")
        return [self._detail_row(m) for m in messages[:self.SEARCH_MAX]]

    def list_labels(self):
        result = self._request("GET", "/labels")
        labels = result.get("labels", [])
        if not isinstance(labels, list) or len(labels) > self.LABEL_MAX:
            raise OAuthRefused("Gmail returned an unexpected label list")
        out = []
        for row in labels:
            if isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("name"), str):
                out.append({"id": row["id"][:128], "name": row["name"][:200], "type": str(row.get("type", ""))[:16]})
        return out

    def create_label(self, name):
        if not isinstance(name, str) or not 1 <= len(name) <= 100:
            raise OAuthRefused("Gmail label name is invalid")
        result = self._request("POST", "/labels", body={"name": name, "labelListVisibility": "labelShow",
                                                        "messageListVisibility": "show"})
        if not isinstance(result.get("id"), str):
            raise OAuthRefused("Gmail label creation was not confirmed")
        return {"id": result["id"], "name": result.get("name", name)}

    def modify(self, ident, add=(), remove=()):
        from .gmail_triage import _id
        add, remove = [str(x) for x in add][:10], [str(x) for x in remove][:10]
        if not add and not remove:
            raise OAuthRefused("Gmail label change needs at least one label")
        result = self._request("POST", "/messages/" + urllib.parse.quote(_id(ident), safe="") + "/modify",
                               body={"addLabelIds": add, "removeLabelIds": remove})
        if result.get("id") != ident:
            raise OAuthRefused("Gmail label change was not confirmed")
        labels = result.get("labelIds", [])
        return labels if isinstance(labels, list) else []

    def create_draft(self, raw_b64, thread_id=None):
        if not isinstance(raw_b64, str) or not 1 <= len(raw_b64) <= 256 * 1024:
            raise OAuthRefused("Gmail draft content is invalid")
        message = {"raw": raw_b64}
        if thread_id:
            from .gmail_triage import _id
            message["threadId"] = _id(thread_id)
        result = self._request("POST", "/drafts", body={"message": message})
        draft_id = result.get("id")
        if not isinstance(draft_id, str) or not draft_id:
            raise OAuthRefused("Gmail draft creation was not confirmed")
        inner = result.get("message") or {}
        return {"draft_id": draft_id, "message_id": inner.get("id", ""), "thread_id": inner.get("threadId", "")}

    def delete_draft(self, draft_id):
        from .gmail_triage import _id
        # A Gmail draft is not a message: deleting one discards unsent text only.
        self._request("DELETE", "/drafts/" + urllib.parse.quote(_id(draft_id), safe=""))

    def send_draft(self, draft_id):
        from .gmail_triage import _id
        result = self._request("POST", "/drafts/send", body={"id": _id(draft_id)})
        message_id = result.get("id")
        if not isinstance(message_id, str) or not message_id:
            raise OAuthRefused("Gmail send outcome was not confirmed")
        labels = result.get("labelIds", [])
        return {"message_id": message_id, "thread_id": result.get("threadId", ""),
                "labels": labels if isinstance(labels, list) else []}


class GmailConnector:
    """Bounded single-account OAuth callback and production triage composition."""
    def __init__(self, view, vault=None, opener=google_urlopen, browser=webbrowser.open):
        self.view, self.opener, self.browser = view, opener, browser
        self.vault = vault or GmailVault(__import__("jarvis_engine.keystore", fromlist=["WinCredBackend"]).WinCredBackend())
        self.connect_state = {}
        self.pending_states = {}
        self.callback_servers = []
        self.callback_threads = []
        self.callback_timers = []
        self._lock = __import__("threading").RLock()
        self._account_locks = {}
        self._recover_pending_oauth()

    def _account_lock(self, account_id):
        with self._lock:
            return self._account_locks.setdefault(account_id, __import__("threading").RLock())

    def _recover_pending_oauth(self):
        """A GUI restart has no live callback listener, so expire orphan PKCE states and secrets."""
        try:
            with self.view._store().connect() as conn:
                states = [row[0] for row in conn.execute("SELECT state_hash FROM google_connection WHERE used=0")]
                conn.execute("UPDATE google_connection SET used=1,verifier='' WHERE used=0")
        except Exception:
            return
        for state_hash in states:
            try: self.vault.remove_verifier(state_hash)
            except Exception: pass

    def _account(self, account_id):
        from . import db
        import re
        if not isinstance(account_id, str) or not re.fullmatch(r"[a-f0-9]{32}", account_id):
            raise OAuthRefused("Invalid Gmail account")
        with db.Store(self.view.home, self.view.allowed_base, self.view.resolver).connect() as conn:
            row = conn.execute("SELECT label,client_id,revision,status,token_ref FROM connected_account WHERE id=?", (account_id,)).fetchone()
        if not row:
            raise OAuthRefused("Gmail account was not found")
        return row

    def status(self, account_id):
        row = self._account(account_id)
        client = bool(row[1] and self.vault.read(account_id, "client"))
        tokens = self.vault.read(account_id, "tokens")
        connected = row[3] == "connected" and client and bool(tokens and tokens.get("refresh_token"))
        return {"status": "connected" if connected else "pending", "label": row[0], "connected": connected,
                "client_configured": client, "permissions": [SCOPE]}

    def _callback(self, account_id, client_id, redirect_uri, expected_state, expected_scope=SCOPE):
        from http.server import BaseHTTPRequestHandler, HTTPServer
        connector = self
        parsed = urllib.parse.urlsplit(redirect_uri)

        import threading
        class Callback(BaseHTTPRequestHandler):
            def handle(self):
                from . import outbound
                timer = threading.Timer(CALLBACK_HEADER_TIMEOUT, lambda: outbound.shut(self.connection))
                timer.daemon = True
                timer.start()
                try:
                    super().handle()
                finally:
                    timer.cancel()

            def log_message(self, *_args):
                return

            def do_GET(self):
                allowed_hosts = {"127.0.0.1:%d" % self.server.server_port,
                                 "localhost:%d" % self.server.server_port}
                if (self.headers.get("Host", "").lower() not in allowed_hosts or
                    self.headers.get("Origin") not in (None, "http://127.0.0.1:%d" % self.server.server_port,
                                                        "http://localhost:%d" % self.server.server_port)):
                    self.send_error(403); return
                q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query, keep_blank_values=True)
                optional_google_fields = {"scope", "authuser", "prompt", "hd", "iss"}
                if urllib.parse.urlsplit(self.path).path != "/oauth/google/callback" or set(q) - {"state", "code", "error"} - optional_google_fields:
                    self.send_error(404); return
                if q.get("iss") and q["iss"] != ["https://accounts.google.com"]:
                    self.send_error(400); return
                if (q.get("state", [None])[0] != expected_state or len(q.get("state", [])) != 1):
                    self.send_error(400); return
                if q.get("error") and len(q["error"]) == 1 and "code" not in q:
                    connector._cancel_oauth(account_id, expected_state)
                    with connector._lock:
                        connector.connect_state[account_id] = "denied"
                        connector.pending_states.pop(account_id, None)
                    body = b"Google authorization was denied. You can close this page and reconnect in Jarvis."
                    code = 200
                else:
                    try:
                        from . import accounts, actionlog
                        if len(q.get("code", [])) != 1 or "error" in q:
                            raise OAuthRefused("Invalid Google authorization callback")
                        code_value = q.get("code", [None])[0]
                        with connector.view._store().connect() as conn:
                            accounts.finish(conn, actionlog.ActionLog(conn, connector.view.tree.nodes()),
                                expected_state, code_value, "cj_gui", vault=connector.vault,
                                exchange=lambda args: exchange_code(code=args["code"], client_id=client_id,
                                    client_secret=connector.vault.read(account_id, "client"),
                                    redirect_uri=args["redirect_uri"], code_verifier=args["code_verifier"],
                                    opener=connector.opener, scope=expected_scope))
                        with connector._lock:
                            connector.connect_state[account_id] = "connected"
                            connector.pending_states.pop(account_id, None)
                        body, code = b"Gmail is connected to Jarvis. You can close this page.", 200
                    except Exception:
                        connector._cancel_oauth(account_id, expected_state)
                        with connector._lock:
                            connector.connect_state[account_id] = "failed"
                            connector.pending_states.pop(account_id, None)
                        body, code = b"Jarvis could not finish Gmail setup. Return to Jarvis Settings and try again.", 400
                self.send_response(code); self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", str(len(body)))
                self.end_headers(); self.wfile.write(body)
                self.server.timeout_timer.cancel()
                threading.Thread(target=self.server.shutdown, daemon=True).start()

        class CallbackServer(ThreadingMixIn, HTTPServer):
            daemon_threads = True
            block_on_close = False

            def __init__(self, address, handler):
                self.active_connections = set()
                self.active_lock = threading.Lock()
                self.ready = threading.Event()
                super().__init__(address, handler)

            def server_bind(self):
                from socketserver import TCPServer
                TCPServer.server_bind(self)
                self.server_name = "localhost"
                self.server_port = self.socket.getsockname()[1]

            def service_actions(self):
                self.ready.set()

            def get_request(self):
                request, address = super().get_request()
                request.settimeout(CALLBACK_HEADER_TIMEOUT)
                with self.active_lock:
                    self.active_connections.add(request)
                return request, address

            def process_request(self, request, client_address):
                with self.active_lock:
                    if request not in self.active_connections or len(self.active_connections) > 1:
                        reject = True
                    else:
                        reject = False
                if reject:
                    from . import outbound
                    outbound.shut(request)
                    self.shutdown_request(request)
                    return
                super().process_request(request, client_address)

            def close_request(self, request):
                with self.active_lock:
                    self.active_connections.discard(request)
                super().close_request(request)

        callback = CallbackServer(("127.0.0.1", parsed.port), Callback)
        def expire():
            self._cancel_oauth(account_id, expected_state)
            with self._lock:
                self.connect_state[account_id] = "timed_out"
                self.pending_states.pop(account_id, None)
            callback.shutdown()
        timer = threading.Timer(300, expire)
        timer.daemon = True
        callback.timeout_timer = timer
        self.callback_servers.append(callback)
        self.callback_timers.append(timer)
        def listen():
            try:
                callback.serve_forever(poll_interval=0.2)
            finally:
                callback.server_close()
        thread = threading.Thread(target=listen, daemon=True)
        self.callback_threads.append(thread)
        thread.start()
        if not callback.ready.wait(2):
            callback.server_close()
            raise OAuthRefused("Gmail callback listener did not start")
        timer.start()

    def close(self):
        for account_id, state in list(self.pending_states.items()):
            self._cancel_oauth(account_id, state)
        for timer in self.callback_timers:
            timer.cancel()
        for callback in self.callback_servers:
            try: callback.shutdown()
            except Exception: pass
            from . import outbound
            with callback.active_lock:
                active = list(callback.active_connections)
            for request in active:
                outbound.shut(request)
            try: callback.server_close()
            except Exception: pass
        self.callback_servers.clear()
        self.callback_timers.clear()
        for thread in self.callback_threads:
            thread.join(timeout=1)
        self.callback_threads.clear()

    def _cancel_oauth(self, account_id, state):
        state_hash = hashlib.sha256(state.encode()).hexdigest()
        try: self.vault.remove_verifier(state_hash)
        except Exception: pass
        try:
            with self.view._store().connect() as conn:
                conn.execute("UPDATE google_connection SET used=1,verifier='' WHERE state_hash=? AND account_id=?",
                             (state_hash, account_id))
        except Exception: pass

    def connect(self, account_id, reconnect=False, purpose="gmail"):
        """Start one browser consent: Gmail's (unchanged) or Calendar's own incremental consent
        (`purpose="calendar"`), through the same bounded loopback callback."""
        from . import accounts, actionlog
        row = self._account(account_id)
        if not row[1] or not self.vault.read(account_id, "client"):
            raise OAuthRefused("Add the Google Desktop client secret in Accounts & Connectors first.")
        port = __import__("socket").socket
        sock = port(); sock.bind(("127.0.0.1", 0)); chosen = sock.getsockname()[1]; sock.close()
        redirect_uri = "http://127.0.0.1:%d/oauth/google/callback" % chosen
        with self.view._store().connect() as conn:
            url = accounts.begin(conn, actionlog.ActionLog(conn, self.view.tree.nodes()), account_id,
                                 redirect_uri, "cj_gui", vault=self.vault, exchange=lambda _args: {},
                                 purpose=purpose)
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        state = query["state"][0]
        asked_scope = (query.get("scope", [SCOPE])[0].split() or [SCOPE])[0]
        with self._lock:
            self.pending_states[account_id] = state
        self._callback(account_id, self._account(account_id)[1], redirect_uri, state, expected_scope=asked_scope)
        with self._lock:
            self.connect_state[account_id] = "awaiting_browser_consent"
        try:
            opened = self.browser(url)
        except Exception:
            opened = False
        if not opened:
            with self._lock:
                self.connect_state[account_id] = "browser_error"
            self.close()
            raise OAuthRefused("Jarvis could not open a browser. Try Connect %s again." %
                               ("Calendar" if purpose == "calendar" else "Gmail"))
        return {"status": "awaiting_browser_consent", "message": "Finish Google's browser consent, then return to Jarvis."}

    def disconnect_calendar(self, account_id):
        """Remove the Calendar authorization alone; the Gmail connection is untouched."""
        with self._account_lock(account_id):
            self._account(account_id)
            saved = self.vault.read(account_id, "calendar")
            refresh = saved.get("refresh_token") if isinstance(saved, dict) else None
            revoked = revoke_google_token(refresh, self.opener) if refresh else True
            self.vault.remove(account_id, "calendar")
            with self.view._store().connect() as conn:
                conn.execute("DELETE FROM engine_state WHERE key = ?", ("calendar:connected:" + account_id,))
            return {"ok": True, "revoked": revoked,
                    "message": "Calendar disconnected and its Google authorization revoked." if revoked else
                               "Calendar disconnected on this device, but Google did not confirm authorization revocation."}

    def disconnect(self, account_id):
        with self._account_lock(account_id):
            return self._disconnect_locked(account_id)

    def _disconnect_locked(self, account_id):
        saved = self.vault.read(account_id, "tokens")
        refresh = saved.get("refresh_token") if isinstance(saved, dict) else None
        revoked = revoke_google_token(refresh, self.opener) if refresh else True
        with self.view._store().connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self.vault.remove(account_id, "tokens")
            conn.execute("UPDATE connected_account SET status='pending',token_ref=NULL,revision=revision+1 WHERE id=?", (account_id,))
            pending = [row[0] for row in conn.execute("SELECT state_hash FROM google_connection WHERE account_id=? AND used=0", (account_id,))]
            conn.execute("UPDATE google_connection SET used=1,verifier='' WHERE account_id=?", (account_id,))
            from . import availability
            email_map = json.loads(availability._get(conn, 'gmail_account_emails') or '{}')
            email_map.pop(account_id, None)
            availability._put(conn, 'gmail_account_emails', json.dumps(email_map))
            from . import control
            control._withdraw_held(conn, "account_changed")  # v1.1.42 (D169, plan audit r6 L3): same transaction
            conn.execute("COMMIT")
        for state_hash in pending:
            try: self.vault.remove_verifier(state_hash)
            except Exception: pass
        state = self.pending_states.pop(account_id, None)
        if state:
            self._cancel_oauth(account_id, state)
        return {"ok": True, "revoked": revoked,
                "message": "Gmail disconnected and Google authorization revoked." if revoked else
                           "Gmail disconnected on this device, but Google did not confirm authorization revocation."}

    def triage(self, account_id, cancel=None, progress_callback=None):
        from .gmail_triage import Triage
        from . import availability
        from .dataroot import check, ensure_dir, pin_file, check_entries, SQLITE_SIDECARS
        row = self._account(account_id)
        if row[3] != "connected":
            raise OAuthRefused("Connect Gmail in Settings before scanning messages.")
        root = check(self.view.home, self.view.allowed_base, self.view.resolver)
        data = ensure_dir(root, "data", self.view.allowed_base, self.view.resolver)
        folder = ensure_dir(data, "gmail", self.view.allowed_base, self.view.resolver)
        journal_name = account_id + ".sqlite"
        pin = pin_file(folder, journal_name, self.view.allowed_base, self.view.resolver, sidecars=SQLITE_SIDECARS)
        def journal_guard():
            pin.verify()
            check_entries(folder, [journal_name + suffix for suffix in SQLITE_SIDECARS],
                          self.view.allowed_base, self.view.resolver)
        try:
            journal_guard()
            with self.view._store().connect() as conn:
                raw = availability._get(conn, 'gmail_preferences')
                rules_raw = availability._get(conn, 'gmail_sender_rules:' + account_id)
            prefs = json.loads(raw) if raw else {'confidence_threshold': 0.9}
            sender_rules = json.loads(rules_raw) if rules_raw else {'allowlist': [], 'blocklist': [], 'never_spam': []}
            transport = GmailRestTransport(account_id, row[1], self.vault, self.opener)
            transport.account_lock = self._account_lock(account_id)
            def current_generation():
                current = self._account(account_id)
                return current[2] == row[2] and current[3] == "connected"
            transport.generation_check = current_generation
            from . import gmail_auth
            gmail_auth.attach(transport, self.view._store().connect, account_id)  # v1.1.25 item 1
            return Triage(transport, journal_path=pin.path, confidence_threshold=prefs['confidence_threshold'],
                          journal_pin=pin, journal_guard=journal_guard, sender_rules=sender_rules,
                          cancel=cancel, progress_callback=progress_callback)
        except BaseException:
            pin.close()
            raise
