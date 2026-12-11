"""World news poster: 6:00 AM, 11:00 AM, 6:00 PM and 11:58 PM (India time).

  python main.py --dry-run               # build slides + captions into output/, post nothing
  python main.py                         # build and post to Facebook + Instagram now
  python main.py --wait                  # wait until the exact slot time, then post (used by GitHub)
  python main.py --slot night --dry-run  # preview a specific slot
"""
import os
import json
import time
import argparse
from datetime import datetime, timezone, timedelta

from fetch_news import fetch_items, rank_stories
from write_caption import prepare_stories, build_captions
from get_photos import find_photo
from make_card import make_slides, single_card

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state", "posted.json")

# name, label, hour, minute, text for "next update"
SLOTS = [
    ("sunrise", "Sunrise Brief", 6, 0, "11:00 AM"),
    ("morning", "Morning Brief", 11, 0, "6:00 PM"),
    ("evening", "Evening Brief", 18, 0, "11:58 PM"),
    ("night", "Night Brief", 23, 58, "6:00 AM"),
]


def load_env(path=os.path.join(HERE, "settings.env")):
    """Read settings.env (KEY=value lines) when running on your own computer."""
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def pick_slot(now, forced=None):
    """Return the slot nearest to now and its exact target time (handles runs just after midnight)."""
    best = None
    for name, label, hh, mm, nxt in SLOTS:
        for day in (-1, 0, 1):
            target = (now + timedelta(days=day)).replace(hour=hh, minute=mm, second=0, microsecond=0)
            gap = abs((target - now).total_seconds())
            if (forced and name != forced) or (best and gap >= best[0]):
                continue
            best = (gap, name, label, target, nxt)
    return best[1:]


def main():
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--wait", action="store_true", help="sleep until the exact slot time before posting")
    ap.add_argument("--slot", choices=[s[0] for s in SLOTS])
    args = ap.parse_args()

    brand = os.getenv("BRAND_NAME") or "Dawn & Dusk World"
    handle = os.getenv("HANDLE") or "@dawndusk.world"
    hashtags = os.getenv("HASHTAGS") or "#WorldNews #InternationalNews #GlobalNews #NewsUpdate #DawnDuskWorld"
    tz = timezone(timedelta(minutes=int(os.getenv("UTC_OFFSET_MINUTES", "330"))))  # IST default
    now = datetime.now(tz)
    slot, slot_label, target, next_time = pick_slot(now, args.slot)
    date_label = target.strftime("%d %b %Y")

    # Build everything first, so the post goes out right on time.
    history = json.load(open(STATE)) if os.path.exists(STATE) else []
    stories = rank_stories(fetch_items(), already_posted=[set(h) for h in history],
                           top_n=int(os.getenv("STORIES_PER_POST", "5")))
    if len(stories) < 3:
        print("[stop] Not enough fresh stories found; nothing posted.")
        return

    prepare_stories(stories)
    used = set()
    for s in stories:
        p = find_photo(s["image_query"], used)
        if p:
            s["photo"], s["photo_credit"] = p["image"], p["credit"]
            used.add(p["id"])
    facebook, instagram = build_captions(stories, slot_label, date_label, brand, handle, hashtags, next_time)

    out = os.path.join(HERE, "output")
    os.makedirs(out, exist_ok=True)
    stamp = target.strftime("%Y%m%d_") + slot
    if os.getenv("POST_STYLE", "single") == "carousel":
        slides = make_slides(stories, slot, slot_label, date_label, brand, handle, next_time, out, stamp)
    else:  # one image with all stories (default)
        slides = [os.path.join(out, f"{stamp}.jpg")]
        single_card(stories, slot, slot_label, date_label, brand, handle, next_time).save(slides[0], "JPEG", quality=92)
    open(os.path.join(out, f"{stamp}_facebook.txt"), "w", encoding="utf-8").write(facebook)
    open(os.path.join(out, f"{stamp}_instagram.txt"), "w", encoding="utf-8").write(instagram)
    reel = None
    if os.getenv("MAKE_REEL", "1") == "1":
        from make_reel import build
        from make_card import THEMES
        try:
            reel = build(slides[0], os.path.join(out, f"{stamp}_reel.mp4"), slot_label,
                         THEMES.get(slot, THEMES["morning"])["accent"])
        except Exception as exc:
            print(f"[warn] reel not made: {exc}")
    print(f"[ok] {len(slides)} image(s), {'1 reel, ' if reel else ''}captions saved to output/{stamp}*")

    if args.dry_run:
        print("[dry-run] Nothing was posted.")
        return

    if os.getenv("BUFFER_API_KEY"):  # Buffer: schedule for the exact time, no waiting needed
        from buffer_publish import schedule_brief
        reel_cap = (f"{slot_label}: top 5 world stories in 15 seconds. Follow {handle} for 4 updates a day. "
                    f"{hashtags}")
        schedule_brief(slides[0], reel, facebook, instagram, reel_cap, target)
    else:
        if args.wait:
            delay = (target - datetime.now(tz)).total_seconds()
            if 0 < delay < 3600:
                print(f"[wait] Posting at {target.strftime('%H:%M')} ({int(delay)} s from now)")
                time.sleep(delay)
        from publish import post_facebook, post_instagram
        urls = post_facebook(slides, facebook)
        if os.getenv("IG_USER_ID"):
            post_instagram(urls, instagram)
        if reel:
            from publish import post_facebook_reel, post_instagram_reel
            try:
                video_url = post_facebook_reel(reel, facebook)
                if os.getenv("IG_USER_ID") and video_url:
                    post_instagram_reel(video_url, instagram)
            except Exception as exc:
                print(f"[warn] reel not posted: {exc}")

    history = (history + [sorted(s["kw"]) for s in stories])[-90:]  # remember ~6 days
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(history, open(STATE, "w"))


if __name__ == "__main__":
    main()
