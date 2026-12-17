#!/usr/bin/env python3
"""Collect recent Pokémon VGC / Champions news from RSS and Atom feeds into news.json.

Each feed is optional: a feed that fails or returns nothing is skipped with a
warning. General Pokémon feeds are filtered to competitive / Champions stories.
If every feed fails, news.json is left unchanged so the site keeps its last news.
"""
import html
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

OUT = os.environ.get("NEWS_OUT", "news.json")
MAX_ITEMS = 30
MAX_AGE_DAYS = 90

# (source name, feed url, keyword filter or None to keep every story)
VGC_WORDS = re.compile(
    r"\b(vgc|champions|doubles|regulation|reg [a-z]|worlds|world championships?|regional|"
    r"international championships?|tournament|play!? pok[eé]mon|mega)\b",
    re.I,
)
GOOGLE_NEWS = (
    "https://news.google.com/rss/search?q=Pokemon+(%22Pokemon+Champions%22+OR+VGC+OR+%22Play+Pokemon%22)"
    "+-site:youtube.com+-site:tradingview.com+when:30d&hl=en-US&gl=US&ceid=US:en"
)
FEEDS = [
    ("Victory Road", "https://victoryroad.pro/feed/", None),
    # Google News titles end in " - Publisher"; the publisher becomes the source
    ("Google News", GOOGLE_NEWS, re.compile(r"pok[eé]mon", re.I)),
]
PER_SOURCE = 15
# Google News also returns social posts, shops and old wiki pages, so only keep
# stories from these publishers
GOOD_PUBLISHERS = re.compile(
    r"^(pokemon\.com|pok[eé]mon|the pok[eé]mon company.*|victory road|nintendo.*|serebii.*|pikalytics|"
    r"rk9.*|pok[eé]beach.*|bulbagarden.*|bulbanews|dexerto|polygon|ign.*|game ?rant|eurogamer.*|"
    r"nintendo life|my nintendo news|gonintendo|siliconera|the gamer|thegamer|vgc ?guide|"
    r"pokemon blog|pok[eé]jungle.*|dot esports|esports\.gg|kotaku|the verge|video games chronicle|vgc)$",
    re.I,
)
SKIP_TITLES = re.compile(r"\b(tcg|trading card|psa \d+|graded|booster|pocket)\b", re.I)

ATOM = "{http://www.w3.org/2005/Atom}"
TAG_RE = re.compile(r"<[^>]+>")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (doubles-meta-tracker news bot)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def clean(text, limit=None):
    text = html.unescape(TAG_RE.sub(" ", text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0] + "…"
    return text


def parse_date(value):
    if not value:
        return None
    value = value.strip()
    try:
        d = parsedate_to_datetime(value)  # RSS: "Tue, 15 Dec 2026 10:00:00 +0000"
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(value.replace("Z", "+00:00"))  # Atom: ISO 8601
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def parse_feed(raw):
    """Yield (title, link, date, summary) from an RSS 2.0 or Atom document."""
    root = ET.fromstring(raw)
    for item in root.iter("item"):  # RSS
        yield (
            item.findtext("title"),
            item.findtext("link"),
            parse_date(item.findtext("pubDate")),
            item.findtext("description"),
        )
    for entry in root.iter(ATOM + "entry"):  # Atom (Reddit)
        link = entry.find(ATOM + "link")
        yield (
            entry.findtext(ATOM + "title"),
            link.get("href") if link is not None else None,
            parse_date(entry.findtext(ATOM + "updated") or entry.findtext(ATOM + "published")),
            entry.findtext(ATOM + "summary") or entry.findtext(ATOM + "content"),
        )


def unchanged(path, data):
    """True when the file already holds the same stories (ignoring the fetch time)."""
    try:
        with open(path) as f:
            old = json.load(f)
    except (OSError, ValueError):
        return False
    return {k: v for k, v in old.items() if k != "last_fetched"} == {k: v for k, v in data.items() if k != "last_fetched"}


def main():
    cutoff = datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)
    items, seen, ok, failed = [], set(), 0, set()
    for source, url, keep in FEEDS:
        try:
            entries = list(parse_feed(get(url)))
        except Exception as e:
            print(f"::warning::Could not read {source} feed: {e}")
            failed.add(source)
            continue
        ok += 1
        count = 0
        for title, link, date, summary in entries:
            title, summary = clean(title), clean(summary, 220)
            if not title or not link or not date or date < cutoff or link in seen:
                continue
            if keep and not (keep.search(title) and VGC_WORDS.search(title + " " + summary)):
                continue
            shown_source = source
            if source == "Google News" and " - " in title:
                title, shown_source = title.rsplit(" - ", 1)
                summary = ""  # Google's summary just repeats the title
                if not GOOD_PUBLISHERS.match(shown_source.strip()) or SKIP_TITLES.search(title):
                    continue
            if title.lower() in seen:
                continue
            seen.add(title.lower())
            if count >= PER_SOURCE:
                break
            seen.add(link)
            count += 1
            items.append({
                "title": title,
                "url": link.strip(),
                "source": shown_source,
                "feed": source,
                "date": date.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "summary": summary,
            })
        print(f"{source}: {count} stories")
    if not ok:
        print("::warning::No news feed could be read; news.json unchanged")
        return 0
    # Keep the last stories of a feed that was down this run, so they don't vanish for an hour
    try:
        with open(OUT) as f:
            old = json.load(f).get("items", [])
    except (OSError, ValueError):
        old = []
    for item in old:
        if item.get("feed", item.get("source")) in failed and item["url"] not in seen and item["date"] >= cutoff.strftime("%Y-%m-%dT%H:%M:%SZ"):
            seen.add(item["url"])
            items.append(item)
    items.sort(key=lambda x: x["date"], reverse=True)
    data = {
        "last_fetched": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "items": items[:MAX_ITEMS],
    }
    if unchanged(OUT, data):
        print("News unchanged")
        return 0
    with open(OUT, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=0)
        f.write("\n")
    print(f"Wrote {len(data['items'])} stories to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
