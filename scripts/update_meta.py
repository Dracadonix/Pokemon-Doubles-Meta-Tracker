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


# How many entries to keep per section of the moveset file
SET_LIMITS = {"abilities": 3, "items": 5, "moves": 8, "tera types": 3, "teammates": 6}
PCT_LINE_RE = re.compile(r"^\s*\|\s*(.+?)\s+\+?([\d.]+)%\s*\|\s*$")
BORDER_RE = re.compile(r"^\s*\+-+\+\s*$")


def parse_movesets(text):
    """Parse a Smogon moveset .txt into {pokemon: {section: [[name, pct], ...]}}.

    Each Pokémon is a run of +----+ delimited blocks: the first holds its name,
    the next its raw counts, then one block per section (Abilities, Items,
    Moves, Teammates, ...) whose first line is the heading.
    """
    sets, blocks, cur = {}, [], []
    for line in text.splitlines():
        if BORDER_RE.match(line):
            if cur:
                blocks.append(cur)
            cur = []
        elif line.strip().startswith("|"):
            cur.append(line.strip().strip("|").strip())
    if cur:
        blocks.append(cur)

    name = None
    for i, block in enumerate(blocks):
        # A name block is a single line followed by a "Raw count" block
        if len(block) == 1 and i + 1 < len(blocks) and blocks[i + 1] and blocks[i + 1][0].startswith("Raw count"):
            name = block[0]
            sets[name] = {}
            continue
        if not name or not block:
            continue
        heading = block[0].lower()
        if heading not in SET_LIMITS:
            continue
        entries = []
        for line in block[1:]:
            m = PCT_LINE_RE.match("| " + line + " |")
            if not m or m.group(1) in ("Other", "Nothing"):
                continue
            entries.append([m.group(1), round(float(m.group(2)), 1)])
        sets[name][heading.replace(" ", "_")] = entries[: SET_LIMITS[heading]]
    return sets


def fetch_sets(month, fmt):
    try:
        return parse_movesets(get(f"{BASE}{month}/moveset/{fmt}-{CUTOFF}.txt"))
    except Exception as e:  # sets are a bonus; never block the usage update on them
        print(f"::warning::Could not load movesets: {e}")
        return {}


def unchanged(path, data):
    """True when the file already holds the same stats (ignoring the fetch time)."""
    try:
        with open(path) as f:
            old = json.load(f)
    except (OSError, ValueError):
        return False
    return {k: v for k, v in old.items() if k != "last_fetched"} == {k: v for k, v in data.items() if k != "last_fetched"}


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
            "sets": {k: v for k, v in fetch_sets(month, fmt).items() if k in usage},
        }
        if unchanged(OUT, data):
            print(f"No new data in {data['source']}")
            return 0
        with open(OUT, "w") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
        print(f"Wrote {len(usage)} Pokémon and {len(data['sets'])} sets from {data['source']}")
        return 0
    print("::warning::No Champions VGC stats found in the last 3 months; meta_data.json unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
