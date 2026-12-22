# Step 3, first look: were teammate props priced right when a star sat?

December 21, 2026. Free DunkAPI tier: 24 games from 2024-25 (480 credits). The 2025-26 season is still untouched.

## Setup
- Games: the star was listed Questionable or Doubtful on the ~1 PM ET official injury report, then sat, and the team's other star played. 24 games were picked at random (fixed seed), with at most two per team.
- Lines: closing pregame lines from 7 books (median capture about 9 minutes before tip, so after the news was out). Margin removed per book. One line per player and stat (the median across books).
- Control group: the opposing team's players in the same games, from the same books.

## Result
| Group | Props | Fair chance of over | Over actually hit | Gap (SE, clustered by game) |
|---|---|---|---|---|
| Teammates of the absent star | 140 | 49.3% | 60.7% | +11.4 pts (5.2) |
| Opponents (control) | 163 | 49.1% | 52.8% | +3.7 pts (3.4) |

- By stat for teammates: points +14.8, assists +13.2, rebounds +6.2 (each with an SE of 6 to 10 points).
- Lines moved up only part of the way. On average, a teammate's points line was 1.1 above his usual median, but he actually scored 2.5 above it. For assists it was +0.3 vs +0.9, and for rebounds +0.3 vs +0.9. But opponents show a similar pattern for points (+0.8 vs +1.8), so this comparison is weak evidence.

## How much to trust it
- **Suggestive, not proven.** The teammate gap is about 2 standard errors. The gap between teammates and the control is +7.7 points, which is only about 1.5 standard errors. With 24 games, luck could explain it.
- Opponents' overs also hit a bit more than priced (especially points), so part of the teammate gap may just be this sample running hot.
- The archive has one capture per game for this season, so this checks accuracy at the close, not CLV.
- Several subgroups were looked at. Read the overall teammate number, not the best-looking stat.

## What would settle it
Around 300 or more star-out games, plus normal games for the same teammates as a baseline. That's beyond the free tier.
