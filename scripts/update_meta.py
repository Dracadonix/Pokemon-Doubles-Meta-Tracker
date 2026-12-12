#!/usr/bin/env python3
"""Fetch the latest Pokémon Champions VGC usage stats from Smogon and write meta_data.json.

Finds the newest monthly folder on smogon.com/stats, picks the newest
gen9championsvgc<year>reg<letters> format in it (best-of-1, ladder cutoff 0),
and parses its usage table. Exits 0 without touching meta_data.json if
nothing suitable is found, so a missing month never breaks the site.
"""
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone

BASE = os.environ.get("SMOGON_STATS_URL", "https://www.smogon.com/stats/").rstrip("/") + "/"
OUT = os.environ.get("META_OUT", "meta_data.json")
CUTOFF = os.environ.get("SMOGON_CUTOFF", "0")
FORMAT_RE = re.compile(r'href="(gen9championsvgc(\d{4})reg([a-z]+))-' + re.escape(CUTOFF) + r'\.txt"')
ROW_RE = re.compile(r"^\s*\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([\d.]+)%")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "doubles-meta-tracker"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def pick_format(month):
    listing = get(f"{BASE}{month}/")
    found = {m.group(1): (m.group(2), m.group(3)) for m in FORMAT_RE.finditer(listing)}
    if not found:
        return None
    # newest year, then latest regulation letters (rega < regma < regmb ...)
    return max(found, key=lambda f: (found[f][0], len(found[f][1]), found[f][1]))


def main():
    months = sorted(set(re.findall(r'href="(\d{4}-\d{2})(?:-DLC\d+)?/"', get(BASE))), reverse=True)
    for month in months[:3]:  # newest month first; fall back if it has no Champions VGC file yet
        fmt = pick_format(month)
        if not fmt:
            continue
        text = get(f"{BASE}{month}/{fmt}-{CUTOFF}.txt")
        usage = {}
        for line in text.splitlines():
            m = ROW_RE.match(line)
            if m:
                usage[m.group(2)] = round(float(m.group(3)), 3)
        battles = re.search(r"Total battles:\s*(\d+)", text)
        if len(usage) < 10:
            print(f"::warning::{fmt} for {month} had only {len(usage)} rows; skipping")
            continue
        reg = re.search(r"reg([a-z]+)$", fmt).group(1).upper()
        data = {
            "format": fmt,
            "regulation": reg[0] + "-" + reg[1:] if len(reg) > 1 else reg,
            "month": month,
            "cutoff": int(CUTOFF),
            "battles": int(battles.group(1)) if battles else None,
            "source": f"{BASE}{month}/{fmt}-{CUTOFF}.txt",
            "last_fetched": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "usage": usage,
        }
        with open(OUT, "w") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
            f.write("\n")
        print(f"Wrote {len(usage)} Pokémon from {data['source']}")
        return 0
    print("::warning::No Champions VGC stats found in the last 3 months; meta_data.json unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
