"""Build ``kairat_player_pass_stats.csv`` — passes per 90 and pass accuracy for Kairat.

Aggregates StatsBomb ``Pass`` events from ``data/raw/statsbomb/league_phase`` across
all Kairat UCL league-phase matches; joins minutes and position from
``league_player_metrics.csv``.

A completed pass is one with no ``pass.outcome`` (StatsBomb convention).
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd

from name_map import get_display_name

ROOT = Path(__file__).resolve().parents[1]

MATCHES_CSV = ROOT / "data" / "raw" / "matches.csv"
EVENTS_DIR = ROOT / "data" / "raw" / "statsbomb" / "league_phase"
LEAGUE_FILE = ROOT / "data" / "processed" / "analysis3" / "league_player_metrics.csv"
OUTPUT_CSV = ROOT / "data" / "processed" / "analysis3" / "kairat_player_pass_stats.csv"

TARGET_TEAM = "Kairat"


def is_completed_pass(event: dict[str, Any]) -> bool:
    """True when ``pass.outcome`` is absent (StatsBomb completed pass)."""
    return (event.get("pass") or {}).get("outcome") is None


def load_match_events(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    return data if isinstance(data, list) else []


def aggregate_pass_counts() -> dict[str, dict[str, int]]:
    """Sum pass attempts and completions per player (StatsBomb full names)."""
    totals: dict[str, dict[str, int]] = defaultdict(lambda: {"attempted": 0, "completed": 0})

    with MATCHES_CSV.open(encoding="utf-8") as handle:
        k_rows = [
            row
            for row in csv.DictReader(handle)
            if row["home"] == TARGET_TEAM or row["away"] == TARGET_TEAM
        ]

    for row in k_rows:
        path = EVENTS_DIR / f"{row['statsbomb']}.json"
        if not path.exists():
            continue

        for event in load_match_events(path):
            team_name = (event.get("team") or {}).get("name")
            if team_name != TARGET_TEAM:
                continue

            event_type = event.get("type") or {}
            if event_type.get("id") != 30 and event_type.get("name") != "Pass":
                continue

            player_name = (event.get("player") or {}).get("name")
            if not player_name:
                continue

            totals[player_name]["attempted"] += 1
            if is_completed_pass(event):
                totals[player_name]["completed"] += 1

    return dict(totals)


def build_table() -> pd.DataFrame:
    pass_by_player = aggregate_pass_counts()
    league = pd.read_csv(LEAGUE_FILE)
    kairat = league[league["team"] == TARGET_TEAM].copy()

    rows = []
    for _, r in kairat.iterrows():
        full = str(r["player"])
        st = pass_by_player.get(full, {"attempted": 0, "completed": 0})
        attempted = st["attempted"]
        completed = st["completed"]
        minutes = float(r["minutes"])
        p90 = round(attempted * 90 / minutes, 2) if minutes > 0 else 0.0
        acc = round(100 * completed / attempted, 2) if attempted > 0 else None

        rows.append(
            {
                "player": full,
                "display_name": get_display_name(full),
                "position": r["position"],
                "minutes": round(minutes, 2),
                "matches": int(r["matches"]),
                "passes_attempted": attempted,
                "passes_completed": completed,
                "passes_per90": p90,
                "pass_acc_pct": acc,
            }
        )

    out = pd.DataFrame(rows)
    return out.sort_values(["passes_per90", "player"], ascending=[False, True]).reset_index(
        drop=True
    )


def main() -> None:
    out = build_table()
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUTPUT_CSV, index=False)
    zeros = int((out["passes_attempted"] == 0).sum())
    print(f"Saved {len(out)} rows to {OUTPUT_CSV}")
    print(f"Players with zero StatsBomb pass events: {zeros}")
    print("\nTop 5 by passes_per90:")
    print(
        out[["display_name", "passes_per90", "pass_acc_pct"]]
        .head(5)
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
