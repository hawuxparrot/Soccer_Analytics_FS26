"""
Compute manual Dominance × Verticality components per team-match row and fit FA (Option B).

Outputs under out-dir:
- team_match_manual_axes.csv
- team_centroids_manual_axes.csv
- fa_model_dominance.json
- fa_model_verticality.json
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
from sklearn.decomposition import FactorAnalysis, PCA
import unicodedata


GOAL_X = 120.0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--matches-csv", type=Path, required=True)
    p.add_argument("--events-dir", type=Path, required=True)
    p.add_argument("--statsbomb-column", type=str, default="statsbomb")
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--highlight-team", type=str, default="Kairat")
    p.add_argument("--random-state", type=int, default=42)
    return p.parse_args()


def load_events(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def _norm_team(s: str) -> str:
    """Normalize team names for matching across data sources."""
    s = (s or "").strip().lower()
    s = "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))
    # common punctuation/spacing normalization
    for ch in ("’", "'", ".", ","):
        s = s.replace(ch, "")
    s = s.replace("&", "and")
    s = " ".join(s.split())
    return s


def _map_expected_to_actual(expected_home: str, expected_away: str, actual_teams: list[str]) -> tuple[str, str]:
    """Map matches.csv home/away names to event JSON team names.

    StatsBomb team naming can differ from our matches.csv (e.g. 'Bayern München' vs 'Bayern Munich').
    We map by normalized string similarity (exact normalized match first), otherwise fall back to
    a simple best-overlap heuristic.
    """
    if len(actual_teams) != 2:
        return expected_home, expected_away
    a0, a1 = actual_teams
    nh, na = _norm_team(expected_home), _norm_team(expected_away)
    n0, n1 = _norm_team(a0), _norm_team(a1)
    # exact normalized match
    if nh == n0 and na == n1:
        return a0, a1
    if nh == n1 and na == n0:
        return a1, a0

    def score(ne: str, na_: str) -> int:
        # token overlap score
        te = set(ne.split())
        ta = set(na_.split())
        return len(te & ta)

    # assign home to the better-scoring actual team
    s00 = score(nh, n0)
    s01 = score(nh, n1)
    if s00 > s01:
        return a0, a1
    if s01 > s00:
        return a1, a0
    # tie: use away score as tiebreaker
    s10 = score(na, n0)
    s11 = score(na, n1)
    if s10 > s11:
        return a0, a1
    if s11 > s10:
        return a1, a0
    # last resort: keep order
    return a0, a1


def event_time_seconds(e: dict[str, Any]) -> float:
    minute = float(e.get("minute", 0))
    second = float(e.get("second", 0))
    period = int(e.get("period", 1))
    base = {1: 0.0, 2: 45 * 60.0, 3: 90 * 60.0, 4: 105 * 60.0}.get(period, 0.0)
    return base + minute * 60.0 + second


def is_completed_pass(e: dict[str, Any]) -> bool:
    p = e.get("pass") or {}
    return p.get("outcome") is None


def is_cross_pass(e: dict[str, Any]) -> bool:
    p = e.get("pass") or {}
    t = (p.get("type") or {}).get("name") or ""
    return bool(p.get("cross")) or t.lower() == "cross"


def pass_end_location(e: dict[str, Any]) -> tuple[float, float] | None:
    p = e.get("pass") or {}
    end = p.get("end_location")
    if not end or len(end) < 2:
        return None
    return float(end[0]), float(end[1])


def loc_xy(e: dict[str, Any]) -> tuple[float, float] | None:
    loc = e.get("location")
    if not loc or len(loc) < 2:
        return None
    return float(loc[0]), float(loc[1])


def is_progressive_pass(e: dict[str, Any]) -> bool:
    start = loc_xy(e)
    end = pass_end_location(e)
    if start is None or end is None:
        return False
    return (end[0] - start[0]) >= 10.0


def is_tackle_duel(e: dict[str, Any]) -> bool:
    if (e.get("type") or {}).get("name") != "Duel":
        return False
    duel = e.get("duel") or {}
    dname = (duel.get("type") or {}).get("name") or ""
    return dname.lower() == "tackle"


def in_box(loc: tuple[float, float] | None) -> bool:
    if loc is None:
        return False
    x, y = loc
    return (x >= 102.0) and (18.0 <= y <= 62.0)


def in_zone14(loc: tuple[float, float] | None) -> bool:
    if loc is None:
        return False
    x, y = loc
    return (90.0 <= x <= 102.0) and (30.0 <= y <= 50.0)


def is_on_ball_action(typ: str) -> bool:
    return typ in {"Pass", "Carry", "Shot", "Dribble"}


@dataclass
class TeamRow:
    match_id: str
    date: str | None
    utc: str | None
    home_away: str
    team_name: str
    opponent_name: str
    minutes: float
    # dominance-related raw components
    actions: int
    actions_share: float
    passes_attempted: int
    passes_completed: int
    pass_completion_rate: float | None
    field_tilt: float | None
    avg_sequence_duration_sec: float | None
    deep_completions: int
    deep_completions_per90: float | None
    zone14_touches: int
    zone14_touches_per90: float | None
    ppda: float | None
    ppda_pressing: float | None
    # verticality-related raw components
    direct_speed_mps: float | None
    progressive_pass_ratio: float | None
    pass_distance_ratio: float | None
    direct_attack_volume: int
    direct_attack_volume_per90: float | None
    line_breaking_passes: int
    line_breaking_passes_per90: float | None
    avg_pass_length: float | None
    hockey_assists: int
    hockey_assists_per90: float | None


def _safe_div(a: float, b: float) -> float | None:
    if b <= 0:
        return None
    return a / b


def _per90(count: float, minutes: float) -> float | None:
    if minutes <= 0:
        return None
    return 90.0 * float(count) / float(minutes)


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
    # keep original order by index/timestamp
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


def compute_team_match_rows(match_id: str, date: str | None, utc: str | None, home: str, away: str, events: list[dict[str, Any]]) -> list[TeamRow]:
    # minutes proxy: last event minute/second
    mins = 90.0
    if events:
        mins = max(float(e.get("minute", 0)) + float(e.get("second", 0)) / 60.0 for e in events) or 90.0

    poss = group_possessions(events)
    # precompute per-possession ordering of passes for hockey assist
    pass_prev_in_poss: dict[str, str] = {}
    for pid, evs in poss.items():
        last_pass_id: str | None = None
        for e in evs:
            if (e.get("type") or {}).get("name") == "Pass":
                eid = str(e.get("id"))
                if last_pass_id is not None:
                    pass_prev_in_poss[eid] = last_pass_id
                last_pass_id = eid

    # build per-team accumulators
    # map expected team names to actual event team names for counting.
    actual_teams = sorted({(e.get("team") or {}).get("name") for e in events if (e.get("team") or {}).get("name")})
    actual_home, actual_away = _map_expected_to_actual(home, away, actual_teams)
    # store expected names in output, but count events using actual names
    teams = [(home, actual_home, "home", away, actual_away), (away, actual_away, "away", home, actual_home)]
    # action totals for share
    actions_by_team: dict[str, int] = defaultdict(int)
    for e in events:
        tname = (e.get("team") or {}).get("name")
        typ = (e.get("type") or {}).get("name") or ""
        if tname and is_on_ball_action(typ):
            actions_by_team[tname] += 1
    actions_total = sum(actions_by_team.values())

    # final-third completed passes for field tilt (per match)
    final_third_completed_by_team: dict[str, int] = defaultdict(int)
    for e in events:
        if (e.get("type") or {}).get("name") != "Pass":
            continue
        tname = (e.get("team") or {}).get("name")
        if not tname:
            continue
        start = loc_xy(e)
        if start is None:
            continue
        if start[0] < 80.0:
            continue
        if not is_completed_pass(e):
            continue
        final_third_completed_by_team[tname] += 1
    ft_total = sum(final_third_completed_by_team.values())

    # sequence-level stats per team
    seq_durs: dict[str, list[float]] = defaultdict(list)
    direct_speeds: dict[str, list[float]] = defaultdict(list)
    direct_attack_count: dict[str, int] = defaultdict(int)
    for pid, evs in poss.items():
        tname = possession_team_name(evs)
        if not tname:
            continue
        dur = possession_duration_sec(evs)
        if dur is not None:
            seq_durs[tname].append(dur)
        start = possession_start_loc(evs)
        end = possession_end_loc(evs)
        if start is not None and end is not None and dur and dur > 0 and possession_ends_in_shot_or_box_touch(evs):
            dx = max(0.0, float(end[0] - start[0]))
            direct_speeds[tname].append(dx / float(dur))
        if start is not None and start[0] < 60.0 and dur is not None and dur <= 15.0 and possession_ends_in_shot_or_box_touch(evs):
            direct_attack_count[tname] += 1

    # hockey assists per team: shot.key_pass_id then previous pass in same possession
    hockey_by_team: dict[str, int] = defaultdict(int)
    for e in events:
        if (e.get("type") or {}).get("name") != "Shot":
            continue
        tname = (e.get("team") or {}).get("name")
        if not tname:
            continue
        sh = e.get("shot") or {}
        kp = sh.get("key_pass_id")
        if not kp:
            continue
        prev = pass_prev_in_poss.get(str(kp))
        if prev:
            hockey_by_team[tname] += 1

    rows: list[TeamRow] = []
    for team_name, actual_team, ha, opp, actual_opp in teams:
        # per-team event scans
        pass_att = 0
        pass_comp = 0
        progressive_passes = 0
        deep_comp = 0
        zone14 = 0
        line_break = 0
        pass_len_sum = 0.0
        pass_len_n = 0
        pass_vert = 0.0
        pass_horiz = 0.0
        # PPDA pieces
        opp_completed_passes_own60 = 0
        def_actions_att60 = 0

        for e in events:
            tname = (e.get("team") or {}).get("name")
            typ = (e.get("type") or {}).get("name") or ""
            loc = loc_xy(e)

            if tname == actual_team:
                if in_zone14(loc):
                    zone14 += 1
                if typ == "Pass":
                    pass_att += 1
                    if is_completed_pass(e):
                        pass_comp += 1
                    if is_progressive_pass(e):
                        progressive_passes += 1
                    # deep completions: completed non-cross ending within 20m of goal
                    end = pass_end_location(e)
                    if end is not None and is_completed_pass(e) and (not is_cross_pass(e)) and end[0] >= (GOAL_X - 20.0):
                        deep_comp += 1
                    # avg pass length
                    plen = (e.get("pass") or {}).get("length")
                    if plen is not None:
                        pass_len_sum += float(plen)
                        pass_len_n += 1
                    # distance ratio (completed passes only)
                    if is_completed_pass(e) and loc is not None and end is not None:
                        dx = float(end[0] - loc[0])
                        dy = float(end[1] - loc[1])
                        pass_vert += max(0.0, dx)
                        pass_horiz += abs(dy)
                    # line-breaking proxy: completed pass with big forward gain into final third
                    if is_completed_pass(e) and loc is not None and end is not None:
                        if (end[0] - loc[0]) >= 20.0 and end[0] >= 80.0:
                            line_break += 1

                # defensive actions for PPDA denominator (in attacking 60%: x>=48)
                if loc is not None and loc[0] >= 48.0:
                    if typ == "Pressure":
                        def_actions_att60 += 1
                    elif typ == "Interception":
                        def_actions_att60 += 1
                    elif is_tackle_duel(e):
                        def_actions_att60 += 1

            elif tname == actual_opp:
                # PPDA numerator: opponent completed passes in their own 60% (x<=72)
                if typ == "Pass" and is_completed_pass(e):
                    if loc is not None and loc[0] <= 72.0:
                        opp_completed_passes_own60 += 1

        actions = int(actions_by_team.get(actual_team, 0))
        actions_share = float(actions) / float(actions_total) if actions_total > 0 else float("nan")
        pcr = _safe_div(pass_comp, pass_att)
        field_tilt = _safe_div(final_third_completed_by_team.get(actual_team, 0), ft_total) if ft_total > 0 else None
        avg_seq = float(np.mean(seq_durs.get(team_name, []))) if seq_durs.get(team_name) else None
        ppda = _safe_div(opp_completed_passes_own60, def_actions_att60)
        ppda_pressing = (-ppda) if ppda is not None else None

        rows.append(
            TeamRow(
                match_id=match_id,
                date=str(date) if date is not None else None,
                utc=str(utc) if utc is not None else None,
                home_away=ha,
                team_name=team_name,
                opponent_name=opp,
                minutes=float(mins),
                actions=actions,
                actions_share=actions_share,
                passes_attempted=pass_att,
                passes_completed=pass_comp,
                pass_completion_rate=float(pcr) if pcr is not None else None,
                field_tilt=float(field_tilt) if field_tilt is not None else None,
                avg_sequence_duration_sec=float(avg_seq) if avg_seq is not None else None,
                deep_completions=deep_comp,
                deep_completions_per90=_per90(deep_comp, mins),
                zone14_touches=zone14,
                zone14_touches_per90=_per90(zone14, mins),
                ppda=float(ppda) if ppda is not None else None,
                ppda_pressing=float(ppda_pressing) if ppda_pressing is not None else None,
                direct_speed_mps=float(np.mean(direct_speeds.get(actual_team, []))) if direct_speeds.get(actual_team) else None,
                progressive_pass_ratio=_safe_div(progressive_passes, pass_att),
                pass_distance_ratio=_safe_div(pass_vert, pass_horiz + 1e-9),
                direct_attack_volume=int(direct_attack_count.get(actual_team, 0)),
                direct_attack_volume_per90=_per90(direct_attack_count.get(actual_team, 0), mins),
                line_breaking_passes=line_break,
                line_breaking_passes_per90=_per90(line_break, mins),
                avg_pass_length=(pass_len_sum / pass_len_n) if pass_len_n > 0 else None,
                hockey_assists=int(hockey_by_team.get(actual_team, 0)),
                hockey_assists_per90=_per90(hockey_by_team.get(actual_team, 0), mins),
            )
        )

    return rows


def zscore(df: pd.DataFrame, cols: list[str]) -> tuple[pd.DataFrame, dict[str, float], dict[str, float]]:
    mu = {}
    sd = {}
    out = df.copy()
    for c in cols:
        v = pd.to_numeric(out[c], errors="coerce")
        m = float(v.mean(skipna=True))
        s = float(v.std(skipna=True, ddof=0))
        if s <= 0:
            s = 1.0
        mu[c] = m
        sd[c] = s
        out[c + "_z"] = (v - m) / s
    return out, mu, sd


def fit_fa_1factor(Z: np.ndarray, random_state: int) -> tuple[FactorAnalysis, np.ndarray]:
    fa = FactorAnalysis(n_components=1, random_state=int(random_state))
    scores = fa.fit_transform(Z).reshape(-1)
    return fa, scores


def fa_variance_explained(fa: FactorAnalysis, Z: np.ndarray, cols: list[str]) -> dict[str, Any]:
    """Variance explained by a 1-factor FA on z-scored team-match components."""
    loadings = fa.components_[0].astype(float)
    noise = fa.noise_variance_.astype(float)
    scores = fa.transform(Z).reshape(-1)
    z_hat = np.outer(scores, loadings)
    resid = Z - z_hat
    ss_tot = float(np.sum(Z**2))
    ss_res = float(np.sum(resid**2))
    communalities = loadings**2
    return {
        "n_obs": int(Z.shape[0]),
        "n_components": len(cols),
        "mean_communality": float(np.mean(communalities)),
        "total_variance_explained_ratio": float(np.sum(communalities) / len(cols)),
        "reconstruction_r2": float(1.0 - ss_res / ss_tot) if ss_tot > 0 else 0.0,
        "per_variable": {
            cols[i]: {
                "loading": float(loadings[i]),
                "communality": float(communalities[i]),
                "noise_variance": float(noise[i]),
            }
            for i in range(len(cols))
        },
    }


def pca_benchmark(Z: np.ndarray, n_components: int) -> dict[str, float]:
    """PCA on the same z-scored matrix (data-driven upper bound for k components)."""
    k = min(int(n_components), Z.shape[1], Z.shape[0])
    pca = PCA(n_components=k, random_state=0)
    pca.fit(Z)
    evr = pca.explained_variance_ratio_.astype(float).tolist()
    return {
        "n_components": k,
        "explained_variance_ratio": evr,
        "cumulative_explained_variance_ratio": float(np.sum(evr)),
    }


def main() -> None:
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    matches = pd.read_csv(args.matches_csv)
    if args.statsbomb_column not in matches.columns:
        raise KeyError(f"Missing {args.statsbomb_column} in matches CSV.")
    if not {"home", "away"}.issubset(matches.columns):
        raise KeyError("matches.csv must contain home and away columns.")

    all_rows: list[dict[str, Any]] = []
    missing: list[str] = []
    for _, r in matches.iterrows():
        mid = str(r[args.statsbomb_column])
        path = args.events_dir / f"{mid}.json"
        if not path.exists():
            missing.append(path.name)
            continue
        events = load_events(path)
        team_rows = compute_team_match_rows(
            match_id=mid,
            date=r.get("date"),
            utc=r.get("utc"),
            home=str(r["home"]),
            away=str(r["away"]),
            events=events,
        )
        for tr in team_rows:
            all_rows.append(tr.__dict__)

    df = pd.DataFrame(all_rows)
    if df.empty:
        raise ValueError("No team-match rows produced.")

    # define component sets
    dominance_cols = [
        "actions_share",
        "field_tilt",
        "pass_completion_rate",
        "avg_sequence_duration_sec",
        "ppda_pressing",
        "zone14_touches_per90",
        "deep_completions_per90",
    ]
    verticality_cols = [
        "direct_speed_mps",
        "progressive_pass_ratio",
        "pass_distance_ratio",
        "direct_attack_volume_per90",
        "line_breaking_passes_per90",
        "avg_pass_length",
        "hockey_assists_per90",
    ]

    # Z-score components and fit FA separately
    df_z, mu_dom, sd_dom = zscore(df, dominance_cols)
    df_z, mu_ver, sd_ver = zscore(df_z, verticality_cols)

    # FactorAnalysis cannot handle NaNs. Missing component values are treated as
    # "typical" (z = 0) so they do not drive either axis.
    domZ = df_z[[c + "_z" for c in dominance_cols]].to_numpy(dtype=float)
    verZ = df_z[[c + "_z" for c in verticality_cols]].to_numpy(dtype=float)
    domZ = np.nan_to_num(domZ, nan=0.0, posinf=0.0, neginf=0.0)
    verZ = np.nan_to_num(verZ, nan=0.0, posinf=0.0, neginf=0.0)

    dom_fa, dom_scores = fit_fa_1factor(domZ, args.random_state)
    ver_fa, ver_scores = fit_fa_1factor(verZ, args.random_state)

    df_z["dominance_score"] = dom_scores
    df_z["verticality_score"] = ver_scores

    df_z.to_csv(args.out_dir / "team_match_manual_axes.csv", index=False)

    cent = (
        df_z.groupby("team_name")[["dominance_score", "verticality_score"]]
        .mean(numeric_only=True)
        .reset_index()
    )
    cent.to_csv(args.out_dir / "team_centroids_manual_axes.csv", index=False)

    def _fa_model_json(fa: FactorAnalysis, cols: list[str], mu: dict[str, float], sd: dict[str, float]) -> dict[str, Any]:
        # sklearn FactorAnalysis: components_ shape (n_components, n_features)
        loadings = fa.components_[0].astype(float).tolist()
        noise = fa.noise_variance_.astype(float).tolist()
        # score coefficients to reproduce fa.transform on standardized Z:
        # coef = inv(L L^T + diag(psi)) @ L   where L = components_.T
        L = fa.components_.T.astype(float)  # (p, 1)
        psi = np.diag(fa.noise_variance_.astype(float))  # (p, p)
        cov = L @ L.T + psi
        coef = np.linalg.solve(cov, L).reshape(-1).astype(float).tolist()
        return {
            "components": cols,
            "zscore_mean": mu,
            "zscore_std": sd,
            "fa_loadings": {cols[i]: float(loadings[i]) for i in range(len(cols))},
            "fa_noise_variance": {cols[i]: float(noise[i]) for i in range(len(cols))},
            "fa_score_coef": {cols[i]: float(coef[i]) for i in range(len(cols))},
        }

    (args.out_dir / "fa_model_dominance.json").write_text(
        json.dumps(_fa_model_json(dom_fa, dominance_cols, mu_dom, sd_dom), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    (args.out_dir / "fa_model_verticality.json").write_text(
        json.dumps(_fa_model_json(ver_fa, verticality_cols, mu_ver, sd_ver), indent=2, sort_keys=True),
        encoding="utf-8",
    )

    dom_ve = fa_variance_explained(dom_fa, domZ, dominance_cols)
    ver_ve = fa_variance_explained(ver_fa, verZ, verticality_cols)
    allZ = np.hstack([domZ, verZ])
    all_cols = dominance_cols + verticality_cols
    z_hat_all = np.hstack(
        [
            np.outer(dom_scores, dom_fa.components_[0]),
            np.outer(ver_scores, ver_fa.components_[0]),
        ]
    )
    ss_tot_all = float(np.sum(allZ**2))
    ss_res_all = float(np.sum((allZ - z_hat_all) ** 2))
    variance_report = {
        "method": "1-factor FA per hand-defined axis (z-scored components)",
        "dominance_axis": dom_ve,
        "verticality_axis": ver_ve,
        "combined_2d_map": {
            "n_obs": int(allZ.shape[0]),
            "n_components": len(all_cols),
            "reconstruction_r2": float(1.0 - ss_res_all / ss_tot_all) if ss_tot_all > 0 else 0.0,
            "mean_communality": float(
                (dom_ve["mean_communality"] * len(dominance_cols) + ver_ve["mean_communality"] * len(verticality_cols))
                / len(all_cols)
            ),
            "total_variance_explained_ratio": float(
                (dom_ve["total_variance_explained_ratio"] * len(dominance_cols)
                 + ver_ve["total_variance_explained_ratio"] * len(verticality_cols))
                / len(all_cols)
            ),
        },
        "pca_benchmark_same_features": {
            "dominance_pc1": pca_benchmark(domZ, 1),
            "verticality_pc1": pca_benchmark(verZ, 1),
            "all_components_pc1_pc2": pca_benchmark(allZ, 2),
            "all_components_pc1": pca_benchmark(allZ, 1),
        },
        "fa_vs_pca_pc1_correlation": {
            "dominance": float(np.corrcoef(dom_scores, PCA(1, random_state=0).fit_transform(domZ).ravel())[0, 1]),
            "verticality": float(np.corrcoef(ver_scores, PCA(1, random_state=0).fit_transform(verZ).ravel())[0, 1]),
        },
    }
    (args.out_dir / "fa_variance_explained.json").write_text(
        json.dumps(variance_report, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    c2 = variance_report["combined_2d_map"]
    pca2 = variance_report["pca_benchmark_same_features"]["all_components_pc1_pc2"]
    print(
        f"Variance explained — dominance FA: {dom_ve['total_variance_explained_ratio']:.1%} "
        f"(R²={dom_ve['reconstruction_r2']:.3f}); "
        f"verticality FA: {ver_ve['total_variance_explained_ratio']:.1%} "
        f"(R²={ver_ve['reconstruction_r2']:.3f}); "
        f"combined 2D: {c2['total_variance_explained_ratio']:.1%} "
        f"(R²={c2['reconstruction_r2']:.3f}); "
        f"PCA(PC1+PC2) on same 14 features: {pca2['cumulative_explained_variance_ratio']:.1%}",
        flush=True,
    )

    if missing:
        (args.out_dir / "missing_event_files.txt").write_text(
            "\n".join(missing), encoding="utf-8"
        )

    print(f"Wrote {args.out_dir / 'team_match_manual_axes.csv'}")
    print(f"Wrote {args.out_dir / 'team_centroids_manual_axes.csv'}")


if __name__ == "__main__":
    main()

