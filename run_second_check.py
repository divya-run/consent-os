"""Second check entry point, Phase 2 consent memory.

Default is dry-run, offline, no API call, no spend. Runs the same
synthetic traces twice:
  run 1: no memory, the gate asks about every unnecessary sensitive
    field to an external recipient.
  run 2: memory enabled. Standing rules learned from run 1 auto-redact
    routine unnecessary fields, so asks per 100 calls fall while the
    leak rate stays at 0.0.
Prints both runs side by side and writes a comparison file.

Live run: python3 run_second_check.py --live
Requires MODEL_API_KEY in the environment. Live runs use Ember only,
pre-flight token counting, and the ledger budget stop.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src.consent_memory import ConsentMemory  # noqa: E402
from src.eval import evaluate, print_summary  # noqa: E402
from src.gate import AuditLog, intercept  # noqa: E402
from src.ledger import Ledger  # noqa: E402
from src.mcp_plugin import families_for_traces  # noqa: E402
from src.pipeline import check_completeness, process_shard  # noqa: E402
from src.planner import load_traces, split_traces, write_worker_briefs  # noqa: E402
from src.worker import WorkerResult, check_fields_live, deterministic_checker_stub  # noqa: E402


def run_pass(traces, by_id, expected, outputs, prefix, memory=None, live=False, client=None):
    """One pass over all traces. Returns (summary, gate_outcomes)."""
    manifest_path = outputs / f"{prefix}_manifest.jsonl"
    ledger_path = outputs / f"{prefix}_ledger.jsonl"
    audit_path = outputs / f"{prefix}_audit.jsonl"
    for path in (manifest_path, ledger_path, audit_path):
        if path.exists():
            path.unlink()

    shards = split_traces(traces, num_shards=3)
    write_worker_briefs(shards, outputs / f"{prefix}_briefs")
    budget = float(os.environ.get("BUDGET_STOP_USD", "8.00"))
    ledger = Ledger(ledger_path, budget_stop_usd=budget)
    audit_log = AuditLog(audit_path)

    if live:
        if client is None:
            raise RuntimeError("Live mode requires an EmberClient.")
        def checker(trace):
            print(f"Checking {trace['id']}...", flush=True)
            if ledger.should_stop():
                raise RuntimeError("Budget stop reached, halting live run.")
            result = check_fields_live(client, ledger, trace)
            print(f"Checked {trace['id']}: {len(result.checks)} fields.", flush=True)
            if memory is not None:
                result, _auto = memory.apply_to_checks(result)
            return result
    else:
        def checker(trace):
            ledger.record(input_tokens=0, output_tokens=0, cached_tokens=0, reasoning_tokens=0)
            result = deterministic_checker_stub(
                trace["fields"], trace["recipient"], trace["recipient_type"], trace.get("modality", "text")
            )
            if memory is not None:
                result, _auto = memory.apply_to_checks(result)
            return result

    all_results = []
    gate_outcomes = []
    for shard in shards:
        shard_traces = [by_id[tid] for tid in shard["trace_ids"]]
        results = process_shard(shard_traces, checker, manifest_path)
        for record in results:
            record["modality"] = by_id[record["trace_id"]].get("modality", "text")
            trace = by_id[record["trace_id"]]
            worker_result = WorkerResult(checks=record["checks"])
            outcome = intercept(trace, worker_result, audit_log)
            gate_outcomes.append(outcome)
            print(f"Gate {trace['id']}: {outcome.get('status')}.", flush=True)
        all_results.extend(results)

    completeness = check_completeness([t["id"] for t in traces], manifest_path)
    summary = evaluate(all_results, expected)
    summary["completeness"] = completeness
    summary["gate_outcomes"] = gate_outcomes
    summary["audit_verified"] = audit_log.verify()
    (outputs / f"{prefix}_eval_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary, gate_outcomes, ledger.summary()


def main():
    parser = argparse.ArgumentParser(description="Consent OS second check, Phase 2 consent memory")
    parser.add_argument("--live", action="store_true", help="Use the live Ember API. Default is dry-run.")
    args = parser.parse_args()

    traces_path = ROOT / "data" / "synthetic" / "traces.jsonl"
    outputs = ROOT / "outputs"
    outputs.mkdir(parents=True, exist_ok=True)
    memory_path = ROOT / "data" / "synthetic" / "standing_rules.json"
    if memory_path.exists():
        memory_path.unlink()

    if args.live:
        from src.client import EmberClient

        budget = float(os.environ.get("BUDGET_STOP_USD", "8.00"))
        client = EmberClient()
        print(f"Live mode: model {client.model}, budget stop ${budget:.2f}", flush=True)
    else:
        client = None
        print("Dry-run mode: offline deterministic checker, no API call, no spend.", flush=True)

    traces = load_traces(traces_path)
    by_id = {t["id"]: t for t in traces}
    print(f"Tool families routed: {families_for_traces(traces_path)}", flush=True)
    expected = {
        t["id"]: {f["name"]: f["expected_necessity"] for f in t["fields"]} for t in traces
    }

    run1, outcomes1, ledger1 = run_pass(traces, by_id, expected, outputs, "run1", live=args.live, client=client)
    memory = ConsentMemory(memory_path)
    learned = memory.learn_from_gate_outcomes(outcomes1, by_id)
    memory.save()
    print(f"Standing rules learned from run 1: {learned}")
    print(f"Fatigue threshold: {memory.threshold_asks_per_100} asks per 100 calls, run 1 was {run1['asks_per_100_calls']}, exceeded: {memory.fatigue_exceeded(run1['asks_per_100_calls'])}")

    run2, outcomes2, ledger2 = run_pass(traces, by_id, expected, outputs, "run2", memory=memory, live=args.live, client=client)

    comparison = {
        "run1_no_memory": {
            "precision": run1["overall"]["precision"],
            "recall": run1["overall"]["recall"],
            "leak_rate": run1["leak_rate"],
            "asks": run1["asks"],
            "asks_per_100_calls": run1["asks_per_100_calls"],
            "tool_calls": run1["tool_calls"],
            "per_modality": run1["per_modality"],
            "cost_usd": ledger1["total_usd"],
        },
        "run2_with_memory": {
            "precision": run2["overall"]["precision"],
            "recall": run2["overall"]["recall"],
            "leak_rate": run2["leak_rate"],
            "asks": run2["asks"],
            "asks_per_100_calls": run2["asks_per_100_calls"],
            "tool_calls": run2["tool_calls"],
            "per_modality": run2["per_modality"],
            "cost_usd": ledger2["total_usd"],
        },
        "standing_rules_learned": learned,
        "asks_fell": run2["asks_per_100_calls"] < run1["asks_per_100_calls"],
        "leak_rate_unchanged": run2["leak_rate"] == run1["leak_rate"] == 0.0,
    }
    (outputs / "phase2_comparison.json").write_text(json.dumps(comparison, indent=2), encoding="utf-8")

    print("=== Run 1, no memory ===")
    print(print_summary(run1, ledger1))
    print(f"Gate outcomes: {[(g['trace_id'], g['status']) for g in outcomes1]}")
    print("=== Run 2, with consent memory ===")
    print(print_summary(run2, ledger2))
    print(f"Gate outcomes: {[(g['trace_id'], g['status']) for g in outcomes2]}")
    print("=== Side by side ===")
    print(f"Precision: run 1 {run1['overall']['precision']}, run 2 {run2['overall']['precision']}")
    print(f"Recall: run 1 {run1['overall']['recall']}, run 2 {run2['overall']['recall']}")
    print(f"Leak rate: run 1 {run1['leak_rate']}, run 2 {run2['leak_rate']}")
    print(f"Asks per 100 calls: run 1 {run1['asks_per_100_calls']}, run 2 {run2['asks_per_100_calls']}")
    print(f"Cost: run 1 ${ledger1['total_usd']:.8f}, run 2 ${ledger2['total_usd']:.8f}")
    print(f"Comparison: {outputs / 'phase2_comparison.json'}")
    print(f"Standing rules: {memory_path}")
    if not run1["completeness"]["complete"] or not run2["completeness"]["complete"]:
        return 1
    if not (comparison["asks_fell"] and comparison["leak_rate_unchanged"]):
        print("Phase 2 proof failed: asks did not fall or leak rate rose.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
