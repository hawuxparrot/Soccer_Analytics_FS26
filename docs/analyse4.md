# General Player Roles 

## Purpose of the Analysis

The question this section answers is straightforward: take each main player (played over 300 Minutes) in the team and figure out the general player role in this team.

I use two complementary perspectives at the same time:

| Path | Comparison pool | What it reveals | How it's shown |
|------|-----------------|-----------------|----------------|
| A – League phase percentiles | All UCL players in the same position with ≥300 minutes played in the league phase | Where Kairat's players stand at Champions League level, using 12 outfield metrics (`shots_p90`, `xg_p90`, `box_touches_p90`, `shot_assists_p90`, `goal_assists_p90`, `passes_into_box_p90`, `progressive_passes_p90`, `progressive_carries_p90`, `pressures_p90`, `interceptions_p90`, `clearances_p90`, `obv_total_p90`). Goalkeepers are reduced to 6 metrics. | Percentile overlay radar charts |
| B – Off-ball dynamics | Kairat teammates in the same position line | Who does which off-ball work within the squad, using 17 SkillCorner `*_p90` columns (runs, passing options, ball involvement). | Two per-metric squad ranking tables per position line (8 off-ball run metrics; 9 passing/engagement metrics) |

Path A tells me what kind of player Kairat's player looks like in the eyes of Champions League opponents. Path B shows me how the work is divided internally. Read together, the role allocation becomes clear.

There are also two supplementary tables covering passing and accurcy and finishing
 Detailed explanations are below under [Passing and Accuracy](#passing-and-accuracy) and [Finishing: xG vs Actual Goals](#finishing-xg-vs-actual-goals).

First, the simplest conclusion: Kairat is not a balanced, jack-of-all-trades team. It's a puzzle-piece team – a few players have Champions League-elite spikes in very narrow areas, and the rest mop up everything else. The squad is deliberately built asymmetrically: strong on the left, defensive-minded on the right, with centre-backs doing nearly the same progressive work as midfielders.

## Data, Charts, and Reproducibility

This section uses both StatsBomb event data (league phase) and SkillCorner tracking event files. The core A/B tables come from Part 3 "Aim of the analysis" and are used directly:

- `league_player_metrics.csv`
- `kairat_dynamic_metrics.csv`

The passing and finishing sub-sections generated two additional tables (produced specifically for this section, not part of the original 12-metric radar pipeline):

- `kairat_player_pass_stats.csv` – each player's total passes, successful passes, `passes_per90`, and pass completion rate (StatsBomb `Pass` events, sourced from `data/raw/statsbomb/league_phase`, aggregating all Kairat league phase matches; minutes used from `league_player_metrics.csv`)
- `kairat_player_xg_goals.csv` – season `xg` (StatsBomb shot data, from `league_player_metrics.csv`) matched against actual `goals` (SkillCorner match JSON `players[].goal`, summed per player)

The plotting code is split into independent snippets per chart, with shared modules ensuring consistent radar and ranking styling across position lines:

- `$10` `10_kairat_attackers_overlay_radar.py` — Track A overlay radar, attackers.
- `$12` `12_kairat_midfielders_overlay_radar.py` — Track A overlay radar, midfielders.
- `$13` `13_kairat_defenders_overlay_radar.py` — Track A overlay radar, defenders.
- `$14` `14_kairat_attackers_radar_ranking_table.py` — Track A per-metric ranking, attackers.
- `$15` `15_kairat_midfielders_radar_ranking_table.py` — Track A per-metric ranking, midfielders.
- `$16` `16_kairat_defenders_radar_ranking_table.py` — Track A per-metric ranking, defenders.
- `$221` `221_kairat_attackers_dynamic_radar_ranking_table_part1.py` — Track B off-ball runs, attackers (part 1).
- `$222` `222_kairat_attackers_dynamic_radar_ranking_table_part2.py` — Track B passing/engagement, attackers (part 2).
- `$231` `231_kairat_midfielders_dynamic_radar_ranking_table_part1.py` — Track B off-ball runs, midfielders (part 1).
- `$232` `232_kairat_midfielders_dynamic_radar_ranking_table_part2.py` — Track B passing/engagement, midfielders (part 2).
- `$241` `241_kairat_defenders_dynamic_radar_ranking_table_part1.py` — Track B off-ball runs, defenders (part 1).
- `$242` `242_kairat_defenders_dynamic_radar_ranking_table_part2.py` — Track B passing/engagement, defenders (part 2).
- `$2775` `2775_build_kairat_player_pass_stats.py` - (pass volume + accuracy).

Shared modules: `overlay_radar_common.py` (Path A radar + UCL same-position percentiles), `position_radar_benchmark_common.py` (Path A ranking matrix + table generation), `dynamic_radar_common.py` (Path B ranking table, merging `league_player_metrics.csv` and `kairat_dynamic_metrics.csv`), `name_map.py` (player short names + alias cache, e.g., `Aleksandr Shirobokov` matches `Alexander Shirobokov`, `Dan Glazer` matches `Dan Leon Glazer`). This is because player names are inconsistent across the two CSVs.

Running the code snippets above produces these outputs:

- `10_Kairat_Attackers_Overlay_Radar.png`, 
`12_Kairat_Midfielders_Overlay_Radar.png`, 
`13_Kairat_Defenders_Overlay_Radar.png`, 
`14_Kairat_Attackers_Radar_Ranking_Table.png`, 
`15_Kairat_Midfielders_Radar_Ranking_Table.png`, 
`16_Kairat_Defenders_Radar_Ranking_Table.png`
- `kairat_attackers_dynamic_radar_rankings_part1.csv`, `kairat_attackers_dynamic_radar_rankings_part2.csv`
- `kairat_midfielders_dynamic_radar_rankings_part1.csv`, `kairat_midfielders_dynamic_radar_rankings_part2.csv`
- `kairat_defenders_dynamic_radar_rankings_part1.csv`, `kairat_defenders_dynamic_radar_rankings_part2.csv`
- `221_Kairat_Attackers_Dynamic_Radar_Ranking_Table_Part1.png`, `222_Kairat_Attackers_Dynamic_Radar_Ranking_Table_Part2.png`
- `231_Kairat_Midfielders_Dynamic_Radar_Ranking_Table_Part1.png`, `232_Kairat_Midfielders_Dynamic_Radar_Ranking_Table_Part2.png`
- `241_Kairat_Defenders_Dynamic_Radar_Ranking_Table_Part1.png`, `242_Kairat_Defenders_Dynamic_Radar_Ranking_Table_Part2.png`
- `kairat_player_pass_stats.csv`
- `Kairat_xG_vs_Goals.png` — supplementary finishing chart (see below).

On qualification threshold: players must have played at least 300 minutes in the league phase to enter the percentile pool. But one player is included as exceptions – midfielder Ofri Arad
he doesn't meet the minutes threshold but are tactically important; they are listed alongside regulars in the radars and tables with this noted.

On Path B: the percentile for each `*_p90` column is calculated against Kairat regulars (≥300 min) in the same position, so Path B rankings are within the squad, not Champions League-wide. It answers "who runs/receives/engages the most in this team," not "who does it most across the whole UCL." Each position line uses two figures (`221`/`222`, `231`/`232`, `241`/`242`) so column labels stay readable; run `$221`–`$242` in `snippets/` to regenerate them.

## Passing and Accuracy

Path A already flags who breaks lines (`progressive_passes_p90`). The passing table answers a different question: how many passes does each player actually attempt, and how accurately?
Squad data is in `data/processed/analysis3/kairat_player_pass_stats.csv` (25 players, UCL league phase).

Here I list the top 6 players:

| Rank | Player | `passes_per90` | Pass Accurcy | Position |
|------|--------|----------------|-----------------|----------------|
| 1 | A. Martynovich | 58.97 | 86.6% |  RCB |
| 2 | E. Sorokin | 55.54 | 79.4% | LCB |
| 3 | O. Arad | 52.31 | 81.3% | LDM |
| 4 | A. Shirobokov | 50.32 | 73.8% | RCB |
| 5 | E. Tapalov | 48.58 | 69.4% | RB |
| 6 | Luís Mata | 45.89 | 76.4% | LB |

**Methodology:** Each row is a StatsBomb `Pass` event from Kairat's 8 league phase matches (`data/raw/statsbomb/league_phase/{statsbomb_id}.json`). A pass is judged successful when `pass.outcome` is null; anything else (e.g., "Incomplete") counts as not completed. `passes_per90 = total passes × 90 / minutes played`, using the same minutes from `league_player_metrics.csv` used throughout this chapter.

**Structural conclusion:** The top four passers per 90 minutes are three centre-backs and one midfielder (Martynovich, Sorokin, Arad, Shirobokov). This shows how important the defenders' roles are in Kairat's team system. 

Reproduce the CSV: run `2775_build_kairat_player_pass_stats.py` from the `snippets/` directory (requires data in `data/raw/statsbomb/league_phase/`).

## Finishing: xG vs Actual Goals

`league_player_metrics.csv` stores cumulative `xG` from StatsBomb shots, but does not have a goals column. Actual season goals are taken from the SkillCorner match JSONs (`goal` field per player per match). The combined table is `kairat_player_xg_goals.csv`; the chart below plots everyone with xG > 0 or at least one goal scored.

![Kairat – Total xG vs Goals (UCL League Phase)](../results/figures/player_benchmarks/Kairat_xG_vs_Goals.png)

**Squad level:** Across 8 league phase matches, Kairat scored a total of 7 goals (SkillCorner sum). For players who took at least one shot, the total xG from StatsBomb is roughly 6.14 – overall about +0.86 above expectation, but extremely unevenly distributed: Satpaev and Jorginho have the highest opportunity, Gromyko has 0.67 xG but zero goals, and midfielders scored improbable goals on almost zero shot quality (Sadybekov).


## Attackers

Path A: ![Kairat Attackers – UCL Percentile Overlay](../results/figures/player_benchmarks/10_Kairat_Attackers_Overlay_Radar.png)

Path B (off-ball runs): ![Kairat Attackers – off-ball runs](../results/figures/player_benchmarks/221_Kairat_Attackers_Dynamic_Radar_Ranking_Table_Part1.png)

Path B (passing & engagement): ![Kairat Attackers – passing & engagement](../results/figures/player_benchmarks/222_Kairat_Attackers_Dynamic_Radar_Ranking_Table_Part2.png)

The Path A per-metric ranking table is at `$14`; Path B per-90 values quoted below are taken from the two part tables above (`$221`, `$222`).

### V. Gromyko – Elite Wide Playmaker

Gromyko is this team's undisputed creative engine. He leads the forward line in three metrics: `passes_into_box_p90` (6.21), `progressive_passes_p90` (11.61), and `shot_assists_p90` (1.47), placing him in the 80th–100th percentile range for UCL wide players. Path B backs this up: he has the highest `received_passing_options_p90` among Kairat attackers, meaning teammates habitually find him when they get the ball. He doesn't directly threaten goal himself, and his pressing intensity is below the UCL median, but the team's left-sided attack almost entirely revolves around him – he's the sole hub. When Kairat manages to progress the ball near the box, the final action is overwhelmingly a right-footed delivery from Gromyko.

### D. Satpayev – High-Output Pressing Forward

Satpayev's value to the team is that he does everything that costs physical effort, in volume. He leads the forward line in `shots_p90` (2.38), `xg_p90` (0.33), `box_touches_p90` (4.16), `pressures_p90` (25.73), and `progressive_carries_p90` (3.36), and the SkillCorner ranking table also shows him prominent in `dangerous_off_ball_runs_p90` and `behind_runs_p90`. The pressing number alone puts him around the 80th percentile for his position in the UCL. How to understand him – a front-line disruptor on European nights, the first line of defensive pressure, the primary shooting outlet, willing to trade physical output for entries into the box against Champions League-level defences. His playing style leans more towards an inside forward probing between full-back and centre-back than a touchline winger.

### A. Mrynskiy – Defensive Winger

Mrynskiy's data is odd for a nominal winger. He has the highest `interceptions_p90` (0.61) and `clearances_p90` (2.20) of all Kairat attackers – close to the 100th percentile for the position – yet simultaneously the lowest `shots_p90`, `xg_p90`, `box_touches_p90`, and `obv_total_p90` in the attack. His Path B ranking has high `run_ahead_runs_p90` but mediocre output in truly dangerous runs. Honestly, against strong opponents he effectively functions as a second right-back: protecting the right flank with exaggerated defensive volume while providing some vertical off-ball stretching, but you cannot count on him to generate real danger at this level.

### Edmilson – Constrained Target Man

Edmilson's radar profile is essentially tucked inside the 50th-percentile ring in the UCL. Both on-ball and off-ball metrics hover around or below the median, and there's no category where he leads in Path B. To be fair, this isn't saying he's absolutely poor; it's that he's a traditional target man who struggles physically at Champions League level, and Kairat's system deliberately shifts supply routes away from him toward the Gromyko-Satpayev combination on the left.

## Midfielders

Path A: ![Kairat Midfielders – UCL Percentile Overlay](../results/figures/player_benchmarks/12_Kairat_Midfielders_Overlay_Radar.png)

Path B (off-ball runs): ![Kairat Midfielders – off-ball runs](../results/figures/player_benchmarks/231_Kairat_Midfielders_Dynamic_Radar_Ranking_Table_Part1.png)

Path B (passing & engagement): ![Kairat Midfielders – passing & engagement](../results/figures/player_benchmarks/232_Kairat_Midfielders_Dynamic_Radar_Ranking_Table_Part2.png)

The Path A per-metric ranking is at `$15`.

### Glazer – Ball-Winning Midfielder

Glazer's defensive `pressures_p90` is 27.44, the highest in the squad, and an elite number for a defensive midfielder even in the Champions League. He also ranks second among squad midfielders in `interceptions_p90` and `clearances_p90`. The Path B ranking aligns perfectly: `pressures_p90`, `stop_possession_danger_p90`, and `force_backward_p90` are all very high. He's the player who allows Kairat to hold a midfield line against European opponents; once the ball gets past the front three, he's the most reliable stone on the defensive wall.

### O. Arad – Box-to-Box Midfielder

Arad is a typical B2B midfielder in this sample. He leads all squad midfielders in 6 of the 12 Path A metrics – `shots_p90`, `shot_assists_p90`, `passes_into_box_p90` (2.45), `progressive_passes_p90` (16.83), `progressive_carries_p90` (3.67), and `obv_total_p90` (0.29) – and the Path B ranking adds high-level `off_ball_runs_p90` and `off_ball_xthreat_p90`. He's the transition hub: after Glazer wins the ball, Arad is the only midfielder who can both drive it forward under Champions League pressure and arrive late into the opponent's box. His sample is small (about 294 league minutes; we included him as an exception due to injury) – that's the only caveat; everything else points to one conclusion: he is the structural reason Kairat's midfield progression exists at all.

### Jorginho – Shadow Striker

Jorginho has the highest `box_touches_p90` (3.02) and `xg_p90` (0.20) among midfielders, but his progressive numbers are low. The Path B ranking emphasises this with prominent `behind_runs_p90` and `off_ball_xthreat_p90`. He doesn't carry the progression burden; He acts as a receiving threat inside or near the box. The right way to view him is as a shadow striker, not a true attacking midfielder.

### D. Kasabulat – Deep-Lying Defensive Midfielder

Kasabulat has the highest `interceptions_p90` and `clearances_p90` among midfielders, but ranks last in progression and `obv_total_p90` in the midfield group. There's no glimpse of a creative side in his sample. He stays behind the ball, protecting the area in front of the centre-backs when Arad or the full-backs push up; when Kairat needs to protect a lead, he's the natural partner in a double pivot.

Overall, this midfield line is protective rather than driving. Progressive output is concentrated entirely in Arad; Glazer holds the line; Kasabulat covers; Jorginho hunts space in the final third. The division of labour makes internal sense, but it's clearly vulnerable if Arad is unavailable.

## Defenders

Path A: ![Kairat Defenders – UCL Percentile Overlay](../results/figures/player_benchmarks/13_Kairat_Defenders_Overlay_Radar.png)

Path B (off-ball runs): ![Kairat Defenders – off-ball runs](../results/figures/player_benchmarks/241_Kairat_Defenders_Dynamic_Radar_Ranking_Table_Part1.png)

Path B (passing & engagement): ![Kairat Defenders – passing & engagement](../results/figures/player_benchmarks/242_Kairat_Defenders_Dynamic_Radar_Ranking_Table_Part2.png)

The Path A per-metric ranking is at `$16`.

### E. Sorokin – Elite Ball-Playing Centre-Back

Sorokin's `progressive_passes_p90` is 25.73, near the 100th percentile for UCL centre-backs and also the highest in the entire Kairat squad. He also ranks first among defenders in `xg_p90` and `clearances_p90`. His Path B ranking shows very high `passing_options_p90` and `received_passing_options_p90`. How to read him – the primary outlet against high pressure: his long diagonals and line-breaking passes launch the majority of Kairat's attacks; a large chunk of the team's vertical penetration traces back to one of his passes.

### A. Martynovich – Progressive Sweeper

Martynovich occupies the right centre-back slot. He passes the most per 90 Minutes and at the same time he has the hightest passing accurcy in the team. He leads the defenders in `progressive_carries_p90` (5.59), `obv_total_p90` (0.46), and `pressures_p90` (13.49), and his Path B ranking has the highest `on_ball_engagements_p90` and `dangerous_passing_options_p90` in the back line. He's Sorokin's complement: when the passing lane is blocked, he can carry the ball through the press himself. Together, the two centre-backs cover both passing and carrying progression – that's why Kairat survives against teams that try to strangle them in midfield.

### A. Shirobokov – High-Volume Covering Defender

Shirobokov has the highest `interceptions_p90` in the entire squad (2.40), and ranks second in `progressive_passes_p90` (24.92) and `clearances_p90` (5.51), but he registers zero shots, zero xG, and zero box touches. His role is high-volume duelling plus acting as a secondary passing outlet behind Sorokin.

### E. Tapalov and Luís Mata – Asymmetric Full-Backs

These two full-backs are deliberately designed to do different jobs.

Tapalov is the more balanced one. He leads the defenders in `box_touches_p90` (1.73), `shot_assists_p90` (0.86), and `pressures_p90` (19.19), making him both an attacking outlet on the right and a high-intensity defender. His Path B data also shows good `run_ahead_runs_p90` and involvement volume.

Mata is the more attacking one. He leads the defenders in `shots_p90` (0.58) and `passes_into_box_p90` (3.22), and ranks second in `box_touches_p90` and `shot_assists_p90`. Because Gromyko habitually drifts inside to playmaker positions, Mata gets almost the entire left flank's overlapping channel: he attacks the box directly, delivering the crosses that Gromyko would otherwise provide from deeper positions.

The defensive line shoulders more build-up and progression responsibility than any midfielder – this is the most obvious structural feature of Kairat's system.
The two starting centre-backs have extreme passing/carrying spikes, while the third defender provides high tackle volume.

This table is not making the claim that these players are individually as good as UCL benchmark names.  The focus is on the shape of the percentile distributions: it tells us what kind of role each player plays in Kairat.