## analysis2_final — Manual Dominance × Verticality

This folder is **self-contained**: scripts here do **not** import from `src/` or `deliverables/analysis2/`.

### What this produces
Instead of PCA/clustering, we construct a **hand-defined 2D map**:

- **X-axis: Dominance**  (all stats measured on per 90 minute basis)
  - built from following proxies:
    - possession/actions share: share of on-ball actions (pass, carry, shot)
    - field tilt: share of completed passes starting in final third ($x \ge 80$)
    - pass completion rate
    - avg sequence duration (average Statsbomb possession duration in seconds)
    - PPDA (Passes per defensive action, measures how aggressively the team presses after losing possession)
    - zone14 touches (touches in area directly infront of penalty area, most high-value area on pitch)
    - deep completions: completed non-cross passes ending within 20m of goal ($x \ge 100$)
- **Y-axis: Verticality / Tempo**
  - built from following proxies:
    - direct speed (m/s): mean goalward progress per second for possessions that end in shot or box touch
    - progressive pass ratio: progressive passes / attempted passes, how many passes actually move ball forward
    - pass distance ratio: how much progressive passes move ball forward
    - direct attacks (≤15s)
    - line-breaking passes: completed passes with $\delta x \ge 20$ ending in final third
    - avg pass length
    - hockey assists: count of pass before 'key pass'

We z-score each component across all team-match rows, then use **Factor Analysis (FA) Option B**:
- Fit a **1-factor** model on **Dominance components** → `dominance_score`
- Fit a **1-factor** model on **Verticality components** → `verticality_score`

### Run
From repo root:

```bash
python3 deliverables/analysis2_final/run_per90_pipeline.py --tag per90_mins
```

Outputs are written to:
- `deliverables/analysis2_final/outputs/<tag>/`

### Main outputs
- Figures (kept the same filenames for drop-in replacement in your write-up):
  - `fig_playstyle_centroids_and_variance.png` (all teams: match clouds + team centroids)
  - `fig_pca_clusters.png` (match-level map, Kairat highlighted/annotated; **not PCA** anymore)
  - `fig_kairat_players_on_team_pca.png` (player overlay; **not PCA** anymore)
- Tables / artifacts:
  - `team_match_manual_axes.csv` (team-match rows: raw + z-scored components + final scores)
  - `team_centroids_manual_axes.csv` (team centroids in 2D)
  - `kairat_players_manual_axes.csv` (top players with projected scores)
  - `fa_model_dominance.json`, `fa_model_verticality.json` (component means/stds + FA loadings)

