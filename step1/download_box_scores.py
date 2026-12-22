"""
Step 1, part A: download player box scores for 2023-24 and 2024-25.

Source: the sportsdataverse "hoopR" project, which publishes ESPN box scores
as free files on GitHub. We use it instead of stats.nba.com because it is one
file per season, needs no API key, and anyone can re-download the exact same
file. ESPN labels a season by the year it ends, so:
    2024 = the 2023-24 season
    2025 = the 2024-25 season

We deliberately do NOT download 2026 (the 2025-26 season). That season is the
one-time holdout test, and we should not look at it until the model is locked.

Run:  python download_box_scores.py
Needs: pandas, pyarrow, requests
"""
from pathlib import Path

import requests

URL = ("https://github.com/sportsdataverse/sportsdataverse-data/releases/"
       "download/espn_nba_player_boxscores/player_box_{season}.parquet")
SEASONS = [2024, 2025]          # 2025-26 (=2026) is held out on purpose
DATA_DIR = Path(__file__).parent / "data"


def main():
    DATA_DIR.mkdir(exist_ok=True)
    for season in SEASONS:
        out = DATA_DIR / f"pb_{season}.parquet"
        if out.exists():
            print(f"{out.name} already downloaded")
            continue
        r = requests.get(URL.format(season=season), timeout=120)
        r.raise_for_status()
        out.write_bytes(r.content)
        print(f"saved {out.name} ({len(r.content) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
