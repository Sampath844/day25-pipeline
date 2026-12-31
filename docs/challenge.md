# Day 25 Challenges

---

# Challenge A: The monitor page and alerts

## What we are building

Turn JSONL request logs into a monitor summary, group-by tables and threshold alerts. The Streamlit page draws the summary, time and cost charts, prompt-version table, and alert lines from `src/monitor.py`.

```mermaid
flowchart LR
    L[golden, incident, or live JSONL] --> R[load_logs: ask events, timestamps, store IDs]
    R --> S[summary: errors, p95, costs, wrong numbers]
    R --> G[by hour and prompt version]
    S --> A[check configured alert limits]
    S --> P[Streamlit metric cards]
    G --> C[time and cost charts + version table]
    A --> P
```

## Files

- **You edit:** `src/monitor.py` (`load_logs`, `summary`, `by_group`, `check_alerts`)
- **Read-only:** `tests/test_a_monitor.py`, `config/alerts.json`, `app/monitor_app.py`, `src/llm.py`
- **Run scripts:** `scripts/run_golden.py`, `scripts/monitor_report.py`

## Run and output

```bash
python -m pytest -k test_a_
# 5 passed, 29 deselected

python -m scripts.run_golden
# 20 questions, 20 ok, 20 right numbers (stand-in)

python -m scripts.monitor_report
# Log: logs/golden.jsonl
# requests 20, errors 0, error_rate_pct 0.0, p95_ms 1310
# cost_total_usd 0.001788, cost_per_question_usd 0.000089
# wrong_numbers 0; No alerts.

python -m scripts.monitor_report logs/incident_night.jsonl
python -m streamlit run app/monitor_app.py
```

The incident log has 139 requests, one error, p95 of 2351 ms, average cost of $0.000432 per question, and four wrong-number answers. It raises the expected alerts:

```text
ALERT p95_ms: 2351 > 2000
ALERT cost_per_question_usd: 0.000432 > 0.0002
```

In the incident's hourly table, cost per question rises at 30 Dec 21:00 from $0.000089 at 20:00 to $0.000537; the prompt changes from v1 to v2. There is no wrong-number alert because `wrong_numbers` is not configured in `config/alerts.json`.

## Stand-in versus live

The `--live` commands were run, but this environment reported that `AZURE_OPENAI_ENDPOINT` and `AZURE_OPENAI_API_KEY` are not configured, so they used the stand-in. The live log has v1 at $0.000089 and v2 at $0.000597 per question, about 6.68 times by unrounded average costs (about 6.7 times from the displayed values), close to the stand-in's 6.6 times. The `tokens_in` field explains the increase: the stand-in averaged 92.9 input tokens for v1 and 1,362.3 for v2, which sends the whole facts table. This is not evidence about the real Azure model; rerun with the VM credentials set in the environment to compare the real model.

## Check questions (plain answers)

1. **At which hour did cost per question jump, and from what to what?**
   - At 30 Dec 21:00, from $0.000089 in the previous hour to $0.000537. The same hour-by-hour table shows p95 increasing from 1296 ms to 2345 ms as traffic switches to prompt v2.

2. **Why are there no alert lines for the four wrong numbers?**
   - The summary reports `wrong_numbers: 4`, but `config/alerts.json` has no `wrong_numbers` threshold. `check_alerts` skips metrics without a configured limit, so only p95 and cost alert.

3. **How much more does v2 cost, and what explains the difference?**
   - In the stand-in fallback log, v2 averages $0.000597 per question versus $0.000089 for v1, about 6.68 times using unrounded averages. The higher `tokens_in` for v2 explains the increase; it includes the full facts table instead of just one store's facts. No real-model comparison was possible without Azure credentials.

---

# Challenge B: Stop v2 for good

## Local implementation and checks

`ops/branch_protection.json` now matches the five jobs in `.github/workflows/pre-pr.yml`:
`lint`, `test`, `evaluate`, `scan`, and `document`. It requires the branch to be up to date,
enforces the rule for admins, requires one approval, and disables force pushes and branch
deletion. `python -c 'from scripts.check_ready import check; print(check("R8"))'` reports
`R8 PASS`.

With the approved v1 in `config/app.json`, `python -m scripts.pre_pr` reports all five
stages passing and `READY FOR PR`. To exercise the rejection path, v2 was selected locally
and the same command stopped at `evaluate`:

```text
PASS  lint
PASS  test        14 passed
FAIL  evaluate    EVAL GATE BLOCKED: wrong numbers: 3; cost per question up 571%; p95 up 81%
skip  scan
skip  document
NOT READY
```

The config was restored to v1 and the full pre-PR chain passed again. This demonstrates the
local gate behavior; it does not prove that GitHub has the rule enabled.

## Rollback and audit

Ran:

```bash
python -m scripts.promote rollback prod v1 --reason "v2 raised cost 571%, p95 81%, and returned wrong numbers; restore approved v1"
```

`python -m scripts.promote status` now reports prod on v1 (dev and staging remain on v2).
`logs/audit.jsonl` records user `learner`, action `rollback`, environment `prod`,
`v2 -> v1`, and the reason above. This command updates the repository's simulated
environment configuration; it is not evidence that an external live deployment has changed.
For an actual store, verify the deployed prompt version and run a read-only smoke/golden
check, then watch errors, wrong numbers, latency, and cost for the next hour.

## GitHub evidence still required

A separate public repository, `Sampath844/day25-pipeline`, was created; the invitation
to collaborator `N1sChaLLL` is pending. The FDE-Forge GitHub repository was not made
public or pushed to. No source has been pushed to the new repository, so its `main`
branch protection, v2 PR, and authentic `results/protection.png` /
`results/pr_blocked.png` screenshots are still outstanding. The screenshots must show the
live rule and the PR's blocked `evaluate` check, not a mock-up. Consequently,
`python -m pytest -k test_b_` currently reports two passed and one failed because the
screenshots are not present.
