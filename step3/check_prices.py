"""
Step 3, part B: were teammate prop prices already right when a star sat?

For each of the 24 bought games (star listed Questionable/Doubtful at ~1 PM,
then sat), we compare three groups of players in the SAME games and books:
  * "teammates": players on the absent star's team (the group we care about);
  * "opponents": players on the other team (a control group with no star news);
and ask two questions:

1. Calibration. Each book's over/under price is turned into a fair chance of
   the over (margin removed by scaling the two implied chances to add to 1).
   If prices are right, the over should hit about as often as those fair
   chances say. If books under-adjust for the star's absence, teammates'
   overs should hit MORE often than priced, while opponents should not.

2. Size of the adjustment. For each teammate, how far did the line move above
   his usual output (his 2024-25 average in games before this date where both
   stars played)? Compare that with how much he actually beat that average.

Only lines captured before the scheduled start and not marked stale are used.
A player who did not play is dropped (the prop would have been voided).
Results are per player-market (median line across books), so one player
does not count seven times. Picks in the same game are NOT independent, so
standard errors are clustered by game.

Run:  python check_prices.py
"""
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "step1"))
import teammate_changes as tc  # noqa: E402

MARKETS = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists"}


def fair_over(over_odds, under_odds):
    """American odds -> margin-free chance of the over."""
    def implied(o):
        return np.where(o < 0, -o / (-o + 100), 100 / (o + 100))
    with np.errstate(divide="ignore"):    # np.where computes both branches
        po, pu = implied(over_odds), implied(under_odds)
    return po / (po + pu)


def load_props():
    rows = []
    for f in glob.glob(str(HERE / "data" / "props" / "*.json")):
        rows += json.load(open(f))["props"]
    p = pd.DataFrame(rows)
    p = p[p.market.isin(MARKETS) & (p.minutes_before_scheduled_start > 0) & (p.stale != True)]  # noqa: E712
    p = p.dropna(subset=["line", "over_odds", "under_odds"])
    p["p_over"] = fair_over(p.over_odds.values, p.under_odds.values)
    p["stat"] = p.market.map(MARKETS)
    p["athlete_id"] = p.player_id.astype(str)
    return p


def consensus(p):
    """One row per player-market: median line, and fair over chance at that line."""
    p["med_line"] = p.groupby(["game_id", "athlete_id", "stat"]).line.transform("median")
    at_med = p[p.line == p.med_line]
    return (at_med.groupby(["game_id", "athlete_id", "player_name", "stat"])
            .agg(line=("line", "first"), p_over=("p_over", "mean"), books=("bookmaker", "nunique"))
            .reset_index())


def clustered_mean(x, groups):
    """Mean and standard error that treats each game as one cluster."""
    x, groups = np.asarray(x, float), np.asarray(groups)
    m = x.mean()
    sums = pd.Series(x - m).groupby(groups).sum()
    se = np.sqrt((sums ** 2).sum()) / len(x)
    return m, se


def main():
    buy = pd.read_csv(HERE / "games_to_buy.csv", dtype={"game_id": str})
    df = tc.load_box_scores()
    df["athlete_id"] = df.athlete_id.astype(str)
    df["game_id"] = df.game_id.astype(str)

    props = consensus(load_props())
    box = df[df.game_id.isin(buy.game_id)][["game_id", "athlete_id", "team_abbreviation",
                                            "played"] + tc.STATS]
    x = props.merge(box, on=["game_id", "athlete_id"])
    x = x.merge(buy[["game_id", "team_abbreviation", "star_name"]].rename(
        columns={"team_abbreviation": "star_team"}), on="game_id")
    x = x[x.played]
    x["group"] = np.where(x.team_abbreviation == x.star_team, "teammates", "opponents")
    x["actual"] = x.apply(lambda r: r[r.stat], axis=1)
    x = x[x.actual != x.line]                       # drop pushes
    x["over_hit"] = (x.actual > x.line).astype(float)
    x["surprise"] = x.over_hit - x.p_over           # > 0: overs beat the price

    # Usual output before this date, in 2024-25 games where both stars played
    stars = tc.pick_stars(df.assign(athlete_id=df.athlete_id.astype(int)))
    status = tc.star_status_by_game(df.assign(athlete_id=df.athlete_id.astype(int)), stars)
    status["game_id"] = status.game_id.astype(str)
    both_in = status[status.star1_played & status.star2_played][["game_id", "game_date", "team_abbreviation"]]
    hist = df[df.played & (df.season == 2025)].merge(both_in, on=["game_id", "game_date", "team_abbreviation"])
    gdate = df[["game_id", "game_date"]].drop_duplicates()
    x = x.merge(gdate, on="game_id")

    def usual(r):
        h = hist[(hist.athlete_id == r.athlete_id) & (hist.game_date < r.game_date)]
        return pd.Series({"usual": h[r.stat].median() if len(h) >= 5 else np.nan, "n_usual": len(h)})
    x[["usual", "n_usual"]] = x.apply(usual, axis=1)

    lines = ["STEP 3 PRICE CHECK (24 games, 2024-25; star Questionable/Doubtful at ~1 PM, then sat)\n"]
    p = lines.append
    p("1. Calibration: over hit rate minus fair price (positive = overs underpriced)")
    p(f"   {'group':10s} {'stat':9s} {'n':>4s} {'fair P(over)':>13s} {'hit rate':>9s} {'gap':>7s} {'SE':>6s}")
    for (g, st), d in x.groupby(["group", "stat"]):
        m, se = clustered_mean(d.surprise, d.game_id)
        p(f"   {g:10s} {st:9s} {len(d):4d} {d.p_over.mean():13.3f} {d.over_hit.mean():9.3f} {m:+7.3f} {se:6.3f}")
    for g, d in x.groupby("group"):
        m, se = clustered_mean(d.surprise, d.game_id)
        p(f"   {g:10s} {'ALL':9s} {len(d):4d} {d.p_over.mean():13.3f} {d.over_hit.mean():9.3f} {m:+7.3f} {se:6.3f}")
    t = x[x.group == "teammates"]
    o = x[x.group == "opponents"]
    diff = t.surprise.mean() - o.surprise.mean()
    p(f"   teammates minus opponents: {diff:+.3f}")

    p("\n2. How far lines moved above a teammate's usual median (both-stars-in games before this date)")
    tt = t.dropna(subset=["usual"])
    p(f"   {'stat':9s} {'n':>4s} {'line - usual':>13s} {'actual - usual':>15s}")
    for st, d in tt.groupby("stat"):
        p(f"   {st:9s} {len(d):4d} {(d.line - d.usual).mean():+13.2f} {(d.actual - d.usual).mean():+15.2f}")
    oo = o.dropna(subset=["usual"])
    for st, d in oo.groupby("stat"):
        p(f"   (opp) {st:5s} {len(d):4d} {(d.line - d.usual).mean():+13.2f} {(d.actual - d.usual).mean():+15.2f}")

    text = "\n".join(lines)
    print(text)
    (HERE / "output").mkdir(exist_ok=True)
    (HERE / "output" / "price_check.txt").write_text(text + "\n")
    x.drop(columns=["played"]).round(3).to_csv(HERE / "output" / "price_check_rows.csv", index=False)


if __name__ == "__main__":
    main()
