from collections import Counter, defaultdict
from pathlib import Path
import csv
import json

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
MATCHES_CSV = ROOT / "data" / "raw" / "matches.csv"
SKILLCORNER_DIR = ROOT / "data" / "raw" / "skillcorner"
OUTPUT = ROOT / "data" / "processed" / "analysis3" / "kairat_dynamic_metrics.csv"
ALIASES = {
    "Dastan Satpayev": "Dastan Satpaev",
}


def load_matches():
    with MATCHES_CSV.open(encoding="utf-8") as handle:
        rows = csv.DictReader(handle)
        return [row for row in rows if row["home"] == "Kairat" or row["away"] == "Kairat"]


def load_player_info(match_id):
    path = SKILLCORNER_DIR / match_id / f"{match_id}.json"
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    kairat_team_id = data["home_team"]["id"] if "Kairat" in data["home_team"]["name"] else data["away_team"]["id"]
    info = {}
    for player in data["players"]:
        if player["team_id"] != kairat_team_id:
            continue
        short_name = player["short_name"]
        full_name = f"{player['first_name']} {player['last_name']}".strip()
        full_name = ALIASES.get(full_name, full_name)
        total = player.get("playing_time") or {}
        total = total.get("total") or {}
        info[short_name] = {
            "player": full_name,
            "position": player["player_role"]["acronym"],
            "minutes": float(total.get("minutes_played_regular_time") or 0.0),
        }
    return info


def build_table():
    totals = defaultdict(lambda: defaultdict(float))
    names = {}
    positions = defaultdict(list)

    usecols = [
        "team_shortname",
        "event_type",
        "event_subtype",
        "player_name",
        "duration",
        "distance_covered",
        "xthreat",
        "dangerous",
        "received",
        "stop_possession_danger",
        "reduce_possession_danger",
        "force_backward",
    ]

    for row in load_matches():
        match_id = row["skillcorner"]
        player_info = load_player_info(match_id)
        path = SKILLCORNER_DIR / match_id / f"{match_id}_dynamic_events.csv"
        frame = pd.read_csv(path, usecols=usecols, low_memory=False)
        frame = frame[frame["team_shortname"].astype(str).str.contains("Kairat", case=False, na=False)]

        for short_name, info in player_info.items():
            names[short_name] = info["player"]
            positions[short_name].append(info["position"])
            totals[short_name]["minutes"] += info["minutes"]

        for item in frame.itertuples(index=False):
            short_name = item.player_name
            if pd.isna(short_name):
                continue

            if pd.notna(item.duration):
                totals[short_name]["tracked_duration"] += float(item.duration)

            if item.event_type == "off_ball_run":
                totals[short_name]["off_ball_runs"] += 1
                if pd.notna(item.distance_covered):
                    totals[short_name]["off_ball_distance"] += float(item.distance_covered)
                if pd.notna(item.xthreat):
                    totals[short_name]["off_ball_xthreat"] += float(item.xthreat)
                if bool(item.dangerous):
                    totals[short_name]["dangerous_off_ball_runs"] += 1
                subtype = str(item.event_subtype)
                if subtype == "behind":
                    totals[short_name]["behind_runs"] += 1
                if subtype == "run_ahead_of_the_ball":
                    totals[short_name]["run_ahead_runs"] += 1
                if subtype == "overlap":
                    totals[short_name]["overlap_runs"] += 1
                if subtype == "support":
                    totals[short_name]["support_runs"] += 1
            elif item.event_type == "passing_option":
                totals[short_name]["passing_options"] += 1
                if pd.notna(item.xthreat):
                    totals[short_name]["passing_option_xthreat"] += float(item.xthreat)
                if bool(item.dangerous):
                    totals[short_name]["dangerous_passing_options"] += 1
                if bool(item.received):
                    totals[short_name]["received_passing_options"] += 1
            elif item.event_type == "on_ball_engagement":
                totals[short_name]["on_ball_engagements"] += 1
                if bool(item.stop_possession_danger):
                    totals[short_name]["stop_possession_danger"] += 1
                if bool(item.reduce_possession_danger):
                    totals[short_name]["reduce_possession_danger"] += 1
                if bool(item.force_backward):
                    totals[short_name]["force_backward"] += 1
            elif item.event_type == "player_possession":
                totals[short_name]["player_possessions"] += 1

    rows = []
    metric_names = [
        "off_ball_runs",
        "off_ball_distance",
        "off_ball_xthreat",
        "dangerous_off_ball_runs",
        "behind_runs",
        "run_ahead_runs",
        "overlap_runs",
        "support_runs",
        "passing_options",
        "passing_option_xthreat",
        "dangerous_passing_options",
        "received_passing_options",
        "on_ball_engagements",
        "stop_possession_danger",
        "reduce_possession_danger",
        "force_backward",
        "player_possessions",
    ]

    for short_name, values in totals.items():
        minutes = values.get("minutes", 0.0)
        if minutes <= 0:
            continue

        row = {
            "short_name": short_name,
            "player": names.get(short_name, short_name),
            "position": Counter(positions[short_name]).most_common(1)[0][0] if positions[short_name] else "",
            "minutes": round(minutes, 3),
        }

        for metric in metric_names:
            value = float(values.get(metric, 0.0))
            row[metric] = round(value, 6) if metric in {"off_ball_distance", "off_ball_xthreat", "passing_option_xthreat"} else int(value)
            row[f"{metric}_p90"] = round(value * 90 / minutes, 6)

        rows.append(row)

    frame = pd.DataFrame(rows)
    if frame.empty:
        raise SystemExit("No Kairat dynamic events were loaded.")

    frame = frame.sort_values(["minutes", "player"], ascending=[False, True]).reset_index(drop=True)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(OUTPUT, index=False)


if __name__ == "__main__":
    build_table()
