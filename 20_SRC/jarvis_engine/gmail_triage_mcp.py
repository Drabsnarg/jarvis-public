"""Narrow JSON-RPC stdio boundary for injected Gmail triage transports.

Production startup deliberately requires an explicit transport and durable journal.
No token, network connection, or account is created by importing this module.
"""
import json

TOOLS = {
    "gmail_identity": {"type": "object", "properties": {}, "additionalProperties": False},
    "gmail_list_candidates": {"type": "object", "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 25}}, "additionalProperties": False},
    "gmail_get_preview": {"type": "object", "properties": {"ordered_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 25}}, "required": ["ordered_ids"], "additionalProperties": False},
    "gmail_trash_confirmed": {"type": "object", "properties": {"account": {"type": "string"}, "proposal_id": {"type": "string"}, "digest": {"type": "string"}, "ordered_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 25}}, "required": ["account", "proposal_id", "digest", "ordered_ids"], "additionalProperties": False},
    "gmail_untrash_operation": {"type": "object", "properties": {"account": {"type": "string"}, "operation_id": {"type": "string"}, "proposal_digest": {"type": "string"}}, "required": ["account", "operation_id", "proposal_digest"], "additionalProperties": False},
}


def dispatch(triage, request):
    if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
        raise ValueError("Invalid JSON-RPC request")
    method = request.get("method")
    if method == "initialize":
        return {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "jarvis-gmail-triage", "version": "0.1.0"}}
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"tools": [{"name": name, "description": "Bounded local Gmail triage operation", "inputSchema": schema} for name, schema in TOOLS.items()]}
    if method != "tools/call":
        raise ValueError("Unsupported method")
    params = request.get("params")
    if not isinstance(params, dict) or set(params) != {"name", "arguments"}:
        raise ValueError("Exact tool parameters required")
    name, args = params["name"], params["arguments"]
    if name not in TOOLS or not isinstance(args, dict):
        raise ValueError("Unknown tool")
    schema = TOOLS[name]
    if not set(schema.get("required", ())) <= set(args) or not set(args) <= set(schema["properties"]):
        raise ValueError("Tool arguments do not match the allowlist")
    if name == "gmail_identity":
        result = {"account": triage.identity()}
    elif name == "gmail_list_candidates":
        result = triage.list_candidates(args.get("limit", 25))
    elif name == "gmail_get_preview":
        result = triage.get_preview(args["ordered_ids"])
    elif name == "gmail_trash_confirmed":
        result = triage.trash_confirmed(args["account"], args["proposal_id"], args["digest"], args["ordered_ids"])
    else:
        result = triage.untrash_operation(args["account"], args["operation_id"], args["proposal_digest"])
    return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, sort_keys=True)}], "isError": False}


def serve(triage, source, target):
    """One request per bounded line; EOF closes the supplied transport and journal."""
    try:
        for line in source:
            if len(line) > 65536:
                continue
            request = None
            try:
                request = json.loads(line)
                response = dispatch(triage, request)
                if response is None:
                    continue
                output = {"jsonrpc": "2.0", "id": request.get("id"), "result": response}
            except Exception:
                output = {"jsonrpc": "2.0", "id": request.get("id") if isinstance(request, dict) else None,
                          "error": {"code": -32602, "message": "Invalid or unavailable triage request"}}
            target.write(json.dumps(output, ensure_ascii=False) + "\n")
            target.flush()
    finally:
        triage.close()
