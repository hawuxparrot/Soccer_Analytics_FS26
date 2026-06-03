# Soccer Analytics FS26

FC Kairat's 2025/26 UEFA Champions League league phase — team playstyle, player roles, and key-player profiles from StatsBomb events and SkillCorner tracking. Data is proprietary StatsBomb data and is deliberately excluded from the repo.

## Analyses


| #   | Topic              | Question                                                                                    | Code                                           | Write-up                                 |
| --- | ------------------ | ------------------------------------------------------------------------------------------- | ---------------------------------------------- | ---------------------------------------- |
| 2   | **Team playstyle** | How does Kairat's tactical identity compare to other UCL teams, and which players shape it? | `deliverables/analysis2_final/`                | `[docs/analysis2.md](docs/analysis2.md)` |
| 3   | **Key players**    | Which individuals most change what Kairat can do (Satpaev, Gromyko, Martynovich)?           | `snippets/2751`–`2754`                         | `[docs/analysis3.md](docs/analysis3.md)` |
| 4   | **Player roles**   | What is each regular's role — vs UCL peers and within the squad?                            | `snippets/10`–`16`, `221`–`242`, `2774`–`2775` | `[docs/analyse4.md](docs/analyse4.md)`   |


**Analysis 2** maps every team–match onto a hand-defined **Dominance × Verticality** plane (factor analysis on z-scored per-90 proxies), then overlays Kairat matches and top players.

**Analysis 3** builds league-wide and Kairat-specific player tables, spatial profile maps, and benchmark peer tables for three hinge players.

**Analysis 4** compares Kairat regulars (≥300 min) on 12 StatsBomb metrics via overlay radars and ranking tables (Path A), and on 17 SkillCorner off-ball metrics within the squad (Path B), plus passing accuracy and xG vs goals supplements.

## Setup

Python 3.9+. From the repo root:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

Required data: `data/matches.csv` and StatsBomb event JSONs under `data/statsbomb/league_phase/`. Analyses 3–4 also use SkillCorner files under `data/raw/`.

## Workflows

### Analysis 2 — playstyle map (current)

Self-contained scripts in `deliverables/analysis2_final/` (no `src/` imports):

```bash
python deliverables/analysis2_final/run_per90_pipeline.py --tag per90_mins
```

Outputs → `deliverables/analysis2_final/outputs/<tag>/` (centroid map, Kairat match overlay, player overlay, CSVs, FA models).

Individual steps: `team_match_manual_axes.py` → `plot_manual_axes.py` → `kairat_players_manual_axes.py`. See `[deliverables/analysis2_final/README.md](deliverables/analysis2_final/README.md)`.

**Alternative:** package-based PCA / DBSCAN pipeline via `analyses/02/run_analysis2_per90.py` (`src/features/`, `src/models/`, `src/visualization/`). Legacy flat scripts in `deliverables/analysis2/`.

### Analysis 3 — key players

Run from repo root in order:

```bash
python snippets/2751_build_league_player_table.py
python snippets/2752_build_kairat_dynamic_table.py
python snippets/2753_make_key_player_maps.py
python snippets/2754_make_key_player_benchmarks.py
```

Produces league/Kairat metric tables, three spatial profile figures, and benchmark summaries.

### Analysis 4 — player roles

Build shared inputs first (same as Analysis 3 steps 1–2), then run position-specific snippets in `snippets/`:

- **Path A (UCL percentiles):** `10`, `12`, `13` (overlay radars); `14`, `15`, `16` (ranking tables)
- **Path B (squad off-ball):** `221`–`242` (dynamic ranking tables, two parts per line)
- **Supplements:** `2775_build_kairat_player_pass_stats.py`, `2774_kairat_xg_vs_goals_chart.py`

Shared styling: `overlay_radar_common.py`, `position_radar_benchmark_common.py`, `dynamic_radar_common.py`, `name_map.py`.

## Repo layout


| Path                                            | Purpose                                                |
| ----------------------------------------------- | ------------------------------------------------------ |
| `src/`                                          | Reusable package (feature extraction, clustering, viz) |
| `deliverables/analysis2_final/`                 | Current Analysis 2 pipeline                            |
| `snippets/`                                     | One-off scripts for Analyses 3–4 figures and tables    |
| `docs/`                                         | Methodology and narrative notes                        |
| `data/raw/`, `data/interim/`, `data/processed/` | Inputs and intermediate tables                         |
| `results/`, `models/`, `reports/`               | General output locations                               |


