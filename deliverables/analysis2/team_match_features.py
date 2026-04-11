"""
Build a team-match feature table for playstyle clustering (StatsBomb JSON).

One row per (match_id, team_name), so each match yields two rows (home + away).
Outputs raw counts plus:
- per90: 90 * metric / team_minutes
- per100actions: 100 * metric / team_actions

This is intentionally simple/transparent and reuses the same definitions as
`src/features/role_lineup_balance_analysis.py` for progressive passes, box touches, etc.

Deliverable (deliverables/analysis2/): run from repo root. Outputs default
next to this file (same folder as these scripts).
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent

EXTRA_STYLE_COLS = ("pass_completion_rate", "mean_start_x_actions")


def select_playstyle_feature_columns(
    df: pd.DataFrame,
    feature_set: str,
    *,
    include_style_extras: bool = True,
) -> list[str]:
    if feature_set not in ("per90", "per100actions"):
        raise ValueError(f"feature_set must be per90 or per100actions, got {feature_set!r}")
    suffix = "_per90" if feature_set == "per90" else "_per100actions"
    cols = sorted(c for c in df.columns if c.endswith(suffix))
    if include_style_extras:
        for c in EXTRA_STYLE_COLS:
            if c in df.columns:
                cols.append(c)
    return cols


def parse_args() -> argparse.Namespace:
    """Parse CLI for building the team-match playstyle feature table."""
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
        default=ROOT / "team_match_features.csv",
        help="Output CSV (default: this folder).",
    )
    return p.parse_args()


def load_events(path: Path) -> list[dict[str, Any]]:
    """Load a StatsBomb Open Data JSON event list (one file per match).

    Args:
        path: Path to ``{match_id}.json`` containing a top-level JSON array of events.

    Returns:
        Event dicts in file order, or an empty list if the root is not a list.
    """
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def event_time_minutes(e: dict[str, Any]) -> float:
    """Clock time of an event in minutes from kickoff (StatsBomb ``minute`` + ``second``).

    Args:
        e: Single event dict.

    Returns:
        Floating-point minutes (e.g. 45.5 for 45:30).
    """
    return float(e.get("minute", 0)) + float(e.get("second", 0)) / 60.0


def match_duration_minutes(events: list[dict[str, Any]]) -> float:
    """Latest event time in the match, used as a crude match-length proxy.

    Args:
        events: Full event list for one match.

    Returns:
        Maximum ``event_time_minutes`` over events, or ``90.0`` if empty.
    """
    if not events:
        return 90.0
    return max(event_time_minutes(e) for e in events)


def playing_time_and_positions_one_match(
    events: list[dict[str, Any]], team_name: str
) -> tuple[dict[str, float], list[tuple[str, str]]]:
    """Minutes per player and position rows from Starting XI + substitutions."""
    end_m = match_duration_minutes(events)
    starters: list[dict[str, Any]] = []
    subs: list[dict[str, Any]] = []
    position_rows: list[tuple[str, str]] = []

    for e in events:
        tname = e.get("team", {}).get("name")
        typ = e.get("type", {}).get("name")

        if typ == "Starting XI" and tname == team_name:
            tactics = e.get("tactics") or {}
            for slot in tactics.get("lineup", []) or []:
                pl = slot.get("player") or {}
                pos = (slot.get("position") or {}).get("name") or ""
                name = pl.get("name")
                if name:
                    starters.append({"name": name, "position": pos})
                    position_rows.append((name, pos))

        elif typ == "Substitution" and tname == team_name:
            subs.append(e)

    current: dict[str, float] = {s["name"]: 0.0 for s in starters}
    segments: dict[str, list[tuple[float, float]]] = defaultdict(list)

    subs_sorted = sorted(
        subs,
        key=lambda e: (
            e.get("period", 1),
            e.get("minute", 0),
            e.get("second", 0),
        ),
    )

    for e in subs_sorted:
        t = event_time_minutes(e)
        off = (e.get("player") or {}).get("name")
        rep = ((e.get("substitution") or {}).get("replacement") or {}).get("name")
        if off and off in current:
            start = current.pop(off)
            segments[off].append((start, t))
        if rep:
            current[rep] = t

    for name, start in current.items():
        segments[name].append((start, end_m))

    minutes: dict[str, float] = {}
    for name, segs in segments.items():
        minutes[name] = sum(max(0.0, b - a) for a, b in segs)

    for e in events:
        if e.get("team", {}).get("name") != team_name:
            continue
        pl = e.get("player") or {}
        pos = (e.get("position") or {}).get("name")
        name = pl.get("name")
        if name and pos:
            position_rows.append((name, pos))

    return minutes, position_rows


def in_either_penalty_box(loc: list[float] | None) -> bool:
    """True if ``location`` is inside either penalty area (120×80m pitch model).

    Uses StatsBomb metres: attacking box ``x >= 102``, defending ``x <= 18``,
    with ``y`` restricted to the goal mouth strip [18, 62].

    Args:
        loc: ``event['location']`` as ``[x, y]`` or None.

    Returns:
        Whether the point lies in either penalty box.
    """
    if not loc or len(loc) < 2:
        return False
    x, y = float(loc[0]), float(loc[1])
    if not (18.0 <= y <= 62.0):
        return False
    return x >= 102.0 or x <= 18.0


def is_progressive_pass(event: dict[str, Any]) -> bool:
    """StatsBomb-style progressive pass: forward move of at least 10 m toward the goal line.

    Args:
        event: Event with ``type.name == "Pass"``, ``location``, and ``pass.end_location``.

    Returns:
        True if horizontal delta-x toward higher ``x`` is at least 10 (metres).
    """
    loc = event.get("location")
    if not loc or len(loc) < 2:
        return False
    p = event.get("pass") or {}
    end = p.get("end_location")
    if not end or len(end) < 2:
        return False
    return float(end[0]) - float(loc[0]) >= 10.0


def is_progressive_carry(event: dict[str, Any]) -> bool:
    """Same 10 m forward threshold as ``is_progressive_pass``, for carry end locations.

    Args:
        event: Event with ``type.name == "Carry"``.

    Returns:
        True if carry advances the ball by at least 10 m in ``x``.
    """
    loc = event.get("location")
    if not loc or len(loc) < 2:
        return False
    c = event.get("carry") or {}
    end = c.get("end_location")
    if not end or len(end) < 2:
        return False
    return float(end[0]) - float(loc[0]) >= 10.0


def is_completed_pass(event: dict[str, Any]) -> bool:
    """Completed pass: no ``pass.outcome`` (StatsBomb omits outcome for successful passes).

    Args:
        event: Pass event dict.

    Returns:
        True if the pass is treated as completed.
    """
    p = event.get("pass") or {}
    return p.get("outcome") is None


def is_tackle_duel(event: dict[str, Any]) -> bool:
    """Duel event with ``duel.type.name == "Tackle"`` (ground duels).

    Args:
        event: StatsBomb event dict.

    Returns:
        True if classified as a tackle duel.
    """
    if (event.get("type") or {}).get("name") != "Duel":
        return False
    duel = event.get("duel") or {}
    dname = (duel.get("type") or {}).get("name") or ""
    return dname.lower() == "tackle"


def is_on_ball_action(event_type: str) -> bool:
    """Rough proxy for on-ball volume used in ``per100actions`` denominators.

    Args:
        event_type: ``type.name`` string from a StatsBomb event.

    Returns:
        True for Pass, Carry, Shot, or Dribble.
    """
    return event_type in {"Pass", "Carry", "Shot", "Dribble"}


def final_third_entry_from_pass(event: dict[str, Any]) -> bool:
    """Pass that moves the ball from outside to inside the attacking third (``x >= 80``).

    Args:
        event: Pass event with start and end locations.

    Returns:
        True if start ``x < 80`` and end ``x >= 80`` (metres).
    """
    loc = event.get("location")
    if not loc or len(loc) < 2:
        return False
    p = event.get("pass") or {}
    end = p.get("end_location")
    if not end or len(end) < 2:
        return False
    return float(loc[0]) < 80.0 and float(end[0]) >= 80.0


def final_third_entry_from_carry(event: dict[str, Any]) -> bool:
    """Carry-based final-third entry (same ``x`` threshold as pass version).

    Args:
        event: Carry event.

    Returns:
        True if the carry enters the attacking third from before ``x == 80``.
    """
    loc = event.get("location")
    if not loc or len(loc) < 2:
        return False
    c = event.get("carry") or {}
    end = c.get("end_location")
    if not end or len(end) < 2:
        return False
    return float(loc[0]) < 80.0 and float(end[0]) >= 80.0


def mean_start_x(values: list[float]) -> float | None:
    """Arithmetic mean of a list of pitch x-coordinates.

    Args:
        values: Sequence of ``x`` positions in metres.

    Returns:
        Mean, or None if ``values`` is empty.
    """
    if not values:
        return None
    return float(sum(values) / len(values))


@dataclass
class TeamMatchAgg:
    """Mutable accumulator for one team's counts within a single match event list.

    ``mean_start_x_actions`` is updated from pass and carry start locations only.
    """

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
        """Add start ``x`` from a pass or carry location to the running mean."""
        if not loc or len(loc) < 2:
            return
        self.mean_start_x_actions_sum += float(loc[0])
        self.mean_start_x_actions_n += 1

    def mean_start_x_actions(self) -> float | None:
        """Mean start ``x`` over passes and carries that contributed via ``add_start_x``."""
        if self.mean_start_x_actions_n == 0:
            return None
        return self.mean_start_x_actions_sum / self.mean_start_x_actions_n


def _update_team_match_agg_from_event(agg: TeamMatchAgg, e: dict[str, Any]) -> None:
    """Increment one ``TeamMatchAgg`` from a single StatsBomb event (team already filtered)."""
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


def aggregate_team_match(events: list[dict[str, Any]], team_name: str) -> TeamMatchAgg:
    """Count team-level metrics from StatsBomb events for ``team_name``.

    Filters ``event['team']['name']``; uses the same event-type rules as the
    per-90 / per-100-actions feature columns in the exported CSV.

    Args:
        events: Full match event array (JSON list).
        team_name: Exact string match to ``team.name`` on each event.

    Returns:
        ``TeamMatchAgg`` with raw counts for rate computation.
    """
    agg = TeamMatchAgg()

    for e in events:
        if e.get("team", {}).get("name") != team_name:
            continue
        _update_team_match_agg_from_event(agg, e)

    return agg


def aggregate_players_match(events: list[dict[str, Any]], team_name: str) -> dict[str, TeamMatchAgg]:
    """Per-player ``TeamMatchAgg`` for one match (same event rules as ``aggregate_team_match``).

    Args:
        events: Full match event list.
        team_name: Team to attribute events to.

    Returns:
        Mapping ``player_name ->`` accumulated counts for that player in this match.
    """
    out: dict[str, TeamMatchAgg] = defaultdict(TeamMatchAgg)
    for e in events:
        if e.get("team", {}).get("name") != team_name:
            continue
        player = (e.get("player") or {}).get("name")
        if not player:
            continue
        _update_team_match_agg_from_event(out[player], e)
    return dict(out)


def merge_team_match_agg(dst: TeamMatchAgg, src: TeamMatchAgg) -> None:
    """Add ``src`` counts into ``dst`` (season-style accumulation)."""
    dst.pass_attempts += src.pass_attempts
    dst.pass_completed += src.pass_completed
    dst.progressive_passes += src.progressive_passes
    dst.carries += src.carries
    dst.progressive_carries += src.progressive_carries
    dst.final_third_entries += src.final_third_entries
    dst.mean_start_x_actions_sum += src.mean_start_x_actions_sum
    dst.mean_start_x_actions_n += src.mean_start_x_actions_n
    dst.shots += src.shots
    dst.touches_in_box += src.touches_in_box
    dst.pressures += src.pressures
    dst.pressures_att_half += src.pressures_att_half
    dst.interceptions += src.interceptions
    dst.clearances += src.clearances
    dst.tackles += src.tackles
    dst.team_actions += src.team_actions


def team_match_agg_to_measure_dict(agg: TeamMatchAgg, minutes: float) -> dict[str, Any]:
    """Raw counts plus ``*_per90`` / ``*_per100actions`` / rate columns (team_match CSV schema)."""
    pass_completion_rate = safe_rate(agg.pass_completed, agg.pass_attempts)
    mean_x = agg.mean_start_x_actions()

    base: dict[str, Any] = {
        "team_actions": agg.team_actions,
        "pass_attempts": agg.pass_attempts,
        "pass_completed": agg.pass_completed,
        "pass_completion_rate": None
        if pass_completion_rate is None
        else round(float(pass_completion_rate), 4),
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

    return base


def team_minutes_proxy(events: list[dict[str, Any]]) -> float:
    """Minutes available for per-90 denominators (max event time, else 90).

    Args:
        events: Full match event list.

    Returns:
        ``match_duration_minutes`` or 90.0 if that is zero.
    """
    return match_duration_minutes(events) or 90.0


def safe_rate(numer: float, denom: float) -> float | None:
    """Division guard for completion rates.

    Args:
        numer: Numerator.
        denom: Denominator.

    Returns:
        ``numer / denom``, or None if ``denom <= 0``.
    """
    if denom <= 0:
        return None
    return numer / denom


def main() -> None:
    """Build ``team_match_features.csv`` (one row per team per match) from StatsBomb JSON."""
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
            base = {
                "match_id": match_id,
                "date": r.get("date"),
                "utc": r.get("utc"),
                "home_away": ha,
                "team_name": team,
                "opponent_name": opponent,
                "minutes": round(float(minutes), 3),
                **team_match_agg_to_measure_dict(agg, float(minutes)),
            }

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

