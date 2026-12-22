"""
Step 3, part A: choose which star-out games to spend odds credits on.

We only have about 24 games of free odds, so we pick the games most likely
to show a pricing gap if one exists:
  * 2024-25 season (the odds archive has full coverage there);
  * the star SAT and the team's other star PLAYED (same setup as step 1);
  * the star was listed Questionable or Doubtful on the ~1 PM ET injury report,
    i.e. the news was still uncertain early in the day;
  * at most two games per team, so one team does not dominate.

It also writes injury_status.csv: each star's status on the ~1 PM ET report
for every game in step 1, so later steps can tell "known out" from "late news".

Run after step1/teammate_changes.py and step2/download_injury_reports.py.
"""
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "step1"))
import teammate_changes as tc  # noqa: E402  (reuse step 1's definitions)

N_GAMES = 24
MAX_PER_TEAM = 2


def to_report_name(display_name):
    """Box scores say 'Jalen Brunson'; the injury report says 'Brunson, Jalen'."""
    first, _, last = display_name.partition(" ")
    return f"{last}, {first}"


def main():
    df = tc.load_box_scores()
    stars = tc.pick_stars(df)
    status = tc.star_status_by_game(df, stars)
    games = tc.label_games(df, stars, status)
    star_games = (games[["game_id", "game_date", "season", "team_abbreviation",
                         "star_id", "star_name", "cond"]].drop_duplicates())

    inj = pd.read_csv(HERE.parent / "step2" / "data" / "injury_reports.csv")
    inj = inj[inj.snapshot == "pick"]
    inj["game_date"] = pd.to_datetime(inj["Game Date"], format="%m/%d/%Y")
    inj = inj.rename(columns={"Player Name": "report_name", "Current Status": "status_1pm"})
    inj = inj[["game_date", "report_name", "status_1pm"]].drop_duplicates(["game_date", "report_name"])

    star_games["report_name"] = star_games.star_name.map(to_report_name)
    star_games = star_games.merge(inj, on=["game_date", "report_name"], how="left")
    star_games["status_1pm"] = star_games.status_1pm.fillna("Not listed")
    star_games.drop(columns="report_name").to_csv(HERE / "injury_status.csv", index=False)

    print("Star status on the ~1 PM report, by whether he then sat:")
    print(pd.crosstab(star_games.status_1pm, star_games.cond), "\n")

    pool = star_games[(star_games.season == 2025) & (star_games.cond == "out")
                      & star_games.status_1pm.isin(["Questionable", "Doubtful"])]
    pool = pool.sample(frac=1, random_state=7)            # random order, fixed seed
    pick = pool.groupby("team_abbreviation").head(MAX_PER_TEAM).head(N_GAMES)
    pick = pick.sort_values("game_date")
    pick[["game_id", "game_date", "team_abbreviation", "star_name", "status_1pm"]].to_csv(
        HERE / "games_to_buy.csv", index=False)
    print(f"{len(pool)} eligible games; picked {len(pick)}")
    print(pick[["game_date", "team_abbreviation", "star_name", "status_1pm"]].to_string(index=False))


if __name__ == "__main__":
    main()
