from collections import Counter, defaultdict
from pathlib import Path
import csv
import json

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
MATCHES_CSV = ROOT / "data" / "raw" / "matches.csv"
EVENTS_DIR = ROOT / "data" / "raw" / "statsbomb" / "league_phase"
OUTPUT = ROOT / "data" / "processed" / "analysis3" / "league_player_metrics.csv"


def event_time(event):
    return float(event.get("minute", 0)) + float(event.get("second", 0)) / 60


def load_matches():
    with MATCHES_CSV.open(encoding="utf-8") as handle:
        return [row for row in csv.DictReader(handle) if row.get("statsbomb")]


def box_touch(event_type, location):
    if event_type not in {"Ball Receipt", "Carry", "Pass", "Shot", "Dribble", "Miscontrol", "Dispossessed"}:
        return False
    if not location or len(location) < 2:
        return False
    x, y = float(location[0]), float(location[1])
    return x >= 102 and 18 <= y <= 62


def build_table():
    minutes = defaultdict(float)
    matches = defaultdict(set)
    teams = {}
    positions = defaultdict(list)
    stats = defaultdict(lambda: defaultdict(float))

    for row in load_matches():
        path = EVENTS_DIR / f"{row['statsbomb']}.json"
        if not path.exists():
            continue

        with path.open(encoding="utf-8") as handle:
            events = json.load(handle)

        if not events:
            continue

        end_time = max(event_time(event) for event in events)
        active = defaultdict(dict)

        for event in events:
            team = (event.get("team") or {}).get("name")
            event_type = (event.get("type") or {}).get("name")

            if event_type == "Starting XI":
                for slot in ((event.get("tactics") or {}).get("lineup") or []):
                    player = (slot.get("player") or {}).get("name")
                    position = (slot.get("position") or {}).get("name")
                    if player:
                        active[team][player] = 0.0
                        teams[player] = team
                        if position:
                            positions[player].append(position)
            elif event_type == "Substitution":
                player_off = (event.get("player") or {}).get("name")
                player_on = (((event.get("substitution") or {}).get("replacement")) or {}).get("name")
                when = event_time(event)
                if player_off in active[team]:
                    minutes[player_off] += when - active[team].pop(player_off)
                    matches[player_off].add(row["statsbomb"])
                if player_on:
                    active[team][player_on] = when
                    teams[player_on] = team
            else:
                player = (event.get("player") or {}).get("name")
                position = (event.get("position") or {}).get("name")
                if player:
                    teams[player] = team
                    if position:
                        positions[player].append(position)

        for team, players in active.items():
            for player, start in players.items():
                minutes[player] += end_time - start
                matches[player].add(row["statsbomb"])

        for event in events:
            player = (event.get("player") or {}).get("name")
            if not player:
                continue

            event_type = (event.get("type") or {}).get("name")
            location = event.get("location") or [None, None]

            stats[player]["obv_total"] += event.get("obv_total_net") or 0
            if box_touch(event_type, location):
                stats[player]["box_touches"] += 1

            if event_type == "Shot":
                shot = event.get("shot") or {}
                stats[player]["shots"] += 1
                stats[player]["xg"] += shot.get("statsbomb_xg") or 0
            elif event_type == "Pass":
                passed = event.get("pass") or {}
                end = passed.get("end_location") or [None, None]
                if location[0] is not None and end[0] is not None and float(end[0]) - float(location[0]) >= 10:
                    stats[player]["progressive_passes"] += 1
                if passed.get("shot_assist"):
                    stats[player]["shot_assists"] += 1
                if passed.get("goal_assist"):
                    stats[player]["goal_assists"] += 1
                if end[0] is not None and end[1] is not None and float(end[0]) >= 102 and 18 <= float(end[1]) <= 62:
                    stats[player]["passes_into_box"] += 1
            elif event_type == "Carry":
                carried = event.get("carry") or {}
                end = carried.get("end_location") or [None, None]
                if location[0] is not None and end[0] is not None and float(end[0]) - float(location[0]) >= 10:
                    stats[player]["progressive_carries"] += 1
            elif event_type == "Pressure":
                stats[player]["pressures"] += 1
            elif event_type == "Interception":
                stats[player]["interceptions"] += 1
            elif event_type == "Clearance":
                stats[player]["clearances"] += 1

    rows = []
    metric_names = [
        "shots",
        "xg",
        "box_touches",
        "shot_assists",
        "goal_assists",
        "passes_into_box",
        "progressive_passes",
        "progressive_carries",
        "pressures",
        "interceptions",
        "clearances",
        "obv_total",
    ]

    for player, total_minutes in minutes.items():
        if total_minutes <= 0:
            continue

        row = {
            "player": player,
            "team": teams.get(player, ""),
            "minutes": round(total_minutes, 3),
            "matches": len(matches[player]),
            "position": Counter(positions[player]).most_common(1)[0][0] if positions[player] else "",
        }

        for metric in metric_names:
            value = stats[player].get(metric, 0.0)
            row[metric] = round(value, 6) if metric in {"xg", "obv_total"} else int(value)
            row[f"{metric}_p90"] = round(float(value) * 90 / total_minutes, 6)

        rows.append(row)

    frame = pd.DataFrame(rows)
    if frame.empty:
        raise SystemExit("No league data was loaded.")

    frame = frame.sort_values(["team", "minutes", "player"], ascending=[True, False, True]).reset_index(drop=True)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(OUTPUT, index=False)


if __name__ == "__main__":
    build_table()
