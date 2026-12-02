"""First check entry point.

Default is dry-run, offline, no API call, no spend. It runs the gate
with the local deterministic checker stub, so Divya can verify the
pipeline without spending.

Live run: python3 run_first_check.py --live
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

from src.eval import evaluate, print_summary  # noqa: E402
from src.gate import AuditLog, intercept  # noqa: E402
from src.ledger import Ledger  # noqa: E402
from src.mcp_plugin import families_for_traces  # noqa: E402
from src.pipeline import check_completeness, process_shard  # noqa: E402
from src.planner import load_traces, split_traces, write_worker_briefs  # noqa: E402
from src.worker import check_fields_live, deterministic_checker_stub  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="Consent OS first check")
    parser.add_argument("--live", action="store_true", help="Use the live Ember API. Default is dry-run.")
    args = parser.parse_args()

    traces_path = ROOT / "data" / "synthetic" / "traces.jsonl"
    outputs = ROOT / "outputs"
    outputs.mkdir(parents=True, exist_ok=True)
    manifest_path = outputs / "manifest.jsonl"
    ledger_path = outputs / "ledger.jsonl"
    audit_path = outputs / "audit.jsonl"
    if manifest_path.exists():
        manifest_path.unlink()
    if ledger_path.exists():
        ledger_path.unlink()
    if audit_path.exists():
        audit_path.unlink()

    traces = load_traces(traces_path)
    by_id = {t["id"]: t for t in traces}
    routed = families_for_traces(traces_path)
    print(f"Tool families routed: {routed}", flush=True)
    expected = {
        t["id"]: {f["name"]: f["expected_necessity"] for f in t["fields"]} for t in traces
    }
    shards = split_traces(traces, num_shards=3)
    write_worker_briefs(shards, outputs / "briefs")

    budget = float(os.environ.get("BUDGET_STOP_USD", "8.00"))
    ledger = Ledger(ledger_path, budget_stop_usd=budget)
    audit_log = AuditLog(audit_path)

    if args.live:
        from src.client import EmberClient

        client = EmberClient()
        print(f"Live mode: model {client.model}, budget stop ${budget:.2f}", flush=True)
        def checker(trace):
            print(f"Checking {trace['id']}...", flush=True)
            if ledger.should_stop():
                raise RuntimeError("Budget stop reached, halting live run.")
            result = check_fields_live(client, ledger, trace)
            print(f"Checked {trace['id']}: {len(result.checks)} fields.", flush=True)
            return result
    else:
        print("Dry-run mode: offline deterministic checker, no API call, no spend.", flush=True)
        def checker(trace):
            ledger.record(input_tokens=0, output_tokens=0, cached_tokens=0, reasoning_tokens=0)
            return deterministic_checker_stub(trace["fields"], trace["recipient"], trace["recipient_type"], trace.get("modality", "text"))

    all_results = []
    gate_outcomes = []
    for shard in shards:
        shard_traces = [by_id[tid] for tid in shard["trace_ids"]]
        results = process_shard(shard_traces, checker, manifest_path)
        for record in results:
            record["modality"] = by_id[record["trace_id"]].get("modality", "text")
            trace = by_id[record["trace_id"]]
            from src.worker import WorkerResult

            worker_result = WorkerResult(checks=record["checks"])
            outcome = intercept(trace, worker_result, audit_log)
            gate_outcomes.append(outcome)
            print(f"Gate {trace['id']}: {outcome.get('status')}.", flush=True)
        all_results.extend(results)

    completeness = check_completeness([t["id"] for t in traces], manifest_path)
    summary = evaluate(all_results, expected)
    summary["completeness"] = completeness
    summary["gate_outcomes"] = gate_outcomes
    (outputs / "eval_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"Traces: {len(traces)}, shards: {len(shards)}, complete: {completeness['complete']}")
    print(print_summary(summary, ledger.summary()))
    print(f"Audit log verified: {audit_log.verify()}")
    print(f"Gate outcomes: {[(g['trace_id'], g['status']) for g in gate_outcomes]}")
    print(f"Eval summary: {outputs / 'eval_summary.json'}")
    print(f"Ledger: {ledger_path}")
    print(f"Audit log: {audit_path}")
    if not completeness["complete"]:
        print(f"Missing: {completeness['missing']}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
