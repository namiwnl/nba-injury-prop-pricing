# Do sportsbooks misprice NBA player props when a star is questionable?

A pregame NBA player-prop study built on 2023-24 and 2024-25. The 2025-26 season is held out for a single locked test (see `HOLDOUT_PLAN.md`).

**Short answer: mostly no.** Teammate props were priced correctly when a star sat, both at 1 PM and at the close. A simple minutes × per-minute-rate pricing model is far worse than the market on its own. It does add a small amount of information to 1 PM lines, in both seasons, but it doesn't add anything at the close and doesn't show closing line value.

## Question
When a star is listed Questionable, do books (a) adjust teammates' points, rebounds and assists props enough, and (b) price them well before the news is final?

## Steps and results
| Step | What | Result |
|---|---|---|
| 1 | Box scores: how teammates' minutes and stats change when a star sits | Real changes (+3.4 min, +1.9 pts for the average teammate), stable within a season. Who gets the boost is only weakly predictable from one season to the next. [step1/step1_summary.md](step1/step1_summary.md) |
| 2 | Official NBA injury reports at 1 PM ET, so every test uses only what was public at the time | Stars listed Questionable at 1 PM sat about a third of the time. |
| 3 | 374 Questionable-star games with 1 PM and closing lines (The Odds API), margin removed, opposing players as a control group | **No edge.** At the close, teammates were priced like the control (-1.4 vs -1.4 pts). At 1 PM, the teammate over hit 50.1%. An earlier 24-game sample looked like an edge (61%) and turned out to be noise. [step3/step3b_results.md](step3/step3b_results.md) |
| 4 | A simple pricing model (projected minutes × shrunk per-minute rates → negative binomial) | Much worse than the market alone. Adds a small, repeatable signal to 1 PM lines (logistic weight 0.27, SE 0.08, in both seasons). None at the close, and no CLV. [step4/step4_results.md](step4/step4_results.md) |
| 5 | Logged search: 90 betting rules on all 170k quotes (line shopping, stale books, unders, line size, juice, own injury status, back-to-backs, model edges), with a false discovery rate correction | One weak survivor (the step 4 model at 10+ point disagreements, 1 PM: +4.5% ROI, negative CLV where measurable). Everything else is at or below the vig (props carry 5% to 8% overround). [step5/OVERNIGHT_RUNDOWN.md](step5/OVERNIGHT_RUNDOWN.md) |

## Method choices
- **No hindsight.** Bettable tests use the 1 PM price on every Questionable game, including ones where the star played.
- **Margin removed** per book before comparing with results. The median line is taken across books.
- **Control group:** opposing players in the same games, from the same books.
- **Clustered standard errors by game,** because props in the same game are not independent.
- **Locked holdout:** 2025-26 is tested once, on hypotheses written down in advance.

## Reproduce
```bash
pip install -r requirements.txt          # Java is also needed for nbainjuries
python step1/download_box_scores.py
python step1/teammate_changes.py
python step2/download_injury_reports.py
python step3/pick_games.py
# paid: put your key in step3/odds_api_key.txt (never committed)
python step3/pull_oddsapi.py
python step3/check_prices_oddsapi.py
python step4/pricing_model.py
python step5/build_table.py
python step5/explore.py
```
Sources: ESPN box scores via [sportsdataverse](https://github.com/sportsdataverse), official injury report PDFs via [nbainjuries](https://pypi.org/project/nbainjuries/), and prop odds from [The Odds API](https://the-odds-api.com). A first 24-game look used [DunkAPI](https://dunkapi.com) (`step3/pull_props.py`, `step3/check_prices.py`). Odds data is not included in this repository.
