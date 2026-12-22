# Step 1: Do teammates' stats really change when a star sits?

Draft, December 21, 2026. Data: 2023-24 and 2024-25 NBA regular-season box scores (ESPN, via the free sportsdataverse files). The 2025-26 season has not been downloaded or looked at.

## What I did
- **Stars:** each team's top two players by total minutes, among its top three in shots per game (field goal tries plus free-throw trips), with at least 20 games. That gives 120 star-team-seasons.
- **Star out:** a team game, while the star was on that team, where he logged no minutes and the team's other star played. Games where both stars sat are left out, so each absence is measured on its own. 1,094 such games.
- **Comparison:** for each teammate, average minutes, points, rebounds and assists in "star out" games minus "both stars in" games, using only games the teammate played (a prop on a player who does not play is voided). A pair is reported with at least 5 out games and 10 in games: 746 pairs, with a median of only 8 out games each.

## What I found
1. **The missing production is mostly absorbed.** Teammates who played picked up all of the star's minutes and rebounds, but only about 80% of his points and assists. The team scores less, as you would expect.
2. **The average teammate gains about +3.4 minutes, +1.9 points, +0.6 rebounds and +0.4 assists.**
3. **The changes are not just noise.** With luck alone, about 5% of pairs would show a "significant" change (|t| > 2). Here it is 34% for minutes, 24% for points and 17% for rebounds and assists. Splitting each pair's games into two halves, the halves agree (correlation +0.65 for minutes, about +0.3 to +0.4 for the counting stats).
4. **Who gets the boost is only weakly predictable from one season to the next.** For the 79 star-teammate pairs that appear in both seasons, the correlation of their changes is only +0.1 to +0.25. A simple rule learned on 2023-24 (star's average, teammate's average, same position, starter or bench) beats "no change" in 2024-25 easily, but barely beats "everyone gets the average boost" (R² +0.02 to +0.11).

## Go or no-go
**Go, with caveats.** The changes are real and stable within a season, which is what this step tests. But this does not show an edge: a book that applies the average boost already captures most of what a simple rule does. If there is an edge, it is most likely in *which* teammate gets the boost (this season's specific patterns, bench players), and in rebounds and assists, which is what Step 3 must check against real prices.

## Weaknesses (could be luck or bias)
- Small samples: a median of 8 "out" games per pair, so single-pair numbers are noisy.
- No injury reports yet, so rest days, long injuries and short absences are mixed together, and other teammates' absences in the same games are not controlled for.
- Changes in role over a season (trades, rookies earning minutes) can look like a star effect.
- Nothing here says the books misprice anything.
