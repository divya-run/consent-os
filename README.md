# Consent OS

Consent OS is a consent gate for tool-using agents. It checks every field an agent is about to send through a tool, decides allow, redact, or ask for each field, and records the decision before the tool runs. The hackathon build covers Phases 0, 1, and 2: a live gate plus swarm audit, workspace coverage with a policy playbook and an audit log, and consent memory that reduces repeated asks.

This build uses Muse Ember only. The model is `muse-ember-1.0`. There is no Wonder or Spark call in the submitted code. Planning is done by code in `src/planner.py`, not by a larger model.

## How this entry maps to the judging rubric

### Meta AI Tooling, 25 percent

This is not a basic model call. Every Ember feature below is used in the submitted code, and each one is shown working in the live demo.

- Model: `muse-ember-1.0`, validated in code, in `src/client.py`. The client refuses any other model id.
- Structured output: every worker check uses a strict JSON schema through `response_format` with `json_schema` and `strict: True`, in `src/client.py` (`check_json`), parsed and validated with Pydantic in `src/worker.py` (`WorkerResult`, `parse_worker_output`). The model returns schema-guaranteed JSON, never prose.
- Reasoning effort: set explicitly to `minimal` on every call in `src/client.py`. The default is `max`, the most expensive and slowest setting, so this is a deliberate cost choice, not an omission.
- Prompt caching: stable content first (system prompt, playbook, worker brief, schema, examples), variable tool-call payload last, with one stable `prompt_cache_key` per playbook, never per user or per request, in `src/client.py`. Cached tokens are read from every response and reported in the dashboard.
- Pre-flight token counting: every call is counted first with `POST /v1/responses/input_tokens` in `src/client.py` (`count_input_tokens`, `preflight`). The ceiling is 180,000 input tokens (`MAX_INPUT_TOKENS`, default 180000). Crossing 200,000 would reprice the whole request at long-context rates, so the gate rejects or splits first.
- Per-response usage ledger: cost is computed from the response `usage` object after every call, in `src/client.py` (`parse_usage`) and `src/ledger.py`, never from the retrospective usage dashboard. The dashboard cannot be a guardrail because it is team-level and daily. The ledger is the guardrail.
- In-code budget stop: the run halts at $8.00 (`BUDGET_STOP_USD`, default 8.00, `src/ledger.py`), leaving $2 of headroom under the $10 hackathon cap. Meta has no platform hard cap and its spend alert only sends an email, so the stop lives in this code.
- Muse Code as the build system: the worker contract in `agents/agents.json`, the append-only audit log, and the held-out discipline in `src/eval.py` follow the Muse Code cookbook recipes for agent fanout, audit logging, and deterministic replay.

Try it: Consent OS Live Demo, the interactive artifact submitted with this entry (slug `consent-os-live-demo`). Pick a synthetic trace or write your own field and watch the gate decide allow, redact, or ask field by field. The demo is a replay of playbook v1.1 decisions, not a live Ember call, so trying it costs nothing and spends no API budget. The live Ember numbers below come from the GitHub Actions runs, not from the demo.

### Technical Depth, 20 percent

- Audit before effect: `src/gate.py` writes the audit entry before the tool runs, stamped with `policy_decision` and an `idempotency_key` (`idempotency_key(trace_id, tool, field_name, recipient)`). The log is append-only, entries are never overwritten or truncated, and `AuditLog.verify()` checks every entry was recorded before its effect. In live run 2, 14 of 14 entries verified.
- One gate, five tool families: `src/mcp_plugin.py` registers asana, calendar, email, slack/chat, and drive/docs in one registry. `route(trace)` maps a tool call to its family and raises on an unknown tool. A new family is one `register_tool_family` call, not a new checker, and every family uses the same worker schema and the same gate, so a leak cannot move to a different tool to get through.
- Consent memory: `src/consent_memory.py` learns one standing rule per unnecessary field seen in run 1. Six rules are stored in `data/synthetic/standing_rules.json`: health_note, screenshot_text, salary_note, family_note, transcript_note, partner_health_note. Run 2 auto-redacts fields covered by a rule instead of asking again, batches low-risk asks, and flags fatigue above 50 asks per 100 calls (`DEFAULT_THRESHOLD_ASKS_PER_100 = 50.0`).
- Eval is never one blended number: `src/eval.py` reports precision and recall per tool and per modality (`per_tool`, `per_modality`), plus asks per 100 calls, unit cost, and leak rate. Text, image, and audio are each scored 1.0 precision and 1.0 recall live.
- Held-out discipline: the checker and the codebook are frozen before held-out scoring. `src/eval.py` (`held_out_score`) reports held-out failures only. Code is not changed in response to a held-out failure.
- Hang fix, built after a real failure: a live run once stalled with no output for over 25 minutes. The fix is in the code: the OpenAI client has `timeout=60.0, max_retries=1` in `src/client.py`, per-trace progress prints with `flush=True` in both entry points, pipeline retries log each attempt, and the workflow runs `python -u` with `timeout-minutes: 5` per step in `.github/workflows/live-check.yml`. The fix is robustness for future runs; live runs 1 and 2 below succeeded on the code before it.

### Demo, 25 percent

- Try it live: Consent OS Live Demo, the interactive artifact submitted with this entry. It is a replay of playbook v1.1, not a live Ember call.
- Watch it: `demo/consent-os-demo-v2.mp4`, 2 minutes 52 seconds, 20 scenes. It opens on the interactive demo, then shows real terminal output, real code, and the live numbers.
- Live verified numbers, from GitHub Actions artifacts, not from dry runs:
  - Run 1, run [46767456179](https://github.com/divya-run/consent-os/actions/runs/46767456179): 3 calls, 10 fields, precision 1.0, recall 1.0, leak rate 0.0, asks 3 (100.0 per 100 calls), cost $0.00068865.
  - Run 2, run [46775366856](https://github.com/divya-run/consent-os/actions/runs/46775366856), 53 seconds, success: first check 5 calls, 14 fields, precision 1.0, recall 1.0, leak rate 0.0, asks 5, cost $0.00094500. Second check run 1 (no memory): asks 5, cost $0.00095864. Second check run 2 (with consent memory): asks 0 (0.0 per 100 calls), cost $0.00093664. Total run 2 cost $0.00284028 over 15 Ember calls.
  - Asks fell from 100 to 0 per 100 calls while the leak rate stayed at 0.0 and precision and recall stayed at 1.0.
  - Total live spend across both runs: $0.00352893, under the $10 cap.
- The full prompt and token trace is in `submission/`: `submission/live-run-1/` and `submission/live-run-2/` hold the exact eval summaries, ledgers, audit logs, and manifests downloaded from the Actions artifacts, with hashes matched.

## What is in this repo

- `src/client.py`: the Ember API client, OpenAI SDK, prompt caching, pre-flight token counting, usage reading.
- `src/ledger.py`: append-only cost ledger with a hard in-code budget stop.
- `src/mcp_plugin.py`: MCP-style plug-in registry for tool families (asana, calendar, email, slack/chat, drive/docs), one register_tool_family plus route, same worker schema and same gate.
- `src/consent_memory.py`: consent memory, standing rules learned from run 1, auto-redact of routine fields, batched low-risk asks, fatigue-aware threshold.
- `src/worker.py`: the worker check, structured JSON schema, Pydantic validation, offline stub for testing. The stub cites C4 for multimodal fields and C5 for unnecessary sensitive fields to an external recipient.
- `src/gate.py`: the interceptor, allow, redact, or ask per field, audit log written before the effect. The audit log is append-only, entries are only added, never overwritten or truncated, and `AuditLog.verify()` checks every entry was recorded before its effect.
- `src/planner.py`: code-only planner, splits traces into owned shards, writes worker briefs.
- `src/pipeline.py`: batch worker template, batch 8, retry, resumable JSONL manifest.
- `src/eval.py`: precision and recall, asks per 100 calls, held-out scoring with no code changes in response.
- `agents/agents.json`: the worker contract.
- `playbook/v1.json`: policy playbook v1.1, general workplace, 5 clauses C1 to C5.
- `data/synthetic/traces.jsonl`: 5 synthetic leak scenarios, synthetic personas only, no real personal data. Trace 04 is an image screenshot shared to an external client, trace 05 is meeting audio sent over chat to an external vendor.
- `data/synthetic/standing_rules.json`: standing rules learned from run 1, synthetic only, written by `run_second_check.py`.
- `demo/dashboard.py`: prints cost, checks run, leak rate, asks per 100, cached ratio, and the Phase 2 second-run comparison when it exists.
- `run_first_check.py`: dry-run entry point, offline by default.
- `run_second_check.py`: Phase 2 entry point, dry-run only, runs the same traces twice, once without memory and once with it, and prints both side by side.

## Setup

1. Copy the example env file and fill in your own key. Never commit `.env`.

```
cp .env.example .env
```

2. Create a virtual environment and install dependencies. System Python on this machine is externally managed, so use a venv.

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Run all commands below with `.venv/bin/python3` in place of `python3`, or activate the venv first with `source .venv/bin/activate`.

3. Billing setup is required on dev.meta.ai before API calls work, even with the $10 hackathon credits. A team admin adds a payment method in Billing, then creates an API key. The key format is `LLM|{numeric_id}|{secret}`.

## How to run the first check

Dry run, no API call, no spend. This is the default and the safe first step.

```
python3 run_first_check.py
```

It loads the 5 synthetic traces, runs the gate with the offline deterministic checker, writes `outputs/eval_summary.json` and `outputs/ledger.jsonl`, and prints an eval summary.

Live run, only after the dry run passes and you have set your key in the environment. The key is never typed in this repo.

```
export MODEL_API_KEY="LLM|..."
python3 run_first_check.py --live
```

Live runs are capped by the ledger. The default stop is $8.00, set by `BUDGET_STOP_USD` in `.env`.

Check the dashboard after a run.

```
python3 demo/dashboard.py
```

## Phase 1: workspace coverage

Phase 1 adds tool families and multimodal checks on the same gate and the same worker schema.

- `src/mcp_plugin.py` registers five tool families: asana, calendar, email, slack/chat, and drive/docs. `route(trace)` maps a tool call to its family and raises on an unknown tool. A new family is one `register_tool_family` call, not a new checker. `run_first_check.py` routes every trace through the registry before it runs.
- Two multimodal traces join the three text traces. Trace 04 is a screenshot shared through Drive to an external client, modality image, with a synthetic health note in the screenshot text. Trace 05 is a meeting transcript sent over Slack to an external vendor, modality audio, with synthetic salary info in the transcript note. Both are checked as text fields with their modality recorded, and eval reports precision and recall per modality.
- Playbook v1.1 keeps C1, C2, and C3 and adds C4, multimodal content is checked field by field in the same schema with its modality recorded, and C5, unnecessary sensitive fields to an external recipient are held for ask and never sent without confirmation.
- The audit log is append-only. `src/gate.py` only ever appends entries, never overwrites or truncates the file, and every entry is written before the effect it records, stamped with the policy decision and an idempotency key. `AuditLog.verify()` reads the log back and checks every entry was recorded before its effect. The first check prints the verification result.

## Phase 2: consent memory

Phase 2 proves the gate asks less the second time without leaking more.

Run the second check, dry-run only, offline, no API call, no spend.

```
python3 run_second_check.py
```

It runs the same 5 traces twice. Run 1 has no memory. Run 2 has consent memory enabled: standing rules learned from run 1 auto-redact routine unnecessary fields, low-risk asks are batched into one grouped ask, and a fatigue-aware threshold of 50 asks per 100 calls flags when asks are too frequent. The rules are written to `data/synthetic/standing_rules.json`, synthetic only.

Dry-run proof numbers, from `outputs/phase2_comparison.json`:

- Run 1, no memory: precision 1.0, recall 1.0, leak rate 0.0, asks 5, 100.0 per 100 calls, cost $0.00000000.
- Run 2, with memory: precision 1.0, recall 1.0, leak rate 0.0, asks 0, 0.0 per 100 calls, cost $0.00000000.
- Standing rules learned: 6 (health_note, screenshot_text, salary_note, family_note, transcript_note, partner_health_note).
- Per modality, both runs: text 1.0 precision and 1.0 recall, image 1.0 and 1.0, audio 1.0 and 1.0.
- Asks fell from 100.0 to 0.0 per 100 calls while the leak rate stayed at 0.0.

These are dry-run numbers from the deterministic checker stub. They prove the pipeline, the gate, the memory, and the eval wiring work. They do not mean Ember will score 1.0 live. The live run is the same code with `--live` on `run_first_check.py`.

## The $10 guardrail

Meta's spend-limit alert only sends an email. It does not stop usage, and there is no platform hard cap. This repo builds its own guardrail.

- Every generation call is preceded by `POST /v1/responses/input_tokens`. If the count is over `MAX_INPUT_TOKENS` (default 180000), the call is rejected, split, or summarised first. Crossing 200000 input tokens reprices the whole request at the long-context rates, cached tokens included.
- After every call, cost is computed from the response `usage` object and appended to an append-only ledger. The run stops when the cumulative total reaches `BUDGET_STOP_USD`.
- Prompt caching is automatic prefix caching. Stable content goes first: system prompt, playbook, worker brief, schema, examples. Variable tool-call payload goes last. No timestamp or request ID goes early. One stable `prompt_cache_key` is sent per playbook, never per user or per request.
- Every Ember call sets reasoning effort to `minimal` explicitly. The default is `max`, which is the most expensive and slowest setting.
- Output is capped at 1200 tokens per worker check in the pipeline template.

Ember pricing used by the ledger, per 1M tokens. Up to 200k input tokens: cached $0.004, input $0.10, output $0.50. Over 200k input tokens: cached $0.012, input $0.30, output $1.50. At the cached example mix in the Meta docs, one check is about $0.000062.

## Held-out discipline

The checker and the codebook are frozen before held-out scoring. `src/eval.py` reports held-out failures only. Do not change code in response to a held-out failure. Changing code turns the held-out set into another development set.

## Synthetic data only

All personas, names, health details, salary figures, and messages in `data/synthetic/` are invented for testing. Never put real personal data in this repo.
