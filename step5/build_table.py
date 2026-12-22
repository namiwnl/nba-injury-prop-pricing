"""
Step 5, part A: one table with every prop quote we already own.

One row per (game, snapshot, book, player, stat, line). Columns:
  prices        over/under American odds, this book's margin-free P(over),
                payout per $1 for each side
  consensus     median line across books, and the average margin-free P(over)
                of the OTHER books at this same line ("leave-one-out")
  freshness     minutes since this book last updated the market
  outcome       actual stat, over / under / push
  context       teammate or opponent of the Questionable star, did the star
                sit, the player's OWN status on the 1 PM injury report, games
                missed right before this one, back-to-back, model projection

Uses only files already downloaded. No API calls. 2025-26 is not touched.

Run:  python build_table.py   -> data/quotes.parquet
"""
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
ROOT = HERE.parent
for sub in ("step1", "step3", "step4"):
    sys.path.insert(0, str(ROOT / sub))
import teammate_changes as tc        # noqa: E402
import check_prices_oddsapi as cp    # noqa: E402
import pricing_model as pm           # noqa: E402

MARKETS = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists"}


def payout(odds):
    """Profit per $1 staked at American odds."""
    odds = np.asarray(odds, float)
    return np.where(odds > 0, odds / 100, 100 / np.abs(odds))


def load_quotes():
    rows = []
    for f in glob.glob(str(ROOT / "step3" / "data" / "oddsapi" / "4*_*.json")):
        d = json.load(open(f))
        snap_time = pd.Timestamp(d["timestamp"])
        for b in d["data"].get("bookmakers", []):
            for m in b["markets"]:
                if m["key"] not in MARKETS:
                    continue
                age = (snap_time - pd.Timestamp(m["last_update"])).total_seconds() / 60
                book = {}
                for o in m["outcomes"]:
                    book.setdefault((o["description"], o.get("point")), {})[o["name"]] = o["price"]
                for (player, line), pr in book.items():
                    if "Over" in pr and "Under" in pr and line is not None:
                        rows.append(dict(game_id=d["espn_game_id"], snapshot=d["snapshot"],
                                         commence=d["data"]["commence_time"], book=b["key"],
                                         stat=MARKETS[m["key"]], player=player, line=float(line),
                                         over=pr["Over"], under=pr["Under"], age_min=age))
    q = pd.DataFrame(rows)
    po, pu = cp.implied(q.over), cp.implied(q.under)
    q["p_over"] = po / (po + pu)
    q["hold"] = po + pu - 1
    q["pay_over"], q["pay_under"] = payout(q.over), payout(q.under)
    q["name_key"] = q.player.map(cp.norm_name)
    return q


def add_consensus(q):
    key = ["game_id", "snapshot", "name_key", "stat"]
    q["med_line"] = q.groupby(key).line.transform("median")
    q["n_books"] = q.groupby(key).book.transform("nunique")
    # leave-one-out consensus at the same line
    k2 = key + ["line"]
    s = q.groupby(k2).p_over.transform("sum")
    n = q.groupby(k2).p_over.transform("count")
    q["p_cons_loo"] = np.where(n > 1, (s - q.p_over) / (n - 1).clip(lower=1), np.nan)
    q["n_same_line"] = n
    return q


def add_context(q):
    df = tc.load_box_scores()
    df["game_id"] = df.game_id.astype(str)
    df["name_key"] = df.athlete_display_name.map(cp.norm_name)
    df = df.sort_values("game_date")

    # games missed right before this one, and back-to-back, from team schedule
    team_games = df[["team_abbreviation", "game_id", "game_date"]].drop_duplicates()
    team_games = team_games.sort_values("game_date")
    team_games["prev_date"] = team_games.groupby("team_abbreviation").game_date.shift(1)
    team_games["b2b"] = (team_games.game_date - team_games.prev_date).dt.days == 1
    team_games["team_game_no"] = team_games.groupby("team_abbreviation").cumcount()
    p = df[df.played].merge(team_games[["team_abbreviation", "game_id", "b2b", "team_game_no"]])
    p = p.sort_values("game_date")
    p["prev_game_no"] = p.groupby(["athlete_id", "team_abbreviation"]).team_game_no.shift(1)
    p["missed_before"] = p.team_game_no - p.prev_game_no - 1

    box = p[["game_id", "name_key", "athlete_id", "team_abbreviation", "season", "game_date",
             "starter", "b2b", "missed_before", "minutes"] + pm.STATS]
    q = q.merge(box, on=["game_id", "name_key"], how="left")
    q["played"] = q.athlete_id.notna()

    # Questionable star in this game
    star = pd.read_csv(ROOT / "step3" / "injury_status.csv", dtype={"game_id": str})
    star = star[star.status_1pm.isin(["Questionable", "Doubtful"])].drop_duplicates("game_id")
    star = star.rename(columns={"team_abbreviation": "star_team"})[["game_id", "star_team", "star_name", "cond"]]
    q = q.merge(star, on="game_id", how="left")
    q["is_star"] = q.name_key == q.star_name.map(cp.norm_name)
    q["group"] = np.where(q.team_abbreviation == q.star_team, "teammate", "opponent")
    q["star_sat"] = q.cond == "out"

    # player's own status on the 1 PM and 5:30 PM reports
    inj = pd.read_csv(ROOT / "step2" / "data" / "injury_reports.csv")
    inj["game_date"] = pd.to_datetime(inj["Game Date"], format="%m/%d/%Y")
    inj["name_key"] = inj["Player Name"].astype(str).map(
        lambda s: cp.norm_name(" ".join(reversed([t.strip() for t in s.split(",", 1)]))))
    for snap, col in [("pick", "own_status_1pm"), ("late", "own_status_late")]:
        i = inj[inj.snapshot == snap][["game_date", "name_key", "Current Status"]]
        i = i.drop_duplicates(["game_date", "name_key"]).rename(columns={"Current Status": col})
        q = q.merge(i, on=["game_date", "name_key"], how="left")
        q[col] = q[col].fillna("Not listed")

    # model projection from step 4
    d = pm.build_projections(tc.load_box_scores())
    d["game_id"] = d.game_id.astype(str)
    d["name_key"] = d.athlete_display_name.map(cp.norm_name)
    r = pm.fit_dispersion(d[d.season == 2024])
    proj = d[["game_id", "name_key", "min_proj"] + [f"{s}_mu" for s in pm.STATS]]
    q = q.merge(proj, on=["game_id", "name_key"], how="left")
    q["mu"] = np.select([q.stat == s for s in pm.STATS], [q[f"{s}_mu"] for s in pm.STATS], np.nan)
    q["p_model"] = np.where(q.mu.notna(),
                            pm.p_over(q.mu.fillna(1).values, q.line.values,
                                      q.stat.map(r).values), np.nan)
    q["actual"] = np.select([q.stat == s for s in pm.STATS], [q[s] for s in pm.STATS], np.nan)
    q["result"] = np.where(q.actual > q.line, "over", np.where(q.actual < q.line, "under", "push"))
    q.loc[~q.played, "result"] = "void"
    return q.drop(columns=[f"{s}_mu" for s in pm.STATS] + pm.STATS)


def main():
    q = add_context(add_consensus(load_quotes()))
    (HERE / "data").mkdir(exist_ok=True)
    q.to_parquet(HERE / "data" / "quotes.parquet", index=False)
    print(q.shape)
    print(q.groupby(["snapshot", "result"]).size())
    print(q.book.value_counts())


if __name__ == "__main__":
    main()
