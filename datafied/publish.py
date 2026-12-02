"""Publishes an approved carousel through the Instagram Graph API.

Uses a never-expiring system-user token from the Datafied business portfolio, which goes through
graph.facebook.com, and the Instagram account id it is assigned to.
Instagram downloads images itself, so every slide must already be reachable at a public HTTPS URL.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request

GRAPH = "https://graph.facebook.com/v23.0"


class PublishError(RuntimeError):
    pass


def _call(method, path, token, **params):
    params["access_token"] = token
    data = urllib.parse.urlencode(params).encode()
    url = f"{GRAPH}/{path}"
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data.decode()}")
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace").replace(token, "***")
        raise PublishError(f"{method} {path} failed ({e.code}): {body}") from None


def _wait_ready(container_id, token, timeout=300):
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = _call("GET", container_id, token, fields="status_code")["status_code"]
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise PublishError(f"Container {container_id} status {status}")
        time.sleep(5)
    raise PublishError(f"Container {container_id} not ready after {timeout}s")


def check_urls(urls, wait=300):
    """Guard: refuse to publish unless every image is live and is a JPEG. Waits for a fresh push to appear."""
    deadline = time.time() + wait
    for url in urls:
        while True:
            try:
                with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as resp:
                    ctype = resp.headers.get("Content-Type", "")
                    if "jpeg" not in ctype:
                        raise PublishError(f"{url} is not a JPEG ({ctype})")
                    break
            except urllib.error.HTTPError as e:
                if e.code != 404 or time.time() > deadline:
                    raise PublishError(f"{url} is not reachable ({e.code})") from None
                time.sleep(15)


def publish_carousel(user_id, token, image_urls, caption):
    if not 2 <= len(image_urls) <= 10:
        raise PublishError("A carousel needs 2-10 images")
    check_urls(image_urls)
    children = []
    for url in image_urls:
        child = _call("POST", f"{user_id}/media", token, image_url=url, is_carousel_item="true")["id"]
        _wait_ready(child, token)
        children.append(child)
    carousel = _call("POST", f"{user_id}/media", token,
                     media_type="CAROUSEL", children=",".join(children), caption=caption)["id"]
    _wait_ready(carousel, token)
    return _call("POST", f"{user_id}/media_publish", token, creation_id=carousel)["id"]


RUPLOAD = "https://rupload.facebook.com/ig-api-upload/v23.0/{container}"


def upload_reel(user_id, token, video_path, caption, cover_url=None):
    """Creates a Reel container and uploads the video file directly to Instagram (resumable upload), so the
    video never has to be hosted anywhere public. Returns the container id once Instagram has processed it."""
    from pathlib import Path
    params = {"media_type": "REELS", "upload_type": "resumable", "caption": caption, "share_to_feed": "true"}
    if cover_url:
        params["cover_url"] = cover_url
    container = _call("POST", f"{user_id}/media", token, **params)["id"]
    data = Path(video_path).read_bytes()
    req = urllib.request.Request(RUPLOAD.format(container=container), data=data, method="POST", headers={
        "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(len(data))})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            result = json.load(resp)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace").replace(token, "***")
        raise PublishError(f"Reel upload failed ({e.code}): {body}") from None
    if not result.get("success", True):
        raise PublishError(f"Reel upload not accepted: {result}")
    _wait_ready(container, token, timeout=600)  # video processing takes longer than images
    return container


def publish_reel(user_id, token, video_path, caption, cover_url=None):
    container = upload_reel(user_id, token, video_path, caption, cover_url)
    return _call("POST", f"{user_id}/media_publish", token, creation_id=container)["id"]
