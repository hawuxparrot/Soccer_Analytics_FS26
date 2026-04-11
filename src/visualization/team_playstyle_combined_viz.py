"""
Combined team-aggregate + team-match visualization.

1. Fit StandardScaler on team-match rows (stable scaling).
2. Fit KMeans on team-aggregate rows in scaled space (team-level playstyle clusters).
3. Assign each team-match to nearest style cluster via kmeans.predict on match vectors.
4. PCA (fit on matches) for 2D plots: match clouds + team centroids.

Feature sets (--feature-set):
- per100actions: rates per 100 on-ball actions (possession-style intensity).
- per90: rates per 90 minutes (not normalized by action counts).

Typical two analyses (use --output-tag so outputs do not overwrite):

  python -m visualization.team_playstyle_combined_viz --feature-set per100actions --output-tag per100actions \\
      --main-figure-only
  python -m visualization.team_playstyle_combined_viz --feature-set per90 --output-tag per90 --main-figure-only

Outputs: tables under data/interim/playstyle/ (optional output-tag subfolder); figures under results/figures/analysis_b_playstyle/.
- team_clusters_kmeans.csv, team_match_style_clusters.csv, model_selection_metrics_team.csv (if k auto)
- fig_playstyle_centroids_and_variance.png (main figure)
- Unless --main-figure-only: fig_team_cluster_profiles.png, fig_kairat_match_variance.png
"""

from __future__ import annotations

import argparse
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from features.playstyle_features_common import select_playstyle_feature_columns
from features.paths import PLAYSTYLE_FIGURES, PLAYSTYLE_INTERIM, PLAYSTYLE_PROCESSED


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Combined aggregate + match playstyle PCA visualization.")
    p.add_argument(
        "--match-csv",
        type=Path,
        default=PLAYSTYLE_PROCESSED / "team_match_features.csv",
    )
    p.add_argument(
        "--aggregate-csv",
        type=Path,
        default=PLAYSTYLE_PROCESSED / "team_aggregate_features.csv",
    )
    p.add_argument(
        "--interim-dir",
        type=Path,
        default=PLAYSTYLE_INTERIM,
        help="Root directory for clustering CSV / PCA text (not final reports).",
    )
    p.add_argument(
        "--figures-dir",
        type=Path,
        default=PLAYSTYLE_FIGURES,
        help="Root directory for PNG outputs.",
    )
    p.add_argument(
        "--feature-set",
        type=str,
        default="per100actions",
        choices=["per90", "per100actions"],
        help="per90 = time-normalized; per100actions = normalized by on-ball action counts.",
    )
    p.add_argument(
        "--output-tag",
        type=str,
        default=None,
        help="If set, outputs go under data/interim/playstyle/<tag>/ and figures under .../analysis_b_playstyle/<tag>/",
    )
    p.add_argument(
        "--main-figure-only",
        action="store_true",
        help="Only write the main PCA centroid figure (skip cluster bar profiles and Kairat variance).",
    )
    p.add_argument("--no-style-extras", action="store_true", help="Exclude pass_completion_rate and mean_start_x_actions.")
    p.add_argument("--k-min", type=int, default=2)
    p.add_argument("--k-max", type=int, default=8)
    p.add_argument("--k", type=int, default=None, help="Fix k; else pick by silhouette on aggregate.")
    p.add_argument("--random-state", type=int, default=42)
    p.add_argument("--highlight-team", type=str, default="Kairat")
    return p.parse_args()


def prepare_matrix(df: pd.DataFrame, cols: list[str]) -> np.ndarray:
    X = df[cols].copy().astype(float)
    X = X.fillna(0.0)
    # mean_start_x can be 0-filled if missing; pass_completion_rate 0 ok for rare edge cases
    return X.to_numpy()


def _short_feat(name: str) -> str:
    return name.replace("_per100actions", "").replace("_per90", "")


def pc_linear_formula(pc_idx: int, pca: PCA) -> tuple[float, np.ndarray]:
    """
    sklearn PCA: score = (X - mean) @ components_.T
    => PC_i = b + w·z with z = scaled features per row, b = -w·mean
    """
    w = pca.components_[pc_idx]
    mu = pca.mean_
    intercept = float(-np.dot(w, mu))
    return intercept, w


def format_pc_axis_label(
    pc_idx: int,
    pca: PCA,
    feature_cols: list[str],
    *,
    wrap_width: int = 95,
) -> str:
    intercept, w = pc_linear_formula(pc_idx, pca)
    ev = pca.explained_variance_ratio_[pc_idx]
    terms = [f"{intercept:+.6f}"]
    for j, c in enumerate(feature_cols):
        terms.append(f"{w[j]:+.6f}·{_short_feat(c)}")
    body = " + ".join(terms)
    title = f"PC{pc_idx + 1} (explained variance {100 * ev:.1f}%)\n"
    return title + "\n".join(textwrap.wrap(body, width=wrap_width))


def distinct_team_colors(n_teams: int) -> list:
    """Distinct RGBA colors for teams (tab20 + tab20b + Set3 + rainbow fallback)."""
    pool: list = []
    for name in ("tab20", "tab20b", "Set3", "Pastel2", "Dark2"):
        cm = matplotlib.colormaps[name]
        if hasattr(cm, "colors"):
            pool.extend(list(cm.colors))
        else:
            for i in range(12):
                pool.append(cm(i / 11.0))
    if n_teams <= len(pool):
        return pool[:n_teams]
    cmap = matplotlib.colormaps["gist_rainbow"]
    extra = [cmap(i / max(n_teams - len(pool) - 1, 1)) for i in range(n_teams - len(pool))]
    return pool + extra


def kmeans_sweep(X: np.ndarray, k_min: int, k_max: int, random_state: int) -> pd.DataFrame:
    rows = []
    for k in range(k_min, k_max + 1):
        km = KMeans(n_clusters=k, n_init="auto", random_state=random_state)
        labels = km.fit_predict(X)
        sil = None
        if len(set(labels)) > 1 and len(labels) > k:
            sil = float(silhouette_score(X, labels))
        rows.append({"k": k, "inertia": float(km.inertia_), "silhouette": sil})
    return pd.DataFrame(rows)


def plot_playstyle_centroids_figure(
    *,
    XYm: np.ndarray,
    XYa: np.ndarray,
    match_df: pd.DataFrame,
    agg_df: pd.DataFrame,
    pca: PCA,
    feature_cols: list[str],
    highlight_team: str,
    out_path: Path,
    dpi: int = 150,
) -> None:
    """
    Match clouds (faint) + team aggregate centroids in PCA space; highlight_team ringed.
    Reusable for alternate feature sets (per90 vs per100actions) if matrices share construction.
    """
    team_names_sorted = sorted(agg_df["team_name"].astype(str).unique())
    palette = distinct_team_colors(len(team_names_sorted))
    team_to_color = {t: palette[i] for i, t in enumerate(team_names_sorted)}
    match_color_rgba = [team_to_color[str(t)] for t in match_df["team_name"]]

    fig, ax = plt.subplots(figsize=(11, 7.5))
    ax.scatter(
        XYm[:, 0],
        XYm[:, 1],
        c=match_color_rgba,
        alpha=0.22,
        s=14,
        linewidths=0,
        zorder=1,
    )
    for i, tn in enumerate(agg_df["team_name"].astype(str)):
        col = team_to_color[tn]
        ax.scatter(
            XYa[i, 0],
            XYa[i, 1],
            c=[col],
            s=120,
            marker="o",
            edgecolors="white",
            linewidths=0.6,
            zorder=5,
            label=None,
        )
        if tn == highlight_team:
            ax.scatter(
                XYa[i, 0],
                XYa[i, 1],
                s=220,
                facecolors="none",
                edgecolors="black",
                linewidths=1.8,
                zorder=6,
            )

    legend_handles: list[mpatches.Patch] = []
    for tn in team_names_sorted:
        legend_handles.append(
            mpatches.Patch(color=team_to_color[tn], label=tn, alpha=0.95)
        )

    ax.set_title(
        "Playstyle PCA: team-match clouds (faint) + team centroids (labeled); "
        f"{highlight_team} ringed"
    )
    ax.set_xlabel(format_pc_axis_label(0, pca, feature_cols), fontsize=7)
    ax.set_ylabel(format_pc_axis_label(1, pca, feature_cols), fontsize=7)
    ax.legend(
        handles=legend_handles,
        loc="center left",
        bbox_to_anchor=(1.01, 0.5),
        fontsize=5,
        frameon=True,
        title="Team",
        ncol=2,
    )
    # Don't shrink the main axes to "make room" for the legend; instead, let the
    # saved canvas expand to include it (avoids the horizontally-smushed look).
    fig.tight_layout()
    fig.savefig(out_path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    args = parse_args()
    for pth in (args.match_csv, args.aggregate_csv):
        if not pth.exists():
            raise FileNotFoundError(pth)
    out_interim = (
        args.interim_dir / args.output_tag if args.output_tag else args.interim_dir
    )
    out_figures = (
        args.figures_dir / args.output_tag if args.output_tag else args.figures_dir
    )
    out_interim.mkdir(parents=True, exist_ok=True)
    out_figures.mkdir(parents=True, exist_ok=True)

    match_df = pd.read_csv(args.match_csv)
    agg_df = pd.read_csv(args.aggregate_csv)

    include_extras = not args.no_style_extras
    cols = select_playstyle_feature_columns(
        match_df, args.feature_set, include_style_extras=include_extras
    )
    missing = [c for c in cols if c not in match_df.columns or c not in agg_df.columns]
    if missing:
        raise KeyError(f"Missing columns for combined viz: {missing}")

    Xm_raw = prepare_matrix(match_df, cols)
    Xa_raw = prepare_matrix(agg_df, cols)

    scaler = StandardScaler()
    scaler.fit(Xm_raw)
    Xm = scaler.transform(Xm_raw)
    Xa = scaler.transform(Xa_raw)

    if args.k is None:
        metrics = kmeans_sweep(Xa, args.k_min, args.k_max, args.random_state)
        metrics_path = out_interim / "model_selection_metrics_team.csv"
        metrics.to_csv(metrics_path, index=False)
        best = metrics.dropna(subset=["silhouette"]).sort_values(
            ["silhouette", "inertia"], ascending=[False, True]
        )
        k = int(best["k"].iloc[0]) if not best.empty else args.k_min
    else:
        k = args.k
        metrics_path = None

    km = KMeans(n_clusters=k, n_init="auto", random_state=args.random_state)
    team_cluster = km.fit_predict(Xa)
    match_style_cluster = km.predict(Xm)

    team_out = agg_df.copy()
    team_out["team_cluster"] = team_cluster
    team_out.to_csv(out_interim / "team_clusters_kmeans.csv", index=False)

    match_assign = match_df[
        ["match_id", "date", "team_name", "opponent_name", "home_away"]
    ].copy()
    match_assign["style_cluster"] = match_style_cluster
    match_assign.to_csv(out_interim / "team_match_style_clusters.csv", index=False)

    if metrics_path:
        print(f"Wrote {metrics_path}")

    # PCA on matches, project both
    pca = PCA(n_components=2, random_state=0)
    XYm = pca.fit_transform(Xm)
    XYa = pca.transform(Xa)

    # Save exact PC formulas + centroids for the report
    formula_lines = [
        "# PC = intercept + sum_j w_j * z_j  (z_j = standardized features from match scaler)",
        "# sklearn: score = dot(X - pca.mean_, components_.T)",
        "",
    ]
    for pc_idx in range(2):
        intercept, w = pc_linear_formula(pc_idx, pca)
        ev = pca.explained_variance_ratio_[pc_idx]
        formula_lines.append(f"PC{pc_idx + 1} explained_variance_ratio={ev:.8f}")
        formula_lines.append(f"  intercept b = {intercept:.10f}")
        for j, c in enumerate(cols):
            formula_lines.append(f"  w[{_short_feat(c)}] = {w[j]:.10f}")
        formula_lines.append("")
    formula_path = out_interim / "pca_pc1_pc2_linear_formulas.txt"
    formula_path.write_text("\n".join(formula_lines), encoding="utf-8")

    centroids_tbl = pd.DataFrame(
        {
            "team_name": agg_df["team_name"].astype(str),
            "pc1": XYa[:, 0],
            "pc2": XYa[:, 1],
            "team_cluster": team_cluster,
        }
    )
    centroids_tbl.to_csv(out_interim / "team_centroids_pca.csv", index=False)

    plot_playstyle_centroids_figure(
        XYm=XYm,
        XYa=XYa,
        match_df=match_df,
        agg_df=agg_df,
        pca=pca,
        feature_cols=cols,
        highlight_team=args.highlight_team,
        out_path=out_figures / "fig_playstyle_centroids_and_variance.png",
    )

    if not args.main_figure_only:
        # --- Cluster profile: KMeans centers in scaled feature space
        centers = km.cluster_centers_
        n_clusters = centers.shape[0]
        top_n = min(8, centers.shape[1])
        fig2, axes = plt.subplots(n_clusters, 1, figsize=(10, max(3, 2.2 * n_clusters)))
        if n_clusters == 1:
            axes = [axes]
        feat_short = [c.replace("_per90", "").replace("_per100actions", "") for c in cols]
        for ci in range(n_clusters):
            c = centers[ci]
            idx = np.argsort(np.abs(c))[-top_n:]
            idx = idx[np.argsort(c[idx])]
            ax = axes[ci]
            ax.barh(range(len(idx)), c[idx], color="#2c5282")
            ax.set_yticks(range(len(idx)))
            ax.set_yticklabels([feat_short[j] for j in idx], fontsize=8)
            ax.axvline(0, color="black", linewidth=0.8)
            ax.set_title(f"Team-style cluster {ci} (scaled centroid)")
        fig2.tight_layout()
        fig2.savefig(out_figures / "fig_team_cluster_profiles.png", dpi=150)
        plt.close(fig2)

        # --- Kairat-only variance
        kmask = match_df["team_name"].astype(str) == args.highlight_team
        if kmask.any():
            XYk = XYm[kmask.values]
            opp = match_df.loc[kmask, "opponent_name"].astype(str).values
            fig3, ax3 = plt.subplots(figsize=(8, 6))
            uo = sorted(set(opp))
            o_to_i = {o: i for i, o in enumerate(uo)}
            col_idx = [o_to_i[o] for o in opp]
            ax3.scatter(
                XYk[:, 0],
                XYk[:, 1],
                c=col_idx,
                cmap="tab20",
                s=80,
                alpha=0.85,
                edgecolors="black",
                linewidths=0.4,
            )
            ax3.set_title(f"{args.highlight_team} matches in PCA space (colored by opponent)")
            ax3.set_xlabel("PC1")
            ax3.set_ylabel("PC2")
            fig3.tight_layout()
            fig3.savefig(out_figures / "fig_kairat_match_variance.png", dpi=150)
            plt.close(fig3)

    print(f"Wrote {out_interim / 'team_clusters_kmeans.csv'}")
    print(f"Wrote {out_interim / 'team_match_style_clusters.csv'}")
    print(f"Wrote {out_interim / 'pca_pc1_pc2_linear_formulas.txt'}")
    print(f"Wrote {out_interim / 'team_centroids_pca.csv'}")
    print(f"Wrote {out_figures / 'fig_playstyle_centroids_and_variance.png'}")
    if not args.main_figure_only:
        print(f"Wrote {out_figures / 'fig_team_cluster_profiles.png'}")
        print(f"Wrote {out_figures / 'fig_kairat_match_variance.png'}")


if __name__ == "__main__":
    main()
