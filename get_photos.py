"""Find a free-to-use photo for each story.

Photos come from Pexels (free API, free for commercial use). The news outlets'
own photos are NOT used: they belong to the outlets and agencies (Reuters, AP,
Getty...), and reposting them can get your page copyright strikes or taken down.
Each slide is labelled "Representative image" and the photographer is credited.
"""
import io
import os
import re
import requests
from PIL import Image

STOP = {"The", "A", "An", "In", "On", "At", "As", "After", "Over", "Amid", "With", "New", "How", "Why", "What"}


def guess_query(headline):
    """Without AI: use place/organisation names from the headline as the search."""
    caps = [w for w in re.findall(r"[A-Z][a-zA-Z]+", headline) if w not in STOP]
    return " ".join(caps[:2]) or " ".join(headline.split()[:3])


def find_photo(query, used_ids=()):
    key = os.getenv("PEXELS_API_KEY")
    if not key or not query:
        return None
    try:
        r = requests.get("https://api.pexels.com/v1/search",
                         headers={"Authorization": key},
                         params={"query": query, "orientation": "portrait", "per_page": 8},
                         timeout=30)
        r.raise_for_status()
        for p in r.json().get("photos", []):
            if p["id"] in used_ids:
                continue  # don't repeat a photo inside one post
            img = requests.get(p["src"]["large2x"], timeout=60)
            img.raise_for_status()
            return {"image": Image.open(io.BytesIO(img.content)).convert("RGB"),
                    "credit": f"Photo: {p['photographer']} / Pexels", "id": p["id"]}
    except Exception as exc:
        print(f"[warn] photo search failed for '{query}': {exc}")
    return None
