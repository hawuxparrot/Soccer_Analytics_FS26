"""
Build a team-match feature table for playstyle clustering (StatsBomb JSON).

One row per (match_id, team_name), so each match yields two rows (home + away).
Outputs raw counts plus:
- per90: 90 * metric / team_minutes
- per100actions: 100 * metric / team_actions

This is intentionally simple/transparent and reuses the same definitions as
`src/role_lineup_balance_analysis.py` for progressive passes, box touches, etc.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Extract team-match playstyle features.")
    p.add_argument(
        "--matches-csv",
        type=Path,
        default=Path("data/matches.csv"),
        help="Match metadata CSV (default: data/matches.csv).",
    )
    p.add_argument(
        "--events-dir",
        type=Path,
        default=Path("data/statsbomb/league_phase"),
        help="Directory with one <statsbomb_id>.json per match.",
    )
    p.add_argument(
        "--statsbomb-column",
        type=str,
        default="statsbomb",
        help="Column with StatsBomb match ids.",
    )
    p.add_argument(
        "--output",
        type=Path,
        default=Path("results/analysis_b_playstyle/team_match_features.csv"),
        help="Output CSV path.",
    )
    return p.parse_args()


def load_events(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def event_time_minutes(e: dict[str, Any]) -> float:
    return float(e.get("minute", 0)) + float(e.get("second", 0)) / 60.0


def match_duration_minutes(events: list[dict[str, Any]]) -> float:
    if not events:
        return 90.0
    return max(event_time_minutes(e) for e in events)


def in_either_penalty_box(loc: list[float] | None) -> bool:
    if not loc or len(loc) < 2:
        return False
    x, y = float(loc[0]), float(loc[1])
    if not (18.0 <= y <= 62.0):
        return False
    return x >= 102.0 or x <= 18.0


def is_progressive_pass(event: dict[str, Any]) -> bool:
    loc = event.get("location")
    if not loc or len(loc) < 2:
        return False
    p = event.get("pass") or {}
    end = p.get("end_location")
    if not end or len(end) < 2:
        return False
    return float(end[0]) - float(loc[0]) >= 10.0


def is_progressive_carry(event: dict[str, Any]) -> bool:
    loc = event.get("location")
    if not loc or len(loc) < 2:
        return False
    c = event.get("carry") or {}
    end = c.get("end_location")
    if not end or len(end) < 2:
        return False
    return float(end[0]) - float(loc[0]) >= 10.0


def is_completed_pass(event: dict[str, Any]) -> bool:
    p = event.get("pass") or {}
    return p.get("outcome") is None


def is_tackle_duel(event: dict[str, Any]) -> bool:
    if (event.get("type") or {}).get("name") != "Duel":
        return False
    duel = event.get("duel") or {}
    dname = (duel.get("type") or {}).get("name") or ""
    return dname.lower() == "tackle"


def is_on_ball_action(event_type: str) -> bool:
    # Simple, robust proxy. Keep aligned across teams.
    return event_type in {"Pass", "Carry", "Shot", "Dribble"}


def final_third_entry_from_pass(event: dict[str, Any]) -> bool:
    loc = event.get("location")
    if not loc or len(loc) < 2:
        return False
    p = event.get("pass") or {}
    end = p.get("end_location")
    if not end or len(end) < 2:
        return False
    return float(loc[0]) < 80.0 and float(end[0]) >= 80.0


def final_third_entry_from_carry(event: dict[str, Any]) -> bool:
    loc = event.get("location")
    if not loc or len(loc) < 2:
        return False
    c = event.get("carry") or {}
    end = c.get("end_location")
    if not end or len(end) < 2:
        return False
    return float(loc[0]) < 80.0 and float(end[0]) >= 80.0


def mean_start_x(values: list[float]) -> float | None:
    if not values:
        return None
    return float(sum(values) / len(values))


@dataclass
class TeamMatchAgg:
    pass_attempts: int = 0
    pass_completed: int = 0
    progressive_passes: int = 0
    carries: int = 0
    progressive_carries: int = 0
    final_third_entries: int = 0
    mean_start_x_actions_sum: float = 0.0
    mean_start_x_actions_n: int = 0
    shots: int = 0
    touches_in_box: int = 0
    pressures: int = 0
    pressures_att_half: int = 0
    interceptions: int = 0
    clearances: int = 0
    tackles: int = 0
    team_actions: int = 0

    def add_start_x(self, loc: list[float] | None) -> None:
        if not loc or len(loc) < 2:
            return
        self.mean_start_x_actions_sum += float(loc[0])
        self.mean_start_x_actions_n += 1

    def mean_start_x_actions(self) -> float | None:
        if self.mean_start_x_actions_n == 0:
            return None
        return self.mean_start_x_actions_sum / self.mean_start_x_actions_n


def aggregate_team_match(events: list[dict[str, Any]], team_name: str) -> TeamMatchAgg:
    agg = TeamMatchAgg()

    for e in events:
        if e.get("team", {}).get("name") != team_name:
            continue

        typ = (e.get("type") or {}).get("name") or ""
        loc = e.get("location")

        if is_on_ball_action(typ):
            agg.team_actions += 1

        if typ == "Pass":
            agg.pass_attempts += 1
            if is_completed_pass(e):
                agg.pass_completed += 1
            if is_progressive_pass(e):
                agg.progressive_passes += 1
            if final_third_entry_from_pass(e):
                agg.final_third_entries += 1
            agg.add_start_x(loc)

        elif typ == "Carry":
            agg.carries += 1
            if is_progressive_carry(e):
                agg.progressive_carries += 1
            if final_third_entry_from_carry(e):
                agg.final_third_entries += 1
            agg.add_start_x(loc)

        elif typ == "Shot":
            agg.shots += 1

        elif typ == "Pressure":
            agg.pressures += 1
            if loc and len(loc) >= 2 and float(loc[0]) >= 60.0:
                agg.pressures_att_half += 1

        elif typ == "Interception":
            agg.interceptions += 1

        elif typ == "Clearance":
            agg.clearances += 1

        if is_tackle_duel(e):
            agg.tackles += 1

        if loc and in_either_penalty_box(loc):
            agg.touches_in_box += 1

    return agg


def team_minutes_proxy(events: list[dict[str, Any]]) -> float:
    # Team-match minutes proxy: match length in minutes.
    # (Later: could incorporate actual stoppage time by period if needed.)
    return match_duration_minutes(events) or 90.0


def safe_rate(numer: float, denom: float) -> float | None:
    if denom <= 0:
        return None
    return numer / denom


def main() -> None:
    args = parse_args()
    if not args.matches_csv.exists():
        raise FileNotFoundError(f"Matches CSV not found: {args.matches_csv}")
    if not args.events_dir.exists():
        raise FileNotFoundError(f"Events directory not found: {args.events_dir}")

    matches = pd.read_csv(args.matches_csv)
    if args.statsbomb_column not in matches.columns:
        raise KeyError(
            f"Column '{args.statsbomb_column}' missing. Columns: {list(matches.columns)}"
        )
    if not {"home", "away"}.issubset(matches.columns):
        raise KeyError("Matches CSV must include 'home' and 'away' columns.")

    rows: list[dict[str, Any]] = []
    missing: list[str] = []

    for _, r in matches.iterrows():
        match_id = str(r[args.statsbomb_column])
        path = args.events_dir / f"{match_id}.json"
        if not path.exists():
            missing.append(path.name)
            continue

        events = load_events(path)
        minutes = team_minutes_proxy(events)

        for ha in ("home", "away"):
            team = str(r[ha])
            opponent = str(r["away"] if ha == "home" else r["home"])

            agg = aggregate_team_match(events, team)
            pass_completion_rate = safe_rate(agg.pass_completed, agg.pass_attempts)
            mean_x = agg.mean_start_x_actions()

            base = {
                "match_id": match_id,
                "date": r.get("date"),
                "utc": r.get("utc"),
                "home_away": ha,
                "team_name": team,
                "opponent_name": opponent,
                "minutes": round(float(minutes), 3),
                "team_actions": agg.team_actions,
                "pass_attempts": agg.pass_attempts,
                "pass_completed": agg.pass_completed,
                "pass_completion_rate": None if pass_completion_rate is None else round(float(pass_completion_rate), 4),
                "progressive_passes": agg.progressive_passes,
                "carries": agg.carries,
                "progressive_carries": agg.progressive_carries,
                "final_third_entries": agg.final_third_entries,
                "mean_start_x_actions": None if mean_x is None else round(float(mean_x), 3),
                "shots": agg.shots,
                "touches_in_box": agg.touches_in_box,
                "pressures": agg.pressures,
                "pressures_att_half": agg.pressures_att_half,
                "interceptions": agg.interceptions,
                "clearances": agg.clearances,
                "tackles": agg.tackles,
            }

            # per90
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
                    base[f"{k}_per90"] = round(90.0 * float(base[k]) / float(minutes), 4)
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
                    base[f"{k}_per90"] = None

            # per100actions
            if agg.team_actions > 0:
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
                    base[f"{k}_per100actions"] = round(
                        100.0 * float(base[k]) / float(agg.team_actions), 4
                    )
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
                    base[f"{k}_per100actions"] = None

            rows.append(base)

    out_df = pd.DataFrame(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(args.output, index=False)

    print(f"Saved {len(out_df)} team-match rows to {args.output}")
    if missing:
        print(
            f"Warning: {len(missing)} match JSON files missing under {args.events_dir} "
            f"(e.g. {missing[:3]})"
        )


if __name__ == "__main__":
    main()

