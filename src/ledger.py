"""Append-only cost ledger with a hard in-code budget stop.

Ember tiers, per 1M tokens:
  up to 200k input tokens: cached $0.004, input $0.10, output $0.50
  over 200k input tokens:  cached $0.012, input $0.30, output $1.50
The tier is set by total input tokens in the request, cached
tokens included, and the whole request reprices at the higher tier.
"""
import json
import os
import time
from pathlib import Path

TIER_LOW = {"cached": 0.004, "input": 0.10, "output": 0.50}
TIER_HIGH = {"cached": 0.012, "input": 0.30, "output": 1.50}
TIER_CUTOFF = 200000


def cost_for(input_tokens, cached_tokens, output_tokens):
    """Cost in USD for one call. Cached tokens are a subset of input."""
    tier = TIER_HIGH if input_tokens > TIER_CUTOFF else TIER_LOW
    cached = min(int(cached_tokens), int(input_tokens))
    uncached = int(input_tokens) - cached
    cost = (
        cached * tier["cached"]
        + uncached * tier["input"]
        + int(output_tokens) * tier["output"]
    ) / 1_000_000
    return cost, ("high" if input_tokens > TIER_CUTOFF else "low")


class Ledger:
    def __init__(self, path, budget_stop_usd=8.00):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.budget_stop_usd = float(budget_stop_usd)
        self.total_usd = 0.0
        self.total_input = 0
        self.total_cached = 0
        self.total_output = 0
        self.calls = 0
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                record = json.loads(line)
                self.total_usd += float(record.get("cost_usd", 0.0))
                self.total_input += int(record.get("input_tokens", 0))
                self.total_cached += int(record.get("cached_tokens", 0))
                self.total_output += int(record.get("output_tokens", 0))
                self.calls += 1

    def record(self, input_tokens, output_tokens, cached_tokens=0, reasoning_tokens=0, model="muse-ember-1.0"):
        cost, tier = cost_for(input_tokens, cached_tokens, output_tokens)
        self.total_usd += cost
        self.total_input += int(input_tokens)
        self.total_cached += int(cached_tokens)
        self.total_output += int(output_tokens)
        self.calls += 1
        entry = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "model": model,
            "input_tokens": int(input_tokens),
            "cached_tokens": int(cached_tokens),
            "output_tokens": int(output_tokens),
            "reasoning_tokens": int(reasoning_tokens),
            "tier": tier,
            "cost_usd": round(cost, 8),
            "cumulative_usd": round(self.total_usd, 8),
        }
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
        return entry

    def should_stop(self):
        return self.total_usd >= self.budget_stop_usd

    def cached_ratio(self):
        if self.total_input == 0:
            return 0.0
        return self.total_cached / self.total_input

    def summary(self):
        return {
            "calls": self.calls,
            "total_usd": round(self.total_usd, 8),
            "budget_stop_usd": self.budget_stop_usd,
            "should_stop": self.should_stop(),
            "total_input_tokens": self.total_input,
            "total_cached_tokens": self.total_cached,
            "total_output_tokens": self.total_output,
            "cached_ratio": round(self.cached_ratio(), 4),
            "avg_cost_per_check_usd": round(self.total_usd / self.calls, 8) if self.calls else 0.0,
        }
