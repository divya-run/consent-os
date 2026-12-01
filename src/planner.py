"""Code-only planner. No model plans the work.

Splits synthetic traces into owned shards, at most 16, and writes
one worker brief per shard. Each brief names only its own shard,
the exact command to run, and the reporting rule. Workers never
edit files outside their brief.
"""
import json
from pathlib import Path

MAX_SHARDS = 16


def load_traces(path):
    traces = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                traces.append(json.loads(line))
    return traces


def split_traces(traces, num_shards=16):
    if num_shards < 1:
        raise ValueError("num_shards must be at least 1")
    if num_shards > MAX_SHARDS:
        raise ValueError(f"num_shards must be at most {MAX_SHARDS}")
    shards = [{"shard_id": i, "trace_ids": []} for i in range(num_shards)]
    for index, trace in enumerate(traces):
        shards[index % num_shards]["trace_ids"].append(trace["id"])
    return [s for s in shards if s["trace_ids"]]


def write_worker_briefs(shards, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    briefs = []
    for shard in shards:
        brief = {
            "shard_id": shard["shard_id"],
            "trace_ids": shard["trace_ids"],
            "command": f"python3 -m src.pipeline --shard {shard['shard_id']} --num-shards {len(shards)}",
            "instructions": "Process only the trace ids in this brief. Do not edit any other shard. Report the result in one short line.",
            "report_first_line": "STATUS: COMMITTED",
        }
        path = out / f"worker_brief_{shard['shard_id']:02d}.json"
        path.write_text(json.dumps(brief, indent=2), encoding="utf-8")
        briefs.append(str(path))
    return briefs
