"""Collect world headlines from trusted RSS feeds and rank them by importance.

Importance = how many different outlets are covering the same story right now,
plus a small bonus for freshness. A story reported by BBC, Al Jazeera and DW at
the same time is almost always a major international story.
"""
import re
import time
import calendar
import feedparser

FEEDS = {
    "BBC": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "Al Jazeera": "https://www.aljazeera.com/xml/rss/all.xml",
    "DW": "https://rss.dw.com/xml/rss-en-world",
    "France 24": "https://www.france24.com/en/rss",
    "The Guardian": "https://www.theguardian.com/world/rss",
    "NPR": "https://feeds.npr.org/1004/rss.xml",
    "UN News": "https://news.un.org/feed/subscribe/en/news/all/rss.xml",
    "NYT": "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
}

STOPWORDS = set("""a an the and or but of to in on at for from by with as is are was were be been
has have had will would can could says say said after over amid into about up out new news
live latest update updates what why how who this that it its his her their they he she we you
not no more than first last day week year years us uk video watch""".split())

MAX_AGE_HOURS = 12  # only stories since roughly the previous post


def _keywords(text):
    words = re.findall(r"[a-z0-9']+", text.lower())
    return {w.strip("'") for w in words if len(w) > 2 and w not in STOPWORDS}


def _clean(html):
    text = re.sub(r"<[^>]+>", " ", html or "")
    return re.sub(r"\s+", " ", text).strip()


def fetch_items(feeds=FEEDS):
    items = []
    now = time.time()
    for source, url in feeds.items():
        try:
            parsed = feedparser.parse(url, agent="Mozilla/5.0 (newsbot)")
        except Exception as exc:  # one bad feed must not stop the run
            print(f"[warn] {source}: {exc}")
            continue
        if not parsed.entries:
            print(f"[warn] {source}: no stories received ({parsed.get('bozo_exception', 'empty feed')})")
            continue
        for e in parsed.entries[:40]:
            ts = e.get("published_parsed") or e.get("updated_parsed")
            published = calendar.timegm(ts) if ts else now
            if now - published > MAX_AGE_HOURS * 3600:
                continue
            title = _clean(e.get("title", ""))
            if not title:
                continue
            items.append({
                "source": source,
                "title": title,
                "summary": _clean(e.get("summary", ""))[:400],
                "link": e.get("link", ""),
                "published": published,
                "kw": _keywords(title + " " + _clean(e.get("summary", ""))[:200]),
            })
        print(f"[info] {source}: ok")
    return items


def _similar(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def rank_stories(items, already_posted=(), top_n=5):
    """Group items about the same event, score each group, return the best."""
    clusters = []
    for it in sorted(items, key=lambda x: -x["published"]):
        for c in clusters:
            if _similar(it["kw"], c["kw"]) >= 0.5:
                c["items"].append(it)
                c["kw"] |= it["kw"]
                break
        else:
            clusters.append({"items": [it], "kw": set(it["kw"])})

    now = time.time()
    stories = []
    for c in clusters:
        sources = sorted({i["source"] for i in c["items"]})
        newest = max(i["published"] for i in c["items"])
        freshness = max(0.0, 1 - (now - newest) / (MAX_AGE_HOURS * 3600))
        lead = c["items"][0]
        stories.append({
            "title": lead["title"],
            "summary": lead["summary"],
            "link": lead["link"],
            "sources": sources,
            "score": len(sources) * 2 + freshness,
            "kw": c["kw"],
        })

    stories.sort(key=lambda s: -s["score"])
    picked = []
    for s in stories:
        if any(_similar(s["kw"], set(p)) >= 0.6 for p in already_posted):
            continue  # covered in an earlier post
        if any(_similar(s["kw"], p["kw"]) >= 0.5 for p in picked):
            continue
        picked.append(s)
        if len(picked) == top_n:
            break
    return picked
