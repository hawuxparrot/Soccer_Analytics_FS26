"""
Cluster team-match playstyle vectors from `team_match_features.csv`.

Supports:
- KMeans with k sweep, silhouette + inertia reporting
- Optional DBSCAN for outlier/noise detection

Also exports cluster assignments and (optionally) a PCA scatter plot.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

_SRC = Path(__file__).resolve().parent
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from playstyle_features_common import select_playstyle_feature_columns


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Cluster team-match playstyle features.")
    p.add_argument(
        "--input",
        type=Path,
        default=Path("results/analysis_b_playstyle/team_match_features.csv"),
        help="Input CSV from team_playstyle_features.py",
    )
    p.add_argument(
        "--output-dir",
        type=Path,
        default=Path("results/analysis_b_playstyle"),
        help="Directory for outputs (CSVs + PNGs).",
    )
    p.add_argument(
        "--feature-set",
        type=str,
        default="per100actions",
        choices=["per90", "per100actions"],
        help="Which normalized feature block to cluster on.",
    )
    p.add_argument(
        "--method",
        type=str,
        default="kmeans",
        choices=["kmeans", "dbscan"],
        help="Clustering method.",
    )
    p.add_argument("--k-min", type=int, default=2)
    p.add_argument("--k-max", type=int, default=8)
    p.add_argument("--k", type=int, default=None, help="If set, run only this k.")
    p.add_argument("--random-state", type=int, default=42)

    # DBSCAN params
    p.add_argument("--eps", type=float, default=None, help="DBSCAN eps; if omitted, only plot k-distance.")
    p.add_argument("--min-samples", type=int, default=8)

    p.add_argument(
        "--highlight-team",
        type=str,
        default="Kairat",
        help="Team to highlight in PCA plot (default: Kairat).",
    )
    p.add_argument(
        "--no-style-extras",
        action="store_true",
        help="Exclude pass_completion_rate and mean_start_x_actions from clustering.",
    )
    return p.parse_args()


@dataclass(frozen=True)
class PreparedData:
    df: pd.DataFrame
    feature_cols: list[str]
    X: np.ndarray
    scaler: StandardScaler


def prepare(
    df: pd.DataFrame, feature_set: str, *, include_style_extras: bool
) -> PreparedData:
    feature_cols = select_playstyle_feature_columns(
        df, feature_set, include_style_extras=include_style_extras
    )
    if not feature_cols:
        raise ValueError(f"No feature columns found for feature-set={feature_set}.")

    X0 = df[feature_cols].copy()
    # If some rows have missing normalization, fill with 0 (rare; would indicate no actions)
    X0 = X0.fillna(0.0)
    scaler = StandardScaler()
    X = scaler.fit_transform(X0.to_numpy(dtype=float))
    return PreparedData(df=df, feature_cols=feature_cols, X=X, scaler=scaler)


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


def run_kmeans(prep: PreparedData, k: int, random_state: int) -> tuple[np.ndarray, KMeans]:
    km = KMeans(n_clusters=k, n_init="auto", random_state=random_state)
    labels = km.fit_predict(prep.X)
    return labels, km


def plot_pca(prep: PreparedData, labels: np.ndarray, out: Path, highlight_team: str) -> None:
    pca = PCA(n_components=2, random_state=0)
    XY = pca.fit_transform(prep.X)

    dfp = prep.df.copy()
    dfp["cluster"] = labels
    dfp["pc1"] = XY[:, 0]
    dfp["pc2"] = XY[:, 1]

    fig, ax = plt.subplots(figsize=(8, 6))
    for cl in sorted(set(labels)):
        sub = dfp[dfp["cluster"] == cl]
        ax.scatter(sub["pc1"], sub["pc2"], s=18, alpha=0.7, label=f"cluster {cl}")

    hi = dfp[dfp["team_name"] == highlight_team]
    if not hi.empty:
        ax.scatter(hi["pc1"], hi["pc2"], s=60, facecolors="none", edgecolors="black", linewidths=1.2, label=highlight_team)

    ax.set_title("PCA of team-match playstyle vectors")
    ax.set_xlabel("PC1")
    ax.set_ylabel("PC2")
    ax.legend(loc="best", fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def centroid_profile_plot(
    prep: PreparedData, km: KMeans, out: Path, top_features: int = 8
) -> None:
    centers = km.cluster_centers_  # in scaled space
    # For each cluster, show top +/- features by absolute z-score
    n_clusters = centers.shape[0]
    fig, axes = plt.subplots(n_clusters, 1, figsize=(10, max(3, 2.4 * n_clusters)), sharex=False)
    if n_clusters == 1:
        axes = [axes]

    for i in range(n_clusters):
        c = centers[i]
        idx = np.argsort(np.abs(c))[-top_features:]
        idx = idx[np.argsort(c[idx])]
        ax = axes[i]
        ax.barh(range(len(idx)), c[idx], color="#2c5282")
        ax.set_yticks(range(len(idx)))
        ax.set_yticklabels([prep.feature_cols[j].replace("_per90", "").replace("_per100actions", "") for j in idx], fontsize=8)
        ax.axvline(0, color="black", linewidth=0.8)
        ax.set_title(f"Cluster {i} centroid (z-scored feature space)")

    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def plot_kairat_cluster_counts(df: pd.DataFrame, out: Path, highlight_team: str) -> None:
    sub = df[df["team_name"] == highlight_team]
    if sub.empty:
        return
    counts = sub["cluster"].value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar([str(i) for i in counts.index], counts.values, color="#285e61")
    ax.set_xlabel("Cluster")
    ax.set_ylabel("Number of Kairat team-matches")
    ax.set_title("Kairat cluster assignment counts")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def k_distance_plot(X: np.ndarray, min_samples: int, out: Path) -> None:
    nbrs = NearestNeighbors(n_neighbors=min_samples)
    nbrs.fit(X)
    dists, _ = nbrs.kneighbors(X)
    kth = np.sort(dists[:, -1])
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(kth)
    ax.set_title(f"DBSCAN k-distance plot (k={min_samples})")
    ax.set_xlabel("Points sorted by distance")
    ax.set_ylabel(f"Distance to {min_samples}-th nearest neighbor")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def main() -> None:
    args = parse_args()
    if not args.input.exists():
        raise FileNotFoundError(f"Input not found: {args.input}")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(args.input)
    prep = prepare(
        df,
        args.feature_set,
        include_style_extras=not args.no_style_extras,
    )

    if args.method == "kmeans":
        if args.k is None:
            metrics = kmeans_sweep(prep.X, args.k_min, args.k_max, args.random_state)
            metrics_path = args.output_dir / "model_selection_metrics.csv"
            metrics.to_csv(metrics_path, index=False)
            best = metrics.dropna().sort_values(["silhouette", "inertia"], ascending=[False, True]).head(1)
            if best.empty:
                k = args.k_min
            else:
                k = int(best["k"].iloc[0])
        else:
            k = args.k
            metrics_path = None

        labels, km = run_kmeans(prep, k=k, random_state=args.random_state)
        out = df.copy()
        out["cluster"] = labels
        assign_path = args.output_dir / "cluster_assignments_kmeans.csv"
        out.to_csv(assign_path, index=False)

        plot_pca(prep, labels, args.output_dir / "fig_pca_clusters.png", args.highlight_team)
        centroid_profile_plot(prep, km, args.output_dir / "fig_cluster_centroid_profiles.png")
        plot_kairat_cluster_counts(out, args.output_dir / "fig_kairat_cluster_counts.png", args.highlight_team)

        print(f"Wrote {assign_path}")
        if metrics_path is not None:
            print(f"Wrote {metrics_path}")

    else:
        # DBSCAN mode
        k_distance_plot(prep.X, args.min_samples, args.output_dir / "fig_dbscan_k_distance.png")
        if args.eps is None:
            print("Wrote k-distance plot. Provide --eps to run DBSCAN.")
            return
        db = DBSCAN(eps=args.eps, min_samples=args.min_samples)
        labels = db.fit_predict(prep.X)
        out = df.copy()
        out["cluster"] = labels
        assign_path = args.output_dir / "cluster_assignments_dbscan.csv"
        out.to_csv(assign_path, index=False)
        plot_pca(prep, labels, args.output_dir / "fig_pca_clusters_dbscan.png", args.highlight_team)
        plot_kairat_cluster_counts(out, args.output_dir / "fig_kairat_cluster_counts_dbscan.png", args.highlight_team)
        print(f"Wrote {assign_path}")


if __name__ == "__main__":
    main()

