# Consent OS

Consent OS is a consent gate for tool-using agents. It checks every field an agent is about to send through a tool, decides allow, redact, or ask for each field, and records the decision before the tool runs. The hackathon build covers Phases 0, 1, and 2: a live gate plus swarm audit, workspace coverage with a policy playbook and an audit log, and consent memory that reduces repeated asks.

This build uses Muse Ember only. The model is `muse-ember-1.0`. There is no Wonder or Spark call in the submitted code. Planning is done by code in `src/planner.py`, not by a larger model.

## What is in this repo

- `src/client.py`: the Ember API client, OpenAI SDK, prompt caching, pre-flight token counting, usage reading.
- `src/ledger.py`: append-only cost ledger with a hard in-code budget stop.
- `src/worker.py`: the worker check, structured JSON schema, Pydantic validation, offline stub for testing.
- `src/gate.py`: the interceptor, allow, redact, or ask per field, audit log written before the effect.
- `src/planner.py`: code-only planner, splits traces into owned shards, writes worker briefs.
- `src/pipeline.py`: batch worker template, batch 8, retry, resumable JSONL manifest.
- `src/eval.py`: precision and recall, asks per 100 calls, held-out scoring with no code changes in response.
- `agents/agents.json`: the worker contract.
- `playbook/v1.json`: policy playbook v1, general workplace, 3 clauses.
- `data/synthetic/traces.jsonl`: 3 synthetic leak scenarios, synthetic personas only, no real personal data.
- `demo/dashboard.py`: prints cost, checks run, leak rate, asks per 100, cached ratio.
- `run_first_check.py`: dry-run entry point, offline by default.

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

It loads the 3 synthetic traces, runs the gate with the offline deterministic checker, writes `outputs/eval_summary.json` and `outputs/ledger.jsonl`, and prints an eval summary.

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
