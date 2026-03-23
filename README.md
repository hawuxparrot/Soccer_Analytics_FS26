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


### For 2nd homework: 3 Elementary Data Analyses
K-Means clustering of players in 3 pairs of related categories: 1 for defensive stats (tackles, blocks, clearances, touches in back third of pitch), 1 for midfield stats (likely passing-related stats, then touches in middle of pitch), then 1 for attacking stats (touches in middle of pitch, participation in offensive actions)

Interpretation: use this to show understanding of different player's roles on the pitch -- isolate important players for defense, midfield, attack respectively.