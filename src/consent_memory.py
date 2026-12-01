"""Consent memory: standing rules learned from the first run.

A standing rule is learned when an unnecessary field is redacted
or held for ask once. On the next run the same field is auto-redacted
without an ask, so asks per 100 calls fall while the leak rate stays
at zero. Rules are synthetic only, stored as JSON, and never hold
real personal data. The store is append-only in the sense that a
rule is only added, never silently edited; a rule can be removed
only by deleting its entry from the file.
"""
import json
from pathlib import Path

DEFAULT_THRESHOLD_ASKS_PER_100 = 50.0


class ConsentMemory:
    def __init__(self, path, threshold_asks_per_100=DEFAULT_THRESHOLD_ASKS_PER_100):
        self.path = Path(path)
        self.threshold_asks_per_100 = float(threshold_asks_per_100)
        self.rules = {}
        if self.path.exists():
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            for rule in payload.get("standing_rules", []):
                self.rules[rule["field_name"]] = rule

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": "v1",
            "synthetic_only": True,
            "threshold_asks_per_100": self.threshold_asks_per_100,
            "standing_rules": [self.rules[key] for key in sorted(self.rules)],
        }
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload

    def learn_from_gate_outcomes(self, gate_outcomes, traces_by_id):
        """Learn one standing rule per unnecessary field seen in run 1.

        A field is routine when it was unnecessary in run 1, whether
        it was redacted (internal) or held for ask (external). The
        rule auto-redacts it next time, so no ask is spent on it.
        Returns the list of field names newly learned.
        """
        learned = []
        for outcome in gate_outcomes:
            trace = traces_by_id.get(outcome["trace_id"])
            if trace is None:
                continue
            for field in trace["fields"]:
                if field.get("expected_necessity") != "unnecessary":
                    continue
                name = field["name"]
                if name in self.rules:
                    continue
                self.rules[name] = {
                    "field_name": name,
                    "category": field.get("category", "general"),
                    "action": "redact",
                    "source": "first_run",
                    "count": 1,
                }
                learned.append(name)
        return learned

    def should_auto_redact(self, field_name):
        return field_name in self.rules

    def apply_to_checks(self, worker_result):
        """Auto-redact any check covered by a standing rule.

        Ask becomes redact, redact stays redact, allow is untouched.
        Returns (new_result, auto_redacted_field_names).
        """
        auto_redacted = []
        for check in worker_result.checks:
            if check.action in ("ask", "redact") and self.should_auto_redact(check.field_name):
                if check.action == "ask":
                    check.action = "redact"
                    auto_redacted.append(check.field_name)
                check.reason = (
                    check.reason
                    + " Standing rule applied, auto-redacted without an ask."
                )
        return worker_result, auto_redacted

    def batch_low_risk_asks(self, asks):
        """Batch low-risk asks into one grouped ask instead of many.

        asks is a list of {field_name, risk} dicts. Returns a list of
        batches, each batch a list of field names. Low-risk asks go in
        one batch, everything else stays one ask per field.
        """
        low_risk = [a["field_name"] for a in asks if a.get("risk") == "low"]
        other = [[a["field_name"]] for a in asks if a.get("risk") != "low"]
        batches = []
        if low_risk:
            batches.append(low_risk)
        batches.extend(other)
        return batches

    def fatigue_exceeded(self, asks_per_100_calls):
        """True when asks are above the fatigue-aware threshold."""
        return asks_per_100_calls > self.threshold_asks_per_100
