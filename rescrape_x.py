"""Re-scrape only the X handles that previously got rate-limited (HTTP 429).

Serial + jittered delays + exponential backoff on further 429s.
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

import requests

from scrape import fetch_x, HEADERS  # reuse parser

ROOT = Path(__file__).parent
FILE = ROOT / "artists_enriched.json"


def main():
    with open(FILE) as f:
        artists = json.load(f)

    todo = [
        a for a in artists
        if a.get("x_handle") and not a.get("x_followers")
        and a.get("x_error") in (None, "http:429", "http:503", "no-next-data")
    ]
    print(f"Total: {len(artists)}; to re-fetch X for: {len(todo)}")

    s = requests.Session()
    fixed = 0
    perma_fail = 0
    base_delay = 4.0  # seconds between successful requests
    for i, art in enumerate(todo, 1):
        h = art["x_handle"]
        r = None
        for attempt in range(4):
            r = fetch_x(h, s)
            if r.get("x_error") == "http:429":
                wait = base_delay * (2 ** attempt) + random.uniform(0, 2)
                print(f"  [{i}/{len(todo)}] {art['name'][:30]} 429, sleeping {wait:.1f}s (attempt {attempt+1})", flush=True)
                time.sleep(wait)
                base_delay = min(base_delay * 1.3, 20)
                continue
            break
        art.update(r)
        if r.get("x_followers") is not None and r.get("x_error") is None:
            fixed += 1
            base_delay = max(4.0, base_delay * 0.95)
        elif r.get("x_error") == "http:429":
            perma_fail += 1
        print(f"  [{i}/{len(todo)}] {art['name'][:30]:30s}  X={r.get('x_followers')}  err={r.get('x_error')}  fixed={fixed} fail={perma_fail}  delay={base_delay:.1f}", flush=True)
        time.sleep(base_delay + random.uniform(0, 1.5))
        if i % 10 == 0:
            with open(FILE, "w") as f:
                json.dump(sorted(artists, key=lambda a: a["id"]), f, indent=2, ensure_ascii=False)
            print(f"  -- saved at {i}", flush=True)

    with open(FILE, "w") as f:
        json.dump(sorted(artists, key=lambda a: a["id"]), f, indent=2, ensure_ascii=False)
    print(f"Done. fixed={fixed} perma_fail={perma_fail}")


if __name__ == "__main__":
    main()
