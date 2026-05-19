"""Generate results/figures/player_benchmarks/13_Kairat_Defenders_Overlay_Radar.png"""
from pathlib import Path

from overlay_radar_common import load_kairat_percentiles, plot_overlay_radar

ROOT = Path(__file__).resolve().parents[1]
LEAGUE_FILE = ROOT / "data" / "processed" / "analysis3" / "league_player_metrics.csv"
DYNAMIC_FILE = ROOT / "data" / "processed" / "analysis3" / "kairat_dynamic_metrics.csv"
OUT_FILE = ROOT / "results" / "figures" / "player_benchmarks" / "13_Kairat_Defenders_Overlay_Radar.png"

MIN_MINUTES = 300
DEFENDER_POSITIONS = {
    "Center Back",
    "Left Center Back",
    "Right Center Back",
    "Left Back",
    "Right Back",
    "Left Wing Back",
    "Right Wing Back",
}


def main():
    df = load_kairat_percentiles(
        MIN_MINUTES,
        league_file=LEAGUE_FILE,
        dynamic_file=DYNAMIC_FILE,
    )
    subset = df[df["position"].isin(DEFENDER_POSITIONS)].copy()
    plot_overlay_radar(
        subset,
        "Kairat Defenders - Overlay Percentile Radar",
        OUT_FILE,
    )


if __name__ == "__main__":
    main()
