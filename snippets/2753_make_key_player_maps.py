from pathlib import Path
import csv
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
MATCHES_CSV = ROOT / "data" / "raw" / "matches.csv"
STATSBOMB_DIR = ROOT / "data" / "raw" / "statsbomb" / "league_phase"
SKILLCORNER_DIR = ROOT / "data" / "raw" / "skillcorner"
OUT_DIR = ROOT / "results" / "figures" / "player_profiles"

SKILLCORNER_NAMES = {
    "Dastan Satpaev": "D. Satpayev",
    "Valeriy Gromyko": "V. Gromyko",
    "Aleksandr Martynovich": "A. Martynovich",
}

ON_BALL_TYPES = {"Ball Receipt", "Carry", "Pass", "Shot", "Dribble", "Miscontrol", "Dispossessed"}


def load_kairat_matches():
    with MATCHES_CSV.open(encoding="utf-8") as handle:
        rows = csv.DictReader(handle)
        return [row for row in rows if row["home"] == "Kairat" or row["away"] == "Kairat"]


def draw_statsbomb_pitch(ax):
    ax.set_xlim(0, 120)
    ax.set_ylim(0, 80)
    ax.plot([0, 120, 120, 0, 0], [0, 0, 80, 80, 0], color="#222222", lw=1)
    ax.plot([60, 60], [0, 80], color="#222222", lw=1)
    ax.add_patch(plt.Circle((60, 40), 10, fill=False, color="#222222", lw=1))
    ax.plot([18, 18, 0], [18, 62, 62], color="#222222", lw=1)
    ax.plot([0, 18, 18], [18, 18, 62], color="#222222", lw=1)
    ax.plot([102, 102, 120], [18, 62, 62], color="#222222", lw=1)
    ax.plot([120, 102, 102], [18, 18, 62], color="#222222", lw=1)
    ax.plot([6, 6, 0], [30, 50, 50], color="#222222", lw=1)
    ax.plot([0, 6, 6], [30, 30, 50], color="#222222", lw=1)
    ax.plot([114, 114, 120], [30, 50, 50], color="#222222", lw=1)
    ax.plot([120, 114, 114], [30, 30, 50], color="#222222", lw=1)
    ax.axis("off")


def draw_skillcorner_pitch(ax):
    ax.set_xlim(-55, 55)
    ax.set_ylim(-37, 37)
    ax.plot([-52.5, 52.5, 52.5, -52.5, -52.5], [-34, -34, 34, 34, -34], color="#222222", lw=1)
    ax.plot([0, 0], [-34, 34], color="#222222", lw=1)
    ax.add_patch(plt.Circle((0, 0), 9.15, fill=False, color="#222222", lw=1))
    ax.plot([-52.5, -36, -36], [-20.16, -20.16, 20.16], color="#222222", lw=1)
    ax.plot([-52.5, -36, -36], [20.16, 20.16, -20.16], color="#222222", lw=1)
    ax.plot([52.5, 36, 36], [-20.16, -20.16, 20.16], color="#222222", lw=1)
    ax.plot([52.5, 36, 36], [20.16, 20.16, -20.16], color="#222222", lw=1)
    ax.axis("off")


def collect_statsbomb_events(player):
    shots = []
    touches = []
    passes = []
    defensive = []

    for row in load_kairat_matches():
        path = STATSBOMB_DIR / f"{row['statsbomb']}.json"
        with path.open(encoding="utf-8") as handle:
            events = json.load(handle)

        for event in events:
            if (event.get("team") or {}).get("name") != "Kairat":
                continue
            if (event.get("player") or {}).get("name") != player:
                continue

            event_type = (event.get("type") or {}).get("name")
            location = event.get("location") or [None, None]

            if event_type in ON_BALL_TYPES and location[0] is not None and location[1] is not None:
                touches.append((float(location[0]), 80 - float(location[1])))

            if event_type == "Shot" and location[0] is not None and location[1] is not None:
                xg = ((event.get("shot") or {}).get("statsbomb_xg")) or 0
                shots.append((float(location[0]), 80 - float(location[1]), float(xg)))

            if event_type == "Pass":
                passed = event.get("pass") or {}
                end = passed.get("end_location") or [None, None]
                if location[0] is not None and end[0] is not None and location[1] is not None and end[1] is not None:
                    start_x, start_y = float(location[0]), 80 - float(location[1])
                    end_x, end_y = float(end[0]), 80 - float(end[1])
                    progressive = end_x - start_x >= 10
                    into_box = end_x >= 102 and 18 <= float(end[1]) <= 62
                    shot_assist = bool(passed.get("shot_assist"))
                    completed = passed.get("outcome") is None
                    passes.append((start_x, start_y, end_x, end_y, progressive, into_box, shot_assist, completed))

            if event_type in {"Pressure", "Interception", "Clearance"} and location[0] is not None and location[1] is not None:
                defensive.append((float(location[0]), 80 - float(location[1]), event_type))

    return shots, touches, passes, defensive


def collect_dynamic_events(short_name):
    runs = []
    for row in load_kairat_matches():
        path = SKILLCORNER_DIR / row["skillcorner"] / f"{row['skillcorner']}_dynamic_events.csv"
        frame = pd.read_csv(
            path,
            usecols=["team_shortname", "event_type", "player_name", "x_start", "y_start", "x_end", "y_end", "dangerous"],
            low_memory=False,
        )
        frame = frame[
            frame["team_shortname"].astype(str).str.contains("Kairat", case=False, na=False)
            & (frame["event_type"] == "off_ball_run")
            & (frame["player_name"] == short_name)
            & (frame["dangerous"] == True)
        ]
        for item in frame.itertuples(index=False):
            runs.append((float(item.x_start), -float(item.y_start), float(item.x_end), -float(item.y_end)))
    return runs


def save_satpaev():
    shots, _, _, _ = collect_statsbomb_events("Dastan Satpaev")
    runs = collect_dynamic_events(SKILLCORNER_NAMES["Dastan Satpaev"])

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    draw_statsbomb_pitch(axes[0])
    for x, y, xg in shots:
        axes[0].scatter(x, y, s=60 + 550 * xg, color="#d69e2e", alpha=0.75, edgecolor="#111111", linewidth=0.6)
    axes[0].set_title("Dastan Satpaev shots")

    draw_skillcorner_pitch(axes[1])
    for x0, y0, x1, y1 in runs:
        axes[1].plot([x0, x1], [y0, y1], color="#1f77b4", alpha=0.35, lw=1.2)
        axes[1].scatter(x1, y1, s=12, color="#1f77b4", alpha=0.7)
    axes[1].set_title("Dangerous off-ball runs")
    axes[0].text(4, 4, "Shot size scales with xG", fontsize=9, color="#444444")

    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_satpaev_profile.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def save_gromyko():
    _, touches, passes, _ = collect_statsbomb_events("Valeriy Gromyko")

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    draw_statsbomb_pitch(axes[0])
    if touches:
        xs = [item[0] for item in touches]
        ys = [item[1] for item in touches]
        heatmap, xedges, yedges = np.histogram2d(xs, ys, bins=(12, 8), range=[[0, 120], [0, 80]])
        axes[0].imshow(
            heatmap.T,
            extent=[0, 120, 0, 80],
            origin="lower",
            cmap="YlOrBr",
            alpha=0.8,
            aspect="auto",
        )
    axes[0].set_title("Valeriy Gromyko touch map")

    draw_statsbomb_pitch(axes[1])
    seen = set()
    for start_x, start_y, end_x, end_y, progressive, into_box, shot_assist, completed in passes:
        if not completed:
            continue
        if not (into_box or shot_assist):
            continue
        color = "#c53030" if shot_assist else "#2b6cb0"
        alpha = 0.9 if shot_assist else 0.45
        label = "Shot assist" if shot_assist else "Pass into box"
        axes[1].plot([start_x, end_x], [start_y, end_y], color=color, alpha=alpha, lw=1.4, label=label if label not in seen else None)
        axes[1].scatter(end_x, end_y, s=16, color=color, alpha=alpha)
        seen.add(label)
    axes[1].set_title("Passes into the box and shot assists")
    axes[1].legend(loc="lower left", frameon=False, fontsize=9)

    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_gromyko_profile.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def save_martynovich():
    _, _, passes, defensive = collect_statsbomb_events("Aleksandr Martynovich")

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    draw_statsbomb_pitch(axes[0])
    for start_x, start_y, end_x, end_y, progressive, into_box, shot_assist, completed in passes:
        if not completed or not progressive:
            continue
        axes[0].plot([start_x, end_x], [start_y, end_y], color="#2f855a", alpha=0.28, lw=1.0)
        axes[0].scatter(end_x, end_y, s=8, color="#2f855a", alpha=0.5)
    axes[0].set_title("Aleksandr Martynovich progressive passes")

    draw_statsbomb_pitch(axes[1])
    colors = {"Pressure": "#6b46c1", "Interception": "#dd6b20", "Clearance": "#c53030"}
    sizes = {"Pressure": 18, "Interception": 26, "Clearance": 22}
    seen = set()
    for x, y, event_type in defensive:
        axes[1].scatter(
            x,
            y,
            s=sizes[event_type],
            color=colors[event_type],
            alpha=0.6,
            label=event_type if event_type not in seen else None,
        )
        seen.add(event_type)
    axes[1].set_title("Defensive actions")
    axes[1].legend(loc="lower left", frameon=False, fontsize=9)

    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_martynovich_profile.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    save_satpaev()
    save_gromyko()
    save_martynovich()


if __name__ == "__main__":
    main()
