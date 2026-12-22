"""
Step 5, part B: a logged search for anything the books may be overlooking.

Rules (to keep this honest):
  * Only data we already own (data/quotes.parquet). No API calls, no 2025-26.
  * Every test is written into a registry BEFORE results are looked at, and
    every test is reported, including the boring ones.
  * A test = a betting rule that could be followed before tip-off using only
    information available at that snapshot. For each prop the rule picks at
    most one bet (one side, at one book), at that book's real price.
  * Score: profit per $1 staked (ROI) at the real price, with standard errors
    clustered by game, plus the hit rate and the break-even rate.
  * Multiple testing: Benjamini-Hochberg false discovery rate across ALL tests,
    and a "survivor" must also have the same sign in BOTH seasons.
  * Survivors are candidates for the 2025-26 holdout, not proven edges.

Run:  python explore.py   -> output/test_log.csv, output/explore_results.txt
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as st

HERE = Path(__file__).parent
Q = pd.read_parquet(HERE / "data" / "quotes.parquet")
Q = Q[Q.result.isin(["over", "under"]) & ~Q.is_star.fillna(False)].copy()
Q["season"] = Q.season.astype(int)
Q["prop"] = Q.game_id + "|" + Q.name_key + "|" + Q.stat

TESTS = []

# closing margin-free P(over) by prop and line (average across books), for CLV
CLOSE_P = (Q[Q.snapshot == "close"].groupby(["prop", "line"]).p_over.mean()
           .rename("p_close").reset_index())


def register(family, name, snapshot, select):
    """select(q) -> DataFrame of candidate bets with column 'side' (over/under)."""
    TESTS.append(dict(family=family, name=name, snapshot=snapshot, select=select))


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
def as_bets(c, side):
    """Turn candidate quotes into bets on `side` ('over'/'under' or a column)."""
    c = c.copy()
    c["side"] = c[side] if side == "side" else side
    c["pay"] = np.where(c.side == "over", c.pay_over, c.pay_under)
    c["p_fair_side"] = np.where(c.side == "over", c.p_over, 1 - c.p_over)
    return c


def best_price(bets):
    """One bet per prop and side: the book paying the most."""
    bets = bets.sort_values("pay", ascending=False)
    return bets.drop_duplicates(["prop", "side"])


def median_line_only(q):
    return q[q.line == q.med_line]


def score(bets):
    if len(bets) == 0:
        return None
    win = (bets.side == bets.result).astype(float)
    ret = np.where(win == 1, bets.pay, -1.0)
    m = ret.mean()
    s = pd.Series(ret - m).groupby(bets.game_id.values).sum()
    se = np.sqrt((s ** 2).sum()) / len(ret)
    # CLV: closing fair chance of our side minus the break-even of our price
    c = bets.merge(CLOSE_P, on=["prop", "line"], how="inner")
    clv = (np.where(c.side == "over", c.p_close, 1 - c.p_close) - 1 / (1 + c.pay)) if len(c) else []
    return dict(n=len(bets), games=bets.game_id.nunique(), hit=win.mean(),
                breakeven=(1 / (1 + bets.pay)).mean(), roi=m, se=se,
                z=m / se if se > 0 else np.nan,
                clv=np.mean(clv) if len(c) and bets.snapshot.iat[0] == "pick" else np.nan,
                clv_n=len(c) if bets.snapshot.iat[0] == "pick" else 0)


# ----------------------------------------------------------------------------
# the registry (written before looking at any result)
# ----------------------------------------------------------------------------
for snap in ("pick", "close"):
    # F1. Blind sides at the best available price (median line)
    for side in ("over", "under"):
        for stat in ("all", "points", "rebounds", "assists"):
            def f(q, side=side, stat=stat):
                c = median_line_only(q)
                c = c if stat == "all" else c[c.stat == stat]
                return best_price(as_bets(c, side))
            register("F1 blind side", f"{side} {stat}", snap, f)

    # F2. Line shopping: a book's price beats the other books' fair price
    for thr in (0.0, 0.02, 0.04, 0.06):
        def f(q, thr=thr):
            c = q[q.p_cons_loo.notna() & (q.n_same_line >= 3)].copy()
            ev_o = c.p_cons_loo * (1 + c.pay_over) - 1
            ev_u = (1 - c.p_cons_loo) * (1 + c.pay_under) - 1
            c["side"] = np.where(ev_o >= ev_u, "over", "under")
            c["ev"] = np.maximum(ev_o, ev_u)
            c = c[c.ev > thr]
            b = as_bets(c, "side").sort_values("ev", ascending=False).drop_duplicates("prop")
            return b
        register("F2 line shopping (EV vs other books)", f"EV > {thr:.0%}", snap, f)

    # F3. Stale quotes: same as F2 at 2%, only quotes not updated for a while
    for age in (30, 120):
        def f(q, age=age):
            c = q[q.p_cons_loo.notna() & (q.n_same_line >= 3) & (q.age_min > age)].copy()
            ev_o = c.p_cons_loo * (1 + c.pay_over) - 1
            ev_u = (1 - c.p_cons_loo) * (1 + c.pay_under) - 1
            c["side"] = np.where(ev_o >= ev_u, "over", "under")
            c["ev"] = np.maximum(ev_o, ev_u)
            c = c[c.ev > 0.02]
            return as_bets(c, "side").sort_values("ev", ascending=False).drop_duplicates("prop")
        register("F3 stale quotes", f"not updated > {age} min, EV > 2%", snap, f)

    # F4. Off-market lines: a book's line differs from the median line
    def f(q):
        c = q[(q.line != q.med_line) & (q.n_books >= 4)].copy()
        c["side"] = np.where(c.line < c.med_line, "over", "under")
        return best_price(as_bets(c, "side"))
    register("F4 off-market line", "over a low line / under a high line", snap, f)

    # F5. Line size (bench vs star props), unders and overs
    sizes = {"points < 10": lambda c: (c.stat == "points") & (c.line < 10),
             "points >= 25": lambda c: (c.stat == "points") & (c.line >= 25),
             "reb/ast line 1.5-2.5": lambda c: (c.stat != "points") & (c.line <= 2.5),
             "reb/ast line >= 8.5": lambda c: (c.stat != "points") & (c.line >= 8.5)}
    for label, cond in sizes.items():
        for side in ("over", "under"):
            def f(q, cond=cond, side=side):
                c = median_line_only(q)
                return best_price(as_bets(c[cond(c)], side))
            register("F5 line size", f"{side}, {label}", snap, f)

    # F6. Favourite / longshot: heavily juiced side
    for side_rule in ("favourite", "longshot"):
        def f(q, side_rule=side_rule):
            c = median_line_only(q)
            cons = c.groupby("prop").p_over.transform("mean")
            c = c[(cons > 0.58) | (cons < 0.42)].copy()
            fav = np.where(cons[c.index] > 0.5, "over", "under")
            c["side"] = fav if side_rule == "favourite" else np.where(fav == "over", "under", "over")
            return best_price(as_bets(c, "side"))
        register("F6 juice", f"bet the {side_rule} when consensus is past 58/42", snap, f)

    # F7. The player's own injury status (known at 1 PM)
    for status in ("Questionable", "Probable"):
        for side in ("under", "over"):
            def f(q, status=status, side=side):
                c = median_line_only(q)
                return best_price(as_bets(c[c.own_status_1pm == status], side))
            register("F7 own status at 1 PM", f"{side}, player himself {status}", snap, f)

    # F8. Back from an absence (known from the schedule)
    for side in ("under", "over"):
        def f(q, side=side):
            c = median_line_only(q)
            return best_price(as_bets(c[c.missed_before >= 3], side))
        register("F8 back from absence", f"{side}, missed 3+ games before this", snap, f)

    # F9. Back-to-back
    for side in ("under", "over"):
        def f(q, side=side):
            c = median_line_only(q)
            return best_price(as_bets(c[c.b2b == True], side))  # noqa: E712
        register("F9 back-to-back", f"{side}, team on 2nd night of back-to-back", snap, f)

    # F10. Teammates / opponents of the Questionable star (from step 3)
    for grp in ("teammate", "opponent"):
        for side in ("over", "under"):
            def f(q, grp=grp, side=side):
                c = median_line_only(q)
                return best_price(as_bets(c[c.group == grp], side))
            register("F10 star context", f"{side}, {grp}s of Questionable star", snap, f)

    # F11. Step 4 pricing model disagrees with the market
    for thr in (0.05, 0.10):
        def f(q, thr=thr):
            c = median_line_only(q)
            c = c[c.p_model.notna()].copy()
            cons = c.groupby("prop").p_over.transform("mean")
            edge = c.p_model - cons
            c = c[edge.abs() >= thr]
            c["side"] = np.where(edge[c.index] > 0, "over", "under")
            return best_price(as_bets(c, "side"))
        register("F11 pricing model", f"model vs market >= {thr:.0%}", snap, f)


    # F12. Follow a book that has moved away from the others: bet its side at
    # the best price among the OTHER books (tests "some books update later")
    for leader in ("any", "fanduel", "draftkings", "betmgm", "williamhill_us", "betrivers", "bovada"):
        def f(q, leader=leader):
            c = q[q.p_cons_loo.notna() & (q.n_same_line >= 3)]
            dev = c.p_over - c.p_cons_loo
            lead = c[(dev.abs() >= 0.03) & ((c.book == leader) if leader != "any" else True)]
            lead = lead.assign(side=np.where(dev[lead.index] > 0, "over", "under"))
            lead = lead.drop_duplicates(["prop", "line"])[["prop", "line", "side", "book"]]
            others = c.merge(lead, on=["prop", "line"], suffixes=("", "_lead"))
            others = others[others.book != others.book_lead]
            return best_price(as_bets(others, "side"))
        register("F12 follow the book that moved", f"leader = {leader}, moved 3+ pts", snap, f)


# F13. Step 4 model blended with the market: blend fitted on 2023-24 1 PM
# props, then used on 2024-25 only (a true out-of-sample check)
def _blend_bets(q, thr):
    import statsmodels.api as sm
    c = median_line_only(q[q.p_model.notna()]).copy()
    cons = c.groupby("prop").p_over.transform("mean")
    c["lm"], c["lk"] = np.log(cons / (1 - cons)), np.log(c.p_model.clip(.01, .99) / (1 - c.p_model.clip(.01, .99)))
    c["y"] = (c.result == "over").astype(float)
    train = c[c.season == 2024].drop_duplicates("prop")
    fit = sm.Logit(train.y, sm.add_constant(train[["lm", "lk"]])).fit(disp=0)
    test = c[c.season == 2025].copy()
    test["p_blend"] = fit.predict(sm.add_constant(test[["lm", "lk"]]))
    edge = test.p_blend - cons[test.index]
    test = test[edge.abs() >= thr]
    test["side"] = np.where(edge[test.index] > 0, "over", "under")
    return best_price(as_bets(test, "side"))


for thr in (0.02, 0.04):
    register("F13 model+market blend (fit 23-24, bet 24-25)", f"blend vs market >= {thr:.0%}", "pick",
             lambda q, thr=thr: _blend_bets(q, thr) if (q.season == 2024).any() and (q.season == 2025).any()
             else q.iloc[0:0].assign(side=[], pay=[]))


# ----------------------------------------------------------------------------
def run():
    rows = []
    for t in TESTS:
        q = Q[Q.snapshot == t["snapshot"]]
        res = {}
        for label, sub in [("both", q), ("2023-24", q[q.season == 2024]), ("2024-25", q[q.season == 2025])]:
            r = score(t["select"](sub))
            res[label] = r
        if res["both"] is None:
            continue
        row = dict(family=t["family"], test=t["name"], snapshot=t["snapshot"], **res["both"])
        if t["family"].startswith("F13"):      # 2024-25 only by design
            row["roi_2023-24"] = row["se_2023-24"] = row["n_2023-24"] = np.nan
        for lab in ("2023-24", "2024-25"):
            r = res[lab] or {}
            row[f"roi_{lab}"], row[f"se_{lab}"], row[f"n_{lab}"] = r.get("roi"), r.get("se"), r.get("n")
        rows.append(row)
    log = pd.DataFrame(rows)
    log["p"] = 2 * st.norm.sf(log.z.abs())
    # Benjamini-Hochberg
    m = len(log)
    order = log.p.rank(method="first")
    log["bh_q"] = (log.p * m / order)
    log["bh_q"] = log.sort_values("p").bh_q[::-1].cummin()[::-1].reindex(log.index).clip(upper=1)
    log["same_sign_both"] = (np.sign(log["roi_2023-24"]) == np.sign(log["roi_2024-25"])) | log["roi_2023-24"].isna()
    log["survivor"] = (log.bh_q < 0.10) & log.same_sign_both & (log.roi > 0)
    return log


if __name__ == "__main__":
    log = run()
    (HERE / "output").mkdir(exist_ok=True)
    log.round(4).to_csv(HERE / "output" / "test_log.csv", index=False)
    pd.set_option("display.width", 250)
    cols = ["family", "test", "snapshot", "n", "games", "hit", "breakeven", "roi", "se", "roi_2023-24",
            "roi_2024-25", "clv", "p", "bh_q", "survivor"]
    print(f"{len(log)} tests")
    print(log.sort_values("p")[cols].round(3).to_string(index=False))
