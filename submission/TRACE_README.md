# Consent OS prompt and token trace

This folder is the proof that Consent OS ran on Muse Ember, and what it cost.
No API key is in this folder, in the repo, or in the video. The key lives only as a GitHub Actions secret named MODEL_API_KEY.

## Model and budget

- Model: muse-ember-1.0, Ember only. No other model is called in the submitted code.
- Hackathon budget: $10 in Meta Model API credits.
- In-code stop: $8.00, set by BUDGET_STOP_USD in .env. The ledger halts the run when the cumulative cost reaches the stop. This stop is in Consent OS code in src/ledger.py, not a Meta setting. Meta has no hard cap, its spend alert only sends an email.
- Pre-flight token count: every call is counted first with POST /v1/responses/input_tokens, and rejected if it is over MAX_INPUT_TOKENS, default 180,000. Crossing 200,000 input tokens reprices the whole request at the long context rates.
- Reasoning effort is set to minimal on every Ember call. The default is max, which is the most expensive setting.

## What each file proves

### eval_summary.json

The evaluation result for one run. It proves precision, recall, leak rate, asks, and asks per 100 calls, overall, per tool, and per modality. It also lists every gate outcome, redacted or paused, and the payload that was actually sent, with sensitive fields shown as [REDACTED].

### ledger.jsonl

The cost ledger, one line per Ember call. Each line records the timestamp, model, input tokens, cached tokens, output tokens, reasoning tokens, pricing tier, cost in dollars for that call, and the running total. Cost is computed from the response usage object after each call, not from the Meta usage dashboard, which is retrospective and cannot stop a run. The final line is the total spend for the run.

### audit.jsonl

The audit log, one line per field checked. Each line records the trace, tool, recipient, field name, necessity, policy clause, risk, action, reason, policy_decision, and an idempotency key. Every line has recorded_before_effect true, which proves the decision was written before the tool ran. If the log entry is missing, the effect does not happen.

### manifest.jsonl

The worker manifest, one line per trace, listing every field check the worker returned for that trace. It proves which checks ran, in which order, and that no trace was skipped. It also shows the synthetic field values the worker judged, so a reviewer can re-check the allow, redact, and ask decisions.

## Live run 1, verified

- GitHub Actions run: 46767456179, Live Ember check, on main at commit b19fa9d, Dec 1, 2026, 3:12 PM PST, 36 seconds, success.
- Run page: https://github.com/divya-run/consent-os/actions/runs/46767456179
- Files: submission/live-run-1/
- Tool calls: 3. Fields checked: 10.
- Precision: 1.0. Recall: 1.0. Leak rate: 0.0.
- Asks: 3. Asks per 100 calls: 100.0.
- Cost: $0.00068865 total. Input tokens: 1,185. Output tokens: 1,234. Cached tokens: 488.
- Gate outcomes: trace-01 Asana, redacted, health note redacted, task sent. Trace-02 calendar invite, paused, salary note and family note asked. Trace-03 email, paused, partner health note asked.
- These files are exact copies of the consent-os-live-results artifact from that run. Their sha256 hashes match the downloaded artifact.

## Live run 2, verified

- GitHub Actions run: 46775366856, Live Ember check, on main at commit b4068c5, Dec 1, 2026, 53 seconds, success.
- Run page: https://github.com/divya-run/consent-os/actions/runs/46775366856
- Files: submission/live-run-2/, 9 files: eval_summary.json, ledger.jsonl, audit.jsonl, manifest.jsonl, phase2_comparison.json, run1_eval_summary.json, run2_eval_summary.json, run1_ledger.jsonl, run2_ledger.jsonl
- First check: 5 tool calls, 14 fields, precision 1.0, recall 1.0, leak rate 0.0, asks 5, asks per 100 calls 100.0, cost $0.00094500 over 5 calls.
- Second check run 1, no memory: 5 tool calls, 14 fields, precision 1.0, recall 1.0, leak rate 0.0, asks 5, asks per 100 calls 100.0, cost $0.00095864 over 5 calls.
- Second check run 2, with consent memory: 5 tool calls, 14 fields, precision 1.0, recall 1.0, leak rate 0.0, asks 0, asks per 100 calls 0.0, cost $0.00093664 over 5 calls.
- Total run 2 live cost: $0.00284028 over 15 Ember calls.
- Standing rules learned: health_note, screenshot_text, salary_note, family_note, transcript_note, partner_health_note.
- Phase 2 proof: asks_fell true, leak_rate_unchanged true, in phase2_comparison.json.
- These files are exact copies of the consent-os-live-results artifact from that run. Their sha256 hashes match the downloaded artifact.

## How to check this yourself

1. Open the run page above and download the consent-os-live-results artifact.
2. Compare its files with submission/live-run-1/ by sha256 hash. They should match.
3. In ledger.jsonl, add the cost_usd values. The sum should be $0.00068865.
4. In eval_summary.json, check overall precision, recall, tp 4, fp 0, fn 0, tn 6, and leak_rate 0.0.
5. In audit.jsonl, check that every line has recorded_before_effect true.
6. For live run 2, repeat the same checks in submission/live-run-2/: in phase2_comparison.json, check asks_fell true and leak_rate_unchanged true, and in run2_eval_summary.json, check asks 0, asks_per_100_calls 0.0, and leak_rate 0.0. The three ledgers should sum to $0.00284028.

## Synthetic data only

All personas, names, health details, salary figures, and messages in the traces are invented for testing. Never put real personal data in this repo or in a trace.
