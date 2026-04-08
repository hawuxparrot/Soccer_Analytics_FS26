## Analysis 3 - Key Players

### Aim of the analysis

The question of this section is the following: which individual players most change what Kairat can do on the pitch, and what does that mean for an opponent preparing for them?

I focus on three players who shape three different parts of Kairat's game:

| Player | Role in this section | Why he is here |
| --- | --- | --- |
| Dastan Satpaev | Main attacking threat | He finished the league phase with 12 shots and 1.66 xG in 454.7 StatsBomb minutes, and SkillCorner still tags him with 12.2 dangerous off-ball runs per 90. |
| Valeriy Gromyko | Main progression and delivery outlet | He combined 71 progressive passes, 38 passes into the box, 9 shot assists, and the highest Kairat totals for off-ball runs and dangerous off-ball runs. |
| Aleksandr Martynovich | Main stabilizer and first-pass defender | He played 128 progressive passes and 28 clearances, and his `obv_total_p90` ranks first among regular league-phase center-backs in the processed comparison set. |

The common theme is clear enough: Kairat's most interesting route is not random. The ball is often stabilized by Martynovich, released toward the left through Gromyko, and finished by Satpaev attacking the box.

### Data, visualizations, and replication

The section uses two raw sources:

- StatsBomb event data from `data/raw/statsbomb/league_phase/*.json`
- SkillCorner dynamic-event and match files from `data/raw/skillcorner/*`

The code for this section is split into four small snippets:

- `$3001` `snippets/3001_build_league_player_table.py` builds the league-wide StatsBomb player table used for role-based benchmarks.
- `$3002` `snippets/3002_build_kairat_dynamic_table.py` aggregates Kairat's SkillCorner off-ball runs, passing options, and on-ball engagements.
- `$3003` `snippets/3003_make_key_player_maps.py` creates the three spatial profile figures in `results/analysis3`.
- `$3004` `snippets/3004_make_key_player_benchmarks.py` exports the benchmark summary and nearest-peer tables in `data/processed/analysis3`.

To reproduce the section:

```bash
python snippets/3001_build_league_player_table.py
python snippets/3002_build_kairat_dynamic_table.py
python snippets/3003_make_key_player_maps.py
python snippets/3004_make_key_player_benchmarks.py
```

Main generated files:

- `data/processed/analysis3/league_player_metrics.csv`
- `data/processed/analysis3/kairat_dynamic_metrics.csv`
- `data/processed/analysis3/key_player_benchmark_summary.csv`
- `data/processed/analysis3/key_player_nearest_peers.csv`
- `results/analysis3/fig_satpaev_profile.png`
- `results/analysis3/fig_gromyko_profile.png`
- `results/analysis3/fig_martynovich_profile.png`

### Player Case Study 1: Dastan Satpaev

![](results/analysis3/fig_satpaev_profile.png)

The two panels tell the same story from different angles. The StatsBomb shot map shows that Satpaev is not living on low-value wing shots. Most of his attempts come from central or near-central positions inside the box, with one especially large chance close to goal. The SkillCorner panel explains how he gets there: many of his dangerous runs start from the left or left half-space and finish in the central lane or at the far post.

That provider split matters. StatsBomb records him mainly as a left winger, while SkillCorner often sees him as a center forward during dynamic events. That is exactly the kind of detail that gets lost if one only reads the lineup sheet. In this sample, Satpaev behaves less like a touchline winger and more like an inside-forward who keeps attacking the gap between full-back and center-back.

The league benchmark is solid, even if it is not spectacular. Among 93 regular attacking peers in the processed comparison sample, he sits around the middle for shot volume, but above that for xG and shot-assist rate. His nearest profiles in the league table are Harvey Barnes, Vangelis Pavlidis, Luis Diaz, and Pedro Goncalves. That is useful because it tells us what kind of player he resembles: not a ball-dominant creator, but a direct runner who becomes dangerous once the move reaches the box.

For an opponent, the message is straightforward. The danger is not only the final shot. The real problem is losing track of him when the ball is moved wide and then recycled back inside. If the weak-side defender stays too narrow too early, Satpaev has a clean far-post lane. If the center-back jumps out too late, he arrives on the blind side.

### Player Case Study 2: Valeriy Gromyko

![](results/analysis3/fig_gromyko_profile.png)

Gromyko is the player who gives Kairat a route into the attacking half even when they do not control the match for long stretches. The touch map is spread across the whole left side, but the hottest zones are not glued to the line. He keeps showing up in the left half-space and the middle third, which already hints that his role is not just to hug the wing and wait.

The pass map makes that more concrete. He does not only move the ball forward; he turns progression into delivery. Across the league-phase sample he logged 71 progressive passes, 38 passes into the box, and 9 shot assists. In the SkillCorner table he also leads Kairat in off-ball runs, dangerous off-ball runs, and received passing options per 90. In other words, he is both an outlet and a next-action player. Kairat can use him to escape pressure and to create the final action from the same flank.

This is where the external benchmark helps. Among regular wide players in the processed league table, Gromyko sits in the 93rd percentile for progressive passes per 90. He is not elite in raw xG or OBV, so the profile is not that of a superstar dribbler or finisher. It is closer to a progression winger who carries the attack from phase one into phase two. The nearest profiles from the role-based comparison are Oscar Gloukh, Pedro Goncalves, Mislav Orsic, and Daniel Podence.

That changes how I would defend Kairat. Gromyko is the player I would least like to see receiving freely on the turn in the left half-space. If he gets time there, Kairat gain both territory and the next pass into the box. Pressing him wide is not enough. The better approach is to deny the first forward pass into him, or force his first touch back toward his own full-back.

### Player Case Study 3: Aleksandr Martynovich

![](results/analysis3/fig_martynovich_profile.png)

Martynovich is the least flashy player in this section, but he may be the most important one structurally. The progressive-pass panel shows how often Kairat trust him to break the first line from deep. The defensive-action panel shows the other half of the job: he is not just circulating the ball, he is also cleaning up in and around Kairat's own box.

In the processed league table, Martynovich ranks first among regular center-backs for `obv_total_p90`. He is also in the top ten to eleven percent for progressive passes and clearances, and above the 80th percentile for pressures. That is a rare mix. Usually the defender with the heavy clearance load is not also the calmest value-adding passer. Kairat get both from him.

The SkillCorner numbers support the same interpretation. He receives 42.6 passing options per 90 and records 3.53 stop-possession-danger actions per 90. That fits what the maps show: he is both a safe reset point and a player who can shut down the next action once Kairat are forced back.

So the tactical reading is not complicated. If an opponent wants to disconnect Kairat, Martynovich is the first hinge to attack. Letting him step out with time gives Kairat a clean first pass into midfield or into the left side. If he is forced square or long, the whole move becomes less controlled. That is probably the best place to start any Kairat pressing plan.

### Comparison to suitable benchmarks

The benchmark sample comes from `data/processed/analysis3/key_player_benchmark_summary.csv` and `data/processed/analysis3/key_player_nearest_peers.csv`, both created by `$3004`.

| Player | Peer group | Strongest benchmark signal | Nearby external profiles |
| --- | --- | --- | --- |
| Dastan Satpaev | LW / RW / CF, at least 300 minutes | 57th percentile for xG per 90 and 60th percentile for shot assists per 90 | Harvey Barnes, Vangelis Pavlidis, Luis Diaz, Pedro Goncalves |
| Valeriy Gromyko | LW / RW, at least 300 minutes | 93rd percentile for progressive passes per 90 | Oscar Gloukh, Pedro Goncalves, Mislav Orsic, Daniel Podence |
| Aleksandr Martynovich | LCB / RCB, at least 300 minutes | 1st in the peer set for `obv_total_p90` | Josko Gvardiol, Alessandro Bastoni |

I do not want to overstate this table. It is not saying that these Kairat players are as good as the biggest names in the competition. It says that their event profiles point in similar directions. For opposition work, that is enough. It tells us what type of problem they pose.

### Integrated interpretation: player dependencies

The three case studies fit together much better than they first appear.

Kairat's most dangerous left-sided pattern in this sample looks like this:

1. Martynovich wins the ball or settles the first pass.
2. Gromyko becomes the release valve on the left.
3. Satpaev attacks the box from the blind side once the move gets close enough.

That is why I would not describe Kairat as a team with one isolated star. Their dependence is more relational than that. Satpaev is the clearest finisher, but he depends on service and on timing. Gromyko is the best route into the final third, but his value drops if the first pass into him is blocked. Martynovich is the quiet enabler underneath both.

If I had to pick the player whose absence would change the structure most, I would choose Martynovich. Kairat can replace shot volume more easily than they can replace a center-back who both survives pressure and moves the ball forward. If I had to pick the player who would change the scoreline fastest in one moment, I would choose Satpaev. If I had to pick the player who ties the chain together during normal play, I would choose Gromyko.

### Practical recommendations for the coaching staff

- Treat Satpaev as an inside-forward, not as a harmless touchline winger. The main risk is the far-post or blind-side run after the first wide progression.
- Use the press to block Martynovich's forward lane rather than only chasing the receiver. If his first pass is slowed down, Kairat's whole attack becomes less clean.
- Be aggressive on Gromyko's first receiving touch in the left half-space. He is the best route from buildup into delivery.
- Keep the weak-side full-back switched on when Kairat attack from the opposite side. Satpaev's run pattern punishes late scanning.
- If Kairat are forced into longer, earlier balls instead of the Martynovich-to-Gromyko route, the attack becomes much easier to read.
