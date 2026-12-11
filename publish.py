"""Post the carousel to a Facebook Page and an Instagram professional account (Meta Graph API)."""
import os
import json
import time
import requests

API = f"https://graph.facebook.com/{os.getenv('GRAPH_VERSION', 'v23.0')}"


def _check(r):
    data = r.json()
    if r.status_code >= 400 or "error" in data:
        raise RuntimeError(f"Meta API error: {data.get('error', data)}")
    return data


def post_facebook(image_paths, caption):
    """Upload the slides as unpublished photos, then publish one multi-photo post.
    Returns public image URLs that Instagram can fetch."""
    page_id, token = os.environ["FB_PAGE_ID"], os.environ["FB_PAGE_TOKEN"]
    if len(image_paths) == 1:  # single image: a normal photo post
        with open(image_paths[0], "rb") as f:
            data = _check(requests.post(f"{API}/{page_id}/photos", data={"message": caption, "access_token": token},
                                        files={"source": f}, timeout=120))
        print(f"[ok] Facebook post: {data.get('post_id', data['id'])}")
        img = _check(requests.get(f"{API}/{data['id']}", params={"fields": "images", "access_token": token}, timeout=60))
        return [max(img["images"], key=lambda i: i["width"])["source"]]
    ids, urls = [], []
    for p in image_paths:
        with open(p, "rb") as f:
            pid = _check(requests.post(f"{API}/{page_id}/photos",
                                       data={"published": "false", "access_token": token},
                                       files={"source": f}, timeout=120))["id"]
        ids.append(pid)
        img = _check(requests.get(f"{API}/{pid}", params={"fields": "images", "access_token": token}, timeout=60))
        urls.append(max(img["images"], key=lambda i: i["width"])["source"])

    data = {"message": caption, "access_token": token}
    for n, pid in enumerate(ids):
        data[f"attached_media[{n}]"] = json.dumps({"media_fbid": pid})
    post = _check(requests.post(f"{API}/{page_id}/feed", data=data, timeout=120))
    print(f"[ok] Facebook post: {post['id']}")
    return urls


def _wait_ready(container, token):
    for _ in range(30):
        status = _check(requests.get(f"{API}/{container}",
                                     params={"fields": "status_code", "access_token": token}, timeout=60))
        if status.get("status_code") == "FINISHED":
            return
        if status.get("status_code") == "ERROR":
            raise RuntimeError("Instagram could not process an image")
        time.sleep(5)


def post_instagram(image_urls, caption):
    ig_id, token = os.environ["IG_USER_ID"], os.environ["FB_PAGE_TOKEN"]
    if len(image_urls) == 1:  # single image post
        c = _check(requests.post(f"{API}/{ig_id}/media",
                                 data={"image_url": image_urls[0], "caption": caption, "access_token": token},
                                 timeout=120))["id"]
        _wait_ready(c, token)
        data = _check(requests.post(f"{API}/{ig_id}/media_publish",
                                    data={"creation_id": c, "access_token": token}, timeout=120))
        print(f"[ok] Instagram post: {data['id']}")
        return
    children = []
    for url in image_urls[:10]:  # Instagram carousels allow up to 10 slides
        c = _check(requests.post(f"{API}/{ig_id}/media",
                                 data={"image_url": url, "is_carousel_item": "true", "access_token": token},
                                 timeout=120))["id"]
        _wait_ready(c, token)
        children.append(c)
    carousel = _check(requests.post(f"{API}/{ig_id}/media",
                                    data={"media_type": "CAROUSEL", "children": ",".join(children),
                                          "caption": caption, "access_token": token}, timeout=120))["id"]
    _wait_ready(carousel, token)
    data = _check(requests.post(f"{API}/{ig_id}/media_publish",
                                data={"creation_id": carousel, "access_token": token}, timeout=120))
    print(f"[ok] Instagram post: {data['id']}")
