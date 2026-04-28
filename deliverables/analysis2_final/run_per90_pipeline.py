#!/usr/bin/env python3
"""
analysis2_final: manual Dominance × Verticality map (FA Option B).

Self-contained: does not import from src/ or deliverables/analysis2.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tag", type=str, default="per90_mins")
    p.add_argument("--skip-build", action="store_true")
    p.add_argument("--skip-plots", action="store_true")
    p.add_argument("--skip-kairat-players", action="store_true")
    p.add_argument("--random-state", type=int, default=42)
    p.add_argument("--highlight-team", type=str, default="Kairat")
    p.add_argument("--additive-scale", type=float, default=11.0)
    return p.parse_args()


def _run(mod_path: Path, *args: str) -> None:
    # Prefer project-local venv interpreter when present, for reproducibility.
    venv_py = ROOT / ".venv" / "bin" / "python"
    py = str(venv_py) if venv_py.exists() else sys.executable
    env = dict(**{k: v for k, v in dict(**__import__("os").environ).items()})
    # Avoid slow/fragile font cache writes in restricted environments.
    env.setdefault("MPLCONFIGDIR", str(ROOT / ".cache" / "matplotlib"))
    cmd = [py, str(mod_path), *args]
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, env=env, check=True)


def main() -> None:
    args = parse_args()
    tag = args.tag.strip().strip("/")
    out_root = HERE / "outputs" / tag
    out_root.mkdir(parents=True, exist_ok=True)

    if not args.skip_build:
        _run(
            HERE / "team_match_manual_axes.py",
            "--matches-csv",
            str(ROOT / "data/matches.csv"),
            "--events-dir",
            str(ROOT / "data/statsbomb/league_phase"),
            "--out-dir",
            str(out_root),
            "--highlight-team",
            str(args.highlight_team),
            "--random-state",
            str(args.random_state),
        )

    if not args.skip_plots:
        _run(
            HERE / "plot_manual_axes.py",
            "--out-dir",
            str(out_root),
            "--highlight-team",
            str(args.highlight_team),
        )

    if not args.skip_kairat_players:
        _run(
            HERE / "kairat_players_manual_axes.py",
            "--matches-csv",
            str(ROOT / "data/matches.csv"),
            "--events-dir",
            str(ROOT / "data/statsbomb/league_phase"),
            "--out-dir",
            str(out_root),
            "--team",
            str(args.highlight_team),
            "--additive-scale",
            str(args.additive_scale),
        )

    print(f"Done. Outputs in {out_root}", flush=True)


if __name__ == "__main__":
    main()

