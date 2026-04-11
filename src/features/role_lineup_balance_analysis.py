"""
Analysis A: Kairat FC positional / line balance from local StatsBomb event JSON.

Reads match ids from CSV (same pattern as notebooks/exploration/01_passes.ipynb),
loads {statsbomb_id}.json event lists, filters to the chosen team (default Kairat),
estimates minutes from Starting XI + Substitution events, maps positions to
Def / Mid / Fwd / GK (stored in CSV), aggregates event counts, exports per-90 tables
and squad-wide bar charts (role shown in parentheses on axis labels). Bar charts
respect --min-minutes / --max-minutes to separate starters vs substitutes; CSV is always full squad.

Assumes StatsBomb pitch coordinates in metres (x ~ 0–120, y ~ 0–80). Progressive
pass: delta-x >= 10 m toward higher x. Touches in either penalty box: standard SB boxes.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .paths import ROLE_LINEUP_FIGURES, ROLE_LINEUP_PROCESSED


def parse_args() -> argparse.Namespace:
    """Define CLI for positional balance analysis (matches CSV + event JSON directory)."""
    p = argparse.ArgumentParser(
        description="Analysis A: player per-90 metrics and basic visualizations (StatsBomb JSON)."
    )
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
        "--team",
        type=str,
        default="Kairat",
        help='Team name as in CSV and event["team"]["name"] (default: Kairat).',
    )
    p.add_argument(
        "--segment",
        type=str,
        default="",
        help=(
            "Optional subfolder under data/processed/role_lineup/ and "
            "results/figures/role_lineup_balance/ (e.g. starters_mins_ge_30)."
        ),
    )
    p.add_argument(
        "--min-minutes",
        type=float,
        default=0.0,
        help="Minimum minutes for bar-chart figures (CSV keeps all players). Use 0 with --max-minutes to target substitutes.",
    )
    p.add_argument(
        "--max-minutes",
        type=float,
        default=None,
        help="If set, only players with minutes <= this value appear in bar charts (e.g. 45 for typical subs). Omit for no upper cap.",
    )
    p.add_argument(
        "--top-n",
        type=int,
        default=8,
        help="How many players to show per horizontal bar chart.",
    )
    return p.parse_args()


def load_events(path: Path) -> list[dict[str, Any]]:
    """Load a StatsBomb Open Data JSON file as a list of events.

    Args:
        path: Path to ``{match_id}.json``.

    Returns:
        Top-level JSON array of event dicts, or empty list if invalid.
    """
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def event_time_minutes(e: dict[str, Any]) -> float:
    """Elapsed match minutes for one event (``minute`` + ``second``/60)."""
    return float(e.get("minute", 0)) + float(e.get("second", 0)) / 60.0


def match_duration_minutes(events: list[dict[str, Any]]) -> float:
    """Latest event time in the match (proxy for full-time minutes)."""
    if not events:
        return 90.0
    return max(event_time_minutes(e) for e in events)


def position_to_line(position_name: str | None) -> str:
    """Map a StatsBomb position label to a coarse line (Def / Mid / Fwd / GK).

    Args:
        position_name: ``position.name`` string from lineup or events, or None.

    Returns:
        One of ``"Def"``, ``"Mid"``, ``"Fwd"``, ``"GK"``, ``"Unknown"``.
    """
    if not position_name:
        return "Unknown"
    p = position_name.lower()
    if "goalkeeper" in p:
        return "GK"
    if "midfield" in p:
        return "Mid"
    if "wing back" in p or ("back" in p and "midfield" not in p):
        return "Def"
    if any(x in p for x in ("striker", "centre forward", "center forward")):
        return "Fwd"
    if "forward" in p:
        return "Fwd"
    if "wing" in p:
        return "Mid"
    return "Unknown"


def playing_time_and_positions_one_match(
    events: list[dict[str, Any]], team_name: str
) -> tuple[dict[str, float], list[tuple[str, str]]]:
    """Estimate minutes played per player from Starting XI + Substitution events.

    Args:
        events: Full StatsBomb event list for the match.
        team_name: Team to filter (``team.name``).

    Returns:
        ``minutes``: player -> minutes in this match.
        ``position_rows``: ``(player_name, position_name)`` from lineup and
        from any event with ``position`` (used for mode position labels).
    """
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
    """Penalty-area membership in metres (same geometry as playstyle script)."""
    if not loc or len(loc) < 2:
        return False
    x, y = float(loc[0]), float(loc[1])
    if not (18.0 <= y <= 62.0):
        return False
    return x >= 102.0 or x <= 18.0


def is_progressive_pass(event: dict[str, Any]) -> bool:
    """Forward pass with ``Δx >= 10`` m between ``location`` and ``pass.end_location``."""
    loc = event.get("location")
    if not loc or len(loc) < 2:
        return False
    p = event.get("pass") or {}
    end = p.get("end_location")
    if not end or len(end) < 2:
        return False
    return float(end[0]) - float(loc[0]) >= 10.0


def is_tackle_duel(event: dict[str, Any]) -> bool:
    """``Duel`` event with ``duel.type.name == "Tackle"``."""
    if (event.get("type") or {}).get("name") != "Duel":
        return False
    duel = event.get("duel") or {}
    dname = (duel.get("type") or {}).get("name") or ""
    return dname.lower() == "tackle"


def aggregate_event_metrics(
    events: list[dict[str, Any]], team_name: str
) -> dict[str, dict[str, int]]:
    """Per-player raw action counts for one match (passes, pressures, box touches, etc.).

    Args:
        events: Full event list.
        team_name: Filter for ``team.name``.

    Returns:
        Nested dict ``player_name -> {metric_key -> count}`` for downstream per-90.
    """
    counts: dict[str, dict[str, int]] = defaultdict(
        lambda: defaultdict(int)
    )

    for e in events:
        if e.get("team", {}).get("name") != team_name:
            continue
        pl = e.get("player") or {}
        name = pl.get("name")
        if not name:
            continue

        typ = (e.get("type") or {}).get("name")

        if typ == "Pressure":
            counts[name]["pressure"] += 1
        elif typ == "Clearance":
            counts[name]["clearance"] += 1
        elif typ == "Interception":
            counts[name]["interception"] += 1
        elif is_tackle_duel(e):
            counts[name]["tackle"] += 1
        elif typ == "Pass":
            counts[name]["pass"] += 1
            if is_progressive_pass(e):
                counts[name]["progressive_pass"] += 1
        elif typ == "Carry":
            counts[name]["carry"] += 1
            loc = e.get("location")
            end = (e.get("carry") or {}).get("end_location")
            if loc and end and len(loc) >= 2 and len(end) >= 2:
                if float(end[0]) - float(loc[0]) >= 10.0:
                    counts[name]["progressive_carry"] += 1
        elif typ == "Shot":
            counts[name]["shot"] += 1
        elif typ == "Dribble":
            counts[name]["dribble"] += 1

        loc = e.get("location")
        if loc and in_either_penalty_box(loc):
            counts[name]["touch_penalty_area"] += 1

    return counts


def mode_position(position_pairs: list[tuple[str, str]]) -> dict[str, str]:
    """Most common StatsBomb position label per player across observations.

    Args:
        position_pairs: Repeated ``(player, position.name)`` pairs.

    Returns:
        Mapping ``player -> mode position string``.
    """
    by_player: dict[str, list[str]] = defaultdict(list)
    for name, pos in position_pairs:
        if pos:
            by_player[name].append(pos)
    out: dict[str, str] = {}
    for name, lst in by_player.items():
        out[name] = Counter(lst).most_common(1)[0][0]
    return out


def run_analysis(
    matches_df: pd.DataFrame,
    events_dir: Path,
    statsbomb_column: str,
    team_name: str,
) -> tuple[pd.DataFrame, list[str]]:
    """Aggregate positional balance metrics for ``team_name`` across all matches in ``matches_df``.

    Args:
        matches_df: Rows with a StatsBomb id column pointing to ``events_dir/{id}.json``.
        events_dir: Folder with one JSON file per match id.
        statsbomb_column: Column name holding match id (file stem).
        team_name: Exact ``team.name`` string as in events.

    Returns:
        ``df``: per-player table with raw counts and ``*_per90`` columns.
        ``missing``: filenames that were not found under ``events_dir``.
    """
    total_minutes: dict[str, float] = defaultdict(float)
    total_counts: dict[str, dict[str, int]] = defaultdict(
        lambda: defaultdict(int)
    )
    all_position_pairs: list[tuple[str, str]] = []
    matches_played: dict[str, set[str]] = defaultdict(set)
    missing: list[str] = []

    for _, row in matches_df.iterrows():
        mid = str(row[statsbomb_column])
        path = events_dir / f"{mid}.json"
        if not path.exists():
            missing.append(path.name)
            continue

        events = load_events(path)
        mins, pos_pairs = playing_time_and_positions_one_match(events, team_name)
        metrics = aggregate_event_metrics(events, team_name)

        for name, m in mins.items():
            total_minutes[name] += m
            matches_played[name].add(mid)

        for name, d in metrics.items():
            for k, v in d.items():
                total_counts[name][k] += v

        all_position_pairs.extend(pos_pairs)

    if not total_minutes and not total_counts:
        raise ValueError(
            "No Kairat data loaded. Check --events-dir, --team, and JSON file names."
        )

    mode_pos = mode_position(all_position_pairs)

    metric_keys = [
        "pressure",
        "clearance",
        "interception",
        "tackle",
        "pass",
        "progressive_pass",
        "carry",
        "progressive_carry",
        "shot",
        "dribble",
        "touch_penalty_area",
    ]

    rows: list[dict[str, Any]] = []
    all_players = set(total_minutes) | set(total_counts)
    for player in sorted(all_players):
        m = total_minutes.get(player, 0.0)
        pos_name = mode_pos.get(player, "")
        line = position_to_line(pos_name)

        row: dict[str, Any] = {
            "player": player,
            "position_mode": pos_name,
            "line": line,
            "minutes": round(m, 2),
            "matches_played": len(matches_played.get(player, set())),
        }
        for k in metric_keys:
            row[k] = total_counts[player].get(k, 0)
        if m > 0:
            for k in metric_keys:
                row[f"{k}_per90"] = round(
                    90.0 * row[k] / m,
                    3,
                )
        else:
            for k in metric_keys:
                row[f"{k}_per90"] = 0.0
        rows.append(row)

    df = pd.DataFrame(rows)
    return df, missing


def plot_minutes_by_line(df: pd.DataFrame, out: Path) -> None:
    """Bar chart of total minutes summed by coarse line (Def/Mid/Fwd/GK).

    Args:
        df: Output of ``run_analysis`` (must include ``line`` and ``minutes``).
        out: PNG path to write.
    """
    sub = df[df["minutes"] > 0].copy()
    if sub.empty:
        return
    line_minutes = sub.groupby("line")["minutes"].sum().reindex(
        ["Def", "Mid", "Fwd", "GK", "Unknown"],
        fill_value=0.0,
    )
    fig, ax = plt.subplots(figsize=(7, 4))
    lines = [x for x in line_minutes.index if line_minutes[x] > 0]
    vals = [line_minutes[x] for x in lines]
    ax.bar(lines, vals, color="#2c5282")
    ax.set_ylabel("Total player-minutes (sum across squad)")
    ax.set_title("Kairat: minutes by line (stacked identity — sum of individual minutes)")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def minutes_window_caption(min_m: float, max_m: float | None) -> str:
    """Human-readable minutes filter for chart titles.

    Args:
        min_m: Lower minute bound for figure filtering.
        max_m: Upper bound, or None for no upper cap.

    Returns:
        Short caption string for plot titles.
    """
    if max_m is None:
        return f"≥ {min_m:g} min played"
    return f"{min_m:g}–{max_m:g} min played"


def _player_axis_label(row: pd.Series) -> str:
    """Label like ``Name (Position)`` for horizontal bar charts.

    Args:
        row: One row with ``player``, ``position_mode``, ``line``.

    Returns:
        Axis label string.
    """
    pos = row.get("position_mode")
    if isinstance(pos, str) and pos.strip():
        role = pos.strip()
    else:
        role = str(row.get("line", "Unknown"))
    return f"{row['player']} ({role})"


def plot_top_per90(
    df: pd.DataFrame,
    metric_col: str,
    title: str,
    out: Path,
    min_minutes: float,
    max_minutes: float | None,
    top_n: int,
) -> None:
    """Horizontal bar chart of top ``top_n`` players by a ``*_per90`` column.

    Args:
        df: Per-player summary (``run_analysis`` output).
        metric_col: Column name such as ``pass_per90``.
        title: Figure title.
        out: PNG output path.
        min_minutes: Minimum minutes to include a player.
        max_minutes: Optional maximum minutes (e.g. subs only).
        top_n: Number of players to show.
    """
    mask = (df["minutes"] >= min_minutes) & (df[metric_col] > 0)
    if max_minutes is not None:
        mask &= df["minutes"] <= max_minutes
    sub = df[mask].nlargest(top_n, metric_col)
    if sub.empty:
        fig, ax = plt.subplots(figsize=(7, 3))
        ax.text(0.5, 0.5, "No data for this chart", ha="center", va="center")
        ax.axis("off")
        fig.savefig(out, dpi=150)
        plt.close(fig)
        return

    sub = sub.sort_values(metric_col, ascending=True)
    labels = sub.apply(_player_axis_label, axis=1)
    fig, ax = plt.subplots(figsize=(9, max(3, 0.4 * len(sub))))
    y = np.arange(len(sub))
    ax.barh(y, sub[metric_col].values, color="#285e61")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlabel(metric_col.replace("_", " "))
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def main() -> None:
    """CLI: write ``player_per90_summary.csv`` and bar charts under processed + figures dirs."""
    args = parse_args()

    if args.max_minutes is not None and args.max_minutes < args.min_minutes:
        raise ValueError(
            f"--max-minutes ({args.max_minutes}) must be >= --min-minutes ({args.min_minutes})."
        )

    if not args.matches_csv.exists():
        raise FileNotFoundError(f"Matches CSV not found: {args.matches_csv}")
    if not args.events_dir.exists():
        raise FileNotFoundError(f"Events directory not found: {args.events_dir}")

    matches_df = pd.read_csv(args.matches_csv)
    if args.statsbomb_column not in matches_df.columns:
        raise KeyError(
            f"Column '{args.statsbomb_column}' missing. Columns: {list(matches_df.columns)}"
        )

    if args.team and {"home", "away"}.issubset(matches_df.columns):
        matches_df = matches_df[
            (matches_df["home"] == args.team)
            | (matches_df["away"] == args.team)
        ].copy()
        if matches_df.empty:
            raise ValueError(
                f"No matches where home/away == '{args.team}' in {args.matches_csv}."
            )

    df, missing = run_analysis(
        matches_df,
        args.events_dir,
        args.statsbomb_column,
        args.team,
    )

    seg = (args.segment or "").strip().strip("/")
    processed_dir = ROLE_LINEUP_PROCESSED
    fig_dir = ROLE_LINEUP_FIGURES
    if seg:
        processed_dir = processed_dir / seg
        fig_dir = fig_dir / seg
    processed_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)
    csv_path = processed_dir / "player_per90_summary.csv"
    df.to_csv(csv_path, index=False)
    mw = minutes_window_caption(args.min_minutes, args.max_minutes)
    plot_minutes_by_line(df, fig_dir / "fig_minutes_by_line.png")
    plot_top_per90(
        df,
        "pressure_per90",
        f"Kairat: top {args.top_n} by pressures / 90 ({mw})",
        fig_dir / "fig_pressures_per90.png",
        args.min_minutes,
        args.max_minutes,
        args.top_n,
    )
    plot_top_per90(
        df,
        "progressive_pass_per90",
        f"Kairat: top {args.top_n} by progressive passes / 90 ({mw})",
        fig_dir / "fig_progressive_passes_per90.png",
        args.min_minutes,
        args.max_minutes,
        args.top_n,
    )
    plot_top_per90(
        df,
        "pass_per90",
        f"Kairat: top {args.top_n} by passes / 90 ({mw})",
        fig_dir / "fig_passes_per90.png",
        args.min_minutes,
        args.max_minutes,
        args.top_n,
    )
    plot_top_per90(
        df,
        "shot_per90",
        f"Kairat: top {args.top_n} by shots / 90 ({mw})",
        fig_dir / "fig_shots_per90.png",
        args.min_minutes,
        args.max_minutes,
        args.top_n,
    )
    plot_top_per90(
        df,
        "touch_penalty_area_per90",
        f"Kairat: top {args.top_n} by touches in box / 90 ({mw})",
        fig_dir / "fig_touches_box_per90.png",
        args.min_minutes,
        args.max_minutes,
        args.top_n,
    )

    print(f"Wrote {csv_path} ({len(df)} players)")
    for name in sorted(
        [
            "fig_minutes_by_line.png",
            "fig_pressures_per90.png",
            "fig_progressive_passes_per90.png",
            "fig_passes_per90.png",
            "fig_shots_per90.png",
            "fig_touches_box_per90.png",
        ]
    ):
        print(f"  {fig_dir / name}")

    if missing:
        print(
            f"\nWarning: {len(missing)} JSON files missing under {args.events_dir} "
            f"(e.g. {missing[:3]})"
        )


if __name__ == "__main__":
    main()
