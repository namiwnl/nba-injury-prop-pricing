"""
Step 3: pull historical player prop lines from DunkAPI for chosen games.

Credits are limited (free tier: 500 a month, about 20 per played game), so:
  * every game is saved to data/props/<game_id>.json and never bought twice;
  * the script first asks DunkAPI what the next game will cost (estimate_only)
    and stops before going over BUDGET.

The API key is read from dunkapi_key.txt (one line). Keep that file out of
any public repo.

Run:  python pull_props.py games_to_buy.csv
      (a CSV with a game_id column, in priority order)
"""
import json
import sys
import time
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).parent
PROPS_DIR = HERE / "data" / "props"
KEY_FILE = HERE / "dunkapi_key.txt"
URL = "https://mcp.dunkapi.com/v1/get_player_props"
BUDGET = 480          # spend cap per run; the free tier is 500 credits a month


def call(key, body):
    r = requests.post(URL, json=body, headers={"x-api-key": key}, timeout=60)
    r.raise_for_status()
    return r.json()["data"]


def main(games_csv):
    key = KEY_FILE.read_text().strip()
    PROPS_DIR.mkdir(parents=True, exist_ok=True)
    spent = 0
    for gid in pd.read_csv(games_csv, dtype={"game_id": str}).game_id:
        out = PROPS_DIR / f"{gid}.json"
        if out.exists():
            continue
        cost = call(key, {"game_id": gid, "estimate_only": True}).get("credits", 20)
        if spent + cost > BUDGET:
            print(f"stopping: next game costs {cost}, spent {spent}")
            break
        data = call(key, {"game_id": gid, "limit": 2000})
        out.write_text(json.dumps(data))
        spent += cost
        print(f"{gid}: {len(data['props'])} prop rows, spent {spent}")
        time.sleep(5)          # stay under the rate limit
    print(f"done, credits spent this run: {spent}")


if __name__ == "__main__":
    main(sys.argv[1])
