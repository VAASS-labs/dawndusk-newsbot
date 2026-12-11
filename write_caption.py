"""Turn ranked stories into short, original wording for the slides and caption.

With an ANTHROPIC_API_KEY, Claude rewrites each story as a short headline, a
one-sentence summary in its own words, a topic tag and a photo search phrase.
Without a key, the bot uses the original headline with a source credit.
"""
import os
import json
import requests
from get_photos import guess_query


def rewrite_with_ai(stories):
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return None
    payload = [{"headline": s["title"], "summary": s["summary"], "sources": s["sources"]}
               for s in stories]
    prompt = (
        "You write for a neutral international news page. For each story below return:\n"
        '"headline": at most 12 words, your own wording\n'
        '"line": one factual sentence, at most 30 words, your own wording\n'
        '"topic": one word such as Politics, Conflict, Economy, Climate, Disaster, Health, Tech, Diplomacy, Sport\n'
        '"image_query": 2-4 words for a stock-photo search that shows the PLACE or THEME, never a '
        'named person (e.g. "Tokyo skyline", "oil refinery", "parliament building")\n'
        "Do not copy phrases, stay strictly neutral, add no facts that are not in the input. "
        "Reply with only a JSON list in the same order.\n\n"
        + json.dumps(payload, ensure_ascii=False)
    )
    try:
        r = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": os.getenv("AI_MODEL", "claude-haiku-5-5"), "max_tokens": 2000,
                  "messages": [{"role": "user", "content": prompt}]},
            timeout=60,
        )
        r.raise_for_status()
        text = r.json()["content"][0]["text"]
        out = json.loads(text[text.find("["): text.rfind("]") + 1])
        if len(out) == len(stories):
            return out
    except Exception as exc:
        print(f"[warn] AI rewrite failed, using headlines: {exc}")
    return None


def prepare_stories(stories):
    ai = rewrite_with_ai(stories)
    for i, s in enumerate(stories):
        a = ai[i] if ai else {}
        s["card_headline"] = a.get("headline") or s["title"]
        s["line"] = a.get("line", "")
        s["topic"] = a.get("topic", "World")
        s["image_query"] = a.get("image_query") or guess_query(s["title"])
    return stories


def build_captions(stories, slot_label, date_label, brand, handle, hashtags, next_time):
    lines = [f"🌍 {brand} | {slot_label} — {date_label}",
             "Today's top world stories 👇", ""]
    for i, s in enumerate(stories, 1):
        lines.append(f"{i}️⃣ {s['card_headline']}")
        if s["line"]:
            lines.append(f"{s['line']}")
        lines.append(f"Source: {', '.join(s['sources'][:3])}")
        lines.append("")
    ask = "💬 Which story matters most to you? Comment the number."
    footer = [ask, f"🔔 Next update at {next_time}. Follow {handle} so you don't miss it.", ""]
    credits = sorted({s["photo_credit"] for s in stories if s.get("photo_credit")})
    if credits:
        footer.append("Representative images. " + "; ".join(credits))
    footer += ["", hashtags]

    links = ["🔗 Read more:"] + [f"{i}. {s['link']}" for i, s in enumerate(stories, 1)] + [""]
    facebook = "\n".join(lines + links + footer)
    instagram = "\n".join(lines + footer)[:2200]  # Instagram caption limit
    return facebook, instagram
