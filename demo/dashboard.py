"""Dashboard: read the ledger and eval output, print a summary."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read_jsonl(path):
    if not Path(path).exists():
        return []
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def main():
    ledger_path = ROOT / "outputs" / "ledger.jsonl"
    eval_path = ROOT / "outputs" / "eval_summary.json"
    rows = read_jsonl(ledger_path)
    total_usd = sum(r.get("cost_usd", 0.0) for r in rows)
    total_input = sum(r.get("input_tokens", 0) for r in rows)
    total_cached = sum(r.get("cached_tokens", 0) for r in rows)
    cached_ratio = (total_cached / total_input) if total_input else 0.0
    print("Consent OS dashboard")
    print(f"Ledger: {ledger_path}")
    print(f"Checks run (ledger calls): {len(rows)}")
    print(f"Total cost: ${total_usd:.8f}")
    print(f"Cached ratio: {cached_ratio:.4f}")
    if eval_path.exists():
        summary = json.loads(eval_path.read_text(encoding="utf-8"))
        print(f"Tool calls: {summary.get('tool_calls')}")
        print(f"Precision: {summary.get('overall', {}).get('precision')}")
        print(f"Recall: {summary.get('overall', {}).get('recall')}")
        print(f"Leak rate: {summary.get('leak_rate')}")
        print(f"Asks per 100 calls: {summary.get('asks_per_100_calls')}")
    else:
        print("No eval summary yet. Run python3 run_first_check.py first.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
