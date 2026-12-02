# Consent OS demo video script

Total length: 3 minutes. No em dashes in this script.
All people, names, health details, salary figures, and messages in the demo are synthetic. No real personal data is used.

## How to use this script

Read the narration lines out loud. Show the on-screen text exactly as written in the cues.
Numbers are labeled LIVE in the script and on screen. All numbers in this video are live Muse Ember numbers from GitHub Actions runs 1 and 2. Do not swap the labels.

## Numbers used in this video

Live run 1, verified from the GitHub Actions artifact, run 46767456179:
- Model: muse-ember-1.0
- Tool calls: 3
- Fields checked: 10
- Precision: 1.0
- Recall: 1.0
- Leak rate: 0.0
- Asks: 3, asks per 100 calls: 100.0
- Cost: $0.00068865 total for 3 calls
- Input tokens: 1,185. Output tokens: 1,234. Cached tokens: 488.

Live run 2, verified from the GitHub Actions artifact, run 46775366856, Dec 1, 2026, 53 seconds, success:
- First check: 5 tool calls, 14 fields, precision 1.0, recall 1.0, leak rate 0.0, asks 5, asks per 100 calls 100.0, cost $0.00094500 over 5 calls
- Second check run 1, no memory: 5 tool calls, 14 fields, precision 1.0, recall 1.0, leak rate 0.0, asks 5, asks per 100 calls 100.0, cost $0.00095864 over 5 calls
- Second check run 2, with consent memory: 5 tool calls, 14 fields, precision 1.0, recall 1.0, leak rate 0.0, asks 0, asks per 100 calls 0.0, cost $0.00093664 over 5 calls
- Total run 2 live cost: $0.00284028 over 15 Ember calls
- Standing rules learned: health_note, screenshot_text, salary_note, family_note, transcript_note, partner_health_note

## Beat 1, 0:00 to 1:00, leak then gate

On-screen text: "Your agent leaks before you notice. Consent OS checks every field first."

Narration: "Agents do not need an attacker to leak. They leak through normal tool calls. Consent OS sits between the agent and the tool. It checks every field, for the task, the recipient, and the policy, and it decides allow, redact, or ask, field by field."

Shot: terminal, run the first check. Show the three synthetic traces.

Narration: "First, an Asana task. The health note is not needed for a launch checklist, so the gate redacts it and the task still goes through."

On-screen text: "Asana: health_note redacted. Task sent."

Narration: "Next, a calendar invite to an outside vendor. The salary note and the family note are not needed, so the gate pauses and asks."

On-screen text: "Calendar: salary_note and family_note paused. Ask before sending."

Narration: "Then an email to an outside client. The partner health note is not needed, so the gate pauses and asks."

On-screen text: "Email: partner_health_note paused. Ask before sending."

Narration: "This is a live run, not a slide. Three calls on Muse Ember, precision 1.0, recall 1.0, leak rate 0.0, cost $0.00068865."

On-screen text: "LIVE, Muse Ember, precision 1.0, recall 1.0, leak 0.0, cost $0.00068865 for 3 calls."

## Beat 2, 1:00 to 2:00, swarm across the workspace

On-screen text: "One gate is not enough. The whole workspace needs the same rule."

Narration: "The same gate covers the whole workspace through one MCP plug-in. Five tool families: Asana, calendar, email, Slack, and Drive. The same schema checks every family, so a leak cannot move to a different tool to get through."

Shot: repo README and src/mcp_plugin.py, showing the five families.

Narration: "It is not text only. A screenshot shared on Drive is checked the same way, field by field, and the health text in the image is redacted. A meeting transcript sent on Slack is checked the same way, and the salary note in the transcript is redacted."

On-screen text: "Image: screenshot_text redacted. Audio: transcript_note redacted."

Narration: "Every decision cites a clause from playbook v1.1. C1 allows only necessary fields. C2 covers health. C3 covers salary, family, and money. C4 says image and audio use the same schema. C5 says outside recipients wait for an ask."

On-screen text: "Playbook v1.1, clauses C1 to C5."

Narration: "And the audit log is written before the tool runs, never after. If the log is missing, the effect does not happen."

On-screen text: "Audit log written before effect. 14 of 14 entries verified."

Shot: audit.jsonl in the terminal, showing recorded_before_effect true.

## Beat 3, 2:00 to 3:00, second run with consent memory

On-screen text: "LIVE. Asks should fall. Leaks must not rise."

Narration: "Asking every time is its own problem. That is consent fatigue. So Consent OS remembers. After the first run, it learns standing rules for routine fields, and it auto-redacts them instead of asking again."

Shot: terminal, run the second check. Show run 1 and run 2 side by side.

Narration: "This part is live, on Muse Ember, in GitHub Actions run 46775366856. In run 1, with no memory, asks are 100 per 100 calls. In run 2, with memory, asks are 0 per 100 calls. The leak rate stays at 0.0 in both runs. Precision and recall stay at 1.0."

On-screen text: "LIVE: asks 100 per 100 down to 0 per 100. Leak still 0.0."

Narration: "That is the whole point of consent memory. The same fields, the same tools, the same policy, and the asks disappear because the routine decisions are already remembered and auto-redacted."

On-screen text: "LIVE run 2: asks 100 per 100 down to 0 per 100. Total cost $0.00284028 for 15 calls."

Narration: "Consent OS: small model, small cost, every field checked, every decision logged. The repo, the live trace, and the cost ledger are linked below."

On-screen text: "Consent OS. Repo: github.com/divya-run/consent-os. Live run 2 cost: $0.00284028 for 15 calls."

## Shot list

1. Terminal, first check, three traces, gate outcomes redacted, paused, paused.
2. Dashboard, demo/dashboard.py, cost, leak rate, asks per 100.
3. GitHub Actions run page, live run 1, success, run 46767456179.
4. Repo README, github.com/divya-run/consent-os, files and workflow.
5. Terminal, second check, run 1 and run 2 side by side, asks falling, leak at 0.0.
6. Playbook v1.1, clauses C1 to C5, and audit.jsonl, recorded_before_effect true.

## Recording notes

- Keep the terminal font large enough to read at video size.
- Pause on each on-screen number for at least two seconds.
- Say LIVE out loud every time a number appears.
- Do not show any API key on screen. The key lives only in the GitHub secret, never in the video, the repo, or the trace files.
