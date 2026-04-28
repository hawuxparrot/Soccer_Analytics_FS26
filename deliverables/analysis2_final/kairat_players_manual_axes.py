#!/usr/bin/env python3
"""
Project Kairat players onto the same manual Dominance × Verticality space.

Approach:
- Compute player aggregates across all matches involving Kairat (StatsBomb JSON).
- Build player-level proxies consistent with team components where possible.
- Convert to team-equivalent units for additive count-like components (× additive_scale).
- Apply the same z-score parameters and FA loadings learned on team-match rows.

Writes:
- kairat_players_manual_axes.csv
- fig_kairat_players_on_team_pca.png (kept name for drop-in replacement)
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


GOAL_X = 120.0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--matches-csv", type=Path, required=True)
    p.add_argument("--events-dir", type=Path, required=True)
    p.add_argument("--statsbomb-column", type=str, default="statsbomb")
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--team", type=str, default="Kairat")
    p.add_argument("--top-n", type=int, default=15)
    p.add_argument("--additive-scale", type=float, default=11.0)
    return p.parse_args()


def load_events(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def event_time_seconds(e: dict[str, Any]) -> float:
    minute = float(e.get("minute", 0))
    second = float(e.get("second", 0))
    period = int(e.get("period", 1))
    base = {1: 0.0, 2: 45 * 60.0, 3: 90 * 60.0, 4: 105 * 60.0}.get(period, 0.0)
    return base + minute * 60.0 + second


def loc_xy(e: dict[str, Any]) -> tuple[float, float] | None:
    loc = e.get("location")
    if not loc or len(loc) < 2:
        return None
    return float(loc[0]), float(loc[1])


def pass_end_location(e: dict[str, Any]) -> tuple[float, float] | None:
    p = e.get("pass") or {}
    end = p.get("end_location")
    if not end or len(end) < 2:
        return None
    return float(end[0]), float(end[1])


def is_completed_pass(e: dict[str, Any]) -> bool:
    p = e.get("pass") or {}
    return p.get("outcome") is None


def is_cross_pass(e: dict[str, Any]) -> bool:
    p = e.get("pass") or {}
    t = (p.get("type") or {}).get("name") or ""
    return bool(p.get("cross")) or t.lower() == "cross"


def is_progressive_pass(e: dict[str, Any]) -> bool:
    start = loc_xy(e)
    end = pass_end_location(e)
    if start is None or end is None:
        return False
    return (end[0] - start[0]) >= 10.0


def in_zone14(loc: tuple[float, float] | None) -> bool:
    if loc is None:
        return False
    x, y = loc
    return (90.0 <= x <= 102.0) and (30.0 <= y <= 50.0)


def in_box(loc: tuple[float, float] | None) -> bool:
    if loc is None:
        return False
    x, y = loc
    return (x >= 102.0) and (18.0 <= y <= 62.0)


def match_duration_minutes(events: list[dict[str, Any]]) -> float:
    if not events:
        return 90.0
    return max(float(e.get("minute", 0)) + float(e.get("second", 0)) / 60.0 for e in events) or 90.0


def playing_time_minutes_one_match(events: list[dict[str, Any]], team_name: str) -> dict[str, float]:
    """Minutes per player from Starting XI + Substitution events (team filtered)."""
    end_m = match_duration_minutes(events)
    starters: list[str] = []
    subs: list[dict[str, Any]] = []

    for e in events:
        if (e.get("team") or {}).get("name") != team_name:
            continue
        typ = (e.get("type") or {}).get("name")
        if typ == "Starting XI":
            tactics = e.get("tactics") or {}
            for slot in tactics.get("lineup", []) or []:
                pl = (slot.get("player") or {}).get("name")
                if pl:
                    starters.append(pl)
        elif typ == "Substitution":
            subs.append(e)

    current = {s: 0.0 for s in starters}
    segments: dict[str, list[tuple[float, float]]] = defaultdict(list)
    subs_sorted = sorted(subs, key=lambda e: (e.get("period", 1), e.get("minute", 0), e.get("second", 0)))

    for e in subs_sorted:
        t = float(e.get("minute", 0)) + float(e.get("second", 0)) / 60.0
        off = (e.get("player") or {}).get("name")
        rep = ((e.get("substitution") or {}).get("replacement") or {}).get("name")
        if off and off in current:
            start = current.pop(off)
            segments[off].append((start, t))
        if rep:
            current[rep] = t

    for name, start in current.items():
        segments[name].append((start, end_m))

    out = {}
    for name, segs in segments.items():
        out[name] = sum(max(0.0, b - a) for a, b in segs)
    return out


def group_possessions(events: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    out: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for e in events:
        pid = e.get("possession")
        if pid is None:
            continue
        try:
            pid_int = int(pid)
        except Exception:
            continue
        out[pid_int].append(e)
    for pid, evs in out.items():
        evs.sort(key=lambda x: int(x.get("index", 0)))
    return dict(out)


def possession_team_name(evs: list[dict[str, Any]]) -> str | None:
    if not evs:
        return None
    pt = evs[0].get("possession_team") or {}
    return pt.get("name")


def possession_duration_sec(evs: list[dict[str, Any]]) -> float | None:
    if not evs:
        return None
    t0 = event_time_seconds(evs[0])
    t1 = event_time_seconds(evs[-1])
    return max(0.0, float(t1 - t0))


def possession_start_loc(evs: list[dict[str, Any]]) -> tuple[float, float] | None:
    for e in evs:
        loc = loc_xy(e)
        if loc is not None:
            return loc
    return None


def possession_end_loc(evs: list[dict[str, Any]]) -> tuple[float, float] | None:
    for e in reversed(evs):
        loc = loc_xy(e)
        if loc is not None:
            return loc
        if (e.get("type") or {}).get("name") == "Pass":
            end = pass_end_location(e)
            if end is not None:
                return end
    return None


def possession_ends_in_shot_or_box_touch(evs: list[dict[str, Any]]) -> bool:
    for e in evs:
        typ = (e.get("type") or {}).get("name") or ""
        if typ == "Shot":
            return True
        if in_box(loc_xy(e)):
            return True
    return False


def _safe_div(a: float, b: float) -> float | None:
    if b <= 0:
        return None
    return a / b


@dataclass
class PlayerAgg:
    pass_att: int = 0
    pass_comp: int = 0
    progressive_passes: int = 0
    pass_vert: float = 0.0
    pass_horiz: float = 0.0
    pass_len_sum: float = 0.0
    pass_len_n: int = 0
    deep_comp: int = 0
    zone14: int = 0
    line_break: int = 0
    hockey: int = 0


def main() -> None:
    args = parse_args()
    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)

    # Load FA models (for z-score params + loadings)
    dom = json.loads((out / "fa_model_dominance.json").read_text(encoding="utf-8"))
    ver = json.loads((out / "fa_model_verticality.json").read_text(encoding="utf-8"))
    dom_cols = dom["components"]
    ver_cols = ver["components"]
    dom_mu = dom["zscore_mean"]
    dom_sd = dom["zscore_std"]
    ver_mu = ver["zscore_mean"]
    ver_sd = ver["zscore_std"]
    dom_coef = dom.get("fa_score_coef") or dom["fa_loadings"]
    ver_coef = ver.get("fa_score_coef") or ver["fa_loadings"]

    team_cent = pd.read_csv(out / "team_centroids_manual_axes.csv")
    krow = team_cent[team_cent["team_name"].astype(str) == args.team]
    if krow.empty:
        raise ValueError(f"Team {args.team!r} not found in centroids.")
    kx = float(krow["dominance_score"].iloc[0])
    ky = float(krow["verticality_score"].iloc[0])

    # Build Kairat baseline z-scores for team-context components that players can't own individually.
    tm = pd.read_csv(out / "team_match_manual_axes.csv")
    kteam_rows = tm[tm["team_name"].astype(str) == args.team].copy()
    baseline_z: dict[str, float] = {}
    if not kteam_rows.empty:
        for c in dom_cols + ver_cols:
            zc = c + "_z"
            if zc in kteam_rows.columns:
                v = pd.to_numeric(kteam_rows[zc], errors="coerce")
                baseline_z[c] = float(v.mean(skipna=True)) if v.notna().any() else 0.0

    matches = pd.read_csv(args.matches_csv)
    sub = matches[(matches["home"] == args.team) | (matches["away"] == args.team)].copy()

    # minutes per player (from Starting XI + subs)
    minutes_by_player: dict[str, float] = defaultdict(float)
    agg_by_player: dict[str, PlayerAgg] = defaultdict(PlayerAgg)
    team_tot = PlayerAgg()
    team_minutes_total = 0.0

    for _, r in sub.iterrows():
        mid = str(r[args.statsbomb_column])
        path = args.events_dir / f"{mid}.json"
        if not path.exists():
            continue
        events = load_events(path)
        mins = match_duration_minutes(events)
        team_minutes_total += float(mins)

        mins_dict = playing_time_minutes_one_match(events, args.team)
        for pname, m in mins_dict.items():
            minutes_by_player[pname] += float(m)

        # hockey assist mapping by possession (pass id -> previous pass id)
        poss = group_possessions(events)
        pass_prev: dict[str, str] = {}
        pass_team: dict[str, str] = {}
        pass_player: dict[str, str] = {}
        for pid, evs in poss.items():
            last_pass_id: str | None = None
            for e in evs:
                if (e.get("type") or {}).get("name") == "Pass":
                    eid = str(e.get("id"))
                    tname = (e.get("team") or {}).get("name") or ""
                    pname = ((e.get("player") or {}).get("name")) or ""
                    pass_team[eid] = tname
                    pass_player[eid] = pname
                    if last_pass_id is not None:
                        pass_prev[eid] = last_pass_id
                    last_pass_id = eid

        for e in events:
            if (e.get("team") or {}).get("name") != args.team:
                continue
            pname = ((e.get("player") or {}).get("name")) or None

            typ = (e.get("type") or {}).get("name") or ""
            if typ == "Pass" and pname:
                a = agg_by_player[pname]
                a.pass_att += 1
                if is_completed_pass(e):
                    a.pass_comp += 1
                if is_progressive_pass(e):
                    a.progressive_passes += 1
                start = loc_xy(e)
                end = pass_end_location(e)
                if is_completed_pass(e) and start is not None and end is not None:
                    dx = float(end[0] - start[0])
                    dy = float(end[1] - start[1])
                    a.pass_vert += max(0.0, dx)
                    a.pass_horiz += abs(dy)
                    if (end[0] - start[0]) >= 20.0 and end[0] >= 80.0:
                        a.line_break += 1
                plen = (e.get("pass") or {}).get("length")
                if plen is not None:
                    a.pass_len_sum += float(plen)
                    a.pass_len_n += 1
                end2 = pass_end_location(e)
                if end2 is not None and is_completed_pass(e) and (not is_cross_pass(e)) and end2[0] >= (GOAL_X - 20.0):
                    a.deep_comp += 1

            if pname and in_zone14(loc_xy(e)):
                agg_by_player[pname].zone14 += 1

            # accumulate team totals in parallel (same events)
            if typ == "Pass":
                team_tot.pass_att += 1
                if is_completed_pass(e):
                    team_tot.pass_comp += 1
                if is_progressive_pass(e):
                    team_tot.progressive_passes += 1
                start = loc_xy(e)
                end = pass_end_location(e)
                if is_completed_pass(e) and start is not None and end is not None:
                    dx = float(end[0] - start[0])
                    dy = float(end[1] - start[1])
                    team_tot.pass_vert += max(0.0, dx)
                    team_tot.pass_horiz += abs(dy)
                    if (end[0] - start[0]) >= 20.0 and end[0] >= 80.0:
                        team_tot.line_break += 1
                plen = (e.get("pass") or {}).get("length")
                if plen is not None:
                    team_tot.pass_len_sum += float(plen)
                    team_tot.pass_len_n += 1
                end2 = pass_end_location(e)
                if end2 is not None and is_completed_pass(e) and (not is_cross_pass(e)) and end2[0] >= (GOAL_X - 20.0):
                    team_tot.deep_comp += 1
            if in_zone14(loc_xy(e)):
                team_tot.zone14 += 1

        # hockey assists: allocate to the player who made the previous pass
        for e in events:
            if (e.get("type") or {}).get("name") != "Shot":
                continue
            if (e.get("team") or {}).get("name") != args.team:
                continue
            sh = e.get("shot") or {}
            kp = sh.get("key_pass_id")
            if not kp:
                continue
            prev = pass_prev.get(str(kp))
            if not prev:
                continue
            prev_player = pass_player.get(prev)
            if prev_player:
                agg_by_player[prev_player].hockey += 1
                team_tot.hockey += 1

    # Build player table in the same component space (approx; some team-only components omitted)
    rows = []
    # team season baselines for ratio-style components
    team_pcr = _safe_div(team_tot.pass_comp, team_tot.pass_att) or 0.0
    team_prog_ratio = _safe_div(team_tot.progressive_passes, team_tot.pass_att) or 0.0
    team_pass_dist_ratio = _safe_div(team_tot.pass_vert, team_tot.pass_horiz + 1e-9) or 0.0
    team_avg_pass_len = (team_tot.pass_len_sum / team_tot.pass_len_n) if team_tot.pass_len_n > 0 else 0.0
    # team per90 baselines for additive components
    team_deep_per90 = 90.0 * team_tot.deep_comp / team_minutes_total if team_minutes_total > 0 else 0.0
    team_zone14_per90 = 90.0 * team_tot.zone14 / team_minutes_total if team_minutes_total > 0 else 0.0
    team_linebreak_per90 = 90.0 * team_tot.line_break / team_minutes_total if team_minutes_total > 0 else 0.0
    team_hockey_per90 = 90.0 * team_tot.hockey / team_minutes_total if team_minutes_total > 0 else 0.0

    for pname, a in agg_by_player.items():
        mins = minutes_by_player.get(pname, 0.0)
        if mins <= 0:
            continue
        # Player baselines (ratios are volatile for low-volume players; we will shrink toward team by involvement)
        pass_completion_rate = _safe_div(a.pass_comp, a.pass_att)
        progressive_pass_ratio = _safe_div(a.progressive_passes, a.pass_att)
        pass_distance_ratio = _safe_div(a.pass_vert, a.pass_horiz + 1e-9)
        avg_pass_length = (a.pass_len_sum / a.pass_len_n) if a.pass_len_n > 0 else None

        # Involvement weight: share of team passes attempted across the season
        w_involve = (float(a.pass_att) / float(team_tot.pass_att)) if team_tot.pass_att > 0 else 0.0
        w_involve = float(max(0.0, min(1.0, w_involve)))

        # TEAM-NORMALIZED component values:
        # - ratios: shrink toward the team baseline by involvement
        pcr_eq = team_pcr + w_involve * ((pass_completion_rate or team_pcr) - team_pcr)
        prog_eq = team_prog_ratio + w_involve * ((progressive_pass_ratio or team_prog_ratio) - team_prog_ratio)
        dist_eq = team_pass_dist_ratio + w_involve * ((pass_distance_ratio or team_pass_dist_ratio) - team_pass_dist_ratio)
        len_eq = team_avg_pass_len + w_involve * ((avg_pass_length or team_avg_pass_len) - team_avg_pass_len)
        # - additive per90: allocate team per90 by share of team totals (so sums match the team)
        deep_eq = team_deep_per90 * (float(a.deep_comp) / float(team_tot.deep_comp)) if team_tot.deep_comp > 0 else 0.0
        zone14_eq = team_zone14_per90 * (float(a.zone14) / float(team_tot.zone14)) if team_tot.zone14 > 0 else 0.0
        linebreak_eq = team_linebreak_per90 * (float(a.line_break) / float(team_tot.line_break)) if team_tot.line_break > 0 else 0.0
        hockey_eq = team_hockey_per90 * (float(a.hockey) / float(team_tot.hockey)) if team_tot.hockey > 0 else 0.0

        rows.append(
            {
                "player": pname,
                "minutes_proxy": mins,
                "involvement_pass_share": w_involve,
                "pass_completion_rate": pcr_eq,
                "deep_completions_per90": deep_eq,
                "zone14_touches_per90": zone14_eq,
                "line_breaking_passes_per90": linebreak_eq,
                "hockey_assists_per90": hockey_eq,
                "progressive_pass_ratio": prog_eq,
                "pass_distance_ratio": dist_eq,
                "avg_pass_length": len_eq,
            }
        )

    pdf = pd.DataFrame(rows)
    if pdf.empty:
        raise ValueError("No player rows produced.")
    pdf = pdf.sort_values("minutes_proxy", ascending=False).head(int(args.top_n)).copy()

    # Map players into dominance/verticality using FA loadings + zscore params.
    def score_axis(
        pdf: pd.DataFrame,
        cols: list[str],
        mu: dict[str, float],
        sd: dict[str, float],
        coef: dict[str, float],
        *,
        additive_scale: float,
        baseline_z: dict[str, float],
    ) -> np.ndarray:
        zcols = []
        for c in cols:
            if c not in pdf.columns:
                # Components players don't "own" (team-context). Use Kairat baseline z so
                # players are plotted relative to the team style they played in.
                z = np.full(len(pdf), float(baseline_z.get(c, 0.0)), dtype=float)
            else:
                v = pd.to_numeric(pdf[c], errors="coerce").fillna(float(mu.get(c, 0.0)))
                # Per90 columns are already team-normalized in this player view.
                z = (v - float(mu.get(c, 0.0))) / float(sd.get(c, 1.0) or 1.0)
            zcols.append(z)
        Z = np.vstack(zcols).T
        weights = np.array([float(coef.get(c, 0.0)) for c in cols], dtype=float)
        return Z @ weights

    pdf["dominance_score"] = score_axis(
        pdf,
        dom_cols,
        dom_mu,
        dom_sd,
        dom_coef,
        additive_scale=float(args.additive_scale),
        baseline_z=baseline_z,
    )
    pdf["verticality_score"] = score_axis(
        pdf,
        ver_cols,
        ver_mu,
        ver_sd,
        ver_coef,
        additive_scale=float(args.additive_scale),
        baseline_z=baseline_z,
    )

    pdf.to_csv(out / "kairat_players_manual_axes.csv", index=False)

    # Plot players + team centroid
    fig, ax = plt.subplots(figsize=(11, 7.5))
    ax.scatter(kx, ky, s=240, c="#2c5282", edgecolors="black", linewidths=1.8, zorder=6, label=f"{args.team} centroid")
    ax.scatter(kx, ky, s=340, facecolors="none", edgecolors="black", linewidths=2.0, zorder=7)
    ax.scatter(pdf["dominance_score"].values, pdf["verticality_score"].values, s=80, c="#285e61", edgecolors="white", linewidths=0.5, zorder=5, alpha=0.92)
    for _, r in pdf.iterrows():
        ax.annotate(str(r["player"]), (float(r["dominance_score"]), float(r["verticality_score"])), xytext=(4, 4), textcoords="offset points", fontsize=7, alpha=0.95)
    ax.set_title(f"{args.team} players on manual Dominance × Verticality map (top {args.top_n} by minutes)")
    ax.set_xlabel("Dominance (FA score)")
    ax.set_ylabel("Verticality / Tempo (FA score)")
    fig.tight_layout()
    out_path = out / "fig_kairat_players_on_team_pca.png"
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()

