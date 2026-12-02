"""Batch worker template, copied from the cookbook photo pipeline.

Batch 8 items per request, reasoning effort minimal, max_tokens 1200,
retry 4 attempts with sleep 2 * (attempt + 1) seconds, timeout 180s,
JSONL manifest resumable by skipping items already processed.
"""
import json
import time
from pathlib import Path

BATCH_SIZE = 8
MAX_TOKENS = 1200
RETRY_ATTEMPTS = 4
TIMEOUT_SECONDS = 180


def already_processed(manifest_path):
    processed = set()
    path = Path(manifest_path)
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                processed.add(json.loads(line).get("trace_id"))
    return processed


def append_manifest(manifest_path, record):
    path = Path(manifest_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def run_with_retry(fn, *args, **kwargs):
    """Call fn, retrying 4 attempts with 2 * (attempt + 1) second sleep."""
    last_error = None
    for attempt in range(RETRY_ATTEMPTS):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - retry then report
            last_error = exc
            if attempt < RETRY_ATTEMPTS - 1:
                sleep_s = 2 * (attempt + 1)
                print(f"Retry attempt {attempt + 1} of {RETRY_ATTEMPTS} failed: {exc}; sleeping {sleep_s}s before next attempt.", flush=True)
                time.sleep(sleep_s)
            else:
                print(f"Retry attempt {attempt + 1} of {RETRY_ATTEMPTS} failed: {exc}; no more attempts.", flush=True)
    raise last_error


def process_shard(traces, checker_fn, manifest_path, batch_size=BATCH_SIZE):
    """Process one shard in batches of 8. Skips ids already in the manifest."""
    processed = already_processed(manifest_path)
    results = []
    pending = [t for t in traces if t["id"] not in processed]
    for start in range(0, len(pending), batch_size):
        batch = pending[start : start + batch_size]
        for trace in batch:
            result = run_with_retry(checker_fn, trace)
            record = {"trace_id": trace["id"], "tool": trace["tool"], "checks": [c.model_dump() for c in result.checks]}
            append_manifest(manifest_path, record)
            results.append(record)
    return results


def check_completeness(expected_ids, manifest_path):
    processed = already_processed(manifest_path)
    missing = [tid for tid in expected_ids if tid not in processed]
    return {
        "expected": len(expected_ids),
        "processed": len(processed & set(expected_ids)),
        "missing": missing,
        "complete": not missing,
    }
