"""
Aggregate team_match_features.csv to one row per team (season / sample totals).

Recomputes pass_completion_rate and mean_start_x_actions (action-weighted),
and per90 / per100actions from summed numerators/denominators.

Deliverable (deliverables/analysis2/): run from repo root.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd

from team_match_features import ROOT


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments for team-level aggregation."""
    p = argparse.ArgumentParser(description="Aggregate team-match features to team-level rows.")
    p.add_argument(
        "--input",
        type=Path,
        default=ROOT / "team_match_features.csv",
        help="Output from features.team_playstyle_features",
    )
    p.add_argument(
        "--output",
        type=Path,
        default=ROOT / "team_aggregate_features.csv",
        help="One row per team_name.",
    )
    return p.parse_args()


COUNT_COLS = [
    "pass_attempts",
    "pass_completed",
    "progressive_passes",
    "carries",
    "progressive_carries",
    "final_third_entries",
    "shots",
    "touches_in_box",
    "pressures",
    "pressures_att_half",
    "interceptions",
    "clearances",
    "tackles",
]


def main() -> None:
    """Aggregate ``team_match_features.csv`` to one row per ``team_name`` with recomputed rates."""
    args = parse_args()
    if not args.input.exists():
        raise FileNotFoundError(args.input)

    df = pd.read_csv(args.input)
    if "team_name" not in df.columns:
        raise KeyError("Expected column team_name")

    rows: list[dict[str, Any]] = []
    for team, g in df.groupby("team_name", sort=True):
        minutes = float(g["minutes"].sum())
        team_actions = float(g["team_actions"].sum())

        row: dict[str, Any] = {
            "team_name": team,
            "n_team_matches": int(len(g)),
            "minutes": round(minutes, 3),
            "team_actions": int(team_actions),
        }

        for c in COUNT_COLS:
            row[c] = int(g[c].fillna(0).sum())

        pa = row["pass_attempts"]
        pc = row["pass_completed"]
        row["pass_completion_rate"] = None if pa <= 0 else round(pc / pa, 4)

        # Weighted mean of per-match mean_start_x by (pass_attempts + carries) per match
        w = (g["pass_attempts"].fillna(0) + g["carries"].fillna(0)).astype(float)
        mx = g["mean_start_x_actions"]
        valid = mx.notna() & (w > 0)
        if valid.any():
            row["mean_start_x_actions"] = round(
                float((mx[valid] * w[valid]).sum() / w[valid].sum()), 3
            )
        else:
            row["mean_start_x_actions"] = None

        if minutes > 0:
            for k in (
                "pass_attempts",
                "progressive_passes",
                "carries",
                "progressive_carries",
                "final_third_entries",
                "shots",
                "touches_in_box",
                "pressures",
                "pressures_att_half",
                "interceptions",
                "clearances",
                "tackles",
            ):
                row[f"{k}_per90"] = round(90.0 * float(row[k]) / minutes, 4)
        else:
            for k in (
                "pass_attempts",
                "progressive_passes",
                "carries",
                "progressive_carries",
                "final_third_entries",
                "shots",
                "touches_in_box",
                "pressures",
                "pressures_att_half",
                "interceptions",
                "clearances",
                "tackles",
            ):
                row[f"{k}_per90"] = None

        if team_actions > 0:
            for k in (
                "pass_attempts",
                "progressive_passes",
                "carries",
                "progressive_carries",
                "final_third_entries",
                "shots",
                "touches_in_box",
                "pressures",
                "pressures_att_half",
                "interceptions",
                "clearances",
                "tackles",
            ):
                row[f"{k}_per100actions"] = round(100.0 * float(row[k]) / team_actions, 4)
        else:
            for k in (
                "pass_attempts",
                "progressive_passes",
                "carries",
                "progressive_carries",
                "final_third_entries",
                "shots",
                "touches_in_box",
                "pressures",
                "pressures_att_half",
                "interceptions",
                "clearances",
                "tackles",
            ):
                row[f"{k}_per100actions"] = None

        rows.append(row)

    out = pd.DataFrame(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.output, index=False)
    print(f"Wrote {len(out)} teams to {args.output}")


if __name__ == "__main__":
    main()
