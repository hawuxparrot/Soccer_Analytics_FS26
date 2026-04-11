"""
Attribute team-playstyle features back to Kairat players.

Inputs:
- team-match features CSV (for match_id list)
- cluster assignments CSV (to group Kairat matches by cluster)
- StatsBomb event JSON directory

Outputs:
- overall Kairat player contributions (counts + per90)
- per-cluster Kairat player contributions (counts + per90)

Definitions match the team feature extraction (progressive passes, box touches, etc.).

Deliverable: run from repo root; imports ROOT from team_match_features.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd

from team_match_features import ROOT


def parse_args() -> argparse.Namespace:
    """Parse CLI for Kairat player contributions by cluster or team-style cluster."""
    p = argparse.ArgumentParser(description="Compute Kairat player contributions by cluster.")
    p.add_argument(
        "--features",
        type=Path,
        default=ROOT / "team_match_features.csv",
        help="Team-match features CSV.",
    )
    p.add_argument(
        "--clusters",
        type=Path,
        default=ROOT / "cluster_assignments_kmeans.csv",
        help="Per-match cluster CSV (match_id, team_name, cluster). Used if --match-style-clusters not set.",
    )
    p.add_argument(
        "--match-style-clusters",
        type=Path,
        default=None,
        help=(
            "Optional: team_match_style_clusters.csv from combined viz "
            "(match_id, team_name, style_cluster). Overrides --clusters for grouping; "
            "writes kairat_player_contributions_by_team_cluster.csv."
        ),
    )
    p.add_argument(
        "--events-dir",
        type=Path,
        default=Path("data/statsbomb/league_phase"),
        help="Directory with one <statsbomb_id>.json per match.",
    )
    p.add_argument(
        "--team",
        type=str,
        default="Kairat",
        help='Team name as in event["team"]["name"] (default: Kairat).',
    )
    p.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT,
        help="Output directory for player contribution CSVs (interim / reusable).",
    )
    return p.parse_args()


def load_events(path: Path) -> list[dict[str, Any]]:
    """Load StatsBomb match JSON as a list of event dicts.

    Args:
        path: ``{match_id}.json`` under ``data/statsbomb/...``.

    Returns:
        Event list, or empty if the file root is not a JSON array.
    """
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def event_time_minutes(e: dict[str, Any]) -> float:
    """Minutes from kickoff for one event (``minute`` + ``second``)."""
    return float(e.get("minute", 0)) + float(e.get("second", 0)) / 60.0


def match_duration_minutes(events: list[dict[str, Any]]) -> float:
    """Latest event time in the match (for minutes weighting).

    Args:
        events: Full event array for one match.

    Returns:
        Max clock time in minutes, or ``90.0`` if empty.
    """
    if not events:
        return 90.0
    return max(event_time_minutes(e) for e in events)


def in_either_penalty_box(loc: list[float] | None) -> bool:
    """See ``team_playstyle_features.in_either_penalty_box`` (120×80 m pitch)."""
    if not loc or len(loc) < 2:
        return False
    x, y = float(loc[0]), float(loc[1])
    if not (18.0 <= y <= 62.0):
        return False
    return x >= 102.0 or x <= 18.0


def is_progressive_pass(event: dict[str, Any]) -> bool:
    """10 m forward pass (aligned with team feature extraction)."""
    loc = event.get("location")
    if not loc or len(loc) < 2:
        return False
    p = event.get("pass") or {}
    end = p.get("end_location")
    if not end or len(end) < 2:
        return False
    return float(end[0]) - float(loc[0]) >= 10.0


def is_progressive_carry(event: dict[str, Any]) -> bool:
    """10 m forward carry."""
    loc = event.get("location")
    if not loc or len(loc) < 2:
        return False
    c = event.get("carry") or {}
    end = c.get("end_location")
    if not end or len(end) < 2:
        return False
    return float(end[0]) - float(loc[0]) >= 10.0


def is_completed_pass(event: dict[str, Any]) -> bool:
    """Completed pass: missing ``pass.outcome``."""
    p = event.get("pass") or {}
    return p.get("outcome") is None


def is_tackle_duel(event: dict[str, Any]) -> bool:
    """Tackle duel subtype (see team feature script)."""
    if (event.get("type") or {}).get("name") != "Duel":
        return False
    duel = event.get("duel") or {}
    dname = (duel.get("type") or {}).get("name") or ""
    return dname.lower() == "tackle"


def aggregate_player_match(events: list[dict[str, Any]], team: str) -> dict[str, dict[str, int]]:
    """Per-player raw counts for one match and one team (subset of team-level metrics).

    Args:
        events: Full event list.
        team: ``team.name`` to filter.

    Returns:
        Nested dict ``player -> metric -> count``.
    """
    counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for e in events:
        if e.get("team", {}).get("name") != team:
            continue
        player = (e.get("player") or {}).get("name")
        if not player:
            continue
        typ = (e.get("type") or {}).get("name") or ""
        loc = e.get("location")

        if typ == "Pass":
            counts[player]["pass_attempts"] += 1
            if is_completed_pass(e):
                counts[player]["pass_completed"] += 1
            if is_progressive_pass(e):
                counts[player]["progressive_passes"] += 1
        elif typ == "Carry":
            counts[player]["carries"] += 1
            if is_progressive_carry(e):
                counts[player]["progressive_carries"] += 1
        elif typ == "Pressure":
            counts[player]["pressures"] += 1
        elif typ == "Shot":
            counts[player]["shots"] += 1

        if is_tackle_duel(e):
            counts[player]["tackles"] += 1

        if loc and in_either_penalty_box(loc):
            counts[player]["touches_in_box"] += 1
    return counts


def merge_counts(dst: dict[str, dict[str, int]], src: dict[str, dict[str, int]]) -> None:
    """Add integer counts from ``src`` into ``dst`` in place."""
    for player, d in src.items():
        for k, v in d.items():
            dst[player][k] += int(v)


def main() -> None:
    """CLI: aggregate Kairat player stats overall and by cluster from events + cluster CSV."""
    args = parse_args()
    if not args.features.exists():
        raise FileNotFoundError(f"Missing input: {args.features}")

    use_team_style = args.match_style_clusters is not None and args.match_style_clusters.exists()
    cluster_src = args.match_style_clusters if use_team_style else args.clusters
    if not cluster_src.exists():
        raise FileNotFoundError(f"Missing input: {cluster_src}")
    if not args.events_dir.exists():
        raise FileNotFoundError(f"Events dir missing: {args.events_dir}")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    feats = pd.read_csv(args.features)
    cl = pd.read_csv(cluster_src)
    cluster_col = "style_cluster" if use_team_style and "style_cluster" in cl.columns else "cluster"
    if cluster_col not in cl.columns:
        raise KeyError(f"Expected '{cluster_col}' or 'cluster' column in {cluster_src}")
    if not {"match_id", "team_name"}.issubset(cl.columns):
        raise KeyError("Cluster CSV must include 'match_id' and 'team_name'.")

    # Kairat team-matches
    k_rows = cl[cl["team_name"] == args.team][["match_id", cluster_col]].copy()
    k_rows = k_rows.rename(columns={cluster_col: "cluster"})
    if k_rows.empty:
        raise ValueError(f"No rows for team_name == '{args.team}' in clusters CSV.")

    match_to_cluster = dict(zip(k_rows["match_id"].astype(str), k_rows["cluster"]))
    match_ids = sorted(match_to_cluster.keys())

    # Aggregate contributions
    overall_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    cluster_counts: dict[int, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))

    total_minutes = 0.0
    minutes_by_cluster: dict[int, float] = defaultdict(float)

    missing: list[str] = []
    for mid in match_ids:
        path = args.events_dir / f"{mid}.json"
        if not path.exists():
            missing.append(path.name)
            continue
        events = load_events(path)
        minutes = match_duration_minutes(events)
        total_minutes += minutes
        c = int(match_to_cluster[mid])
        minutes_by_cluster[c] += minutes

        pc = aggregate_player_match(events, args.team)
        merge_counts(overall_counts, pc)
        for player, d in pc.items():
            for k, v in d.items():
                cluster_counts[c][player][k] += int(v)

    metric_keys = [
        "pass_attempts",
        "pass_completed",
        "progressive_passes",
        "carries",
        "progressive_carries",
        "pressures",
        "tackles",
        "shots",
        "touches_in_box",
    ]

    def to_df(counts: dict[str, dict[str, int]], minutes: float) -> pd.DataFrame:
        rows = []
        for player, d in counts.items():
            row: dict[str, Any] = {"player": player, "minutes": minutes}
            for k in metric_keys:
                row[k] = int(d.get(k, 0))
            if minutes > 0:
                for k in metric_keys:
                    row[f"{k}_per90"] = round(90.0 * row[k] / minutes, 4)
            else:
                for k in metric_keys:
                    row[f"{k}_per90"] = None
            # pass completion at player level
            if row["pass_attempts"] > 0:
                row["pass_completion_rate"] = round(row["pass_completed"] / row["pass_attempts"], 4)
            else:
                row["pass_completion_rate"] = None
            rows.append(row)
        df = pd.DataFrame(rows)
        if not df.empty:
            df = df.sort_values("pass_attempts", ascending=False)
        return df

    overall_df = to_df(overall_counts, total_minutes)
    overall_path = args.output_dir / "kairat_player_contributions_overall.csv"
    overall_df.to_csv(overall_path, index=False)

    by_cluster_rows = []
    for c, counts in cluster_counts.items():
        dfc = to_df(counts, minutes_by_cluster.get(c, 0.0))
        if dfc.empty:
            continue
        dfc.insert(0, "cluster", c)
        by_cluster_rows.append(dfc)

    by_cluster_df = pd.concat(by_cluster_rows, ignore_index=True) if by_cluster_rows else pd.DataFrame()
    if use_team_style:
        by_cluster_path = args.output_dir / "kairat_player_contributions_by_team_cluster.csv"
    else:
        by_cluster_path = args.output_dir / "kairat_player_contributions_by_cluster.csv"
    by_cluster_df.to_csv(by_cluster_path, index=False)

    print(f"Wrote {overall_path}")
    print(f"Wrote {by_cluster_path} (source: {cluster_src.name})")
    if missing:
        print(f"Warning: {len(missing)} missing match JSON files (e.g. {missing[:3]})")


if __name__ == "__main__":
    main()

