"""SkillCorner dynamic metrics: overlay percentile radars and ranking tables."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Set

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import gridspec

from name_map import league_player_name
from overlay_radar_common import (
    ATTACKER_POSITIONS,
    DEFENDER_POSITIONS,
    MIDFIELD_POSITIONS,
    percentile_rank,
)
from position_radar_benchmark_common import (
    GRID,
    HEADER_BG,
    RANK_BG,
    assign_player_colors,
    contrast_text,
)

ROOT = Path(__file__).resolve().parents[1]
LEAGUE_FILE = ROOT / "data" / "processed" / "analysis3" / "league_player_metrics.csv"
DYNAMIC_FILE = ROOT / "data" / "processed" / "analysis3" / "kairat_dynamic_metrics.csv"
FIGURES_DIR = ROOT / "results" / "figures" / "player_benchmarks"

MIN_MINUTES = 300
EXTRA_MIDFIELD_PLAYERS = {"Ofri Arad", "Dan Leon Glazer"}

FIG_BG = "#f4f5f7"
POLAR_BG = "#ffffff"


def league_position_group(position: str) -> str:
    if position in ATTACKER_POSITIONS:
        return "Attacker"
    if position in MIDFIELD_POSITIONS:
        return "Midfielder"
    if position in DEFENDER_POSITIONS:
        return "Defender"
    return "Other"


def dynamic_p90_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c.endswith("_p90")]


def _expand_extra_names(extra_players: Set[str]) -> Set[str]:
    names: Set[str] = set()
    for name in extra_players:
        names.add(name)
        names.add(league_player_name(name))
    return names


def _is_eligible(row: pd.Series, min_minutes: int, extra_names: Set[str]) -> bool:
    if float(row["league_minutes"]) >= min_minutes:
        return True
    if row["league_player"] in extra_names:
        return True
    if row["player"] in extra_names:
        return True
    return False


def load_merged_kairat(league_file: Path, dynamic_file: Path) -> pd.DataFrame:
    """Join Kairat rows from league_player_metrics + kairat_dynamic_metrics only."""
    dynamic = pd.read_csv(dynamic_file)
    league = pd.read_csv(league_file)
    league = league[league["team"] == "Kairat"].copy()
    league = league.rename(
        columns={"player": "league_player", "position": "league_position", "minutes": "league_minutes"}
    )

    dynamic = dynamic.copy()
    dynamic["league_player"] = dynamic["player"].map(league_player_name)

    merged = dynamic.merge(
        league[["league_player", "league_position", "league_minutes"]],
        on="league_player",
        how="inner",
    )
    merged["position_group"] = merged["league_position"].map(league_position_group)
    return merged


def load_dynamic_percentiles(
    position_group: str,
    *,
    league_file: Path,
    dynamic_file: Path,
    min_minutes: int = MIN_MINUTES,
    extra_players: Optional[Set[str]] = None,
) -> pd.DataFrame:
    extra_names = _expand_extra_names(extra_players or set())
    merged = load_merged_kairat(league_file, dynamic_file)
    p90_cols = dynamic_p90_columns(merged)
    group = merged[merged["position_group"] == position_group].copy()
    pool = group[group["league_minutes"] >= min_minutes]
    eligible = group[group.apply(lambda r: _is_eligible(r, min_minutes, extra_names), axis=1)].copy()

    rows = []
    for _, player in eligible.iterrows():
        row = {
            "player": player["player"],
            "short_name": player["short_name"],
            "position": player["position"],
            "minutes": float(player["league_minutes"]),
        }
        for col in p90_cols:
            series = pool[col].fillna(pool[col].median())
            val = player[col]
            if pd.isna(val):
                val = series.median()
            row[f"{col}_pct"] = round(percentile_rank(series, float(val)), 2)
        rows.append(row)

    return pd.DataFrame(rows)


def load_dynamic_ranking_rows(
    position_group: str,
    *,
    league_file: Path,
    dynamic_file: Path,
    min_minutes: int = MIN_MINUTES,
    extra_players: Optional[Set[str]] = None,
) -> pd.DataFrame:
    extra_names = _expand_extra_names(extra_players or set())
    merged = load_merged_kairat(league_file, dynamic_file)
    subset = merged[merged["position_group"] == position_group].copy()
    subset = subset[subset.apply(lambda r: _is_eligible(r, min_minutes, extra_names), axis=1)].copy()
    return subset


def dynamic_metric_pairs(p90_cols: list[str]) -> list[tuple[str, str]]:
    return [(f"{col}_pct", col) for col in p90_cols]


def metric_label(col: str) -> str:
    """Original column name from kairat_dynamic_metrics.csv."""
    return str(col)


def metric_header_label(col: str) -> str:
    """Original name; break at underscores only if needed for column width."""
    name = str(col)
    parts = name.split("_")
    if len(parts) <= 4:
        return name
    mid = len(parts) // 2
    return "_".join(parts[:mid]) + "_\n" + "_".join(parts[mid:])


def plot_dynamic_overlay_radar(
    subset: pd.DataFrame,
    p90_cols: list[str],
    title: str,
    out_file: Path,
) -> None:
    """Polar chart with numbered spokes + metric key panel (no crowded rim text)."""
    pairs = dynamic_metric_pairs(p90_cols)
    n = len(p90_cols)
    angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    angles_closed = angles + angles[:1]

    fig = plt.figure(figsize=(14, 12), dpi=200, facecolor=FIG_BG)
    gs = gridspec.GridSpec(2, 1, figure=fig, height_ratios=[3.5, 1.35], hspace=0.30)
    ax = fig.add_subplot(gs[0], projection="polar", facecolor=POLAR_BG)
    ax_key = fig.add_subplot(gs[1], facecolor=FIG_BG)
    ax_key.axis("off")

    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)

    ax.plot(
        angles_closed,
        [50.0] * (n + 1),
        linestyle="--",
        linewidth=1.8,
        color="#9aa0a6",
        alpha=0.9,
        label="Squad median (50th)",
        zorder=1,
    )

    cmap = plt.get_cmap("tab10", max(len(subset), 1))
    for i, (_, row) in enumerate(subset.sort_values("short_name").iterrows()):
        vals = [float(row[c]) for c, _ in pairs]
        vals += vals[:1]
        color = cmap(i)
        ax.plot(angles_closed, vals, linewidth=2.4, color=color, zorder=2)
        ax.fill(angles_closed, vals, color=color, alpha=0.12, zorder=2)
        ax.plot(
            [],
            [],
            color=color,
            linewidth=2.4,
            label=f"{row['short_name']} ({row['position']})",
        )

    ax.set_xticks(angles)
    ax.set_xticklabels([str(i + 1) for i in range(n)], fontsize=9, color="#333", fontweight="bold")
    ax.tick_params(axis="x", pad=14)
    ax.set_yticks([20, 40, 60, 80, 100])
    ax.set_yticklabels(["20", "40", "60", "80", "100"], fontsize=8, color="#888")
    ax.set_ylim(0, 100)
    ax.grid(color="#dde1e6", linewidth=0.8, alpha=0.9)
    ax.spines["polar"].set_color("#ccd2d9")
    ax.set_title(title, fontsize=16, fontweight="bold", color="#1a1a1a", pad=22, y=1.08)

    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.08),
        ncol=min(len(subset), 4),
        fontsize=9,
        frameon=True,
        fancybox=True,
        edgecolor="#ccd2d9",
        facecolor="#ffffff",
    )

    ncols_key = 2
    nrows_key = int(np.ceil(n / ncols_key))
    for idx, col in enumerate(p90_cols):
        r, c = divmod(idx, ncols_key)
        x = 0.02 + c * 0.50
        y = 0.94 - r * (0.88 / max(nrows_key, 1))
        ax_key.text(
            x,
            y,
            f"{idx + 1}. {metric_label(col)}",
            transform=ax_key.transAxes,
            fontsize=7.5,
            color="#333",
            va="top",
            ha="left",
            family="monospace",
        )

    out_file.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_file, bbox_inches="tight", facecolor=fig.get_facecolor(), edgecolor="none", pad_inches=0.25)
    plt.close(fig)
    print(f"Saved: {out_file}")


def format_dynamic_cell(row: pd.Series, metric: str) -> str:
    value = row[metric]
    name = str(row["short_name"])
    if pd.isna(value):
        return name
    return f"{name}\n{float(value):.1f}"


def build_dynamic_metric_matrix(group_df: pd.DataFrame, metrics: list[str]) -> pd.DataFrame:
    n_players = len(group_df)
    matrix = pd.DataFrame({"rank": list(range(1, n_players + 1))})
    for metric in metrics:
        ranked = group_df.sort_values(
            [metric, "short_name"],
            ascending=[False, True],
            na_position="last",
        ).reset_index(drop=True)
        matrix[metric] = [format_dynamic_cell(ranked.iloc[i], metric) for i in range(n_players)]
    return matrix


def _parse_cell_player(cell) -> str:
    text = str(cell).strip()
    if not text:
        return ""
    if "\n" in text:
        return text.split("\n", 1)[0].strip()
    match = re.match(r"^(.+?)\s+\([^)]+\)\s*$", text)
    return match.group(1).strip() if match else text


def render_dynamic_ranking_table(matrix: pd.DataFrame, title: str, out_path: Path) -> None:
    metric_cols = [c for c in matrix.columns if c != "rank"]
    all_players = []
    for col in metric_cols:
        all_players.extend(_parse_cell_player(v) for v in matrix[col])
    color_map = assign_player_colors(all_players)

    cell_text = []
    cell_colors = []
    for _, row in matrix.iterrows():
        text_row = [str(int(row["rank"]))]
        color_row = [RANK_BG]
        for col in metric_cols:
            val = row[col]
            text_row.append("" if pd.isna(val) else str(val))
            player = _parse_cell_player(val)
            color_row.append(color_map.get(player, "#ffffff") if player else "#ffffff")
        cell_text.append(text_row)
        cell_colors.append(color_row)

    n_rows = len(cell_text)
    n_metrics = len(metric_cols)
    fig_w = 1.75 * n_metrics + 1.0
    fig_h = 0.72 * n_rows + 2.8

    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=200, facecolor=FIG_BG)
    ax.axis("off")

    col_labels = ["#"] + [metric_header_label(c) for c in metric_cols]
    rank_w = 0.045
    metric_w = (1.0 - rank_w) / n_metrics
    col_widths = [rank_w] + [metric_w] * n_metrics

    table = ax.table(
        cellText=cell_text,
        colLabels=col_labels,
        cellColours=cell_colors,
        colWidths=col_widths,
        loc="upper center",
        cellLoc="center",
    )
    table.auto_set_font_size(False)
    table.scale(1.0, 2.35)

    for (row_idx, col_idx), cell in table.get_celld().items():
        cell.set_edgecolor("#d0d5dd")
        cell.set_linewidth(0.5)
        if row_idx == 0:
            cell.set_facecolor(HEADER_BG)
            cell.set_height(cell.get_height() * 1.35)
            cell.set_text_props(color="white", weight="bold", fontsize=6.5, family="monospace")
            continue
        bg = cell_colors[row_idx - 1][col_idx]
        cell.set_facecolor(bg)
        fs = 8.0 if col_idx == 0 else 7.0
        cell.set_text_props(color=contrast_text(bg), fontsize=fs, weight="bold" if col_idx == 0 else "normal")
        if col_idx > 0:
            cell.get_text().set_linespacing(1.15)

    handles = [
        plt.Rectangle((0, 0), 1, 1, facecolor=color_map[name], edgecolor=GRID, label=name)
        for name in sorted(color_map)
    ]
    leg = ax.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.02),
        ncol=min(len(handles), 6),
        frameon=True,
        fancybox=True,
        edgecolor="#ccd2d9",
        facecolor="#ffffff",
        fontsize=8.5,
        title="Players",
        title_fontsize=9,
    )
    leg.get_frame().set_alpha(0.95)

    ax.set_title(title, fontsize=14, fontweight="bold", color="#1a1a1a", pad=14, y=1.02)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    plt.subplots_adjust(left=0.02, right=0.98, top=0.88, bottom=0.14)
    fig.savefig(out_path, bbox_inches="tight", facecolor=fig.get_facecolor(), edgecolor="none", pad_inches=0.3)
    plt.close(fig)
    print(f"Saved: {out_path}")


def run_dynamic_overlay(
    position_group: str,
    *,
    league_file: Path,
    dynamic_file: Path,
    out_png: Path,
    title: str,
    min_minutes: int = MIN_MINUTES,
    extra_players: Optional[Set[str]] = None,
) -> None:
    merged = load_merged_kairat(league_file, dynamic_file)
    p90_cols = dynamic_p90_columns(merged)
    subset = load_dynamic_percentiles(
        position_group,
        league_file=league_file,
        dynamic_file=dynamic_file,
        min_minutes=min_minutes,
        extra_players=extra_players,
    )
    plot_dynamic_overlay_radar(subset, p90_cols, title, out_png)


def run_dynamic_ranking_table(
    position_group: str,
    *,
    league_file: Path,
    dynamic_file: Path,
    ranking_csv: Path,
    out_png: Path,
    title: str,
    min_minutes: int = MIN_MINUTES,
    extra_players: Optional[Set[str]] = None,
) -> None:
    subset = load_dynamic_ranking_rows(
        position_group,
        league_file=league_file,
        dynamic_file=dynamic_file,
        min_minutes=min_minutes,
        extra_players=extra_players,
    )
    if subset.empty:
        raise ValueError(f"No players for dynamic ranking: {position_group}")

    p90_cols = dynamic_p90_columns(subset)
    matrix = build_dynamic_metric_matrix(subset, p90_cols)
    ranking_csv.parent.mkdir(parents=True, exist_ok=True)
    matrix.to_csv(ranking_csv, index=False, encoding="utf-8-sig")
    print(f"Saved: {ranking_csv} ({len(subset)} players × {len(p90_cols)} metrics)")
    render_dynamic_ranking_table(matrix, title, out_png)
