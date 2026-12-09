"""Fetch the newest uploads of Max's subscribed YouTube channels.

Uses each channel's public uploads RSS feed
(https://www.youtube.com/feeds/videos.xml?channel_id=<id>), which lists the
newest 15 uploads and needs no login, cookies or API key.

Shorts: an entry's <link rel="alternate"> is /shorts/<id> for a Short and
/watch?v=<id> for a normal video, so `is_short` comes straight from the feed.
(Adapted from /workspace/mytuber/build_feed.py.)
"""
from __future__ import annotations

import os
import random
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CHANNELS_PATH = os.path.join(BASE_DIR, "data", "channels.json")
FEED_URL = "https://www.youtube.com/feeds/videos.xml?channel_id={cid}"

WORKERS = 12
TIMEOUT = (5, 15)  # (connect, read) seconds
TRIES = 4

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
ATOM = "{http://www.w3.org/2005/Atom}"
YT = "{http://www.youtube.com/xml/schemas/2015}"

_local = threading.local()


def _session() -> requests.Session:
    s = getattr(_local, "session", None)
    if s is None:
        s = requests.Session()
        s.headers.update({"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
        adapter = requests.adapters.HTTPAdapter(pool_connections=4, pool_maxsize=4)
        s.mount("https://", adapter)
        _local.session = s
    return s


def load_channels(path: str = CHANNELS_PATH) -> list[dict]:
    import json

    with open(path, encoding="utf-8") as f:
        channels = json.load(f)
    return [c for c in channels if c.get("channel_id")]


def _get(url: str, tries: int = TRIES):
    """GET with retries and backoff on network errors, 429 and 5xx."""
    delay = 1.0
    last = None
    for attempt in range(tries):
        try:
            r = _session().get(url, timeout=TIMEOUT)
            if r.status_code == 429 or r.status_code >= 500:
                last = f"HTTP {r.status_code}"
                ra = r.headers.get("Retry-After")
                wait = float(ra) if ra and ra.isdigit() else delay + random.random()
                if attempt < tries - 1:
                    time.sleep(min(wait, 10))
                delay *= 2
                continue
            if r.status_code != 200:
                return None, f"HTTP {r.status_code}"
            return r, None
        except requests.RequestException as e:
            last = type(e).__name__
            if attempt < tries - 1:
                time.sleep(delay + random.random() * 0.5)
            delay *= 2
    return None, last


def _parse_ts(p: str | None) -> datetime | None:
    if not p:
        return None
    try:
        d = datetime.fromisoformat(p.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def parse_feed(xml_bytes: bytes) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    out = []
    for e in root.findall(f"{ATOM}entry"):
        vid = e.findtext(f"{YT}videoId")
        if not vid:
            continue
        link = e.find(f"{ATOM}link")
        href = link.get("href", "") if link is not None else ""
        published = _parse_ts(e.findtext(f"{ATOM}published"))
        if published is None:
            continue
        out.append(
            {
                "video_id": vid,
                "title": (e.findtext(f"{ATOM}title") or "").strip(),
                "published": published,
                "feed_channel_name": (e.findtext(f"{ATOM}author/{ATOM}name") or "").strip(),
                "is_short": "/shorts/" in href,
            }
        )
    return out


def fetch_channel(ch: dict) -> tuple[dict, list[dict], str | None]:
    r, err = _get(FEED_URL.format(cid=ch["channel_id"]))
    if r is None:
        return ch, [], err
    try:
        return ch, parse_feed(r.content), None
    except ET.ParseError as e:
        return ch, [], f"parse error: {e}"


def fetch_all(channels: list[dict] | None = None, workers: int = WORKERS) -> dict:
    """Fetch every channel feed concurrently and merge into one newest-first list."""
    if channels is None:
        channels = load_channels()
    t0 = time.monotonic()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(fetch_channel, channels))

    videos, seen = [], set()
    failed, empty = [], []
    for ch, entries, err in results:
        if err:
            failed.append({"name": ch["name"], "channel_id": ch["channel_id"], "error": err})
            continue
        if not entries:
            empty.append(ch["name"])
        for e in entries:
            if e["video_id"] in seen:
                continue
            seen.add(e["video_id"])
            videos.append(
                {
                    "video_id": e["video_id"],
                    "title": e["title"],
                    "published": e["published"],
                    "channel_id": ch["channel_id"],
                    "channel_name": ch["name"],
                    "is_short": e["is_short"],
                }
            )
    videos.sort(key=lambda v: v["published"], reverse=True)
    return {
        "videos": videos,
        "fetched_at": datetime.now(timezone.utc),
        "channels_total": len(channels),
        "feeds_ok": len(channels) - len(failed),
        "failed": failed,
        "empty": empty,
        "elapsed_s": time.monotonic() - t0,
        "shorts_count": sum(v["is_short"] for v in videos),
    }


if __name__ == "__main__":
    res = fetch_all()
    chans_with_videos = len({v["channel_id"] for v in res["videos"]})
    print(
        f"channels {res['channels_total']}, feeds ok {res['feeds_ok']}, failed {len(res['failed'])}, "
        f"empty {len(res['empty'])}, channels with videos {chans_with_videos}; "
        f"videos {len(res['videos'])} (shorts {res['shorts_count']}); {res['elapsed_s']:.1f}s"
    )
    for f in res["failed"][:10]:
        print("  failed:", f)

