"""Generate kairat_midfielders_radar_rankings.csv and 15_Kairat_Midfielders_Radar_Ranking_Table.png"""
from pathlib import Path

from overlay_radar_common import LEAGUE_METRIC_COLUMNS
from position_radar_benchmark_common import (
    build_metric_matrix,
    filter_group,
    load_kairat_players,
    render_ranking_table,
)

ROOT = Path(__file__).resolve().parents[1]
LEAGUE_FILE = ROOT / "data" / "processed" / "analysis3" / "league_player_metrics.csv"
DYNAMIC_FILE = ROOT / "data" / "processed" / "analysis3" / "kairat_dynamic_metrics.csv"
RANKING_CSV = ROOT / "data" / "processed" / "analysis3" / "kairat_midfielders_radar_rankings.csv"
OUT_PNG = ROOT / "results" / "figures" / "player_benchmarks" / "15_Kairat_Midfielders_Radar_Ranking_Table.png"

MIN_MINUTES = 300
EXTRA_PLAYERS = {"Ofri Arad"}
MIDFIELD_POSITIONS = {
    "Center Attacking Midfield",
    "Left Attacking Midfield",
    "Right Attacking Midfield",
    "Left Defensive Midfield",
    "Right Defensive Midfield",
    "Center Defensive Midfield",
    "Left Center Midfield",
    "Right Center Midfield",
    "Left Midfield",
    "Right Midfield",
}
TITLE = "Kairat Midfielders — Per-metric squad ranking (high → low)"


def main():
    df = load_kairat_players(
        EXTRA_PLAYERS,
        league_file=LEAGUE_FILE,
        dynamic_file=DYNAMIC_FILE,
        min_minutes=MIN_MINUTES,
    )
    subset = filter_group(df, MIDFIELD_POSITIONS, EXTRA_PLAYERS)
    matrix = build_metric_matrix(subset, LEAGUE_METRIC_COLUMNS)
    RANKING_CSV.parent.mkdir(parents=True, exist_ok=True)
    matrix.to_csv(RANKING_CSV, index=False, encoding="utf-8-sig")
    print(f"Saved: {RANKING_CSV} ({len(subset)} players × {len(LEAGUE_METRIC_COLUMNS)} metrics)")
    render_ranking_table(matrix, TITLE, OUT_PNG)


if __name__ == "__main__":
    main()
