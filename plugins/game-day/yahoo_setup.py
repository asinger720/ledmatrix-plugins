#!/usr/bin/env python3
"""
One-time Yahoo Fantasy sign-in for Game Day, from a terminal on the Pi.

(The easier way is in the web UI: paste the code into Game Day's
yahoo_auth_code setting. Use this if you prefer SSH.)

Run it from the LEDMatrix folder as the same user LEDMatrix runs as:
    cd ~/LEDMatrix && python3 plugin-repos/game-day/yahoo_setup.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import requests  # noqa: E402
from yahoo import YahooFantasy, auth_url  # noqa: E402


def main():
    root = Path.cwd()
    if not (root / "config").is_dir():
        sys.exit("Run this from the LEDMatrix folder (the one with config/ in it).")
    secrets = {}
    try:
        secrets = json.loads((root / "config" / "config_secrets.json").read_text()).get("game-day", {})
    except Exception:
        pass
    cid = secrets.get("yahoo_client_id") or input("Yahoo Client ID: ").strip()
    sec = secrets.get("yahoo_client_secret") or input("Yahoo Client Secret: ").strip()
    sport = secrets.get("fantasy_sport") or "nba"
    try:
        sport = json.loads((root / "config" / "config.json").read_text()).get("game-day", {}).get("fantasy_sport", sport)
    except Exception:
        pass
    y = YahooFantasy(cid, sec, root / "config" / "game-day-yahoo-token.json", game_code=sport)
    print("\n1. Open this link and approve access:\n\n   %s\n" % auth_url(cid))
    code = input("2. Paste the code Yahoo shows you: ").strip()
    y.exchange_code(requests, code)
    m = y.matchup(requests)
    if m["mode"] == "categories":
        w, l, t = m["record"]
        print("\nSigned in. Week %s: %s vs %s, categories %d-%d-%d" % (m["week"], m["me"]["name"],
                                                                     m["opp"]["name"], w, l, t))
    else:
        print("\nSigned in. Week %s: %s %.1f vs %s %.1f" % (m["week"], m["me"]["name"], m["me"]["points"] or 0,
                                                           m["opp"]["name"], m["opp"]["points"] or 0))
    print("Turn on fantasy_enabled in Game Day's settings if it isn't already.")


if __name__ == "__main__":
    main()
