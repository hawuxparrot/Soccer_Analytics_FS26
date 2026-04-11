# Soccer Analytics (FS 2026): UEFA CL 2025-2026

Meant for easy collaboration on code, visualizations, and data

## Environment
Environment should be configured as follows:
1. Create conda environment with ```conda create -n {$NAME} python=3.11```  (chose low version number to avoid compatibility issues)
2. Navigate to project directory,run ```conda activate {$NAME}``` to activate environment. This should be performed every time you work on the project
3. ```pip install -r requirements.txt``` to install requirements listed in requirements.txt. Feel free to add libraries whenever needed
4. Download and install data (currently found in gitlab repo, may be found in polybox later)

## Notes
The data in the data/statsbomb/league_phase folder does not seem to be friendly to statsbombpy_local, need to write own scripts to extract data.
To save everyones time, Kairat's data is at 4028822_lineups.json, 4028822 seems to be te id

This repository is part of course 
[851-0557-00L Soccer Analytics](https://www.vvz.ethz.ch/Vorlesungsverzeichnis/lerneinheit.view?semkez=2026S&ansicht=ALLE&lerneinheitId=199148&lang=en), 
but all project work is performed in the associated 
[**wiki**](https://gitlab.ethz.ch/socceranalytics/uefa-cl-2025-2026/-/wikis/home
),
where you will also find the slides from the lectures.

<strong><big>[`--- GO TO WIKI ---`](https://gitlab.ethz.ch/socceranalytics/uefa-cl-2025-2026/-/wikis/home)</big></strong>

### Analysis 1

### Analysis 2
Clusters teams based on playstyle feature vector (includes basically every not-really-advanced-stat out there, could add these but they are a pain to implement).

**Per-90 pipeline (team PCA + DBSCAN + Kairat attribution + player PCA overlay):** from the repo root run `python analyses/02/run_analysis2_per90.py` (sets `PYTHONPATH` for you). Default tag is `per90_mins` (matches `docs/analysis2.md` figure paths). This also writes `fig_kairat_players_on_team_pca.png` (top 15 players by minutes on the same PCA as the team centroid). Use `--skip-*` flags to rerun only part of the chain.

**GitLab-style snippets:** see `deliverables/analysis2/README.md` — flat scripts in `deliverables/analysis2/` that import each other; outputs default next to those scripts.

**Manual steps** (with `PYTHONPATH=src` or `pip install -e .`):

- `python -m features.team_playstyle_features` then `python -m features.team_playstyle_aggregate` build `data/processed/playstyle/`.
- `python -m visualization.team_playstyle_combined_viz --feature-set per100actions --output-tag per100actions` (or `--feature-set per90 --output-tag <tag>`) writes clustering tables under `data/interim/playstyle/<tag>/` and figures under `results/figures/analysis_b_playstyle/<tag>/`.

#### Summary of Findings:
Clear similarity of Kairat with other "underdog" teams in CL. We have Man City at one end, which we can interpret as representing dominant, possession-based play focusing on breaking down weaker opposition. At the other we have small teams with less financial resources and therefore few if any superstars and quality players. A notable outlier is Atletico Madrid (lol), who play very similar to Kairat and other underdog teams despite being a well-funded and successful club. (Note: they are known for playing defensively and countering)

*focus on relating this to individual players: show how individual characteristics and quality of Kairat players leads to this playstyle*

### Analysis 3

