"""Generate results/figures/player_benchmarks/12_Kairat_Midfielders_Overlay_Radar.png"""
from pathlib import Path

from overlay_radar_common import load_kairat_percentiles, plot_overlay_radar

ROOT = Path(__file__).resolve().parents[1]
LEAGUE_FILE = ROOT / "data" / "processed" / "analysis3" / "league_player_metrics.csv"
DYNAMIC_FILE = ROOT / "data" / "processed" / "analysis3" / "kairat_dynamic_metrics.csv"
OUT_FILE = ROOT / "results" / "figures" / "player_benchmarks" / "12_Kairat_Midfielders_Overlay_Radar.png"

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


def main():
    df = load_kairat_percentiles(
        MIN_MINUTES,
        extra_players=EXTRA_PLAYERS,
        league_file=LEAGUE_FILE,
        dynamic_file=DYNAMIC_FILE,
    )
    subset = df[
        df["position"].isin(MIDFIELD_POSITIONS) | df["player"].isin(EXTRA_PLAYERS)
    ].copy()
    plot_overlay_radar(
        subset,
        "Kairat Midfielders - Overlay Percentile Radar",
        OUT_FILE,
    )


if __name__ == "__main__":
    main()
