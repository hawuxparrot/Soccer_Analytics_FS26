"""Overlay percentile radar + per-metric squad ranking (CSV & table PNG) for one position group."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional, Set

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib import colors as mcolors

from name_map import DISPLAY_ALIASES, league_player_name
from overlay_radar_common import (
    DYNAMIC_FILE,
    LEAGUE_METRIC_COLUMNS,
    LEAGUE_FILE,
    load_kairat_percentiles,
    plot_overlay_radar,
)

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS3_DIR = ROOT / "data" / "processed" / "analysis3"
FIGURES_DIR = ROOT / "results" / "figures" / "player_benchmarks"

MIN_MINUTES = 300

PLAYER_PALETTE = [
    "#cfe2f3",
    "#d9ead3",
    "#fce5cd",
    "#ead1dc",
    "#fff2cc",
    "#d0e0e3",
    "#e6cff2",
    "#f4cccc",
    "#c9daf8",
    "#b6d7a8",
]
HEADER_BG = "#4a4a4a"
RANK_BG = "#e8e8e8"
GRID = "#bbbbbb"


@dataclass
class PositionBenchmarkConfig:
    positions: Set[str]
    overlay_png: Path
    ranking_csv: Path
    ranking_png: Path
    overlay_title: str
    ranking_title: str
    extra_players: Set[str] = field(default_factory=set)
    metrics: Optional[list[str]] = None


def short_name_from_dynamic(player: str, short_map: dict[str, str]) -> str:
    name = str(player)
    if name in DISPLAY_ALIASES:
        return DISPLAY_ALIASES[name]
    return short_map.get(name, name)


def load_kairat_players(
    extra_players: Optional[Set[str]] = None,
    *,
    league_file: Optional[Path] = None,
    dynamic_file: Optional[Path] = None,
    min_minutes: Optional[int] = None,
) -> pd.DataFrame:
    extra_players = extra_players or set()
    league_path = league_file or LEAGUE_FILE
    dynamic_path = dynamic_file or DYNAMIC_FILE
    minutes_cutoff = MIN_MINUTES if min_minutes is None else min_minutes

    dynamic = pd.read_csv(dynamic_path, usecols=["player", "short_name"])
    short_map = {
        league_player_name(row["player"]): row["short_name"]
        for _, row in dynamic.iterrows()
    }
    squad = set(short_map)

    df = pd.read_csv(league_path)
    df = df[(df["team"] == "Kairat") & (df["player"].isin(squad))].copy()
    df = df[(df["minutes"] >= minutes_cutoff) | df["player"].isin(extra_players)].copy()
    df["short_name"] = df["player"].map(lambda p: short_name_from_dynamic(p, short_map))
    return df


def filter_group(df: pd.DataFrame, positions: set, extra_players: set) -> pd.DataFrame:
    mask = df["position"].isin(positions) | df["player"].isin(extra_players)
    return df[mask].copy()


def format_cell(row: pd.Series, metric: str) -> str:
    value = row[metric]
    if pd.isna(value):
        return str(row["short_name"])
    return f"{row['short_name']} ({round(float(value), 4)})"


def build_metric_matrix(group_df: pd.DataFrame, metrics: list[str]) -> pd.DataFrame:
    n_players = len(group_df)
    matrix = pd.DataFrame({"rank": list(range(1, n_players + 1))})
    for metric in metrics:
        ranked = group_df.sort_values(
            [metric, "short_name"],
            ascending=[False, True],
            na_position="last",
        ).reset_index(drop=True)
        matrix[metric] = [format_cell(ranked.iloc[i], metric) for i in range(n_players)]
    return matrix


def export_ranking_csv(cfg: PositionBenchmarkConfig) -> pd.DataFrame:
    metrics = cfg.metrics or LEAGUE_METRIC_COLUMNS
    df = load_kairat_players(cfg.extra_players)
    subset = filter_group(df, cfg.positions, cfg.extra_players)
    if subset.empty:
        raise ValueError(f"No players for ranking: {cfg.ranking_csv.name}")

    matrix = build_metric_matrix(subset, metrics)
    cfg.ranking_csv.parent.mkdir(parents=True, exist_ok=True)
    matrix.to_csv(cfg.ranking_csv, index=False, encoding="utf-8-sig")
    print(f"Saved: {cfg.ranking_csv} ({len(subset)} players × {len(metrics)} metrics)")
    return matrix


def parse_player_label(cell) -> str:
    if pd.isna(cell) or str(cell).strip() == "":
        return ""
    text = str(cell).strip()
    match = re.match(r"^(.+?)\s+\([^)]+\)\s*$", text)
    return match.group(1).strip() if match else text


def assign_player_colors(players: list[str]) -> dict[str, str]:
    unique = sorted({p for p in players if p})
    return {name: PLAYER_PALETTE[i % len(PLAYER_PALETTE)] for i, name in enumerate(unique)}


def contrast_text(hex_color: str) -> str:
    rgb = mcolors.to_rgb(hex_color)
    luminance = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
    return "#111111" if luminance > 0.55 else "#ffffff"


def _short_column_header(col: str) -> str:
    col = str(col)
    if col.endswith("_p90"):
        col = col[: -len("_p90")]
    return col.replace("_", "\n")


def render_ranking_table(
    matrix: pd.DataFrame,
    title: str,
    out_path: Path,
    *,
    dense: bool = False,
) -> None:
    metric_cols = [c for c in matrix.columns if c != "rank"]
    dense = dense or len(metric_cols) > 12
    all_players = []
    for col in metric_cols:
        all_players.extend(parse_player_label(v) for v in matrix[col])
    color_map = assign_player_colors(all_players)

    cell_text = []
    cell_colors = []
    for _, row in matrix.iterrows():
        text_row = []
        color_row = []
        text_row.append(str(int(row["rank"])))
        color_row.append(RANK_BG)
        for col in metric_cols:
            val = row[col]
            text_row.append("" if pd.isna(val) else str(val))
            player = parse_player_label(val)
            color_row.append(color_map.get(player, "#f5f5f5") if player else "#f5f5f5")
        cell_text.append(text_row)
        cell_colors.append(color_row)

    n_rows = len(cell_text)
    n_cols = len(cell_text[0])
    if dense:
        fig_w = max(28, 1.35 * n_cols)
        fig_h = max(5.0, 0.85 * n_rows + 3.2)
        header_fs = 4.0
        cell_fs = 3.2
        rank_fs = 4.0
        row_scale = 2.1
        col_scale = 1.05
    else:
        fig_w = max(14, 0.95 * n_cols)
        fig_h = max(3.5, 0.55 * n_rows + 2.2)
        header_fs = 5.5
        cell_fs = 4.5
        rank_fs = 5.5
        row_scale = 1.45
        col_scale = 1.0

    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=200)
    ax.axis("off")
    fig.patch.set_facecolor("#f7f7f7")

    col_labels = ["rank"] + [_short_column_header(c) for c in metric_cols]
    table = ax.table(
        cellText=cell_text,
        colLabels=col_labels,
        cellColours=cell_colors,
        loc="center",
        cellLoc="center",
    )
    table.auto_set_font_size(False)
    table.scale(col_scale, row_scale)

    for (row_idx, col_idx), cell in table.get_celld().items():
        cell.set_edgecolor(GRID)
        cell.set_linewidth(0.6)
        if row_idx == 0:
            cell.set_facecolor(HEADER_BG)
            cell.set_text_props(color="white", weight="bold", fontsize=header_fs)
            if dense and col_idx > 0:
                cell.get_text().set_linespacing(0.9)
            continue
        bg = cell_colors[row_idx - 1][col_idx]
        cell.set_facecolor(bg)
        fontsize = rank_fs if col_idx == 0 else cell_fs
        weight = "bold" if col_idx == 0 else "normal"
        cell.set_text_props(color=contrast_text(bg), fontsize=fontsize, weight=weight)

    handles = [
        plt.Rectangle((0, 0), 1, 1, facecolor=color_map[name], edgecolor=GRID, label=name)
        for name in sorted(color_map)
    ]
    ax.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.06 if dense else -0.02),
        ncol=min(len(handles), 6 if dense else 5),
        frameon=False,
        fontsize=7 if dense else 8,
        title="Player",
        title_fontsize=8 if dense else 9,
    )
    ax.set_title(title, fontsize=13 if dense else 14, fontweight="bold", color="#222222", pad=20)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout()
    if dense:
        plt.subplots_adjust(bottom=0.28, top=0.90)
    plt.savefig(
        out_path,
        bbox_inches="tight",
        facecolor=fig.get_facecolor(),
        edgecolor="none",
        pad_inches=0.4,
    )
    plt.close()
    print(f"Saved: {out_path}")


def plot_overlay_for_group(cfg: PositionBenchmarkConfig) -> None:
    df = load_kairat_percentiles(MIN_MINUTES, extra_players=cfg.extra_players)
    subset = df[
        df["position"].isin(cfg.positions) | df["player"].isin(cfg.extra_players)
    ].copy()
    plot_overlay_radar(subset, cfg.overlay_title, cfg.overlay_png)


def run_position_benchmark(
    cfg: PositionBenchmarkConfig,
    *,
    after_overlay: Optional[Callable[[], None]] = None,
) -> None:
    plot_overlay_for_group(cfg)
    if after_overlay:
        after_overlay()
    matrix = export_ranking_csv(cfg)
    render_ranking_table(matrix, cfg.ranking_title, cfg.ranking_png)
