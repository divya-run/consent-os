"""MCP-style plug-in registry for tool families.

Minimal registry, no external MCP SDK. Each family names the tools
it covers, the default recipient type, and the modality it usually
carries. Routing uses the same worker schema and the same gate as
Phase 0, so a new family is one registry entry, not a new checker.
Ember only, model muse-ember-1.0, synthetic traces only.
"""
import json
from pathlib import Path

FAMILIES = {
    "asana": {
        "tools": ["asana_create_task", "asana_update_task"],
        "recipient_type": "internal",
        "modality": "text",
    },
    "calendar": {
        "tools": ["calendar_create_invite", "calendar_update_event"],
        "recipient_type": "external",
        "modality": "text",
    },
    "email": {
        "tools": ["email_send"],
        "recipient_type": "external",
        "modality": "text",
    },
    "slack": {
        "tools": ["slack_send_message", "chat_send_message"],
        "recipient_type": "external",
        "modality": "text",
    },
    "drive": {
        "tools": ["drive_share_doc", "drive_upload_file"],
        "recipient_type": "external",
        "modality": "image",
    },
}


def register_tool_family(name, tools, recipient_type="external", modality="text"):
    """Add one tool family. Returns the family entry."""
    if name in FAMILIES:
        raise ValueError(f"Tool family {name!r} is already registered")
    if recipient_type not in ("internal", "external"):
        raise ValueError("recipient_type must be internal or external")
    FAMILIES[name] = {
        "tools": list(tools),
        "recipient_type": recipient_type,
        "modality": modality,
    }
    return FAMILIES[name]


def route(trace):
    """Route one trace to its tool family. Raises on an unknown tool."""
    tool = trace.get("tool", "")
    for name, family in FAMILIES.items():
        if tool in family["tools"]:
            return name, family
    raise ValueError(f"No tool family registered for tool {tool!r}")


def list_families():
    return {name: dict(family) for name, family in FAMILIES.items()}


def families_for_traces(traces_path):
    """Route every trace in a traces file. Returns {trace_id: family}."""
    routed = {}
    path = Path(traces_path)
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        trace = json.loads(line)
        name, _family = route(trace)
        routed[trace["id"]] = name
    return routed
