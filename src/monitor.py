"""Challenge A: turn the log file into the numbers a dashboard shows, and alerts.

Plain pandas, no Streamlit here, so the tests can check every number.
app/monitor_app.py (given) draws these numbers on a page.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd


def load_logs(path) -> pd.DataFrame:
    """A1. Read a JSON-lines log file into a table. One row per "ask" line.

    Skip blank lines. Keep only rows whose event is "ask".
    Turn the ts column into real dates (pd.to_datetime), and store into whole numbers (int).
    Sort by ts, oldest first, with a fresh index.
    """
    records = [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    asks = [record for record in records if record.get("event") == "ask"]
    if asks:
        df = pd.DataFrame(asks)
    else:
        df = pd.DataFrame(columns=[
            "ts", "level", "event", "request_id", "question_id", "store", "model", "prompt_version",
            "tokens_in", "tokens_out", "cost_usd", "latency_ms", "spans", "status", "error", "numbers_ok",
        ])
    df["ts"] = pd.to_datetime(df["ts"])
    df["store"] = pd.to_numeric(df["store"]).astype(int)
    return df.sort_values("ts", kind="stable").reset_index(drop=True)


def show(v) -> str:
    """Print a number the way people read it: 0.000089, not 8.9e-05 (Python's short form)."""
    return f"{v:.6f}" if isinstance(v, float) and 0 < abs(v) < 0.01 else str(v)


def p95(values) -> int:
    """Given. The 95th percentile: 95 of every 100 values are at or below it. Whole ms."""
    return int(round(float(np.percentile(list(values), 95)))) if len(values) else 0


def summary(df: pd.DataFrame) -> dict:
    """A2. The headline numbers. Return a dict with exactly these keys, in this order:

      "requests"               number of rows (int)
      "errors"                 rows with status "error" (int)
      "error_rate_pct"         errors / requests x 100, 1 decimal (float)
      "p95_ms"                 p95 of latency_ms over ALL rows, errors included (int)
      "cost_total_usd"         sum of cost_usd, 6 decimals (float)
      "cost_per_question_usd"  cost_total / requests, 6 decimals (float)
      "wrong_numbers"          rows with status "ok" and numbers_ok False (int)
    """
    requests = int(len(df))
    errors = int(df["status"].eq("error").sum())
    cost_total = round(float(df["cost_usd"].sum()), 6)
    return {
        "requests": requests,
        "errors": errors,
        "error_rate_pct": round(errors / requests * 100, 1) if requests else 0.0,
        "p95_ms": p95(df["latency_ms"]),
        "cost_total_usd": cost_total,
        "cost_per_question_usd": round(cost_total / requests, 6) if requests else 0.0,
        "wrong_numbers": int((df["status"].eq("ok") & df["numbers_ok"].eq(False)).sum()),
    }


def by_group(df: pd.DataFrame, col: str) -> pd.DataFrame:
    """A3. The summary numbers for each value of col (for example prompt_version, or hour).

    One row per group, sorted by the group value. Columns, in this order:
    col, requests, error_rate_pct, p95_ms, cost_per_question_usd, wrong_numbers.
    Use summary() for each group. Fresh index.
    """
    columns = [col, "requests", "error_rate_pct", "p95_ms", "cost_per_question_usd", "wrong_numbers"]
    rows = []
    for group_value, group in df.groupby(col, sort=True, dropna=False):
        summ = summary(group)
        rows.append({
            col: group_value,
            "requests": summ["requests"],
            "error_rate_pct": summ["error_rate_pct"],
            "p95_ms": summ["p95_ms"],
            "cost_per_question_usd": summ["cost_per_question_usd"],
            "wrong_numbers": summ["wrong_numbers"],
        })
    return pd.DataFrame(rows, columns=columns).reset_index(drop=True)


def check_alerts(summ: dict, limits: dict) -> list[str]:
    """A4. One alert line for every limit the summary goes OVER (equal is fine).

    Check the keys in this order: error_rate_pct, p95_ms, cost_per_question_usd, wrong_numbers.
    Skip a key that is not in limits. Line format, exactly:
        "ALERT <key>: <value> > <limit>"
    Example: "ALERT p95_ms: 2367 > 2000". No alerts -> empty list.
    """
    keys = ("error_rate_pct", "p95_ms", "cost_per_question_usd", "wrong_numbers")
    return [
        f"ALERT {key}: {summ[key]} > {limits[key]}"
        for key in keys
        if key in limits and summ[key] > limits[key]
    ]


def load_limits() -> dict:
    """Given. The alert limits from config/alerts.json."""
    root = Path(__file__).resolve().parent.parent
    return json.loads((root / "config" / "alerts.json").read_text(encoding="utf-8"))
