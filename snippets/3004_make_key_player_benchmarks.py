from pathlib import Path

import pandas as pd
from sklearn.metrics.pairwise import euclidean_distances
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[1]
LEAGUE = ROOT / "data" / "processed" / "analysis3" / "league_player_metrics.csv"
DYNAMIC = ROOT / "data" / "processed" / "analysis3" / "kairat_dynamic_metrics.csv"
SUMMARY = ROOT / "data" / "processed" / "analysis3" / "key_player_benchmark_summary.csv"
PEERS = ROOT / "data" / "processed" / "analysis3" / "key_player_nearest_peers.csv"


CASES = [
    {
        "player": "Dastan Satpaev",
        "role": "attacking_threat",
        "peer_positions": ["Left Wing", "Right Wing", "Center Forward"],
        "rank_metrics": ["shots_p90", "xg_p90", "shot_assists_p90", "progressive_carries_p90"],
        "distance_metrics": ["shots_p90", "xg_p90", "shot_assists_p90", "progressive_carries_p90"],
    },
    {
        "player": "Valeriy Gromyko",
        "role": "progression_creator",
        "peer_positions": ["Left Wing", "Right Wing"],
        "rank_metrics": ["shots_p90", "shot_assists_p90", "passes_into_box_p90", "progressive_passes_p90"],
        "distance_metrics": ["shots_p90", "shot_assists_p90", "passes_into_box_p90", "progressive_passes_p90"],
    },
    {
        "player": "Aleksandr Martynovich",
        "role": "stabilizer",
        "peer_positions": ["Left Center Back", "Right Center Back"],
        "rank_metrics": ["progressive_passes_p90", "obv_total_p90", "pressures_p90", "clearances_p90"],
        "distance_metrics": ["progressive_passes_p90", "obv_total_p90", "pressures_p90", "clearances_p90"],
    },
]


def nearest_peers(target, peers, metrics):
    merged = pd.concat([target, peers], ignore_index=True)
    scaled = StandardScaler().fit_transform(merged[metrics])
    distances = euclidean_distances(scaled[:1], scaled[1:])[0]
    peers = peers.copy()
    peers["distance"] = distances
    return peers.nsmallest(5, "distance")


def build():
    league = pd.read_csv(LEAGUE)
    dynamic = pd.read_csv(DYNAMIC)

    summary_rows = []
    peer_rows = []

    dynamic_lookup = dynamic.set_index("player")

    for case in CASES:
        player = case["player"]
        target = league[league["player"] == player].copy()
        peers = league[
            (league["position"].isin(case["peer_positions"]))
            & (league["minutes"] >= 300)
            & (league["player"] != player)
        ].copy()

        if target.empty or peers.empty:
            continue

        peer_sample = league[
            (league["position"].isin(case["peer_positions"]))
            & (league["minutes"] >= 300)
        ].copy()

        base = {
            "role": case["role"],
            "player": player,
            "team": target.iloc[0]["team"],
            "position": target.iloc[0]["position"],
            "minutes": round(float(target.iloc[0]["minutes"]), 3),
            "peer_sample": len(peer_sample),
        }

        if player in dynamic_lookup.index:
            for column in [
                "off_ball_runs_p90",
                "dangerous_off_ball_runs_p90",
                "off_ball_xthreat_p90",
                "passing_option_xthreat_p90",
                "received_passing_options_p90",
                "stop_possession_danger_p90",
            ]:
                if column in dynamic_lookup.columns:
                    base[column] = round(float(dynamic_lookup.loc[player, column]), 6)

        for metric in case["rank_metrics"]:
            value = float(target.iloc[0][metric])
            rank = int((peer_sample[metric] > value).sum() + 1)
            percentile = float((peer_sample[metric] <= value).mean() * 100)
            base[metric] = round(value, 6)
            base[f"{metric}_rank"] = rank
            base[f"{metric}_percentile"] = round(percentile, 3)

        summary_rows.append(base)

        near = nearest_peers(target, peers, case["distance_metrics"])
        for item in near.itertuples(index=False):
            peer_rows.append(
                {
                    "role": case["role"],
                    "player": player,
                    "peer": item.player,
                    "peer_team": item.team,
                    "peer_position": item.position,
                    "peer_minutes": round(float(item.minutes), 3),
                    "distance": round(float(item.distance), 6),
                }
            )

    pd.DataFrame(summary_rows).to_csv(SUMMARY, index=False)
    pd.DataFrame(peer_rows).to_csv(PEERS, index=False)


if __name__ == "__main__":
    build()
