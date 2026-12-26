"""Image hosting + Instagram Graph API publishing."""
from __future__ import annotations

import logging
import shutil
import time
from pathlib import Path

import requests

from . import config as C

log = logging.getLogger(__name__)


class PublishError(RuntimeError):
    pass


# ---------------------------------------------------------------- hosting
def host_image(path: Path, key: str) -> str:
    """Put the JPEG somewhere public and return its URL. Instagram fetches it from there."""
    if not C.PUBLIC_BASE_URL and C.HOST_MODE != "github":
        raise PublishError("IM_PUBLIC_BASE_URL is not set")
    if C.HOST_MODE == "s3":
        import boto3  # only needed for s3 mode
        s3 = boto3.client("s3", endpoint_url=C.S3_ENDPOINT_URL)
        full_key = f"{C.S3_PREFIX}/{key}".lstrip("/")
        s3.upload_file(str(path), C.S3_BUCKET, full_key,
                       ExtraArgs={"ContentType": "image/jpeg", "CacheControl": "public, max-age=86400"})
        url = f"{C.PUBLIC_BASE_URL}/{full_key}"
    elif C.HOST_MODE == "github":
        url = _github_upload(path, key)
    elif C.HOST_MODE == "local":
        dest = Path(C.LOCAL_WEBROOT) / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)
        url = f"{C.PUBLIC_BASE_URL}/{key}"
    else:
        raise PublishError(f"unknown IM_HOST_MODE {C.HOST_MODE}")
    # Instagram's fetch fails opaquely if the URL isn't public; check first.
    for _ in range(5):
        r = requests.head(url, timeout=15, allow_redirects=True)
        if r.status_code == 200 and "image" in r.headers.get("Content-Type", ""):
            return url
        time.sleep(3)
    raise PublishError(f"hosted image not publicly reachable: {url} ({r.status_code})")


def _github_upload(path: Path, key: str) -> str:
    """Commit the image to an 'images' branch of this (public) repo; return its raw URL.

    Uses the GITHUB_TOKEN that GitHub Actions provides, so no extra account or key."""
    import base64
    import os
    repo, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not (repo and token):
        raise PublishError("github hosting needs GITHUB_REPOSITORY and GITHUB_TOKEN (set by GitHub Actions)")
    api = f"https://api.github.com/repos/{repo}"
    h = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    branch = os.environ.get("IM_GITHUB_IMAGE_BRANCH", "images")
    if requests.get(f"{api}/branches/{branch}", headers=h, timeout=30).status_code == 404:
        default = requests.get(api, headers=h, timeout=30).json()["default_branch"]
        sha = requests.get(f"{api}/git/ref/heads/{default}", headers=h, timeout=30).json()["object"]["sha"]
        r = requests.post(f"{api}/git/refs", headers=h, json={"ref": f"refs/heads/{branch}", "sha": sha}, timeout=30)
        if r.status_code >= 400:
            raise PublishError(f"couldn't create {branch} branch: {r.text}")
    rel = f"{C.S3_PREFIX}/{key}".lstrip("/")
    body = {"message": f"image {rel}", "branch": branch,
            "content": base64.b64encode(path.read_bytes()).decode()}
    existing = requests.get(f"{api}/contents/{rel}", headers=h, params={"ref": branch}, timeout=30)
    if existing.status_code == 200:          # same name again (a re-run, or the weekly recap): replace it
        body["sha"] = existing.json()["sha"]
    r = requests.put(f"{api}/contents/{rel}", headers=h, json=body, timeout=60)
    if r.status_code >= 400:
        raise PublishError(f"GitHub upload failed: {r.status_code} {r.text[:200]}")
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{rel}"


# ---------------------------------------------------------------- instagram
ACCOUNT = {"user_id": None, "token": None, "host": None}   # override to post to a second account (the almanac)


def use_account(user_id: str, token: str, host: str | None = None) -> None:
    ACCOUNT.update(user_id=user_id, token=token, host=host)


def refresh_instagram_token(token: str) -> tuple[str, int]:
    """Instagram Login tokens last 60 days; refreshing (once the token is a day old) restarts the clock.
    Returns (new_token, seconds_valid). The new token may differ from the old one, so store it."""
    r = requests.get("https://graph.instagram.com/refresh_access_token",
                     params={"grant_type": "ig_refresh_token", "access_token": token}, timeout=30)
    body = r.json()
    if r.status_code >= 400 or "access_token" not in body:
        raise PublishError(f"token refresh failed: {body.get('error', r.text)}")
    return body["access_token"], int(body.get("expires_in", 0))


def _uid() -> str:
    return ACCOUNT["user_id"] or C.IG_USER_ID


def _api(method: str, path: str, **params) -> dict:
    token = ACCOUNT["token"] or C.IG_ACCESS_TOKEN
    if not (_uid() and token):
        raise PublishError("Instagram user id / access token not set")
    url = f"{ACCOUNT['host'] or C.IG_GRAPH_HOST}/{C.IG_API_VERSION}/{path}"
    params["access_token"] = token
    r = requests.request(method, url, data=params if method == "POST" else None,
                         params=params if method == "GET" else None, timeout=60)
    body = r.json() if r.headers.get("Content-Type", "").startswith(("application/json", "text/javascript")) else {}
    if r.status_code >= 400 or "error" in body:
        raise PublishError(f"{method} {path}: {body.get('error', r.text)}")
    return body


def publish_image(image_url: str, caption: str | None = None, story: bool = False,
                  location_id: str | None = None, alt_text: str | None = None) -> str:
    """Create a media container, wait for it, publish it. Returns the IG media id."""
    params = {"image_url": image_url}
    if story:
        params["media_type"] = "STORIES"
    else:
        if caption:
            params["caption"] = caption[:2200]
        if location_id:
            params["location_id"] = location_id      # feed posts only
        if alt_text:
            params["alt_text"] = alt_text[:1000]     # feed images only (not Stories)
    try:
        cid = _api("POST", f"{_uid()}/media", **params)["id"]
    except PublishError as e:
        extras = [k for k in ("location_id", "alt_text") if k in params]
        if not extras:
            raise
        # Instagram Login (graph.instagram.com) may not accept every optional field; post without them
        log.warning("container failed with %s (%s); retrying without", extras, e)
        for k in extras:
            params.pop(k)
        cid = _api("POST", f"{_uid()}/media", **params)["id"]
    for _ in range(30):  # up to ~90 s
        status = _api("GET", cid, fields="status_code").get("status_code")
        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED"):
            raise PublishError(f"container {cid} status {status}")
        time.sleep(3)
    else:
        raise PublishError(f"container {cid} never finished")
    media_id = _api("POST", f"{_uid()}/media_publish", creation_id=cid)["id"]
    log.info("published %s %s", "story" if story else "post", media_id)
    return media_id


def _wait(cid: str, tries: int = 40) -> None:
    for _ in range(tries):
        status = _api("GET", cid, fields="status_code").get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise PublishError(f"container {cid} status {status}")
        time.sleep(3)
    raise PublishError(f"container {cid} never finished")


def publish_carousel(image_urls: list[str], caption: str, location_id: str | None = None) -> str:
    """Post up to 10 images as one swipeable carousel. Returns the IG media id."""
    children = []
    for url in image_urls[:10]:
        cid = _api("POST", f"{_uid()}/media", image_url=url, is_carousel_item="true")["id"]
        _wait(cid)
        children.append(cid)
    params = {"media_type": "CAROUSEL", "children": ",".join(children), "caption": caption[:2200]}
    if location_id:
        params["location_id"] = location_id
    try:
        cid = _api("POST", f"{_uid()}/media", **params)["id"]
    except PublishError:
        params.pop("location_id", None)
        cid = _api("POST", f"{_uid()}/media", **params)["id"]
    _wait(cid)
    media_id = _api("POST", f"{_uid()}/media_publish", creation_id=cid)["id"]
    log.info("published carousel %s (%d slides)", media_id, len(children))
    return media_id


def trending_audio(search: str | None = None) -> list[dict]:
    """Music Instagram lets apps attach to Reels. No search term = what's trending today.
    Needs a Facebook-Login token for an account linked to a Facebook Page."""
    params = {"audio_type": "music", "user_id": _uid()}
    if search:
        params["search_query"] = search
    return _api("GET", "ig_audio", **params).get("audio", [])


def audio(audio_id: str) -> dict:
    """One song by its Instagram audio id: title, display_artist, duration_in_ms. Raises if it's gone."""
    return {**_api("GET", audio_id, user_id=_uid()), "audio_id": audio_id}


def _wait_container(cid: str) -> None:
    for _ in range(60):                      # video processing: allow up to ~5 minutes
        status = _api("GET", cid, fields="status_code,status").get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            detail = _api("GET", cid, fields="status").get("status")
            raise PublishError(f"reel container {cid} {status}: {detail}")
        time.sleep(5)
    raise PublishError(f"reel container {cid} never finished processing")


def reel_container_from_url(video: Path, params: dict) -> str:
    """Host the MP4 publicly and let Instagram fetch it (the documented route for attaching a song;
    songs sent with a direct upload were silently dropped). Returns a finished container id."""
    url = host_video(video)
    created = _api("POST", f"{_uid()}/media", video_url=url, **params)
    cid = created["id"]
    _wait_container(cid)
    return cid


def publish_story_video(video: Path) -> str:
    """Share an MP4 (9:16, up to 60 s) as a Story, with the video's own sound."""
    cid = reel_container_from_url(video, {"media_type": "STORIES"})
    media_id = _api("POST", f"{_uid()}/media_publish", creation_id=cid)["id"]
    log.info("published story video %s", media_id)
    return media_id


def host_video(video: Path) -> str:
    if C.HOST_MODE != "github":
        raise PublishError("video hosting needs IM_HOST_MODE=github")
    url = _github_upload(video, f"reels/{video.name}")
    for _ in range(5):
        if requests.head(url, timeout=15, allow_redirects=True).status_code == 200:
            return url
        time.sleep(3)
    raise PublishError(f"hosted video not publicly reachable: {url}")


def poll_json(options: list[str]) -> str:
    """Instagram's caption-poll parameter: 2-4 options of 1-25 characters, 200 characters in all."""
    import json
    if not 2 <= len(options) <= 4 or any(not 1 <= len(o) <= 25 for o in options):
        raise ValueError(f"a poll takes 2-4 options of up to 25 characters: {options}")
    out = json.dumps({f"option_{k}": o for k, o in zip("abcd", options)}, ensure_ascii=False, separators=(",", ":"))
    if len(out) > 200:
        raise ValueError(f"poll is {len(out)} characters; the limit is 200")
    return out


def poll_supported(image_url: str) -> str:
    """Does this account's API accept caption polls? Sends a poll that breaks the rules (option D without C),
    which a working poll feature must refuse. No Reel or post can come of it."""
    try:
        cid = _api("POST", f"{_uid()}/media", image_url=image_url, caption="test",
                   poll_attachment='{"option_a":"A","option_b":"B","option_d":"D"}').get("id")
        return f"NOT recognised: the bad poll was ignored (unpublished container {cid})"
    except PublishError as e:
        return f"refused, as it should be if polls work: {e}"


def publish_reel(video: Path, caption: str | None = None, location_id: str | None = None,
                 thumb_offset_ms: int = 3800, audio_id: str | None = None, poll: list[str] | None = None) -> str:
    """Publish an MP4 as a Reel. poll = 2-4 short options for a poll in the caption (Reels with their own
    sound only); if Instagram refuses the poll, the Reel still posts without it.

    With audio_id, the video is hosted and fetched by Instagram with the song attached
    (its own sound turned almost all the way down). Without one, or if that fails, the
    MP4 goes up directly (resumable upload) with its own composed music."""
    import json
    base = {"media_type": "REELS", "share_to_feed": "true", "thumb_offset": str(thumb_offset_ms)}
    if caption:
        base["caption"] = caption[:2200]
    if location_id:
        base["location_id"] = location_id
    if audio_id:
        conf = json.dumps({"audio_id": audio_id, "audio_volume": 100, "video_volume": 1})
        for drop in ([], ["location_id"]):
            try:
                cid = reel_container_from_url(video, {k: v for k, v in {**base, "audio_configuration": conf}.items()
                                                      if k not in drop})
                media_id = _api("POST", f"{_uid()}/media_publish", creation_id=cid)["id"]
                kind = _api("GET", media_id, fields="media_audio_type").get("media_audio_type")
                log.info("published reel %s with song (Instagram reports %s)", media_id, kind)
                if kind != "MUSIC":
                    log.warning("the song didn't take: Instagram shows the Reel's own audio")
                return media_id
            except PublishError as e:
                log.warning("reel with song failed (%s); %s", e,
                            "retrying without location" if not drop else "posting with its own music")
    params = {**base, "upload_type": "resumable"}
    if poll:
        params["poll_attachment"] = poll_json(poll)
    created = None
    for drop in ([], ["location_id"], ["poll_attachment"]):
        if any(k not in params for k in drop):
            continue
        try:
            created = _api("POST", f"{_uid()}/media", **{k: v for k, v in params.items() if k not in drop})
            break
        except PublishError as e:
            log.warning("reel container failed without %s: %s", drop or "anything dropped", e)
            last = e
    if created is None:
        raise last
    cid = created["id"]
    upload_uri = created.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{C.IG_API_VERSION}/{cid}"
    data = video.read_bytes()
    token = ACCOUNT["token"] or C.IG_ACCESS_TOKEN
    r = requests.post(upload_uri, data=data, timeout=300,
                      headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(len(data))})
    if r.status_code >= 400:
        raise PublishError(f"video upload failed: {r.status_code} {r.text[:300]}")
    _wait_container(cid)
    done = _api("POST", f"{_uid()}/media_publish", creation_id=cid)
    media_id = done["id"]
    if done.get("caption_add_on_attachment_status"):
        log.warning("the caption poll didn't attach: %s", done["caption_add_on_attachment_status"])
    log.info("published reel %s", media_id)
    return media_id


def resolve_ig_user(candidate: str, business_id: str | None, username: str | None) -> str:
    """Return the Instagram user ID the publishing API accepts.

    Business settings shows an asset ID that may differ from the API's IG user ID,
    so try the candidate first, then look it up through the business portfolio."""
    try:
        r = _api("GET", candidate, fields="id,username")
        if r.get("username"):
            return r["id"]
    except PublishError as e:
        log.info("id %s not usable directly (%s); looking it up", candidate, e)
    if business_id:
        # instagram_business_accounts returns the IG user IDs the publishing API uses (1784...)
        for edge in ("instagram_business_accounts", "owned_instagram_accounts", "client_instagram_accounts",
                     "instagram_accounts"):
            try:
                for acct in _api("GET", f"{business_id}/{edge}", fields="id,username").get("data", []):
                    if not username or acct.get("username", "").lower() == username.lower().lstrip("@"):
                        try:   # make sure the publishing API accepts this ID
                            if _api("GET", acct["id"], fields="id,username").get("username"):
                                return acct["id"]
                        except PublishError:
                            continue
            except PublishError as e:
                log.info("lookup via %s failed: %s", edge, e)
                continue
    raise PublishError("couldn't find the Instagram account ID; check ALMANAC_IG_USER_ID / ALMANAC_BUSINESS_ID")


def publishing_quota() -> dict:
    return _api("GET", f"{_uid()}/content_publishing_limit", fields="config,quota_usage")


def whoami() -> dict:
    return _api("GET", _uid(), fields="username,name,followers_count")
