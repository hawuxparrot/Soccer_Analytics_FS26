"""Attackers — dynamic ranking table, passing options & engagements (part 2 of 2)."""
from pathlib import Path

from dynamic_radar_common import run_dynamic_ranking_table

ROOT = Path(__file__).resolve().parents[1]
LEAGUE_FILE = ROOT / "data" / "processed" / "analysis3" / "league_player_metrics.csv"
DYNAMIC_FILE = ROOT / "data" / "processed" / "analysis3" / "kairat_dynamic_metrics.csv"
RANKING_CSV = ROOT / "data" / "processed" / "analysis3" / "kairat_attackers_dynamic_radar_rankings_part2.csv"
OUT_PNG = (
    ROOT
    / "results"
    / "figures"
    / "player_benchmarks"
    / "222_Kairat_Attackers_Dynamic_Radar_Ranking_Table_Part2.png"
)

MIN_MINUTES = 300
TITLE = "Kairat Attackers — Passing options & engagements (per 90, squad rank high → low)"


def main():
    run_dynamic_ranking_table(
        "Attacker",
        league_file=LEAGUE_FILE,
        dynamic_file=DYNAMIC_FILE,
        ranking_csv=RANKING_CSV,
        out_png=OUT_PNG,
        title=TITLE,
        min_minutes=MIN_MINUTES,
        part=2,
    )


if __name__ == "__main__":
    main()
