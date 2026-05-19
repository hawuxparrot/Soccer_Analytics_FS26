"""Generate results/figures/player_benchmarks/10_Kairat_Attackers_Overlay_Radar.png"""
from pathlib import Path

from overlay_radar_common import load_kairat_percentiles, plot_overlay_radar

ROOT = Path(__file__).resolve().parents[1]
LEAGUE_FILE = ROOT / "data" / "processed" / "analysis3" / "league_player_metrics.csv"
DYNAMIC_FILE = ROOT / "data" / "processed" / "analysis3" / "kairat_dynamic_metrics.csv"
OUT_FILE = ROOT / "results" / "figures" / "player_benchmarks" / "10_Kairat_Attackers_Overlay_Radar.png"

MIN_MINUTES = 300
ATTACKER_POSITIONS = {
    "Left Wing",
    "Right Wing",
    "Center Forward",
    "Left Center Forward",
    "Right Center Forward",
}


def main():
    df = load_kairat_percentiles(
        MIN_MINUTES,
        league_file=LEAGUE_FILE,
        dynamic_file=DYNAMIC_FILE,
    )
    subset = df[df["position"].isin(ATTACKER_POSITIONS)].copy()
    plot_overlay_radar(
        subset,
        "Kairat Attackers - Overlay Percentile Radar",
        OUT_FILE,
    )


if __name__ == "__main__":
    main()
