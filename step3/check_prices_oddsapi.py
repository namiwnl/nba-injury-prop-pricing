"""
Step 3b analysis: were teammate prop prices right when a star was Questionable?

Uses the lines pulled by pull_oddsapi.py. Three tests:

A. CLOSE, star sat: 5 minutes before tip, after the news. Did teammates' overs
   hit more often than the margin-free price said? Opponents in the same games
   are the control group.

B. 1 PM, star Questionable (sat OR played): this is the price a bettor could
   actually take without knowing the outcome. Including the games where he
   played is what keeps the test honest (no hindsight about who sat).

C. Line movement from 1 PM to close (a simple CLV check): when the star sat,
   did teammates' lines move up, and by how much?

Margin removal: for each book, the over and under implied chances are scaled
to add to 1. One row per player-stat-snapshot: the median line across books
and the average fair chance among books at that line.
Standard errors are clustered by game, because players in the same game are
not independent bets.

Run:  python check_prices_oddsapi.py
"""
import glob
import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "step1"))
import teammate_changes as tc  # noqa: E402

MARKETS = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists"}


def norm_name(s):
    """'Nikola Jokić' / 'Jaren Jackson Jr.' -> 'nikola jokic' / 'jaren jackson'."""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[.'\-]", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(s.split())


def implied(o):
    """American odds -> implied chance (still includes the book's margin)."""
    o = np.asarray(o, float)
    with np.errstate(divide="ignore"):    # np.where computes both branches
        return np.where(o < 0, -o / (-o + 100), 100 / (np.abs(o) + 100))


def load_lines():
    rows = []
    for f in glob.glob(str(HERE / "data" / "oddsapi" / "*_*.json")):
        if Path(f).name.startswith("events_"):
            continue
        d = json.load(open(f))
        for b in (d.get("data") or {}).get("bookmakers", []):
            for m in b["markets"]:
                if m["key"] not in MARKETS:
                    continue
                book = {}
                for o in m["outcomes"]:
                    k = (o["description"], o.get("point"))
                    book.setdefault(k, {})[o["name"]] = o["price"]
                for (player, line), pr in book.items():
                    if "Over" in pr and "Under" in pr and line is not None:
                        rows.append(dict(game_id=d["espn_game_id"], snapshot=d["snapshot"],
                                         book=b["key"], stat=MARKETS[m["key"]], player=player,
                                         line=line, over=pr["Over"], under=pr["Under"]))
    x = pd.DataFrame(rows)
    po, pu = implied(x.over), implied(x.under)
    x["p_over"] = po / (po + pu)
    x["name_key"] = x.player.map(norm_name)
    # one row per player-stat-snapshot
    x["med"] = x.groupby(["game_id", "snapshot", "name_key", "stat"]).line.transform("median")
    x = x[x.line == x.med]
    return (x.groupby(["game_id", "snapshot", "name_key", "player", "stat"])
            .agg(line=("line", "first"), p_over=("p_over", "mean"), books=("book", "nunique"))
            .reset_index())


def clustered(x, g):
    x, g = np.asarray(x, float), np.asarray(g)
    m = x.mean()
    s = pd.Series(x - m).groupby(g).sum()
    return m, np.sqrt((s ** 2).sum()) / len(x)


def table(d, by, p):
    p(f"   {'group':28s} {'n':>5s} {'games':>6s} {'fair P(over)':>13s} {'hit':>6s} {'gap':>7s} {'SE':>6s}")
    for k, g in d.groupby(by):
        m, se = clustered(g.surprise, g.game_id)
        label = " / ".join(map(str, k)) if isinstance(k, tuple) else str(k)
        p(f"   {label:28s} {len(g):5d} {g.game_id.nunique():6d} {g.p_over.mean():13.3f} "
          f"{g.over_hit.mean():6.3f} {m:+7.3f} {se:6.3f}")


def main():
    status = pd.read_csv(HERE / "injury_status.csv", dtype={"game_id": str})
    status = status[status.status_1pm.isin(["Questionable", "Doubtful"])].drop_duplicates("game_id")
    lines = load_lines()

    box = tc.load_box_scores()
    box = box[box.played].copy()
    box["game_id"] = box.game_id.astype(str)
    box["name_key"] = box.athlete_display_name.map(norm_name)
    box = box[["game_id", "name_key", "team_abbreviation"] + tc.STATS]

    x = lines.merge(box, on=["game_id", "name_key"])          # drops players who did not play
    unmatched = 1 - len(x) / len(lines)
    x = x.merge(status[["game_id", "team_abbreviation", "star_name", "cond"]]
                .rename(columns={"team_abbreviation": "star_team"}), on="game_id")
    x = x[x.name_key != x.star_name.map(norm_name)]           # never score the star himself
    x["group"] = np.where(x.team_abbreviation == x.star_team, "teammates", "opponents")
    x["star"] = np.where(x.cond == "out", "star sat", "star played")
    x["actual"] = [r[r.stat] for _, r in x.iterrows()]
    x = x[x.actual != x.line]                                 # pushes
    x["over_hit"] = (x.actual > x.line).astype(float)
    x["surprise"] = x.over_hit - x.p_over

    out = []
    p = out.append
    p("STEP 3b PRICE CHECK (The Odds API, 2023-24 and 2024-25)")
    p(f"Lines matched to box scores: {1 - unmatched:.0%} (the rest: did not play or name mismatch)\n")
    p("Gap = over hit rate minus margin-free price. Positive = overs were underpriced.\n")

    c = x[(x.snapshot == "close") & (x.cond == "out")]
    p("A. CLOSING lines, games where the star sat")
    table(c, ["group"], p)
    table(c, ["group", "stat"], p)

    k = x[x.snapshot == "pick"]
    p("\nB. 1 PM lines, ALL games where the star was Questionable/Doubtful at 1 PM")
    table(k, ["group"], p)
    table(k[k.group == "teammates"], ["stat"], p)
    p("   (split below uses hindsight; only the rows above are bettable)")
    table(k, ["group", "star"], p)
    t = k[k.group == "teammates"]
    p(f"   teammates' over hit rate at 1 PM: {t.over_hit.mean():.1%} "
      f"(about 52.4% is needed to break even at -110)")

    p("\nC. Line movement 1 PM -> close, teammates, games where the star sat")
    both = (x[(x.group == "teammates")]
            .pivot_table(index=["game_id", "name_key", "stat", "cond"], columns="snapshot",
                         values=["line", "p_over"], aggfunc="first").dropna())
    both.columns = [f"{a}_{b}" for a, b in both.columns]
    both = both.reset_index()
    for cond, g in both.groupby("cond"):
        mv = g.line_close - g.line_pick
        p(f"   {('star sat' if cond == 'out' else 'star played'):12s} n={len(g):4d}  mean line move {mv.mean():+.2f}  "
          f"up {(mv > 0).mean():.0%}  down {(mv < 0).mean():.0%}")
    same = both[(both.line_close == both.line_pick)]
    for cond, g in same.groupby("cond"):
        m, se = clustered(g.p_over_close - g.p_over_pick, g.game_id)
        p(f"   same line, change in fair P(over) ({'sat' if cond == 'out' else 'played'}): {m:+.3f} (SE {se:.3f}, n={len(g)})")

    text = "\n".join(out)
    print(text)
    (HERE / "output").mkdir(exist_ok=True)
    (HERE / "output" / "price_check_oddsapi.txt").write_text(text + "\n")
    x.round(3).to_csv(HERE / "output" / "price_check_oddsapi_rows.csv", index=False)


if __name__ == "__main__":
    main()
