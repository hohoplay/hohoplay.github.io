#!/usr/bin/env python3
"""호호플레이 유튜브 채널의 최신 영상 목록을 data/youtube.json 으로 저장한다.

- 채널 RSS(https://www.youtube.com/feeds/videos.xml?channel_id=...)를 읽는다. API 키 불필요.
- /game/ 페이지의 영상 캐러셀이 이 파일을 읽어 보여 준다.
- 가져오기에 실패하거나 영상이 0개면 기존 파일을 그대로 둔다(덮어쓰지 않음).
- 목록이 바뀌었을 때만 파일을 쓴다(불필요한 커밋 방지).

환경변수(선택): YT_CHANNEL_ID, YT_OUT, YT_FEED_URL(테스트용)
"""
import json
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

CHANNEL_ID = os.environ.get("YT_CHANNEL_ID", "UCR1zAbAlnOE1ylRbEXP2AHA")
OUT = os.environ.get("YT_OUT", "data/youtube.json")
FEED = os.environ.get("YT_FEED_URL") or ("https://www.youtube.com/feeds/videos.xml?channel_id=" + CHANNEL_ID)
LIMIT = 15
NS = {
    "a": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
}
ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def fetch(url):
    last = None
    for n in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; hohoplay-sync/1.0)"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (n + 1))
    raise RuntimeError("feed fetch failed: %s" % last)


def parse(xml_bytes):
    root = ET.fromstring(xml_bytes)
    videos = []
    for e in root.findall("a:entry", NS):
        vid = (e.findtext("yt:videoId", default="", namespaces=NS) or "").strip()
        title = (e.findtext("a:title", default="", namespaces=NS) or "").strip()
        pub = (e.findtext("a:published", default="", namespaces=NS) or "").strip()
        link = ""
        for l in e.findall("a:link", NS):
            if l.get("rel", "alternate") == "alternate":
                link = l.get("href", "")
                break
        if not ID_RE.match(vid) or not title:
            continue
        videos.append({"id": vid, "title": title, "published": pub[:25], "short": "/shorts/" in link})
        if len(videos) >= LIMIT:
            break
    return videos


def main():
    try:
        videos = parse(fetch(FEED))
    except Exception as e:  # noqa: BLE001
        print("::warning::%s — 기존 파일을 유지합니다." % e)
        return 0
    if not videos:
        print("::warning::영상이 0개로 읽혔습니다 — 기존 파일을 유지합니다.")
        return 0

    old = None
    if os.path.exists(OUT):
        try:
            with open(OUT, encoding="utf-8") as f:
                old = json.load(f)
        except Exception:  # noqa: BLE001
            old = None
    if old and old.get("videos") == videos and old.get("channel") == CHANNEL_ID:
        print("변경 없음 (%d개)" % len(videos))
        return 0

    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    payload = {
        "channel": CHANNEL_ID,
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "videos": videos,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("저장: %s (%d개)" % (OUT, len(videos)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
