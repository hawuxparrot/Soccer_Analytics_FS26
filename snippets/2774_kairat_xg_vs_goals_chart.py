"""Total xG vs actual goals for all Kairat players (UCL league phase).

Data sources:
  - xG totals: ``league_player_metrics.csv`` (StatsBomb shots, built by 2751)
  - Goals: SkillCorner match JSON ``players[].goal`` per match (summed across Kairat fixtures)

Outputs:
  - ``data/processed/analysis3/kairat_player_xg_goals.csv``
  - ``results/figures/player_benchmarks/Kairat_xG_vs_Goals.png``
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from name_map import DYNAMIC_TO_LEAGUE, get_display_name

ROOT = Path(__file__).resolve().parents[1]
MATCHES_CSV = ROOT / "data" / "raw" / "matches.csv"
SKILLCORNER_DIR = ROOT / "data" / "raw" / "skillcorner"
LEAGUE_FILE = ROOT / "data" / "processed" / "analysis3" / "league_player_metrics.csv"
OUTPUT_CSV = ROOT / "data" / "processed" / "analysis3" / "kairat_player_xg_goals.csv"
OUTPUT_PNG = ROOT / "results" / "figures" / "player_benchmarks" / "Kairat_xG_vs_Goals.png"

TARGET_TEAM = "Kairat"
XG_COLOR = "#72a6d3"
GOALS_COLOR = "#f19756"

# SkillCorner full name -> league_player_metrics.player
NAME_ALIASES = {
    "Dastan Satpayev": "Dastan Satpaev",
    "Dan Glazer": "Dan Leon Glazer",
    "Aleksandr Shirobokov": "Alexander Shirobokov",
    "Olzhas Baibek": "Olzhas Baybek",
}


def load_kairat_matches() -> list[dict[str, str]]:
    with MATCHES_CSV.open(encoding="utf-8") as handle:
        return [
            row
            for row in csv.DictReader(handle)
            if row["home"] == TARGET_TEAM or row["away"] == TARGET_TEAM
        ]


def aggregate_goals_from_skillcorner() -> dict[str, int]:
    """Sum ``goal`` counts for Kairat players across league-phase matches."""
    goals: dict[str, int] = defaultdict(int)

    for row in load_kairat_matches():
        path = SKILLCORNER_DIR / f"{row['skillcorner']}.json"
        if not path.exists():
            continue

        data = json.loads(path.read_text(encoding="utf-8"))
        if "Kairat" in data["home_team"]["name"]:
            kairat_team_id = data["home_team"]["id"]
        else:
            kairat_team_id = data["away_team"]["id"]

        for player in data["players"]:
            if player["team_id"] != kairat_team_id:
                continue
            full_name = f"{player['first_name']} {player['last_name']}".strip()
            full_name = NAME_ALIASES.get(full_name, full_name)
            full_name = DYNAMIC_TO_LEAGUE.get(full_name, full_name)
            goals[full_name] += int(player.get("goal") or 0)

    return dict(goals)


def build_player_table() -> pd.DataFrame:
    league = pd.read_csv(LEAGUE_FILE)
    kairat = league[league["team"] == TARGET_TEAM].copy()
    goal_map = aggregate_goals_from_skillcorner()

    kairat["goals"] = kairat["player"].map(goal_map).fillna(0).astype(int)
    kairat["xg"] = kairat["xg"].astype(float).round(3)
    kairat["display_name"] = kairat["player"].map(get_display_name)

    out = kairat[
        [
            "player",
            "display_name",
            "position",
            "minutes",
            "matches",
            "xg",
            "goals",
        ]
    ].sort_values(["xg", "goals", "player"], ascending=[False, False, True])
    return out.reset_index(drop=True)


def plot_chart(df: pd.DataFrame) -> None:
    """Horizontal grouped bars for players with xG > 0 or at least one goal."""
    plot_df = df[(df["xg"] > 0) | (df["goals"] > 0)].copy()
    if plot_df.empty:
        raise ValueError("No players with xG or goals to plot.")

    plot_df = plot_df.sort_values("xg", ascending=True)
    labels = plot_df["display_name"].tolist()
    xg_vals = plot_df["xg"].to_numpy()
    goal_vals = plot_df["goals"].to_numpy()

    y = np.arange(len(labels))
    bar_h = 0.36

    fig, ax = plt.subplots(figsize=(10, max(4.5, 0.45 * len(labels))), dpi=200)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    ax.barh(y - bar_h / 2, xg_vals, height=bar_h, color=XG_COLOR, label="xG")
    ax.barh(y + bar_h / 2, goal_vals, height=bar_h, color=GOALS_COLOR, label="Goals")

    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=11)
    ax.set_xlabel("Value", fontsize=13)
    ax.set_title(
        "Total xG vs Goals — Kairat (UCL 2025/26 League Phase)",
        fontsize=16,
        pad=14,
    )

    xmax = max(float(xg_vals.max()), float(goal_vals.max()), 0.5)
    ax.set_xlim(0, xmax * 1.12 + 0.15)
    ax.legend(loc="upper right", frameon=True, fontsize=11)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    OUTPUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(OUTPUT_PNG, bbox_inches="tight", facecolor="white", edgecolor="none")
    plt.close()


def main() -> None:
    df = build_player_table()
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_CSV, index=False)
    plot_chart(df)

    scorers = int((df["goals"] > 0).sum())
    print(f"Saved table ({len(df)} players): {OUTPUT_CSV}")
    print(f"Saved figure: {OUTPUT_PNG}")
    print(f"Players with ≥1 goal (SkillCorner): {scorers} / {len(df)}")
    print(f"Team goals (SkillCorner sum): {int(df['goals'].sum())}")


if __name__ == "__main__":
    main()
