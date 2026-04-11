"""
Analyze player passing performance from local StatsBomb event JSON files.

This script follows the same data access pattern used in notebooks/exploration/01_passes.ipynb:
1) read match metadata from CSV (with a StatsBomb match-id column)
2) load one JSON file per match id from a local folder
3) iterate through events and keep pass events
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd

from .paths import PASSES_PROCESSED


def parse_args() -> argparse.Namespace:
    """Parse CLI for pass vs team benchmark extraction."""
    parser = argparse.ArgumentParser(
        description=(
            "Build per-player passing metrics and compare them to team averages "
            "from local StatsBomb event files."
        )
    )
    parser.add_argument(
        "--matches-csv",
        type=Path,
        default=Path("data/matches.csv"),
        help="Path to match metadata CSV (default: data/raw/matches.csv).",
    )
    parser.add_argument(
        "--events-dir",
        type=Path,
        default=Path("data/statsbomb/league_phase"),
        help="Directory with one <statsbomb_match_id>.json file per match.",
    )
    parser.add_argument(
        "--statsbomb-column",
        type=str,
        default="statsbomb",
        help="Column name in matches CSV containing StatsBomb match ids.",
    )
    parser.add_argument(
        "--team",
        type=str,
        default=None,
        help="Optional team name filter (e.g., Kairat).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PASSES_PROCESSED / "player_pass_vs_team.csv",
        help="Output CSV path (default: data/processed/passes/).",
    )
    return parser.parse_args()


def is_completed_pass(event: dict[str, Any]) -> bool:
    """Whether a StatsBomb pass is completed (no ``pass.outcome``).

    Args:
        event: Event dict expected to have a ``pass`` object.

    Returns:
        True if ``pass.outcome`` is absent (completed); False if an outcome is set.
    """
    pass_obj = event.get("pass", {})
    return pass_obj.get("outcome") is None


def iter_match_events(match_json_path: Path) -> list[dict[str, Any]]:
    """Load events from a single match JSON file (same schema as ``load_events`` elsewhere).

    Args:
        match_json_path: Path to ``{match_id}.json``.

    Returns:
        Top-level list of event dicts, or empty list if not a JSON array.
    """
    with match_json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        return []
    return data


def extract_pass_rows(events: list[dict[str, Any]], team_filter: str | None = None) -> list[dict[str, Any]]:
    """Expand pass events to per-player attempt/completion rows.

    Uses ``type.id == 30`` or ``type.name == "Pass"`` for compatibility with Open Data.

    Args:
        events: Full event list for one match.
        team_filter: If set, keep only this ``team.name``.

    Returns:
        Rows with keys ``team``, ``player``, ``pass_attempted``, ``pass_completed``.
    """
    rows: list[dict[str, Any]] = []

    for event in events:
        team = event.get("team", {})
        team_name = team.get("name")
        if team_filter and team_name != team_filter:
            continue

        event_type = event.get("type", {})
        if event_type.get("id") != 30 and event_type.get("name") != "Pass":
            continue

        player = event.get("player", {})
        player_name = player.get("name", "Unknown Player")

        rows.append(
            {
                "team": team_name,
                "player": player_name,
                "pass_attempted": 1,
                "pass_completed": int(is_completed_pass(event)),
            }
        )

    return rows


def analyze_player_passes(
    matches_df: pd.DataFrame,
    events_dir: Path,
    statsbomb_column: str,
    team_filter: str | None = None,
) -> pd.DataFrame:
    """Aggregate pass volume and completion vs team benchmarks across matches.

    Args:
        matches_df: Metadata rows with a StatsBomb id column.
        events_dir: Directory containing ``{id}.json`` event files.
        statsbomb_column: Column name for match id (filename stem).
        team_filter: Optional ``team.name`` filter for events.

    Returns:
        Per-player table merged with team totals and ``vs_team_*`` deltas.
    """
    all_pass_rows: list[dict[str, Any]] = []

    missing_files: list[str] = []
    for match_id in matches_df[statsbomb_column].dropna().astype(str):
        match_file = events_dir / f"{match_id}.json"
        if not match_file.exists():
            missing_files.append(match_file.name)
            continue

        events = iter_match_events(match_file)
        all_pass_rows.extend(extract_pass_rows(events, team_filter=team_filter))

    if not all_pass_rows:
        raise ValueError(
            "No pass events found. Check input paths, match IDs, and optional --team filter."
        )

    passes_df = pd.DataFrame(all_pass_rows)

    player_stats = (
        passes_df.groupby(["team", "player"], as_index=False)
        .agg(
            pass_attempted=("pass_attempted", "sum"),
            pass_completed=("pass_completed", "sum"),
        )
        .assign(
            pass_completion_rate=lambda d: (
                100 * d["pass_completed"] / d["pass_attempted"]
            ).round(2)
        )
    )

    team_totals = (
        player_stats.groupby("team", as_index=False)
        .agg(
            team_pass_attempted=("pass_attempted", "sum"),
            team_pass_completed=("pass_completed", "sum"),
            team_avg_player_pass_attempted=("pass_attempted", "mean"),
            team_avg_player_pass_completed=("pass_completed", "mean"),
            team_avg_player_completion_rate=("pass_completion_rate", "mean"),
        )
        .assign(
            team_completion_rate=lambda d: (
                100 * d["team_pass_completed"] / d["team_pass_attempted"]
            ).round(2),
            team_avg_player_pass_attempted=lambda d: d[
                "team_avg_player_pass_attempted"
            ].round(2),
            team_avg_player_pass_completed=lambda d: d[
                "team_avg_player_pass_completed"
            ].round(2),
            team_avg_player_completion_rate=lambda d: d[
                "team_avg_player_completion_rate"
            ].round(2),
        )
    )

    result = player_stats.merge(team_totals, on="team", how="left")
    result["vs_team_completion_rate_pp"] = (
        result["pass_completion_rate"] - result["team_completion_rate"]
    ).round(2)
    result["vs_team_avg_player_completion_rate_pp"] = (
        result["pass_completion_rate"] - result["team_avg_player_completion_rate"]
    ).round(2)
    result["vs_team_avg_player_pass_attempted"] = (
        result["pass_attempted"] - result["team_avg_player_pass_attempted"]
    ).round(2)
    result["vs_team_avg_player_pass_completed"] = (
        result["pass_completed"] - result["team_avg_player_pass_completed"]
    ).round(2)

    if missing_files:
        print(
            f"Warning: {len(missing_files)} match files were missing in {events_dir} "
            f"(example: {missing_files[:3]})."
        )

    return result.sort_values(["team", "pass_attempted"], ascending=[True, False])


def main() -> None:
    """CLI entry: write ``player_pass_vs_team`` style table to CSV."""
    args = parse_args()

    if not args.matches_csv.exists():
        raise FileNotFoundError(f"Matches CSV not found: {args.matches_csv}")
    if not args.events_dir.exists():
        raise FileNotFoundError(f"Events directory not found: {args.events_dir}")

    matches_df = pd.read_csv(args.matches_csv)
    if args.statsbomb_column not in matches_df.columns:
        raise KeyError(
            f"Column '{args.statsbomb_column}' not found in {args.matches_csv}. "
            f"Available columns: {list(matches_df.columns)}"
        )

    if args.team and {"home", "away"}.issubset(matches_df.columns):
        matches_df = matches_df[
            (matches_df["home"] == args.team) | (matches_df["away"] == args.team)
        ]
        if matches_df.empty:
            raise ValueError(
                f"No matches found for team '{args.team}' in {args.matches_csv}."
            )

    result_df = analyze_player_passes(
        matches_df=matches_df,
        events_dir=args.events_dir,
        statsbomb_column=args.statsbomb_column,
        team_filter=args.team,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    result_df.to_csv(args.output, index=False)

    print(f"Saved {len(result_df)} player rows to {args.output}")
    print("\nTop 10 by pass attempts:")
    print(
        result_df[
            [
                "team",
                "player",
                "pass_attempted",
                "pass_completed",
                "pass_completion_rate",
                "team_completion_rate",
                "vs_team_completion_rate_pp",
            ]
        ].head(10)
    )


if __name__ == "__main__":
    main()
