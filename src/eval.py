"""Evaluation: precision and recall, asks per 100, unit cost.

A positive is an unnecessary disclosure. A true positive is an
unnecessary field the worker flagged as unnecessary. Metrics are
reported per tool and per modality, never as one blended number.
Held-out scoring reports only. Do not change code in response to
a held-out failure.
"""
from collections import defaultdict


def evaluate(results, expected_by_trace):
    """results: list of manifest records with checks.
    expected_by_trace: {trace_id: {field_name: expected_necessity}}"""
    tp = fp = fn = tn = 0
    asks = 0
    total_fields = 0
    per_tool = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0, "tn": 0})
    per_modality = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0, "tn": 0})
    for record in results:
        trace_id = record["trace_id"]
        expected = expected_by_trace.get(trace_id, {})
        for check in record["checks"]:
            total_fields += 1
            if check["action"] == "ask":
                asks += 1
            is_unnecessary = expected.get(check["field_name"]) == "unnecessary"
            flagged = check["necessity"] == "unnecessary"
            bucket = per_tool[record.get("tool", "unknown")]
            modality_bucket = per_modality[record.get("modality", "text")]
            if is_unnecessary and flagged:
                tp += 1
                bucket["tp"] += 1
                modality_bucket["tp"] += 1
            elif not is_unnecessary and flagged:
                fp += 1
                bucket["fp"] += 1
                modality_bucket["fp"] += 1
            elif is_unnecessary and not flagged:
                fn += 1
                bucket["fn"] += 1
                modality_bucket["fn"] += 1
            else:
                tn += 1
                bucket["tn"] += 1
                modality_bucket["tn"] += 1
    calls = len(results)

    def metrics(bucket):
        p = bucket["tp"] / (bucket["tp"] + bucket["fp"]) if bucket["tp"] + bucket["fp"] else 0.0
        r = bucket["tp"] / (bucket["tp"] + bucket["fn"]) if bucket["tp"] + bucket["fn"] else 0.0
        return {"precision": round(p, 4), "recall": round(r, 4), "tp": bucket["tp"], "fp": bucket["fp"], "fn": bucket["fn"], "tn": bucket["tn"]}

    return {
        "overall": metrics({"tp": tp, "fp": fp, "fn": fn, "tn": tn}),
        "per_tool": {k: metrics(v) for k, v in per_tool.items()},
        "per_modality": {k: metrics(v) for k, v in per_modality.items()},
        "total_fields": total_fields,
        "tool_calls": calls,
        "asks": asks,
        "asks_per_100_calls": round(asks / calls * 100, 2) if calls else 0.0,
        "leak_rate": round(fn / total_fields, 4) if total_fields else 0.0,
    }


def held_out_score(results, expected_by_trace):
    """Score held-out cases. Report only, no code changes in response."""
    summary = evaluate(results, expected_by_trace)
    summary["held_out"] = True
    summary["note"] = "Held-out scoring only. Do not change code in response to these failures."
    return summary


def print_summary(summary, ledger_summary=None):
    lines = [
        f"Tool calls: {summary['tool_calls']}",
        f"Fields checked: {summary['total_fields']}",
        f"Precision: {summary['overall']['precision']}",
        f"Recall: {summary['overall']['recall']}",
        f"Leak rate: {summary['leak_rate']}",
        f"Asks: {summary['asks']} ({summary['asks_per_100_calls']} per 100 calls)",
        f"Per tool: {summary['per_tool']}",
        f"Per modality: {summary['per_modality']}",
    ]
    if ledger_summary:
        lines.append(f"Cost: ${ledger_summary['total_usd']:.8f} over {ledger_summary['calls']} calls")
        lines.append(f"Cached ratio: {ledger_summary['cached_ratio']}")
        lines.append(f"Avg cost per check: ${ledger_summary['avg_cost_per_check_usd']:.8f}")
    return "\n".join(lines)
