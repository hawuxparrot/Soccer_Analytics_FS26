"""
Shared playstyle feature column selection for clustering / PCA.

Clustering uses one of:
- *_per90 — time-normalized (not scaled by on-ball action volume).
- *_per100actions — per 100 on-ball actions (possession-style intensity).

Plus optional style extras: pass_completion_rate, mean_start_x_actions (when present in CSV).
"""

from __future__ import annotations

import pandas as pd

EXTRA_STYLE_COLS = ("pass_completion_rate", "mean_start_x_actions")


def select_playstyle_feature_columns(
    df: pd.DataFrame,
    feature_set: str,
    *,
    include_style_extras: bool = True,
) -> list[str]:
    """Pick columns for clustering or PCA from a team-match feature table.

    Args:
        df: Wide table containing ``*_per90`` and/or ``*_per100actions`` columns
            (StatsBomb-derived aggregates; see ``team_playstyle_features``).
        feature_set: ``"per90"`` (time-normalized rates) or ``"per100actions"``
            (rates per 100 on-ball actions: Pass, Carry, Shot, Dribble).
        include_style_extras: If True, append ``pass_completion_rate`` and
            ``mean_start_x_actions`` when present (not suffix-based).

    Returns:
        Ordered list of column names present in ``df`` for the chosen block.
    """
    if feature_set not in ("per90", "per100actions"):
        raise ValueError(f"feature_set must be per90 or per100actions, got {feature_set!r}")
    suffix = "_per90" if feature_set == "per90" else "_per100actions"
    cols = [c for c in df.columns if c.endswith(suffix)]
    cols = sorted(cols)
    if include_style_extras:
        for c in EXTRA_STYLE_COLS:
            if c in df.columns:
                cols.append(c)
    return cols
