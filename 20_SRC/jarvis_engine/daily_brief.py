"""Deterministic, local-only presentation of the dashboard's read-only Situation facts."""

def chat_text(data):
    """Bound chat output; no model or external provider receives these facts."""
    if not data.get("connected"):
        return "Daily Operations Brief unavailable: local JARVIS data is offline. No action was taken."
    lines = ["Daily Operations Brief · fetched " + str(data.get("generated_at") or "time unavailable")]
    gmail = data.get("gmail_brief") or {}
    lines.append("Gmail: " + str(gmail.get("state") or "unavailable") + " · fetched " + str(gmail.get("fetched_at") or "unknown"))
    for key, title in (("important_unread", "Important unread facts"), ("needs_reply", "Possible replies (suggestions)")):
        rows = (gmail.get(key) or [])[:10]
        lines.append(title + ": " + str(len(rows)))
        for row in rows:
            lines.append("- " + str(row.get("subject") or "(no subject)")[:120] + " · " +
                         str(row.get("account") or "Gmail") + " · " + str(row.get("received") or "date unavailable"))
    cal = data.get("calendar") or {}
    events = (cal.get("items") or [])[:10]
    lines.append("Today's Calendar: " + str(cal.get("state") or "unavailable") + " · " + str(len(events)) + " events")
    for event in events:
        lines.append("- " + str(event.get("title") or "Event")[:120] + " · " + str(event.get("start") or "time unavailable"))
    for key, title, field in (("unfinished", "Open tasks", "title"), ("commitments", "Commitments and waiting items", "text"),
                              ("important_notifications", "Important alerts", "title")):
        rows = (data.get(key) or [])[:8]
        lines.append(title + ": " + str(len(rows)))
        for row in rows:
            lines.append("- " + str(row.get(field) or "Item")[:120])
    waiting = data.get("waiting") or {}
    lines.append("Waiting: " + str(waiting.get("waiting_count", 0)) + " on others; " + str(waiting.get("review", 0)) + " for review")
    health = data.get("sources") or {}
    lines.append("Source states: " + ", ".join(str(k) + "=" + str(v) for k, v in list(health.items())[:12]))
    suggestions = (data.get("suggestions") or [])[:5]
    lines.append("Suggested next actions (review only): " + str(len(suggestions)))
    for item in suggestions:
        lines.append("- " + str(item.get("title") or "Review source")[:120])
    research = data.get("research") or {}
    lines.append("Research Desk: " + {"ready": "Search available", "setup_required": "Search needs setup"}.get(research.get("state"), "Unavailable") +
                 (" · latest saved question: " + str(research["latest_report"])[:120] if research.get("latest_report") else ""))
    lines.append("Research is suggested only; no public search starts from this brief.")
    lines.append("Read only. Open The Situation to navigate sources; later changes require their own preview and confirmation.")
    return "\n".join(lines)[:6000]
