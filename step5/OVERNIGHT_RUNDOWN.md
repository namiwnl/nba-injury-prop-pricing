# Overnight rundown: searching the data we already own for anything the books miss

Written December 21, 2026. Rules followed: no money spent, no new downloads, no API calls, and 2025-26 not touched. Everything below uses the box scores, injury reports and odds already in the folder.

## Bottom line
**I ran 90 betting rules and logged every one. Only one survived a correction for multiple testing, and it is weak.**

The survivor is the step 4 pricing model at 1 PM when it disagrees with the market by 10 points or more: about +4.5% ROI at the best available price, positive in both seasons. But its closing line value is negative where it can be measured, and it disappears in the games where the star sat. **Treat it as a candidate for the 2025-26 test, not as an edge.**

Everything else, including line shopping, chasing books that moved, unders, longshots, back-to-backs, players' own injury status and returns from absence, lost money or was indistinguishable from luck. The biggest single reason is the size of the margin on props.

## What the data is
- **170,485 price quotes:** 13 US books, points, rebounds and assists, from the 374 games bought earlier (one of a team's two stars was Questionable or Doubtful at 1 PM).
- **Two snapshots:**
  - 1 PM ET: all 374 games, about 9,200 props.
  - 5 minutes before tip: the 242 games where the star sat, about 10,500 props.
- **Each quote is joined to:** the result; whether the player was a teammate or opponent of the star; the player's own 1 PM and 5:30 PM injury status; games he missed just before; back-to-backs; and the step 4 model's projection.
- **Limit:** every game here has a Questionable star, so this is not a random sample of NBA games.

## How every test was scored
1. **A rule is something you could do before tip-off,** using only what was known at that snapshot. For example: "at 1 PM, bet the under on every player who is himself Questionable."
2. **One bet per prop:** the rule picks a side and the book paying the most for it, at that book's real price.
3. **Score:** profit per $1 (ROI) at that real price, hit rate vs break-even, and standard errors clustered by game, because props in one game move together.
4. **CLV:** for 1 PM bets, the closing margin-free chance of our side minus the break-even of the price we got. This is only available for games where the star sat, since those are the only games with closing lines.
5. **Multiple testing:** Benjamini-Hochberg false discovery rate across all 90 tests. A survivor needs q < 0.10, a positive ROI, and the same sign in both seasons.

The full log of all 90 tests is in `output/test_log.csv`, sorted output is in `output/explore_results.txt`, and the code is in `build_table.py` and `explore.py`.

## Results by idea

| # | Idea (plan's question it tests) | Best ROI version | Verdict |
|---|---|---|---|
| F1 | Bet every over or every under (is there a blanket bias?) | Unders at close: -1.6% | Loses. Overs at close: -6.0%. |
| F2 | Line shopping: a book's price beats the other books' fair price | EV > 6% at 1 PM: +22% on only 56 bets (SE 14%) | Noise. The broader versions lose (EV > 0%: -0.5% at 1 PM, -2.7% at close). |
| F3 | Stale quotes ("some books update later") | — | Books barely go stale: the median quote was updated 15 to 55 seconds before the snapshot. Nothing found. |
| F4 | Off-market lines: over a book's low line, under its high line | -4.7% | Clear loser. Those lines are priced with extra juice. |
| F5 | Line size: bench props (low lines) vs star props | Star points ≥ 25, under, at close: +9.7% (SE 6.6) | Noise. Doesn't hold in both seasons. Low rebound/assist lines are heavily juiced (-12% under). |
| F6 | Favourite/longshot bias | Favourite at close: -0.5% | Loses. Longshots: -12%. |
| F7 | Player is himself Questionable/Probable at 1 PM | Under on Questionable players: +5.1% (SE 5.2) | Not significant. Overs on these players lose badly (-14%), so books may not discount them enough, but the under doesn't beat the vig reliably. |
| F8 | Back from 3+ missed games | ±1% | Nothing, with a small sample (27 to 53 games). |
| F9 | Second night of a back-to-back | Under at close: +1.8% | Nothing. Overs lose (-9%). |
| F10 | Teammates/opponents of the Questionable star (steps 1 to 3) | Teammate over at 1 PM: -2.5% | Loses, confirming step 3b. |
| F11 | Step 4 pricing model disagrees with market | **≥ 10 pts at 1 PM: +4.5% (SE 1.9); 2023-24 +4.9%, 2024-25 +4.2%** | **The only survivor (q = 0.066).** Caveats below. |
| F12 | Follow a book that moved 3+ pts away from the others | William Hill at close: +7.8%, but +18% then -5% by season | Noise. "Any book moved" loses (-2.7%). |
| F13 | Step 4 model blended with market, fit on 2023-24, bet on 2024-25 only | +4.3% (SE 2.5, p = 0.09) | Same direction as F11, but not significant on its own, and not independent of F11. |

Across all 90 tests, the median ROI was -3%. That's roughly the cost of the margin.

## Why it's so hard: the margin on props
- The average overround (over plus under implied chances, minus 1) is **5% to 8% per book** on these props. FanDuel is lowest at about 5%. William Hill and MyBookie are highest at about 8%.
- At a typical price you need about 52.5% to 53% to break even, even when shopping across 7 or more books.
- **Which books are sharpest** (`output/book_sharpness.csv`): at the close, BetOnline and William Hill were slightly more accurate than the rest of the market. BetRivers, BetMGM and Unibet were slightly worse. At 1 PM, FanDuel was the most accurate. The differences are tiny, about 0.0003 in Brier score.

## The one candidate, examined (F11)
- **What it is:** at 1 PM, bet the side the model prefers whenever model and market disagree by 10+ points, at the best price. 3,050 bets across 368 games.
- **Mostly unders:** 2,506 unders at +4.8% (SE 2.1) and 544 overs at +3.3% (SE 5.0). The model tends to sit below the line, especially for bench players.
- **Where it comes from:** +7.0% in games where the star ended up playing and +0.4% where he sat. By group: opponents +6.3%, teammates +1.7%. By stat: rebounds +10.8%, points +2.3%, assists +2.0%.
- **Warning signs:**
  1. **CLV is negative** (-2.1%) in the only games where we can measure it, the ones where the star sat. That is also where the ROI is about zero. So it's consistent, but we have **no CLV evidence for the games that produce the profit.**
  2. It is the step 4 finding seen again, so it isn't an independent discovery.
  3. At q = 0.066, about 1 in 15 findings like this would be false.
- **Most likely story:** at 1 PM on uncertain-injury days, some lines carry extra cushion that a plain minutes × rate model catches. Books clean it up by tip-off. It could also be luck that happened to repeat across two seasons.
- **Added to `HOLDOUT_PLAN.md` as hypothesis 5,** so it gets exactly one test on 2025-26.

## What this means for you
- **For job applications, this is a strong story.** You set a prediction-market-style question, built it with no hindsight, used a control group, removed the margin, measured CLV, corrected for 90 tests, and reported that the market is efficient. You also have one pre-registered candidate. Sportsbook pricing and trading teams want to see exactly this discipline.
- **For betting:** nothing here justifies real money.

## Next steps (none need spending until January)
1. Put the project on GitHub once your account is linked (staged and ready).
2. In January, run the 2025-26 holdout once on hypotheses 1 to 5. That needs one month of The Odds API at $30.
3. Write the one-page summary and resume bullets from the README and this rundown.
