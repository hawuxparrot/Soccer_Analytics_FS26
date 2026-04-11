"""
Central path constants: data vs results.

- data/processed/: analysis-ready tables reused by multiple scripts or notebooks.
- data/interim/: model/cluster pipeline outputs (regenerable; inputs to later steps).
- results/figures/: plots for reports and slides.
- results/reports/: final write-ups only (e.g. exported prose); not bulk CSV data.
"""

from __future__ import annotations

from pathlib import Path

DATA_PROCESSED = Path("data/processed")
DATA_INTERIM = Path("data/interim")

PLAYSTYLE_PROCESSED = DATA_PROCESSED / "playstyle"
PLAYSTYLE_INTERIM = DATA_INTERIM / "playstyle"

PASSES_PROCESSED = DATA_PROCESSED / "passes"
ROLE_LINEUP_PROCESSED = DATA_PROCESSED / "role_lineup"

FIGURES = Path("results/figures")
PLAYSTYLE_FIGURES = FIGURES / "analysis_b_playstyle"
ROLE_LINEUP_FIGURES = FIGURES / "role_lineup_balance"
