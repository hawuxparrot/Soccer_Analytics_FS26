# Analysis 2 deliverables

Flat Python files in this folder. **`ROOT`** in `team_match_features.py` is this directory; CSVs and PNGs are written **here** by default (same level as the scripts).

Run from **repo root** so `data/matches.csv` and `data/statsbomb/...` resolve.

```bash
python deliverables/analysis2/team_match_features.py
python deliverables/analysis2/aggregate_team_playstyle.py
python deliverables/analysis2/combined_viz.py --feature-set per90
python deliverables/analysis2/clustering.py --feature-set per90 --eps 1.0
python deliverables/analysis2/kairat_player_stats_by_match_style.py \
  --match-style-clusters deliverables/analysis2/team_match_style_clusters.csv
python deliverables/analysis2/kairat_players_pca_scatter.py --feature-set per90
```

**Imports:** `aggregate_*`, `combined_viz`, `clustering`, and `kairat_*` import `ROOT` / helpers from `team_match_features.py`. `kairat_players_pca_scatter.py` also imports `prepare_matrix` and `format_pc_axis_label` from `combined_viz.py`.

**One GitLab snippet:** add every `*.py` file from this folder (same names); run commands with cwd = your clone root.

Sync from `src/` when logic changes; keep the small import edits at the top of each deliverable file.
