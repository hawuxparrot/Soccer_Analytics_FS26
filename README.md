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
generate results by running
```python src/team_playstyle_combined_viz.py --per100actions``` for clustering per 100 actions (normalizes by number of actions), or
```python src/team_playstyle_combined_viz.py --per90``` for clustering per 90 minutes (tracks total number of actions per match)

#### Summary of Findings:
Clear similarity of Kairat with other "underdog" teams in CL. We have Man City at one end, which we can interpret as representing dominant, possession-based play focusing on breaking down weaker opposition. At the other we have small teams with less financial resources and therefore few if any superstars and quality players. A notable outlier is Atletico Madrid (lol), who play very similar to Kairat and other underdog teams despite being a well-funded and successful club. (Note: they are known for playing defensively and countering)

*focus on relating this to individual players: show how individual characteristics and quality of Kairat players leads to this playstyle*

### Analysis 3

