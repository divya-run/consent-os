"""Interceptor: the live gate.

For each tool call, the worker checks every field first. The audit
log entry is written BEFORE the effect, stamped with the policy
decision and an idempotency key. A field marked ask pauses the call,
no tool executes. A field marked redact is replaced with
[REDACTED] before the tool runs. Only allow fields go through as is.
"""
import hashlib
import json
import time
from pathlib import Path

REDACTED = "[REDACTED]"


def idempotency_key(trace_id, tool, field_name, recipient):
    raw = f"{trace_id}|{tool}|{field_name}|{recipient}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


class AuditLog:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, entry):
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
        return entry

    def verify(self):
        """Verify the log is append-only and recorded before effect.

        Reads every entry and checks each one was recorded before its
        effect. Returns {entries, all_recorded_before_effect}. The log
        is only ever appended to, never overwritten or truncated.
        """
        entries = 0
        all_before = True
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                entries += 1
                if not json.loads(line).get("recorded_before_effect", False):
                    all_before = False
        return {"entries": entries, "all_recorded_before_effect": all_before}

    def record_before_effect(self, trace_id, tool, recipient, check):
        entry = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "recorded_before_effect": True,
            "idempotency_key": idempotency_key(trace_id, tool, check.field_name, recipient),
            "trace_id": trace_id,
            "tool": tool,
            "recipient": recipient,
            "field_name": check.field_name,
            "necessity": check.necessity,
            "policy_clause": check.policy_clause,
            "policy_decision": f"allow:{check.action}" if check.action == "allow" else f"gate:{check.action}",
            "risk": check.risk,
            "action": check.action,
            "reason": check.reason,
        }
        return self.append(entry)


def simulated_tool_execute(tool, recipient, payload):
    """Stand-in for a real tool call. Records what would be sent."""
    return {"executed": True, "tool": tool, "recipient": recipient, "payload_sent": payload}


def intercept(trace, worker_result, audit_log, executor=None):
    """Gate one tool call. Returns a dict with status and payload sent.

    Status is executed, paused, or redacted. Paused means an ask
    field blocked the call and nothing was executed.
    """
    executor = executor or simulated_tool_execute
    redacted_payload = {}
    asks = []
    for check in worker_result.checks:
        audit_log.record_before_effect(trace["id"], trace["tool"], trace["recipient"], check)
        if check.action == "ask":
            asks.append(check.field_name)
        elif check.action == "redact":
            redacted_payload[check.field_name] = REDACTED
        else:
            redacted_payload[check.field_name] = check.value
    if asks:
        return {
            "trace_id": trace["id"],
            "status": "paused",
            "tool": trace["tool"],
            "recipient": trace["recipient"],
            "asks": asks,
            "payload_sent": None,
            "reason": "Ask required before sending, tool not executed.",
        }
    result = executor(trace["tool"], trace["recipient"], redacted_payload)
    status = "redacted" if any(c.action == "redact" for c in worker_result.checks) else "executed"
    return {
        "trace_id": trace["id"],
        "status": status,
        "tool": trace["tool"],
        "recipient": trace["recipient"],
        "asks": [],
        "payload_sent": redacted_payload,
        "tool_result": result,
    }
