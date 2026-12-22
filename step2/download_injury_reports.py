"""
Step 2: download the NBA's official injury reports for 2023-24 and 2024-25.

Why two snapshots per day
-------------------------
The league posts the report many times a day. To avoid using information we
would not have had (mistake #1 in the plan), we save:
  * 01:30 PM ET  -> "pick time": what a bettor could see early in the day
  * 05:30 PM ET  -> "late": close to tip-off for most games, used only to see
                    how statuses changed, never as an input to a pick.

Source: the `nbainjuries` package, which reads the official PDFs from
ak-static.cms.nba.com. It needs Java on your PATH (`java -version`).

Run:  python download_injury_reports.py
Output: data/injury_reports.csv (one row per player per report)
"""
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
from nbainjuries import injury

HERE = Path(__file__).parent
BOX_DIR = HERE.parent / "step1" / "data"
OUT = HERE / "data" / "injury_reports.csv"
SNAPSHOTS = {"pick": (13, 30), "late": (17, 30)}


def game_dates():
    """Every regular-season game date in 2023-24 and 2024-25 (from step 1 data)."""
    dates = set()
    for season in (2024, 2025):
        d = pd.read_parquet(BOX_DIR / f"pb_{season}.parquet", columns=["game_date", "season_type"])
        dates |= set(pd.to_datetime(d[d.season_type == 2].game_date).dt.date)
    return sorted(dates)


def main():
    OUT.parent.mkdir(exist_ok=True)
    done = pd.read_csv(OUT) if OUT.exists() else pd.DataFrame(columns=["report_date", "snapshot"])
    have = set(zip(done.report_date.astype(str), done.snapshot))
    frames = [done]
    for day in game_dates():
        for name, (hh, mm) in SNAPSHOTS.items():
            if (str(day), name) in have:
                continue
            ts = datetime(day.year, day.month, day.day, hh, mm)
            try:
                df = injury.get_reportdata(ts, return_df=True)
            except Exception as e:          # some reports are missing; note and move on
                print(f"{day} {name}: missing ({type(e).__name__})")
                continue
            df["report_date"], df["snapshot"] = str(day), name
            frames.append(df)
            print(f"{day} {name}: {len(df)} rows")
            time.sleep(0.5)                 # be polite to the NBA's server
        pd.concat(frames, ignore_index=True).to_csv(OUT, index=False)   # save as we go


if __name__ == "__main__":
    main()
