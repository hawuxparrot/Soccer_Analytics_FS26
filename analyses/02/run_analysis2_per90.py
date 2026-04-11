#!/usr/bin/env python3
"""
Analysis 2 (thin wrapper): per-90 team playstyle clustering + Kairat player attribution.

Runs, in order:
  1. Build team-match and team-aggregate feature tables (processed).
  2. Combined PCA / KMeans visualization (interim + figures under output tag).
  3. Optional DBSCAN match-level clustering (same tag as step 2).
  4. Kairat player contributions by team-style cluster.
  5. Kairat players on team PCA (top minutes vs team centroid figure). Player
     additive per-90 features are scaled to team-equivalent units (default ×11)
     before the same scaler/PCA as team rows; see ``docs/analysis2.md``.

Default output tag ``per90_mins`` matches ``docs/analysis2.md`` figure paths.
Execute from anywhere; project root is detected automatically.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

# Project root: .../Soccer_Analytics (parent of analyses/)
ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"

DEFAULT_TAG = "per90_mins"


def _env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC) + os.pathsep + env.get("PYTHONPATH", "")
    return env


def _run(module: str, *args: str) -> None:
    cmd = [sys.executable, "-m", module, *args]
    print(f"+ {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=ROOT, env=_env(), check=True)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--output-tag",
        default=DEFAULT_TAG,
        help=f"Subfolder under data/interim/playstyle/ and results/figures/... (default: {DEFAULT_TAG!r}).",
    )
    p.add_argument(
        "--skip-build",
        action="store_true",
        help="Skip team_match / team_aggregate feature extraction (steps 1).",
    )
    p.add_argument(
        "--skip-combined-viz",
        action="store_true",
        help="Skip visualization.team_playstyle_combined_viz (step 2).",
    )
    p.add_argument(
        "--skip-dbscan",
        action="store_true",
        help="Skip models.team_playstyle_clustering DBSCAN (step 3).",
    )
    p.add_argument(
        "--skip-kairat",
        action="store_true",
        help="Skip Kairat player contributions (step 4).",
    )
    p.add_argument(
        "--skip-kairat-players-pca",
        action="store_true",
        help="Skip visualization.kairat_players_pca_scatter (step 5).",
    )
    p.add_argument(
        "--additive-scale",
        type=float,
        default=11.0,
        help=(
            "Passed to kairat_players_pca_scatter (step 5): multiply additive "
            "*_per90 features by this before team scaler+PCA (default: 11)."
        ),
    )
    args = p.parse_args()
    tag = args.output_tag.strip().strip("/")

    interim_tag = ROOT / "data" / "interim" / "playstyle" / tag
    match_style_csv = interim_tag / "team_match_style_clusters.csv"

    if not args.skip_build:
        _run("features.team_playstyle_features")
        _run("features.team_playstyle_aggregate")

    if not args.skip_combined_viz:
        _run(
            "visualization.team_playstyle_combined_viz",
            "--feature-set",
            "per90",
            "--output-tag",
            tag,
        )

    if not args.skip_dbscan:
        _run(
            "models.team_playstyle_clustering",
            "--output-tag",
            tag,
            "--feature-set",
            "per90",
        )

    if not args.skip_kairat:
        if not match_style_csv.is_file():
            raise FileNotFoundError(
                f"Expected {match_style_csv} from combined viz. Run without --skip-combined-viz first."
            )
        _run(
            "features.kairat_player_style_contributions",
            "--match-style-clusters",
            str(match_style_csv.relative_to(ROOT)),
            "--output-dir",
            str((ROOT / "data" / "interim" / "playstyle" / tag).relative_to(ROOT)),
        )

    if not args.skip_kairat_players_pca:
        _run(
            "visualization.kairat_players_pca_scatter",
            "--output-tag",
            tag,
            "--feature-set",
            "per90",
            "--additive-scale",
            str(args.additive_scale),
        )

    print("Analysis 2 (per-90) pipeline finished.", flush=True)


if __name__ == "__main__":
    main()
