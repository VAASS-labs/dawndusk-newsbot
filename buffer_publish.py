"""Publish the brief (image post + Reel) to Facebook and Instagram through Buffer's API.

Why Buffer: it needs no Meta developer account. Buffer fetches media from a public URL,
so the files are committed to this (public) repo's media/ folder first and the raw
GitHub URLs are handed to Buffer. Posts are SCHEDULED for the exact time, so it does not
matter if GitHub starts the job a few minutes late.
"""
import os
import json
import subprocess
import time
import requests

API = "https://api.buffer.com"
UPLOADS = "https://uploads.buffer.com/uploads/url"


def _headers():
    key = os.environ["BUFFER_API_KEY"].strip()
    bad = sorted({hex(ord(c)) for c in key if ord(c) > 127})
    if bad:
        raise RuntimeError(f"BUFFER_API_KEY secret is not a valid key: {len(key)} chars, non-ASCII codepoints {bad[:5]}. Re-copy the real key from Buffer.")
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def gql(query):
    r = requests.post(API, headers=_headers(), json={"query": query}, timeout=60)
    try:
        data = r.json()
    except ValueError:
        raise RuntimeError(f"Buffer returned non-JSON ({r.status_code}): {r.text[:300]}")
    if r.status_code >= 400 or data.get("errors"):
        raise RuntimeError(f"Buffer API error: {data.get('errors') or data}")
    return data["data"]


def get_org_id():
    return gql("query { account { organizations { id } } }")["account"]["organizations"][0]["id"]


def get_channels(org_id):
    q = 'query { channels(input: {organizationId: %s}) { id name displayName service } }' % json.dumps(org_id)
    return gql(q)["channels"]


def pick_channels(channels):
    """Return {'facebook': id, 'instagram': id}."""
    found = {}
    for c in channels:
        svc = str(c.get("service", "")).lower()
        if svc in ("facebook", "instagram") and svc not in found:
            found[svc] = c["id"]
    return found


def host_media(paths):
    """Commit files to media/ in the repo and return their public raw URLs."""
    repo = os.environ.get("GITHUB_REPOSITORY", "VAASS-labs/dawndusk-newsbot")
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    urls = {}
    os.makedirs("media", exist_ok=True)
    names = []
    for p in paths:
        name = os.path.basename(p)
        if os.path.abspath(os.path.dirname(p)) != os.path.abspath("media"):
            with open(p, "rb") as src, open(os.path.join("media", name), "wb") as dst:
                dst.write(src.read())
        names.append(name)
        urls[p] = f"https://raw.githubusercontent.com/{repo}/{branch}/media/{name}"
    if os.getenv("GITHUB_ACTIONS"):
        run = lambda *a: subprocess.run(a, check=True)
        run("git", "config", "user.name", "newsbot")
        run("git", "config", "user.email", "newsbot@users.noreply.github.com")
        run("git", "add", *[f"media/{n}" for n in names])
        subprocess.run(["git", "commit", "-m", "Add media for scheduled posts"], check=False)
        subprocess.run(["git", "pull", "--rebase", "origin", branch], check=False)
        run("git", "push")
        time.sleep(5)  # let the raw URL become available
    return urls


def upload(url, org_id):
    """Ask Buffer to fetch a public file; returns the asset id."""
    body = {"url": url, "metadata": {"name": url.rsplit("/", 1)[-1], "organizationId": org_id}}
    last = None
    for attempt in range(6):
        r = requests.post(UPLOADS, headers={**_headers(), "Prefer": "wait=50"}, json=body, timeout=120)
        if r.status_code in (200, 202):
            data = r.json()
            asset_id = data["id"]
            if r.status_code == 202:
                time.sleep(20)  # still downloading; Buffer finishes it in the background
            return asset_id
        last = f"{r.status_code} {r.text[:200]}"
        time.sleep(10 * (attempt + 1))  # raw.githubusercontent may lag right after a push
    raise RuntimeError(f"Buffer upload failed for {url}: {last}")


def _create(channel_id, text, kind, asset_id, due_iso, meta):
    asset = f'{{video: {{id: {json.dumps(asset_id)}}}}}' if kind == "video" else f'{{image: {{id: {json.dumps(asset_id)}}}}}'
    q = ("mutation { createPost(input: {text: %s, channelId: %s, schedulingType: automatic, "
         "mode: customScheduled, dueAt: %s, assets: [%s], metadata: %s}) { "
         "... on PostActionSuccess { post { id } } ... on MutationError { message } } }") % (
        json.dumps(text), json.dumps(channel_id), json.dumps(due_iso), asset, meta)
    res = gql(q)["createPost"]
    if "message" in res:
        raise RuntimeError(f"Buffer refused the post: {res['message']}")
    return res["post"]["id"]


def schedule_brief(image_path, reel_path, fb_caption, ig_caption, reel_caption, due_dt):
    """due_dt: timezone-aware datetime. Schedules 2 posts per platform (image + Reel)."""
    from datetime import timezone, datetime, timedelta
    now = datetime.now(due_dt.tzinfo)
    if due_dt < now + timedelta(minutes=3):  # manual run: post ~3 minutes from now
        due_dt = now + timedelta(minutes=3)
    due = due_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    org = get_org_id()
    ch = pick_channels(get_channels(org))
    if not ch:
        raise RuntimeError("No Facebook/Instagram channel found in Buffer")
    # Reels only by default (set POST_IMAGE=1 to also post the still image).
    want_image = os.getenv("POST_IMAGE", "0") == "1" or not reel_path
    files = ([image_path] if want_image else []) + ([reel_path] if reel_path else [])
    urls = host_media(files)
    img_id = upload(urls[image_path], org) if want_image else None
    vid_id = upload(urls[reel_path], org) if reel_path else None
    done = []
    jobs = []
    if "facebook" in ch:
        if img_id:
            jobs.append(("Facebook post", ch["facebook"], fb_caption, "image", img_id, "{facebook: {type: post}}"))
        if vid_id:
            jobs.append(("Facebook Reel", ch["facebook"], fb_caption, "video", vid_id, "{facebook: {type: reel}}"))
    if "instagram" in ch and os.getenv("POST_INSTAGRAM", "0") == "1":  # Facebook only unless POST_INSTAGRAM=1
        if img_id:
            jobs.append(("Instagram post", ch["instagram"], ig_caption, "image", img_id,
                         "{instagram: {type: post, shouldShareToFeed: true}}"))
        if vid_id:
            jobs.append(("Instagram Reel", ch["instagram"], ig_caption, "video", vid_id,
                         "{instagram: {type: reel, shouldShareToFeed: true}}"))
    for label, cid, text, kind, aid, meta in jobs:
        try:
            pid = _create(cid, text, kind, aid, due, meta)
            print(f"[ok] scheduled {label} for {due} (id {pid})")
            done.append(label)
        except Exception as exc:
            print(f"[warn] {label} failed: {exc}")
    if not done:
        raise RuntimeError("Nothing could be scheduled")
    return done
