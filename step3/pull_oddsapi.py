"""
Step 3b: pull historical teammate prop lines from The Odds API.

Two snapshots answer two different questions:
  * "pick"  = 1:00 PM ET on game day. What a bettor could actually bet while
              the star was still Questionable. To avoid hindsight, we use this
              snapshot for ALL games where the star was Questionable/Doubtful
              at 1 PM, whether he ended up sitting or playing.
  * "close" = 5 minutes before tip-off. Used for games where the star sat,
              to check whether the final price was right and to measure CLV.

Cost (from the docs): 10 credits x markets returned x regions, per snapshot.
We ask for 3 markets (points, rebounds, assists) in the "us" region, so about
30 credits per snapshot. The script stops before going under RESERVE credits.

Every response is saved to data/oddsapi/, so nothing is bought twice.
The key is read from odds_api_key.txt.

Run:  python pull_oddsapi.py
"""
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

HERE = Path(__file__).parent
OUT_DIR = HERE / "data" / "oddsapi"
KEY_FILE = HERE / "odds_api_key.txt"
BASE = "https://api.the-odds-api.com/v4/historical/sports/basketball_nba"
MARKETS = "player_points,player_rebounds,player_assists"
ET = ZoneInfo("America/New_York")
RESERVE = 300          # stop when fewer credits than this remain
N_PICK_SAMPLE = 380    # Questionable games to price at 1 PM (budget limit)


def get(path, key, **params):
    r = requests.get(f"{BASE}/{path}", params=dict(apiKey=key, **params), timeout=60)
    r.raise_for_status()
    return r.json(), int(float(r.headers.get("x-requests-remaining", 0)))


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def plan():
    """Decide which (game, snapshot) pairs to buy, in priority order."""
    s = pd.read_csv(HERE / "injury_status.csv", parse_dates=["game_date"])
    s = s[s.status_1pm.isin(["Questionable", "Doubtful"])]
    s = s.drop_duplicates("game_id")
    sat = s[s.cond == "out"]
    # 1) closing lines for every game where the star sat
    jobs = [(r.game_id, r.game_date, r.team_abbreviation, "close") for r in sat.itertuples()]
    # 2) 1 PM lines for a random sample of ALL Questionable games (sat or played)
    sample = s.sample(n=min(N_PICK_SAMPLE, len(s)), random_state=11)
    jobs += [(r.game_id, r.game_date, r.team_abbreviation, "pick") for r in sample.itertuples()]
    return jobs


def find_event(key, game_date, team_name, cache):
    """Look up The Odds API event id for a team's game on a date (1 credit per date)."""
    d = game_date.date()
    if d not in cache:
        f = OUT_DIR / f"events_{d}.json"
        if f.exists():
            cache[d] = json.loads(f.read_text())
        else:
            when = datetime(d.year, d.month, d.day, 12, 0, tzinfo=ET)
            data, _ = get("events", key, date=iso(when))
            f.write_text(json.dumps(data))
            cache[d] = data
    for ev in cache[d]["data"]:
        if team_name in (ev["home_team"], ev["away_team"]):
            start = datetime.fromisoformat(ev["commence_time"].replace("Z", "+00:00"))
            if start.astimezone(ET).date() == d:
                return ev["id"], start
    return None, None


def main():
    key = KEY_FILE.read_text().strip()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    teams = pd.read_csv(HERE / "team_names.csv")           # ESPN abbreviation -> Odds API name
    name = dict(zip(teams.espn, teams.oddsapi))
    cache, remaining = {}, None
    for game_id, game_date, team, snap in plan():
        out = OUT_DIR / f"{game_id}_{snap}.json"
        if out.exists():
            continue
        if remaining is not None and remaining < RESERVE:
            print(f"stopping: {remaining} credits left")
            break
        ev_id, start = find_event(key, game_date, name[team], cache)
        if ev_id is None:
            print(f"{game_id}: no matching event")
            continue
        d = game_date.date()
        when = (datetime(d.year, d.month, d.day, 13, 0, tzinfo=ET) if snap == "pick"
                else start - timedelta(minutes=5))
        when = min(when, start - timedelta(minutes=5))   # early tip-offs: never after the start
        data, remaining = get(f"events/{ev_id}/odds", key, regions="us", markets=MARKETS,
                              oddsFormat="american", date=iso(when))
        data["espn_game_id"], data["snapshot"] = str(game_id), snap
        out.write_text(json.dumps(data))
        print(f"{game_id} {snap}: saved, {remaining} credits left")
        time.sleep(0.5)


if __name__ == "__main__":
    main()
