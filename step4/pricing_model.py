"""
Step 4: a simple player prop pricing model, built the way a book's first pass
might be, and checked against real market prices.

The model, in plain language
----------------------------
For each player before each game (using ONLY earlier games):
1. Projected minutes = a weighted average of his recent minutes. Recent games
   count more (weights halve every HALFLIFE games).
2. Per-minute rates for points, rebounds and assists, weighted the same way,
   then pulled toward the league average for his position. A player with few
   minutes gets pulled a lot; a regular barely moves. (This "shrinkage" stops
   a hot week from a bench player looking like a new star.)
3. Expected stat = projected minutes x per-minute rate.
4. Turn the expected value into a full distribution with a negative binomial,
   which is like a Poisson but allows more spread (needed because minutes and
   shooting nights vary). The extra spread for each stat is fitted on 2023-24.
5. P(over a line of 22.5) = P(stat >= 23) from that distribution.

How we judge it (2024-25 only, out of sample)
---------------------------------------------
* Accuracy of the projection itself across all player-games.
* Calibration against real lines: when the model says 60% over, does the
  over hit about 60%?
* Versus the market: Brier score (lower is better) for the model and the
  margin-free market price on the same props, and whether the model adds
  anything the market missed (a logistic regression with both).
* Where model and market disagree by 5+ points, who was right?

2025-26 is not used anywhere.

Run:  python pricing_model.py   (after step 1 and step 3 data exist)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as st
import statsmodels.api as sm

HERE = Path(__file__).parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step1"))
sys.path.insert(0, str(ROOT / "step3"))
import teammate_changes as tc            # noqa: E402
import check_prices_oddsapi as cp        # noqa: E402

STATS = ["points", "rebounds", "assists"]
HALFLIFE = 8          # games; how fast old games fade
PRIOR_MIN = 150       # minutes of "league average" mixed into each rate
MIN_PRIOR_GAMES = 5   # need 5 earlier games before we price a player


# ----------------------------------------------------------------------------
# 1-3. Projections
# ----------------------------------------------------------------------------
def ew_prior(s, player):
    """Exponentially weighted AVERAGE of earlier values (this game excluded)."""
    alpha = 1 - 0.5 ** (1 / HALFLIFE)
    return s.groupby(player).transform(
        lambda x: x.shift(1).ewm(alpha=alpha, adjust=False).mean())


def build_projections(df):
    d = df[df.played].sort_values("game_date").copy()
    d["n_prior"] = d.groupby("athlete_id").cumcount()
    d["min_proj"] = ew_prior(d.minutes, d.athlete_id)
    # league per-minute rate by position, from games before this season (or
    # 2023-24 itself for the first season: a small, accepted look-ahead in
    # a single league-wide constant, not in any player's numbers)
    league = (d[d.season == 2024].groupby("pos")[STATS + ["minutes"]].sum())
    for s in STATS:
        league_rate = (league[s] / league.minutes).reindex(d.pos).values
        ew_stat = ew_prior(d[s], d.athlete_id)        # weighted avg of stat
        ew_min = d.min_proj                           # weighted avg of minutes
        # weighted per-minute rate, shrunk toward league: (stat + prior) / (min + prior)
        # "effective minutes" ~ weighted avg minutes x effective number of games
        n_eff = np.minimum(d.n_prior, 2 * HALFLIFE / np.log(2))
        num = ew_stat * n_eff + league_rate * PRIOR_MIN
        den = ew_min * n_eff + PRIOR_MIN
        d[f"{s}_rate"] = num / den
        d[f"{s}_mu"] = d.min_proj * d[f"{s}_rate"]
    return d[d.n_prior >= MIN_PRIOR_GAMES].dropna(subset=["min_proj"])


# ----------------------------------------------------------------------------
# 4. Spread: negative binomial size parameter per stat, fitted on 2023-24
# ----------------------------------------------------------------------------
def nb_logpmf(y, mu, r):
    p = r / (r + mu)
    return st.nbinom.logpmf(y, r, p)


def fit_dispersion(train):
    r_hat = {}
    grid = np.exp(np.linspace(np.log(0.5), np.log(200), 120))
    for s in STATS:
        y, mu = train[s].values, np.maximum(train[f"{s}_mu"].values, 0.05)
        ll = [nb_logpmf(y, mu, r).sum() for r in grid]
        r_hat[s] = grid[int(np.argmax(ll))]
    return r_hat


def p_over(mu, line, r):
    """P(stat > line) for a half-point line, e.g. 22.5 -> P(stat >= 23)."""
    mu = np.maximum(mu, 0.05)
    p = r / (r + mu)
    return st.nbinom.sf(np.floor(line), r, p)


# ----------------------------------------------------------------------------
# Evaluation helpers
# ----------------------------------------------------------------------------
def clustered(x, g):
    x, g = np.asarray(x, float), np.asarray(g)
    m = x.mean()
    s = pd.Series(x - m).groupby(g).sum()
    return m, np.sqrt((s ** 2).sum()) / len(x)


def logit(p):
    p = np.clip(p, 0.01, 0.99)
    return np.log(p / (1 - p))


def main():
    out = []
    p = out.append
    df = tc.load_box_scores()
    d = build_projections(df)
    train, test = d[d.season == 2024], d[d.season == 2025]
    r = fit_dispersion(train)

    p("STEP 4: PRICING MODEL (fit on 2023-24, tested on 2024-25)\n")
    p("Spread (negative binomial size; bigger = closer to Poisson): "
      + ", ".join(f"{s} {r[s]:.1f}" for s in STATS))
    p("\nA. Projection accuracy, all 2024-25 player-games (mean absolute error)")
    p(f"   {'stat':9s} {'model':>7s} {'season avg so far':>18s}")
    for s in ["minutes"] + STATS:
        col = "min_proj" if s == "minutes" else f"{s}_mu"
        # simple benchmark: player's plain season average before the game
        naive = test.groupby(["athlete_id"])[s].transform(lambda x: x.shift(1).expanding().mean())
        ok = naive.notna()
        p(f"   {s:9s} {np.abs(test[col] - test[s])[ok].mean():7.2f} {np.abs(naive - test[s])[ok].mean():18.2f}")

    # ------------------------------------------------------------------ lines
    lines = cp.load_lines()
    # Lines are scored for both seasons. 2023-24 box scores set the spread
    # parameters, but no 2023-24 LINE was used to build anything, so the
    # 2023-24 line comparison is a second, independent check.
    test = d.copy()
    test["game_id"] = test.game_id.astype(str)
    test["name_key"] = test.athlete_display_name.map(cp.norm_name)
    rows = []
    for s in STATS:
        l = lines[lines.stat == s].merge(
            test[["game_id", "name_key", "season", s, f"{s}_mu"]], on=["game_id", "name_key"])
        l = l.rename(columns={s: "actual", f"{s}_mu": "mu"})
        l["p_model"] = p_over(l.mu.values, l.line.values, r[s])
        rows.append(l)
    x = pd.concat(rows, ignore_index=True)
    x = x[x.actual != x.line]
    x["over"] = (x.actual > x.line).astype(float)

    for season, snap, label in [(2025, "pick", "2024-25 1 PM lines"), (2024, "pick", "2023-24 1 PM lines"),
                                (2025, "close", "2024-25 closing lines"), (2024, "close", "2023-24 closing lines")]:
        z = x[(x.snapshot == snap) & (x.season == season)]
        p(f"\nB. Versus the market, {label} ({len(z)} props, {z.game_id.nunique()} games)")
        p(f"   mean (projection - line): {(z.mu - z.line).mean():+.2f}   "
          f"corr(projection, line) by stat: "
          + ", ".join(f"{s} {g.mu.corr(g.line):.2f}" for s, g in z.groupby("stat")))
        bm, bk = ((z.p_model - z.over) ** 2), ((z.p_over - z.over) ** 2)
        diff, se = clustered(bm - bk, z.game_id)
        p(f"   Brier score: model {bm.mean():.4f}  market {bk.mean():.4f}  coin flip 0.2500"
          f"   (model - market {diff:+.4f}, SE {se:.4f})")
        X = sm.add_constant(np.column_stack([logit(z.p_over), logit(z.p_model)]))
        fit = sm.Logit(z.over.values, X).fit(disp=0, cov_type="cluster",
                                             cov_kwds={"groups": pd.factorize(z.game_id)[0]})
        p(f"   Logistic over ~ market + model: market coef {fit.params[1]:.2f} (SE {fit.bse[1]:.2f}), "
          f"model coef {fit.params[2]:.2f} (SE {fit.bse[2]:.2f})")
        p("   Calibration of the model (predicted P(over) bin -> actual over rate):")
        z = z.assign(bin=pd.cut(z.p_model, [0, .35, .45, .55, .65, 1]))
        for b, g in z.groupby("bin", observed=True):
            p(f"     {str(b):13s} n={len(g):5d}  model {g.p_model.mean():.2f}  market {g.p_over.mean():.2f}  actual {g.over.mean():.2f}")
        z["edge"] = z.p_model - z.p_over
        for name, g in [("model 5+ pts above market (bet over)", z[z.edge >= .05]),
                        ("model 5+ pts below market (bet under)", z[z.edge <= -.05])]:
            if len(g) == 0:
                continue
            win = np.where(g.edge > 0, g.over, 1 - g.over)
            price = np.where(g.edge > 0, g.p_over, 1 - g.p_over)
            m, se = clustered(win - price, g.game_id)
            p(f"   {name}: n={len(g)}, side won {win.mean():.1%} vs market-implied {price.mean():.1%}"
              f" (gap {m:+.3f}, SE {se:.3f})")

    text = "\n".join(out)
    print(text)
    (HERE / "output").mkdir(exist_ok=True)
    (HERE / "output" / "pricing_results.txt").write_text(text + "\n")
    x.round(4).to_csv(HERE / "output" / "pricing_vs_market.csv", index=False)


if __name__ == "__main__":
    main()
