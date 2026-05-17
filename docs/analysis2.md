# Playstyle Comparison of Kairat & Players with Other Teams 
To understand the roles and characteristics of FC Kairat's players, it is necessary to view them in their proper context as an underdog team in the Champions League (CL). The objective of the following analysis is to map FC Kairat's tactical identity against CL-level opponents and determine which players have what tactical characteristics compared to the team average.


## Methodology
We analyze Kairat compared with other CL teams by modelling tactical identity as a two-dimensional space with interpretable axes rather than a single data-driven PCA. Each axis is defined *a priori* from footballing concepts of dominance and verticality. For each axis, we then compute Factor Analysis (FA) using z-scored proxies measured at the team–match level (288 rows across the league-phase sample). We then obtain the optimal weighting of each feature within the axis which explains the most variance in the data. This approach allows for easier interpretability within the framework of football tactical theory and clear visualization on how Kairat plays compared to other Champions League teams.

**X-axis — Dominance** (territorial control, possession structure, pressing context):

| Proxy | Definition |
|-------|------------|
| `actions_share` | Share of on-ball actions (pass, carry, shot) in the match |
| `field_tilt` | Share of completed passes starting in the final third |
| `pass_completion_rate` | Completed passes / attempted passes |
| `avg_sequence_duration_sec` | Mean StatsBomb possession duration (seconds) |
| `ppda_pressing` | Passes allowed per defensive action when out of possession (pressing intensity) |
| `zone14_touches_per90` | Touches in zone 14 (per 90 team minutes) |
| `deep_completions_per90` | Completed non-cross passes ending within 20 m of goal, per 90 |

**Y-axis — Verticality / tempo** (directness and speed of progression):

| Proxy | Definition |
|-------|------------|
| `direct_speed_mps` | Mean goalward progress per second on possessions ending in shot or box touch |
| `progressive_pass_ratio` | Progressive passes / attempted passes |
| `pass_distance_ratio` | Forward vs lateral distance on completed passes |
| `direct_attack_volume_per90` | Possessions ending in shot/box touch within 15 s, per 90 |
| `line_breaking_passes_per90` | Completed passes into the final third, per 90 |
| `avg_pass_length` | Mean length of attempted passes (m) |
| `hockey_assists_per90` | Pass before the key pass on a shot, per 90 |

For each axis, components are **z-scored (standardized) across all team–match rows**, then we extract a single factor score using factor analysis FA(`dominance_score`, `verticality_score`). Team centroids are season means of those match scores. Code lives under `deliverables/analysis2_final/` as three standalone scripts (see *Reproducing figures* below).

**Variance explained (FA on z-scored components):**

| Scope | Share of component variance | Reconstruction $R^2$ |
|-------|------------------------------|------------------------|
| Dominance (7 proxies) | **51.6%** | 0.56 |
| Verticality (7 proxies) | **37.2%** | 0.38 |
| Combined 2D map (14 proxies) | **44.4%** | 0.47 |

We see that the dominance factor is driven mainly by `field_tilt` and `actions_share`; the verticality factor is dominated by `progressive_pass_ratio` (several tempo proxies co-move weakly in this sample). As a benchmark, an **unrestricted** PCA on the same 14 z-scored features explains **60.5%** with PC1+PC2—so the hand-defined map trades ~16 percentage points of variance for interpretability. FA scores correlate strongly with the first PC within each block ($r \approx 0.97$ dominance, $0.91$ verticality). Per-variable communalities are in `deliverables/analysis2_final/outputs/per90_mins/fa_variance_explained.json`, produced by step 1 below.

## Reproducing figures

All scripts write to the same output folder. Use one `--out-dir` throughout (default path in this report: `deliverables/analysis2_final/outputs/per90_mins`). Run from the **repository root**. Inputs: `data/matches.csv` and StatsBomb event JSONs in `data/statsbomb/league_phase/`.

`run_per90_pipeline.py` in that folder only chains these scripts for local convenience; it is **not** part of the deliverable snippets.

| Figure | Output file | Scripts to run (in order) |
|--------|-------------|---------------------------|
| Plot 1 — team centroids & match clouds | `fig_playstyle_centroids_and_variance.png` | 1 → 2 |
| Plot 2 — Kairat matches highlighted | `fig_pca_clusters.png` | 1 → 2 |
| Plot 3 — Kairat players vs centroid | `fig_kairat_players_on_team_pca.png` | 1 → 3 |

**Step 1 — build team–match scores and FA models** (required for every figure; produces no PNG):

```bash
python deliverables/analysis2_final/team_match_manual_axes.py \
  --matches-csv data/matches.csv \
  --events-dir data/statsbomb/league_phase \
  --out-dir deliverables/analysis2_final/outputs/per90_mins
```

Writes `team_match_manual_axes.csv`, `team_centroids_manual_axes.csv`, `fa_model_dominance.json`, `fa_model_verticality.json`, `fa_variance_explained.json`.

**Step 2 — Plots 1 & 2** (reads CSVs from step 1 only):

```bash
python deliverables/analysis2_final/plot_manual_axes.py \
  --out-dir deliverables/analysis2_final/outputs/per90_mins
```

**Step 3 — Plot 3** (reads FA models and centroids from step 1; re-reads events for player aggregates):

```bash
python deliverables/analysis2_final/kairat_players_manual_axes.py \
  --matches-csv data/matches.csv \
  --events-dir data/statsbomb/league_phase \
  --out-dir deliverables/analysis2_final/outputs/per90_mins
```

Steps 2 and 3 cannot run until step 1 has completed. To regenerate all three figures from scratch, run steps **1 → 2 → 3**.

## Projecting players onto the same map as the team centroid

The FA models are fit on team–match rows. Player rows use the same proxy names but individual season per-90 rates. For count-like `*_per90` columns, each player value is computed as $90 \times \text{events} / \text{player minutes}$, then multiplied by a **team-equivalent scale** (default **11**, roughly the number of outfield players) before applying the same z-score means/standard deviations and FA loadings as for teams. Ratio features (`pass_completion_rate`, `progressive_pass_ratio`, etc.) are left unscaled. For features that only exist at team level (`actions_share`, `field_tilt`, `ppda_pressing`, `direct_speed_mps`, …), values are imputed from Kairat’s mean match z-scores so players are judged relative to the tactical environment they played in. Override the scale with `--additive-scale` on `kairat_players_manual_axes.py`.


## Results

**3.1 The Dominance axis (~52% of dominance-proxy variance)** Higher `dominance_score` corresponds to more territorial and on-ball control (`field_tilt`, `actions_share`, deep completions into the box). Elite CL sides (Bayern, Manchester City, Barcelona) anchor the right of the map below with strongly positive dominance and often very low verticality. Kairat’s centroid ($-0.53$ dominance, $+0.69$ verticality) sits left of center on dominance, so they do not compete for sustained territorial dominance against top opposition. However, they are also not the highest for the verticality score, nor are they the lowest for the dominance score, which suggests they may not be the typical passive team that parks the bus and sits on the counter.

![Plot 1: Playstyle centroids per team (match clouds + season centroids)](deliverables/analysis2_final/outputs/per90_mins/fig_playstyle_centroids_and_variance.png)

*Reproduce: `team_match_manual_axes.py` then `plot_manual_axes.py` (steps 1 → 2).*

**3.2 Tactical fluidity (match-level spread)** Kairat’s eight league-phase match scores span a wide range on dominance (roughly $-2.0$ to $+2.0$) and verticality ($-0.9$ to $+2.4$), with standard deviations near 1.4 and 1.1 respectively—much larger than the spread of most team centroids. Individual matches therefore diverge sharply from the season centroid. This supports a context-dependent identity: Kairat seems to adapt their approach and pressing intensity to the opponent rather than a single fixed game plan. A plausible interpretation is that domestic habits (more dominant) are often suppressed against stronger European sides, with occasional matches where Kairat still tilt the field or press higher.

![Plot 2: Playstyle points per match (Kairat highlighted)](deliverables/analysis2_final/outputs/per90_mins/fig_pca_clusters.png)

*Reproduce: same as Plot 1 (`team_match_manual_axes.py` then `plot_manual_axes.py`).*

**3.3 Players vs team centroid** The figure below places Kairat’s season centroid alongside the top 15 players by minutes in the same Dominance × Verticality space after team-scale normalization (see *Projecting players* above). The plot is meant to show how individual profiles sit relative to the team’s position—not to rank players from coordinates alone.

![Plot 3: Kairat team centroid and top players on the Dominance × Verticality map](deliverables/analysis2_final/outputs/per90_mins/fig_kairat_players_on_team_pca.png)

*Reproduce: `team_match_manual_axes.py` then `kairat_players_manual_axes.py` (steps 1 → 3). Step 2 is not required for Plot 3, but run it as well if you want all three PNGs.*

Notable deviations (season aggregates vs centroid $\Delta$ dominance / $\Delta$ verticality):

- **Valeriy Gromyko** ($+0.19$ / $-1.54$): furthest **right** among outfield profiles—closer to the “more dominant” direction while playing **less direct** than the team average. Consistent with Analysis 3’s view of Gromyko as a main progression and delivery outlet, but here “progression” shows up more in territorial involvement than in high verticality tempo.
- **Dastan Satpaev** ($+0.06$ / $-3.34$): near the centroid on dominance but **much lower verticality**—an attacking profile that is not especially direct in this framework (fewer fast vertical sequences relative to team norms), despite being the main goal threat in event data.
- **Aleksandr Martynovich** ($-0.02$ / $+1.23$): aligned with the team on dominance but **more vertical** than the centroid—consistent with a defender who advances play progressively rather than only clearing under pressure.
- **Ofri Arad** ($+0.08$ / $-0.66$): slightly more dominant-leaning than the team mean with modestly lower verticality.
- **Alexander Shirobokov** ($-0.19$ / $+2.69$): extreme **verticality** outlier (goalkeeper distribution patterns inflate pass-length and progression ratios); interpret with role context.

Several players cluster near the centroid on dominance; verticality separates outliers (e.g. goalkeepers, Martynovich, Shirobokov) more than dominance separates outfielders in this sample.


## Implications for Individual Player Analyses
Evaluating Kairat players using benchmarks set by high-dominance CL teams leads to misinterpretation of player quality. The same applies to raw volume stats (total passes, shots, goals): Kairat simply see less of the ball in most CL matches.

Because Kairat are often forced into lower blocks, players can accumulate high `clearances_per90`, `interceptions_per90`, and `tackles_per90` as a **system** outcome (low `field_tilt`, low `actions_share`) rather than as pure individual defending skill. In player reports, separate **role** and **match context** from these volume metrics.

## Identifying High-Value Players
The framework still helps flag **archetypes that diverge from the team cluster** and may drive game plans:

- **Gromyko** and **Arad** lean more towards the dominant side than the Kairat centroid --> useful when asking who carries territorial/on-ball responsibility in deeper or transition phases.
- **Martynovich** stands out on verticality while matching the team on dominance --> aligned with Analysis 3’s “first-pass” stabilizer who also advances play.
- **Satpaev** is the attacking focal point in event terms but maps as low verticality here --> chance quality may come from positioning and finishes more than from the direct-speed proxies on this axis.
- **Shirobokov** and **Temirlan Anarbekov** show goalkeeper-driven verticality extremes --> outfield interpretation should filter by position.

Surprises worth deeper review in the full report include **Ofri Arad** (dominance-leaning midfielder) and outfield verticality outliers relative to their defensive roles.

## Normalizing Match Context
Because Kairat shifts substantially match-to-match on both axes (Plot 2), season-long per-90 averages blend different tactical states. A midfielder’s pressing or progression rates will spike in high-press, high-tilt matches and fall in deep-block games. Player grades should be **conditioned on match context** (e.g. dominance/verticality quadrant of that fixture) rather than treated as a single season mean.

## How to gameplan against Kairat
This depends on our own team’s profile. Against stronger opposition Kairat often concede dominance and sit deeper, but they are not purely counter-attacking. Some matches, such as those against Pafos and Inter Milan, show higher `field_tilt` and longer sequences. Use the map to identify who breaks the team pattern (Gromyko’s dominance-leaning profile, Martynovich’s vertical progression from defense, Satpaev as the focal attacker despite low verticality score). Targeting those players with pressing or coverage plans is more reliable than assuming a single “low block” label for every match. It is reasonable to assume that focusing defensive attention on these key players may force Kairat into a more defensive, bus-parking match, which mitigates their attacking threat.
