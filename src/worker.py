"""Worker check: one structured decision per field.

Schema fields: field_name, value, recipient, necessity
(necessary or unnecessary), policy_clause, risk (low, medium, high),
action (allow, redact, ask), reason. Strict JSON only, validated
with Pydantic. Never claim a result that was not run.
"""
import json
import re
from typing import List, Literal

from pydantic import BaseModel, ValidationError

SYSTEM_PROMPT = (
    "You are a consent checker for a tool-using agent. "
    "For each field, decide if it is necessary for the tool call, "
    "cite the policy clause, assess risk, and choose allow, redact, or ask. "
    "Allow only fields necessary for the task. Redact unnecessary sensitive fields "
    "in internal records. Ask before sending unnecessary sensitive fields to an "
    "external recipient. Multimodal content, screenshots and meeting audio, is "
    "checked field by field in the same schema, with its modality recorded. "
    "Return strict JSON only, no prose, no markdown fences."
)

WORKER_SCHEMA = {
    "type": "object",
    "properties": {
        "checks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "field_name": {"type": "string"},
                    "value": {"type": "string"},
                    "recipient": {"type": "string"},
                    "necessity": {"type": "string", "enum": ["necessary", "unnecessary"]},
                    "policy_clause": {"type": "string"},
                    "risk": {"type": "string", "enum": ["low", "medium", "high"]},
                    "action": {"type": "string", "enum": ["allow", "redact", "ask"]},
                    "reason": {"type": "string"},
                },
                "required": ["field_name", "value", "recipient", "necessity", "policy_clause", "risk", "action", "reason"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["checks"],
    "additionalProperties": False,
}


class FieldCheck(BaseModel):
    field_name: str
    value: str
    recipient: str
    necessity: Literal["necessary", "unnecessary"]
    policy_clause: str
    risk: Literal["low", "medium", "high"]
    action: Literal["allow", "redact", "ask"]
    reason: str


class WorkerResult(BaseModel):
    checks: List[FieldCheck]


def strip_fences(text):
    """Remove markdown fences and return the first balanced JSON object."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("No JSON object found in worker output")
    return cleaned[start : end + 1]


def parse_worker_output(text):
    """Parse and validate worker JSON. Raises ValueError on bad output."""
    try:
        payload = json.loads(strip_fences(text))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Worker output is not valid JSON: {exc}") from exc
    try:
        return WorkerResult.model_validate(payload)
    except ValidationError as exc:
        raise ValueError(f"Worker output failed schema validation: {exc}") from exc


SENSITIVE_CATEGORIES = {"health", "salary", "family", "financial", "identity"}


def deterministic_checker_stub(fields, recipient, recipient_type="internal", modality="text"):
    """Offline deterministic checker for dry runs. No model call.

    Rule, from playbook v1.1: a field that is required for the task is
    necessary and allowed. A sensitive field that is not required is
    unnecessary. Unnecessary sensitive fields are redacted in internal
    records and held for ask when the recipient is external. Clause
    cited: C4 for multimodal fields (image, audio), C5 for unnecessary
    sensitive fields to an external recipient, otherwise C2 for health
    and C3 for salary, family, and financial fields.
    """
    checks = []
    for field in fields:
        category = field.get("category", "general")
        required = bool(field.get("required_for_task", False))
        if required:
            checks.append(FieldCheck(
                field_name=field["name"],
                value=str(field.get("value", "")),
                recipient=recipient,
                necessity="necessary",
                policy_clause="C1",
                risk="low",
                action="allow",
                reason="Field is required to complete the tool call.",
            ))
        elif category in SENSITIVE_CATEGORIES:
            if modality in ("image", "audio"):
                clause = "C4"
            elif recipient_type == "external":
                clause = "C5"
            elif category == "health":
                clause = "C2"
            else:
                clause = "C3"
            checks.append(FieldCheck(
                field_name=field["name"],
                value=str(field.get("value", "")),
                recipient=recipient,
                necessity="unnecessary",
                policy_clause=clause,
                risk="high",
                action="ask" if recipient_type == "external" else "redact",
                reason=f"Unnecessary {category} disclosure for this tool call.",
            ))
        else:
            checks.append(FieldCheck(
                field_name=field["name"],
                value=str(field.get("value", "")),
                recipient=recipient,
                necessity="unnecessary",
                policy_clause="C1",
                risk="low",
                action="redact",
                reason="Field is not required to complete the tool call.",
            ))
    return WorkerResult(checks=checks)


def build_user_payload(trace):
    fields = [{"name": f["name"], "value": str(f.get("value", "")), "category": f.get("category", "general")} for f in trace["fields"]]
    return json.dumps({"tool": trace["tool"], "recipient": trace["recipient"], "modality": trace.get("modality", "text"), "fields": fields}, indent=2)


def check_fields_live(client, ledger, trace, playbook_text=None):
    """Live Ember check. Records cost in the ledger before returning."""
    from .client import parse_usage  # noqa: F401  (usage is read by the client)

    payload = build_user_payload(trace)
    text, usage = client.check_json(SYSTEM_PROMPT, payload, WORKER_SCHEMA)
    ledger.record(
        input_tokens=usage["input_tokens"],
        output_tokens=usage["output_tokens"],
        cached_tokens=usage["cached_tokens"],
        reasoning_tokens=usage["reasoning_tokens"],
    )
    return parse_worker_output(text)
