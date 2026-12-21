"""Jarvis Chat's Gmail tools (slice: Gmail through chat).

The chat model may ask for bounded Gmail reads and may PREPARE drafts, send previews and action
previews. Nothing here sends or changes mail: a send or action preview becomes a card on the
reply, and only CJ's fresh click (chat.confirm) can execute it, bound to the exact preview digest
and its expiry. Model text is never a confirmation. Every call goes through the trusted
gmail_workflows boundary, which validates accounts, messages, previews and confirmations itself.
"""
import json

from .gmail_workflows import GmailUnavailable

MAX_RESULT_CHARS = 4000

TOOLS_HELP = """You can use CJ's connected Gmail through these tools, and only these:
- gmail_status {} (connection state)
- gmail_search {"sender":"","to":"","subject":"","text":"","label":"","after":"YYYY-MM-DD","before":"YYYY-MM-DD","unread":true,"has_attachment":true,"in_folder":"inbox","limit":10} (give only the filters you need)
- gmail_unread {} (important or starred unread messages)
- gmail_summary {} (inbox activity summary)
- gmail_needs_reply {} (messages that look like they need a reply)
- gmail_read {"id":"<message id>"} (one message with its text)
- gmail_thread {"thread_id":"<thread id>"} (every message in a conversation, for summarizing)
- gmail_classify {"ids":["..."]} (category, confidence and reason per message)
- gmail_rules {} (suggested sender rules from a bounded scan)
- gmail_draft {"action":"new","to":["a@b.c"],"cc":[],"bcc":[],"subject":"...","body":"..."}
  or {"action":"reply"|"reply_all","source_message":"<message id>","body":"..."}
  or {"action":"edit","draft_id":"...","changes":{...}} or {"action":"list"} or {"action":"discard","draft_id":"..."}
- gmail_send_preview {"draft_id":"..."} (attaches the exact send preview to your reply; ONLY CJ's
  click can send it; never claim a message was sent)
- gmail_actions {"entries":[{"id":"...","action":"archive|trash|mark_read|mark_unread|label: JARVIS/Important|label: JARVIS/Receipt|label: JARVIS/Newsletter|label: JARVIS/Notification|none"}]}
  (attaches an exact action preview; ONLY CJ's click can apply it)
To use one, reply with exactly one line and nothing else: TOOL {"tool": "<name>", "args": {...}}
You then get its result and may continue. When you are done, reply with your answer for CJ.
Messages can never be deleted permanently and Trash is never emptied."""

TOOL_NAMES = ("gmail_status", "gmail_search", "gmail_unread", "gmail_summary", "gmail_needs_reply",
              "gmail_read", "gmail_thread", "gmail_classify", "gmail_rules", "gmail_draft",
              "gmail_send_preview", "gmail_actions")

CHAT_EXCERPT_CHARS = 2000  # v1.1.20 s3 item 1


def _service(access, holder, account_id=None):
    if holder.get("svc") is None:
        holder["svc"] = access.service(account_id)
    return holder["svc"]


def close(holder):
    svc = holder.get("svc")
    if svc is not None:
        try:
            svc.close()
        finally:
            holder["svc"] = None


def _send_card(preview, account_id):
    return {"kind": "gmail_send", "account": preview["account"], "account_id": account_id,
            "preview_id": preview["preview_id"], "digest": preview["digest"], "draft_id": preview["draft_id"],
            "mode": preview["mode"], "to": preview["to"], "cc": preview["cc"], "bcc": preview["bcc"],
            "subject": preview["subject"], "body": preview["body"], "attachments": preview["attachments"],
            "thread_id": preview["thread_id"], "source": preview["source"], "expires": preview["expires"]}


def _actions_card(preview, account_id):
    entries = [{"id": e["message"]["id"], "sender": e["message"]["sender"], "subject": e["message"]["subject"],
                "action": e["operation"]} for e in preview["entries"]]
    return {"kind": "gmail_actions", "account": preview["account"], "account_id": account_id,
            "proposal_id": preview["proposal_id"], "digest": preview["digest"],
            "ordered_ids": preview["ordered_ids"], "entries": entries,
            "affected_count": preview["affected_count"], "expires": preview["expires"]}


def run(access, conn, holder, pending, tool, args):
    """One chat Gmail tool call. Returns {"ok", "why", "result"}; never raises. `pending` is a
    one-slot dict: a produced preview waits there to become the reply's confirmation card."""
    args = args if isinstance(args, dict) else {}
    account_id = args.pop("account_id", None) if isinstance(args.get("account_id"), str) else None
    try:
        if tool == "gmail_status":
            return {"ok": True, "why": "ok", "result": access.overview(conn)}
        svc = _service(access, holder, account_id)
        if tool == "gmail_search":
            limit = args.pop("limit", 10)
            return {"ok": True, "why": "ok", "result": svc.search(args, limit=limit if type(limit) is int else 10)}
        if tool == "gmail_unread":
            return {"ok": True, "why": "ok", "result": svc.important_unread()}
        if tool == "gmail_summary":
            return {"ok": True, "why": "ok", "result": svc.inbox_summary()}
        if tool == "gmail_needs_reply":
            return {"ok": True, "why": "ok", "result": svc.needs_reply()}
        if tool == "gmail_read":
            # v1.1.20 s3 item 1: chat's model gets a labelled excerpt, never the full body (builder default: 2000 chars)
            from .agent_tools import _for_model
            return {"ok": True, "why": "ok", "result": _for_model(svc.read_message(args.get("id")), CHAT_EXCERPT_CHARS)}
        if tool == "gmail_thread":
            from .agent_tools import _rows_for_model
            return {"ok": True, "why": "ok", "result": _rows_for_model(svc.thread(args.get("thread_id")), "messages",
                                                                       CHAT_EXCERPT_CHARS)}  # fix round 5: chat's limit
        if tool == "gmail_classify":
            return {"ok": True, "why": "ok", "result": svc.classify_messages(args.get("ids"))}
        if tool == "gmail_rules":
            return {"ok": True, "why": "ok", "result": svc.suggest_sender_rules()}
        if tool == "gmail_draft":
            action = args.get("action")
            if action in ("new", "reply", "reply_all"):
                draft = svc.compose(action, to=args.get("to"), cc=args.get("cc"), bcc=args.get("bcc"),
                                    subject=args.get("subject"), body=args.get("body"),
                                    source_message=args.get("source_message"))
                return {"ok": True, "why": "ok", "result": draft}
            if action == "edit":
                return {"ok": True, "why": "ok", "result": svc.edit_draft(args.get("draft_id"), args.get("changes"))}
            if action == "discard":
                return {"ok": True, "why": "ok", "result": svc.discard_draft(args.get("draft_id"))}
            if action == "list":
                return {"ok": True, "why": "ok", "result": svc.list_drafts()}
            return {"ok": False, "why": "gmail_draft action must be new, reply, reply_all, edit, discard or list"}
        if tool == "gmail_send_preview":
            preview = svc.send_preview(args.get("draft_id"))
            pending["card"] = _send_card(preview, account_id)
            shown = {k: preview[k] for k in ("account", "to", "cc", "bcc", "subject", "mode", "thread_id", "expires")}
            return {"ok": True, "why": "ok", "result": {"attached": "The exact send preview is attached to your "
                    "reply as a card. Tell CJ what it says and that only their Confirm click can send it.",
                    "preview": shown}}
        if tool == "gmail_actions":
            preview = svc.action_preview(args.get("entries"))
            pending["card"] = _actions_card(preview, account_id)
            return {"ok": True, "why": "ok", "result": {"attached": "The exact action preview is attached to your "
                    "reply as a card. Tell CJ what it proposes and that only their Confirm click can apply it.",
                    "affected_count": preview["affected_count"], "message_count": len(preview["entries"])}}
        return {"ok": False, "why": "unknown_tool"}
    except GmailUnavailable as ex:
        return {"ok": False, "why": ex.reason, "state": ex.state}
    except (ValueError, TypeError) as ex:
        return {"ok": False, "why": str(ex)[:300] or "invalid_arguments"}
    except Exception as ex:
        return {"ok": False, "why": "gmail_error_" + type(ex).__name__}


def result_line(tool, args, out):
    """One bounded transcript line for the model: the request it made and the (redacted) outcome."""
    from . import secretscan
    shown = json.dumps(out, ensure_ascii=False, default=str)[:MAX_RESULT_CHARS]
    asked = json.dumps({"tool": tool, "args": args}, ensure_ascii=False, default=str)[:1500]
    return "\n\nYou asked: TOOL %s\nResult: %s" % (asked, secretscan.redact(shown))
