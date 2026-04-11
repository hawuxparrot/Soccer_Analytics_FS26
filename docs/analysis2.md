## Playstyle Comparison of Kairat & Players with Other Teams 
To understand the roles and characteristics of FC Kairat's players, it is necessary to view them in their proper context as an underdog team in the Champions League (CL). The objective of the following analysis is to map FC Kairat's tactical identity against CL-level opponents and determine how the team style affects the methodology for evaluating individual players on the team. 

We utilized Principal Component Analysis (PCA) on a 14-feature vector to compare the playstyle of FC Kairat to other teams. From the insights gained from this analysis, we argue that raw per-90 statistics may not be enough for player evaluation without first considering the constraints of Kairat's general weakness compared to world-class clubs such as Manchester City and Real Madrid. 

### Methodology
The analysis utilizes 14 per-90 metrics, which can be logically grouped into two distinct tactical profiles:

- **Proactive/Dominance Metrics:** `pass_attempts`, `progressive_passes`, `pressures_att_half`, `touches_in_box`, `mean_start_x` (indicating high territorial control).
- **Reactive/Defensive Metrics:** `clearances`, `interceptions`, `tackles`, low `mean_start_x` (indicating a deep defensive block).

PCA was applied to these vectors across multiple CL matches. Plot 1 maps individual match variance, while Plot 2 maps team centroids (season averages).

#### Projecting players onto the same PCA as the team centroid

The clustering pipeline fits `StandardScaler` and PCA on **team–match** rows: each feature is a **team total** (or team-aggregated quantity) per team-minute. A **player** row uses the **same feature names** but each value is an **individual** rate per player-minute. Those two are not directly comparable: for additive count-like metrics, a team rate is on the order of the **sum** of outfield contributions, while a player rate describes **one** person. Feeding raw player per-90 vectors through the team-fitted scaler therefore pushes all players to an extreme of PC space relative to the Kairat team centroid.

For the player overlay figure, **additive** `*_per90` (and `*_per100actions` when that feature set is used) columns are multiplied by a **team-equivalent scale** (default **11**, i.e. roughly the number of outfield players) **before** `transform` with the existing scaler and PCA. `pass_completion_rate` and `mean_start_x_actions` are left unchanged (scale factor 1) because they are already on a comparable scale to team rows. This does not change the fitted centroids or loadings; it only aligns player magnitudes to the **same units** as team rows so distances in the plot are interpretable relative to the **existing** cluster geometry. The default can be overridden with `--additive-scale` on `visualization.kairat_players_pca_scatter` or `analyses/02/run_analysis2_per90.py`.

### Results

![Plot_1: Playstyle Centroids per Team](results/figures/analysis_b_playstyle/per90_mins/fig_playstyle_centroids_and_variance.png)

![Plot_2: Playstyle points per Match](results/figures/analysis_b_playstyle/per90_mins/fig_pca_clusters.png)

![Plot_3: Kairat team centroid and top players on the same PCA](results/figures/analysis_b_playstyle/per90_mins/fig_kairat_players_on_team_pca.png)

**3.1 The Dominance Axis (PC1 - 81.5% Variance)** PC1 serves as a clear "Dominance Axis." Elite CL teams anchor the far right, characterized by high progression and advanced action start points. Kairat’s team centroid (Plot 2) sits distinctly to the left of these elite teams. This quantitatively confirms that Kairat does not compete for territorial dominance against top-tier opposition, instead operating as a reactive, low-block unit.

**3.2 Tactical Fluidity (Plot 1 Variance)** Despite the left-leaning centroid, Kairat’s individual match points (Plot 1) scatter across both the blue and orange clusters. This indicates a highly context-dependent playstyle. Kairat acts as a tactical chameleon: they adapt their structural depth and pressing intensity drastically depending on the specific opponent, rather than enforcing a rigid, universal game plan. An alternative explanation would be that Kairat are used to playing a more dominant and aggressive playstyle as the dominant club in the Kazakh league, but are often forced to play defensively and on the counter against strong European opposition.

**3.3 Players vs team centroid (Plot 3)** Plot 3 places Kairat’s season team centroid alongside the top players by minutes in the **same** PCA as the clustering analysis, after scaling additive player per-90 features to team-equivalent magnitudes (see *Projecting players onto the same PCA* above). The plot is meant to show how individual profiles sit relative to the team’s position in style space—not to relabel players as “good” or “bad” from raw coordinates alone.

### Implications for Individual Player Analyses
Evaluating Kairat players using benchmarks set by right-side PC1 (dominant) teams leads to severe misinterpretation of player quality. The same goes for statistics counting absolute numbers, including total passes, total shots, and total goals, since Kairat simply does not get many chances on the ball. 

Because Kairat is forced into lower blocks, their players will naturally accumulate high volumes in `clearances_per90`, `interceptions_per90`, and `tackles_per90`. In individual analysis, these stats must be stripped of their "defensive value" bias. A high clearance rate for a Kairat center-back may be a symptom of systemic pressure (low `mean_start_x`), not necessarily an indicator of elite individual defending.

### Identifying High-Value Players
We can however use this framework to identify high-value player archetypes. We see in particular that the players named in Analysis 3, Dastan Satpaev, Valeriy Gromyko, and Aleksandr Martynovich exhibit significant deviations from the Kairat team cluster. Satpaev and Gromyko trend downwards (Gromyko more to down-left) in the direction of dominant, world-class teams such as Manchester City and Real Madrid, which corroborates with the findings of Analysis 3, where we found Satpaev to be the main attacking threat of the team and Gromyko the main progression and delivery outlet.
For Martynovich, Analysis 3 describes him as the main stabilizer of the defense and the first-pass defender. This also corroborates nicely with Plot 3, where we see Matrynovich far to the right and slightly above the Kairat centroid, which suggests that he is instrumental towards passing and ball-dominance, while being a defensive anchor.
From this schema, we also see a few surprises, which are worth looking into for the full report, including Ofri Arad and  Alexander Shirobokov. Arad (DM) trends even further in the direction of dominant teams than Gromyko, suggesting that he is instrumental to ball progression for Kairat. Shirobokov who is far above and slightly to the right of the Kairat centroid, suggesting that he could be a tough, tackling defender who is also above average on the ball compared to other Kairat defenders. He seems to form a solid center-back pariring together with Martynovich.

### Normalizing Match Context
Because Kairat shifts between clusters (Plot 1), an individual player’s per-90 stats will suffer from extreme variance. A midfielder's `pressures_per90` will spike in one match and plummet in the next. Individual player grades cannot be calculated as simple season averages; they must be weighted by the tactical context of each specific match (i.e., evaluating a player's pressing output _only_ in matches where Kairat's vector aligned with the high-press cluster).

### How to gameplan against Kairat
This strongly depends on the strengths/weaknesses and playstyle of our own team. If our team is a strong club with massive advantages in player quality, Kairat will be forced to play very defensively and wait for opportunities on the counter. However, this does not mean that Kairat are only a counter-attacking team, if given the opportunity by weaker opposition, they are also able to play a more ball-dominant, attacking style. We can use the above framework to isolate the most impactful players for Kairat and focus defensive or pressing attention on those players to take them out of the game.