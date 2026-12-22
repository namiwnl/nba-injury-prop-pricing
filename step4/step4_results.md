# Step 4: A simple prop pricing model vs the market

December 21, 2026. Built on 2023-24 box scores, scored on 2023-24 and 2024-25 prop lines. The 2025-26 season is still untouched.

## The model (about 100 lines, `pricing_model.py`)
1. **Projected minutes:** a weighted average of recent minutes. Weights halve every 8 games.
2. **Per-minute rates** for points, rebounds and assists, weighted the same way and pulled toward the league average for the player's position. The pull is worth 150 minutes of league-average play, so bench players move a lot and regulars barely move.
3. **Expected stat** = minutes × rate.
4. **Distribution:** negative binomial, with the spread for each stat fitted on 2023-24. P(over 22.5) = P(23 or more).

The settings (8 games, 150 minutes) were chosen once, before looking at any lines, and never tuned.

## Results
Props come from the 374 Questionable-star games bought in step 3: about 5,000 props per season at each snapshot.

| | 1 PM 2024-25 | 1 PM 2023-24 | Close 2024-25 | Close 2023-24 |
|---|---|---|---|---|
| Brier, model / market (lower is better) | .2537 / .2474 | .2540 / .2485 | .2646 / .2450 | .2677 / .2467 |
| Model weight next to market (logistic, SE) | 0.26 (0.08) | 0.27 (0.08) | -0.05 (0.04) | 0.08 (0.04) |
| Model 5+ pts above market: over won vs implied | 54.2% vs 48.7% | 52.8% vs 48.6% | 49.2% vs 49.3% | 48.1% vs 49.3% |

1. **On its own, the market is much better than the model.** The model is overconfident: when it says 29%, the over actually hits about 44%. Its projection is barely better than a plain season average (points MAE 4.71 vs 4.74). The books know things it doesn't, such as matchups, lineup news and rest.
2. **At 1 PM, the model adds a little information on top of the market, and this repeats in both seasons.** The model's weight is about 0.27, roughly 3 standard errors from zero each season. Where the model was 5+ points higher than the market, overs beat their price by +5.5 (SE 2.1) and +4.2 (SE 2.3) points.
3. **At the close, that information is gone.** The market absorbs it before tip-off.
4. **But it doesn't show up as CLV.** Lines the model liked at 1 PM did not move toward the model by the close any more than other lines did. That's a reason for caution, because a real early-line edge usually shows up as CLV.

## How to read it
- **Most likely story:** early lines on days with injury uncertainty are a bit loose, and a basic minutes-times-rate model catches part of that. Books tighten the lines by tip-off.
- **It's modest.** The sample is only Questionable-star games, so it isn't every game. The props in the same game are correlated, which the standard errors account for. The gap is about 2 standard errors per season.
- **The missing CLV signal** is a real reason to doubt that it's bettable.

## Locked for 2025-26
The tests to run once on 2025-26 are written in `HOLDOUT_PLAN.md`.
