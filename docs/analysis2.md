## Introduction
To understand the roles and characteristics of FC Kairat's players, it is necessary to view them in their proper context as an underdog team in the Champions League (CL). The objective of the following analysis is to map FC Kairat's tactical identity against CL-level opponents and determine how the team style affects the methodology for evaluating individual players on the team. 

We utilized Principal Component Analysis (PCA) on a 14-feature vector to compare the playstyle of FC Kairat to other teams. From the insights gained from this analysis, we argue that raw per-90 statistics may not be enough for player evaluation without first considering the constraints of Kairat's general weakness compared to world-class clubs such as Manchester City and Real Madrid. 

## Methodology
The analysis utilizes 14 per-90 metrics, which can be logically grouped into two distinct tactical profiles:

- **Proactive/Dominance Metrics:** `pass_attempts`, `progressive_passes`, `pressures_att_half`, `touches_in_box`, `mean_start_x` (indicating high territorial control).
- **Reactive/Defensive Metrics:** `clearances`, `interceptions`, `tackles`, low `mean_start_x` (indicating a deep defensive block).

PCA was applied to these vectors across multiple CL matches. Plot 1 maps individual match variance, while Plot 2 maps team centroids (season averages).

## Results

![Plot_1: Playstyle Centroids per Team](results/figures/analysis_b_playstyle/per90_mins/fig_playstyle_centroids_and_variance.png)

![Plot_2: Playstyle points per Match](results/figures/analysis_b_playstyle/per90_mins/fig_pca_clusters.png)

**3.1 The Dominance Axis (PC1 - 81.5% Variance)** PC1 serves as a clear "Dominance Axis." Elite CL teams anchor the far right, characterized by high progression and advanced action start points. Kairat’s team centroid (Plot 2) sits distinctly to the left of these elite teams. This quantitatively confirms that Kairat does not compete for territorial dominance against top-tier opposition, instead operating as a reactive, low-block unit.

**3.2 Tactical Fluidity (Plot 1 Variance)** Despite the left-leaning centroid, Kairat’s individual match points (Plot 1) scatter across both the blue and orange clusters. This indicates a highly context-dependent playstyle. Kairat acts as a tactical chameleon: they adapt their structural depth and pressing intensity drastically depending on the specific opponent, rather than enforcing a rigid, universal game plan. An alternative explanation would be that Kairat are used to playing a more dominant and aggressive playstyle as the dominant club in the Kazakh league, but are often forced to play defensively and on the counter against strong European opposition.

## Implications for Individual Player Analyses
Evaluating Kairat players using benchmarks set by right-side PC1 (dominant) teams leads to severe misinterpretation of player quality. The same goes for statistics counting absolute numbers, including total passes, total shots, and total goals, since Kairat simply does not get many chances on the ball. 

Because Kairat is forced into lower blocks, their players will naturally accumulate high volumes in `clearances_per90`, `interceptions_per90`, and `tackles_per90`. In individual analysis, these stats must be stripped of their "defensive value" bias. A high clearance rate for a Kairat center-back may be a symptom of systemic pressure (low `mean_start_x`), not necessarily an indicator of elite individual defending.

## Identifying High-Value Players
We can however use this framework to identify high-value player archetypes. Because Kairat’s `mean_start_x` is low, the most valuable offensive asset is a player who can generate high `progressive_passes` or `progressive_carries` from deep, congested areas. An individual's ability to bypass the opponent's initial press is worth more than a forward's finishing stats in this system.
With lower overall `pass_attempts_per90`, Kairat relies on sudden shifts in play. Individual analysis should heavily weight players who show high efficiency in `final_third_entries` relative to their low touch volume

## Normalizing Match Context
Because Kairat shifts between clusters (Plot 1), an individual player’s per-90 stats will suffer from extreme variance. A midfielder's `pressures_per90` will spike in one match and plummet in the next. Individual player grades cannot be calculated as simple season averages; they must be weighted by the tactical context of each specific match (i.e., evaluating a player's pressing output _only_ in matches where Kairat's vector aligned with the high-press cluster).

## How to gameplan against Kairat
This strongly depends on the strengths/weaknesses and playstyle of our own team. If our team is a strong club with massive advantages in player quality, Kairat will be forced to play very defensively and wait for opportunities on the counter. However, this does not mean that Kairat are only a counter-attacking team, if given the opportunity by weaker opposition, they are also able to play a more ball-dominant, attacking style. We can use the above framework to isolate the most impactful players for Kairat and focus defensive or pressing attention on those players to take them out of the game.