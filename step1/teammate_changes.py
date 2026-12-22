"""
Step 1, part B: when a star sits, how much do his teammates' minutes, points,
rebounds and assists change?

Plain-language outline
----------------------
1. Keep regular-season games only (playoff rotations are different).
2. Pick each team's two "stars": the top two players by total minutes, among
   players who are also in the team's top three for shots per game.
3. For every team game while a star was on that team, mark whether he played.
4. For each teammate, compare his average stat line in
      "star OUT" games (this star sat, the team's other star played)
   with
      "both IN" games (both stars played).
   Games where both stars sat are left out, so we measure one absence at a time.
   We only use games the teammate actually played, because a prop on a player
   who does not play is voided anyway.
5. Check for noise three ways:
   a. How many teammate changes look "significant" compared with what pure
      luck would give (about 5% at |t| > 2)?
   b. Split-half: split each pair's games into odd and even dates and see if
      the two halves agree.
   c. Season to season: does a simple rule learned on 2023-24 predict the
      changes in 2024-25 better than guessing "no change"?
      And for the same star-teammate pairs in both seasons, do the changes line up?

Nothing here uses injury reports or odds. Passing this step only says the
teammate changes are real and stable, NOT that there is a betting edge.

Run:  python teammate_changes.py      (after download_box_scores.py)
Needs: pandas, numpy, pyarrow
"""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
DATA_DIR = HERE / "data"
OUT_DIR = HERE / "output"
SEASONS = {2024: "2023-24", 2025: "2024-25"}
STATS = ["minutes", "points", "rebounds", "assists"]

MIN_GAMES_FOR_STAR = 20   # a star must have played at least this many games
MIN_OUT_GAMES = 5         # need at least 5 "star out" games to report a pair
MIN_IN_GAMES = 10         # and at least 10 "both in" games

# All-Star weekend "teams" are in the file; they are not real teams.
ALL_STAR_TEAMS = {"EAST", "WEST", "CAN", "CHK", "KEN", "SHQ"}


# ----------------------------------------------------------------------------
# 1. Load data
# ----------------------------------------------------------------------------
def load_box_scores():
    frames = [pd.read_parquet(DATA_DIR / f"pb_{s}.parquet") for s in SEASONS]
    df = pd.concat(frames, ignore_index=True)
    df = df[(df.season_type == 2) & ~df.team_abbreviation.isin(ALL_STAR_TEAMS)]
    df["game_date"] = pd.to_datetime(df.game_date)
    df["minutes"] = df.minutes.fillna(0)
    df["played"] = df.minutes > 0
    # Shot "possessions used" by a player: field goal tries plus free-throw trips.
    # 0.44 is the standard factor that turns free throws into trips.
    df["shots"] = df.field_goals_attempted.fillna(0) + 0.44 * df.free_throws_attempted.fillna(0)
    df["pos"] = df.athlete_position_abbreviation.fillna("").map(position_group)
    return df


def position_group(p):
    """Collapse ESPN positions into guard / forward / center."""
    if p.startswith("C"):
        return "C"
    if p.endswith("G") or p == "G":
        return "G"
    if p.endswith("F") or p == "F":
        return "F"
    return "?"


# ----------------------------------------------------------------------------
# 2. Pick two stars per team-season
# ----------------------------------------------------------------------------
def pick_stars(df):
    played = df[df.played]
    per_player = (played.groupby(["season", "team_abbreviation", "athlete_id",
                                  "athlete_display_name"])
                  .agg(games=("game_id", "nunique"),
                       total_min=("minutes", "sum"),
                       shots_pg=("shots", "mean"),
                       pts_pg=("points", "mean"))
                  .reset_index())
    per_player = per_player[per_player.games >= MIN_GAMES_FOR_STAR]
    stars = []
    for (season, team), g in per_player.groupby(["season", "team_abbreviation"]):
        top3_shooters = g.nlargest(3, "shots_pg").athlete_id
        cand = g[g.athlete_id.isin(top3_shooters)].nlargest(2, "total_min")
        stars.append(cand)
    stars = pd.concat(stars, ignore_index=True)
    stars["star_rank"] = stars.groupby(["season", "team_abbreviation"]).total_min.rank(ascending=False).astype(int)
    return stars


# ----------------------------------------------------------------------------
# 3. Mark, for each team game, whether each star played
# ----------------------------------------------------------------------------
def star_status_by_game(df, stars):
    """
    Returns one row per (season, team, game) with star1_played, star2_played.

    The window we look at: if the star spent the whole season with one team,
    every team game counts (so long injuries are included). If he was traded,
    we only use games between his first and last appearance for that team, so
    "missed because he was on another team" is not counted as "sat".
    """
    team_games = (df[["season", "team_abbreviation", "game_id", "game_date"]]
                  .drop_duplicates())
    played_keys = set(zip(df[df.played].game_id, df[df.played].athlete_id))
    n_teams = (df[df.played].groupby(["season", "athlete_id"])
               .team_abbreviation.nunique())

    rows = []
    for star in stars.itertuples():
        g = team_games[(team_games.season == star.season)
                       & (team_games.team_abbreviation == star.team_abbreviation)].copy()
        if n_teams.loc[(star.season, star.athlete_id)] > 1:   # traded
            mine = df[(df.athlete_id == star.athlete_id) & df.played
                      & (df.team_abbreviation == star.team_abbreviation)
                      & (df.season == star.season)]
            g = g[(g.game_date >= mine.game_date.min()) & (g.game_date <= mine.game_date.max())]
        g["star_rank"] = star.star_rank
        g["star_id"] = star.athlete_id
        g["star_played"] = [(gid, star.athlete_id) in played_keys for gid in g.game_id]
        rows.append(g)
    status = pd.concat(rows, ignore_index=True)
    wide = status.pivot_table(index=["season", "team_abbreviation", "game_id", "game_date"],
                              columns="star_rank", values="star_played", aggfunc="first")
    wide.columns = [f"star{c}_played" for c in wide.columns]
    # A game outside one star's window gets NaN for that star; drop those games.
    return wide.dropna().astype(bool).reset_index()


# ----------------------------------------------------------------------------
# 4. Teammate changes
# ----------------------------------------------------------------------------
def welch(a, b):
    """Difference in means (a - b), its standard error, and t-statistic."""
    diff = a.mean() - b.mean()
    se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return diff, se, (diff / se if se > 0 else np.nan)


def label_games(df, stars, status):
    """Attach, to every teammate box-score row, which star (if any) sat."""
    rows = []
    for star in stars.itertuples():
        other = 3 - star.star_rank
        s = status[(status.season == star.season) & (status.team_abbreviation == star.team_abbreviation)]
        me, them = f"star{star.star_rank}_played", f"star{other}_played"
        cond = np.where(~s[me] & s[them], "out",
                        np.where(s[me] & s[them], "in", "skip"))
        rows.append(pd.DataFrame({"game_id": s.game_id, "season": star.season,
                                  "team_abbreviation": star.team_abbreviation,
                                  "star_id": star.athlete_id,
                                  "star_name": star.athlete_display_name,
                                  "star_rank": star.star_rank, "cond": cond}))
    labels = pd.concat(rows, ignore_index=True)
    labels = labels[labels.cond != "skip"]
    star_ids = set(stars.athlete_id)
    mates = df[df.played & ~df.athlete_id.isin(star_ids)]
    return mates.merge(labels, on=["game_id", "season", "team_abbreviation"])


def teammate_table(games):
    out = []
    keys = ["season", "team_abbreviation", "star_id", "star_name", "athlete_id", "athlete_display_name"]
    for k, g in games.groupby(keys):
        g_out, g_in = g[g.cond == "out"], g[g.cond == "in"]
        if len(g_out) < MIN_OUT_GAMES or len(g_in) < MIN_IN_GAMES:
            continue
        row = dict(zip(keys, k))
        row.update(n_out=len(g_out), n_in=len(g_in),
                   pos=g.pos.mode().iat[0],
                   starter_share_in=g_in.starter.mean())
        for st in STATS:
            d, se, t = welch(g_out[st], g_in[st])
            row[f"{st}_in"] = g_in[st].mean()
            row[f"{st}_out"] = g_out[st].mean()
            row[f"{st}_chg"] = d
            row[f"{st}_se"] = se
            row[f"{st}_t"] = t
        out.append(row)
    t = pd.DataFrame(out)
    t["season_label"] = t.season.map(SEASONS)
    return t


# ----------------------------------------------------------------------------
# 5. Noise checks
# ----------------------------------------------------------------------------
def share_significant(tbl):
    """Share of teammate changes with |t| > 2. Pure luck gives about 5%."""
    return {st: (tbl[f"{st}_t"].abs() > 2).mean() for st in STATS}


def split_half(games):
    """
    Split each pair's games into alternating halves (1st, 3rd, 5th... vs
    2nd, 4th, 6th... by date) and compute the change in each half separately.
    If changes are real, the two halves should agree (positive correlation).
    """
    games = games.sort_values("game_date").copy()
    games["half"] = games.groupby(["star_id", "athlete_id", "season", "cond"]).cumcount() % 2
    halves = []
    for h in (0, 1):
        t = teammate_table_quiet(games[games.half == h], min_out=3, min_in=5)
        halves.append(t.set_index(["season", "star_id", "athlete_id"]))
    both = halves[0].join(halves[1], lsuffix="_a", rsuffix="_b", how="inner")
    res = {st: both[f"{st}_chg_a"].corr(both[f"{st}_chg_b"]) for st in STATS}
    res["pairs"] = len(both)
    return res


def teammate_table_quiet(games, min_out, min_in):
    global MIN_OUT_GAMES, MIN_IN_GAMES
    saved = MIN_OUT_GAMES, MIN_IN_GAMES
    MIN_OUT_GAMES, MIN_IN_GAMES = min_out, min_in
    try:
        return teammate_table(games)
    finally:
        MIN_OUT_GAMES, MIN_IN_GAMES = saved


def same_pairs_across_seasons(tbl):
    """Same star, same teammate, same team in both seasons: do changes agree?"""
    a = tbl[tbl.season == 2024].set_index(["team_abbreviation", "star_id", "athlete_id"])
    b = tbl[tbl.season == 2025].set_index(["team_abbreviation", "star_id", "athlete_id"])
    both = a.join(b, lsuffix="_2324", rsuffix="_2425", how="inner")
    res = {st: both[f"{st}_chg_2324"].corr(both[f"{st}_chg_2425"]) for st in STATS}
    res["pairs"] = len(both)
    cols = ["athlete_display_name_2324", "star_name_2324"] + \
           [f"{st}_chg_{s}" for st in STATS for s in ("2324", "2425")]
    return res, both[cols].reset_index()


def rule_features(tbl, stars, st):
    """
    A deliberately simple rule for predicting a teammate's change in stat `st`:
        change ~ b0 + b1 * (star's average of that stat)
                    + b2 * (teammate's own 'both in' average)
                    + b3 * (same position group as the star)
                    + b4 * (teammate usually starts)
    """
    s = stars[["season", "athlete_id", "pts_pg"]].rename(columns={"athlete_id": "star_id"})
    star_avg = STAR_AVGS[st]
    x = tbl.merge(star_avg, on=["season", "star_id"])
    X = np.column_stack([np.ones(len(x)), x["star_avg"], x[f"{st}_in"],
                         (x.pos == x.star_pos).astype(float),
                         (x.starter_share_in > 0.5).astype(float)])
    return x, X


def rule_test(tbl, stars):
    """Learn the rule on 2023-24 and test it, untouched, on 2024-25."""
    res = {}
    for st in STATS:
        x, X = rule_features(tbl, stars, st)
        y = x[f"{st}_chg"].values
        w = x.n_out.values  # pairs with more "out" games count more
        train, test = (x.season == 2024).values, (x.season == 2025).values
        sw = np.sqrt(w[train])
        beta, *_ = np.linalg.lstsq(X[train] * sw[:, None], y[train] * sw, rcond=None)
        pred = X[test] @ beta

        def wmse(p):
            return np.average((y[test] - p) ** 2, weights=w[test])
        zero = wmse(np.zeros(test.sum()))
        avg = wmse(np.full(test.sum(), np.average(y[train], weights=w[train])))
        rule = wmse(pred)
        res[st] = dict(coef=np.round(beta, 3).tolist(),
                       r2_vs_zero=1 - rule / zero,
                       r2_vs_avg=1 - rule / avg,
                       pred_actual_corr=np.corrcoef(pred, y[test])[0, 1])
    return res


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
STAR_AVGS = {}


def main():
    OUT_DIR.mkdir(exist_ok=True)
    df = load_box_scores()
    stars = pick_stars(df)
    status = star_status_by_game(df, stars)
    games = label_games(df, stars, status)

    # Star averages (in games he played) used by the simple rule.
    star_rows = df[df.played & df.athlete_id.isin(stars.athlete_id)]
    star_rows = star_rows.merge(stars[["season", "team_abbreviation", "athlete_id"]])
    for st in STATS:
        a = star_rows.groupby(["season", "athlete_id"]).agg(
            star_avg=(st, "mean"), star_pos=("pos", lambda p: p.mode().iat[0])).reset_index()
        STAR_AVGS[st] = a.rename(columns={"athlete_id": "star_id"})

    # How many games each star missed (within his window, one star out at a time)
    s_tbl = stars.copy()
    miss = []
    for star in stars.itertuples():
        s = status[(status.season == star.season) & (status.team_abbreviation == star.team_abbreviation)]
        me, them = f"star{star.star_rank}_played", f"star{3 - star.star_rank}_played"
        miss.append(dict(team_games=len(s), missed=int((~s[me]).sum()),
                         missed_other_played=int((~s[me] & s[them]).sum())))
    s_tbl = pd.concat([s_tbl, pd.DataFrame(miss)], axis=1)
    s_tbl["season_label"] = s_tbl.season.map(SEASONS)
    s_tbl.round(2).to_csv(OUT_DIR / "stars.csv", index=False)

    tbl = teammate_table(games)
    tbl.round(3).to_csv(OUT_DIR / "teammate_changes.csv", index=False)

    # Team-level sanity check: when a star sits, how much of his production do
    # teammates who played make up?
    team = (games.groupby(["season", "star_id", "game_id", "cond"])[STATS].sum()
            .groupby(["season", "star_id", "cond"]).mean().unstack("cond"))
    team = team.dropna()
    team_chg = pd.DataFrame({st: team[(st, "out")] - team[(st, "in")] for st in STATS})
    team_chg = team_chg.merge(pd.concat([STAR_AVGS[st].set_index(["season", "star_id"]).star_avg.rename(st + "_star")
                                         for st in STATS], axis=1),
                              left_index=True, right_index=True)

    sig = share_significant(tbl)
    sh = split_half(games)
    pairs, pairs_tbl = same_pairs_across_seasons(tbl)
    pairs_tbl.round(2).to_csv(OUT_DIR / "same_pairs_both_seasons.csv", index=False)
    rule = rule_test(tbl, stars)

    lines = []
    p = lines.append
    p("STEP 1 RESULTS\n")
    p(f"Stars: {len(stars)} star-team-seasons; games missed with the other star playing: "
      f"{s_tbl.missed_other_played.sum()}")
    p(f"Teammate-star pairs reported (>= {MIN_OUT_GAMES} out, >= {MIN_IN_GAMES} in games): {len(tbl)} "
      f"({(tbl.season == 2024).sum()} in 2023-24, {(tbl.season == 2025).sum()} in 2024-25)")
    p(f"Median 'out' games per pair: {tbl.n_out.median():.0f}\n")
    p("Average change per teammate who played (out minus in), weighted by out games:")
    for st in STATS:
        p(f"  {st:9s} {np.average(tbl[st + '_chg'], weights=tbl.n_out):+.2f}")
    p("\nTeam total from teammates who played, star out minus both in (avg over stars):")
    for st in STATS:
        p(f"  {st:9s} teammates {team_chg[st].mean():+.1f}   vs star's own average {team_chg[st + '_star'].mean():.1f}"
          f"   -> {team_chg[st].mean() / team_chg[st + '_star'].mean():.0%} replaced")
    p("\nNoise check A: share of pairs with |t| > 2 (luck alone gives ~5%):")
    for st in STATS:
        p(f"  {st:9s} {sig[st]:.0%}")
    p(f"\nNoise check B: split-half agreement (correlation, {sh['pairs']} pairs):")
    for st in STATS:
        p(f"  {st:9s} {sh[st]:+.2f}")
    p(f"\nNoise check C1: same star+teammate in both seasons ({pairs['pairs']} pairs), correlation of changes:")
    for st in STATS:
        p(f"  {st:9s} {pairs[st]:+.2f}")
    p("\nNoise check C2: simple rule learned on 2023-24, tested on 2024-25")
    p("  (R2 > 0 means better than the benchmark; coef = [const, star avg, mate avg, same pos, starter])")
    for st in STATS:
        r = rule[st]
        p(f"  {st:9s} R2 vs 'no change' {r['r2_vs_zero']:+.2f} | R2 vs 'avg change' {r['r2_vs_avg']:+.2f} | "
          f"corr {r['pred_actual_corr']:+.2f} | coef {r['coef']}")
    text = "\n".join(lines)
    print(text)
    (OUT_DIR / "results.txt").write_text(text + "\n")

    # Biggest, most reliable movers (for the write-up)
    tbl["abs_t_min"] = tbl.minutes_t.abs()
    top = tbl.sort_values("points_t", ascending=False).head(15)[
        ["season_label", "team_abbreviation", "star_name", "athlete_display_name", "n_out", "n_in",
         "minutes_chg", "points_chg", "rebounds_chg", "assists_chg", "points_t"]]
    top.round(2).to_csv(OUT_DIR / "top_movers.csv", index=False)


if __name__ == "__main__":
    main()
