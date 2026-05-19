"""Generate 24_* from league_player_metrics.csv + kairat_dynamic_metrics.csv only."""
from pathlib import Path

from dynamic_radar_common import run_dynamic_ranking_table

ROOT = Path(__file__).resolve().parents[1]
LEAGUE_FILE = ROOT / "data" / "processed" / "analysis3" / "league_player_metrics.csv"
DYNAMIC_FILE = ROOT / "data" / "processed" / "analysis3" / "kairat_dynamic_metrics.csv"
RANKING_CSV = ROOT / "data" / "processed" / "analysis3" / "kairat_defenders_dynamic_radar_rankings.csv"
OUT_PNG = ROOT / "results" / "figures" / "player_benchmarks" / "24_Kairat_Defenders_Dynamic_Radar_Ranking_Table.png"

MIN_MINUTES = 300
TITLE = "Kairat Defenders — Dynamic per-metric squad ranking (high → low)"


def main():
    run_dynamic_ranking_table(
        "Defender",
        league_file=LEAGUE_FILE,
        dynamic_file=DYNAMIC_FILE,
        ranking_csv=RANKING_CSV,
        out_png=OUT_PNG,
        title=TITLE,
        min_minutes=MIN_MINUTES,
    )


if __name__ == "__main__":
    main()
