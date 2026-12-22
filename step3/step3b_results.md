# Step 3b: Are teammate props mispriced when a star is questionable? (The Odds API sample)

December 21, 2026. 2023-24 and 2024-25 regular seasons. The 2025-26 season is still untouched.

## Short answer
**No clear edge.** Across 374 games, the books priced teammates' points, rebounds and assists about right, both at 1 PM and at the close. The promising result from the 24-game free sample (teammates' overs hitting 61%) did not hold up. It was luck.

## Data
- **Games:** every game where one of a team's two stars was listed Questionable or Doubtful on the ~1 PM ET official injury report (from step 2).
- **Lines:** US books via The Odds API (about 7 per game), margin removed per book, then the median line per player and stat.
  - **1 PM snapshot:** 374 games, a random sample that includes games where the star ended up playing. This is the price you could actually have bet.
  - **Closing snapshot (5 minutes before tip):** all 242 games where the star sat.
- **Control group:** the opposing team's players in the same games.
- **Uncertainty:** standard errors are clustered by game, because props in the same game move together.

## Results
Gap = how often the over hit minus the margin-free price. Positive means overs were underpriced.

| Test | Teammates | Opponents (control) |
|---|---|---|
| A. Close, star sat (about 5,400 props each) | -1.4 pts (SE 0.7) | -1.4 pts (SE 0.7) |
| B. 1 PM, all Questionable games (bettable) | +0.6 pts (SE 1.0) | -0.3 pts (SE 0.7) |

- **The close is efficient.** Once the news was out, teammates were priced exactly like the control group. Both groups' overs hit slightly less than priced, which fits the usual small lean toward overs in prop markets.
- **The 1 PM price is right on average.** Teammates' overs hit 50.1%, below the 52.4% needed to break even at -110.
  - With hindsight, overs did better when the star sat (+3.9) and worse when he played (-1.4). That's what you'd expect if books price a sensible blend of the two cases. You can't bet that split without knowing in advance who sits.
  - Stars listed Questionable at 1 PM sat about 38% of the time in this sample.
- **Line movement:** when the star sat, teammates' lines rose an average of +0.33 between 1 PM and the close (29% moved up, 8% moved down). Books do react to the news. On the same line, the fair chance of the over rose by 1.0 point.

## The one weak lead: assists at 1 PM
- Teammates' assist overs at 1 PM: +3.4 pts (SE 1.4, 1,190 props), positive whether the star sat or played.
- But opponents' assist overs were also +1.5 at 1 PM. The part specific to teammates (about +2 pts) is not statistically clear.
- I looked at many subgroups, so one standing out at about 2.4 SE is what chance alone would often produce.
- **Treat it as a hypothesis, not a finding.** The honest way to test it is to write it down now ("teammate assist overs at 1 PM when a star is Questionable") and check it once on 2025-26.

## What this means for the project
The main idea, that books under-adjust teammates when a star sits, is **not supported**. Your plan said this was a valid result, and it is a good one to report. It shows the method (injury-report timing, margin removal, a control group, clustered errors, no hindsight) and the discipline to report a no-edge result.

## Limits
- Two seasons, US books only, three stats.
- 7% of lines couldn't be matched to box scores (players who didn't play, or name mismatches).
- Results show whether prices were accurate, not whether those limits could actually have been bet.
- About 18,900 of your 20,000 credits were used.
