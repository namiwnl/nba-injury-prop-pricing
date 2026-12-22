# 2025-26 holdout plan (written December 21, 2026, before looking at any 2025-26 data)

Nothing from the 2025-26 season has been downloaded or looked at. When this test runs, it runs **once**, with the code exactly as it is on this date. The result is reported whether it is good or bad.

## Data to collect for 2025-26
- Box scores (`step1/download_box_scores.py` with 2026 added).
- Official injury reports at 1 PM ET (`step2/download_injury_reports.py`).
- The Odds API 1 PM and closing lines for points, rebounds and assists, for games where one of a team's two stars was Questionable or Doubtful at 1 PM. Same selection code, as many games as the budget allows.

## Hypotheses (exactly these, nothing added afterward)
1. **Teammate assists at 1 PM.** For teammates of a Questionable/Doubtful star, the over hit rate minus the margin-free 1 PM price is greater than 0. (2023-25 result: +3.4 pts, SE 1.4.)
2. **Pricing model at 1 PM.** In a logistic regression of over on logit(market) + logit(model), the model's coefficient is greater than 0. (2023-25: 0.26 and 0.27, SE 0.08.)
3. **Pricing model disagreements at 1 PM.** Where the model is 5+ points above the market, the over beats its margin-free price. (2023-25: +5.5 and +4.2.)
4. **Pricing model CLV.** For hypothesis 3's props, the close moves toward the model. (2023-25: not seen.)
5. **Pricing model, big disagreements, at the best price (added December 21 after the logged 90-test search in step 5).** At 1 PM, betting the model's side whenever model and market disagree by 10 or more points, at the best available price, has ROI greater than 0. (2023-24: +4.9%, 2024-25: +4.2%, SE 1.9 combined. False discovery rate q = 0.066.)

**Pass** means a one-sided p < 0.05, with standard errors clustered by game. Hypotheses 1, 2, 3 and 5 are tested together, so with a Bonferroni correction each needs p < 0.0125.
