#!/usr/bin/env python3
"""
fix_old_h1_dolbom.py — 돌봄상식 블로그(bumodolbom.blogspot.com) 옛 글 H1 → H2 일괄 정리 (1회성)
================================================================================
Blogger 테마는 글 제목을 H1으로 출력하는데, 옛 글 본문에도 <h1>이 있어 한 페이지에 H1이 2개로 잡힌다.
이 도구는 발행된(live) 글과 정적 페이지의 본문에서 다음만 바꾼다.
  <h1 ...>  → <h2 ...>
  </h1>     → </h2>
  본문 스타일의 ".hero h1{" → ".hero h2{"
제목, 라벨, 발행일, 주소(URL), 그 밖의 본문 내용은 건드리지 않는다. 초안은 대상이 아니다.

안전장치
  - 연결된 블로그 주소에 'bumodolbom' 이 없으면 아무것도 하지 않고 종료한다(엉뚱한 블로그 수정 방지).
  - 기본은 미리 보기(APPLY=false): 수정하지 않고 대상 목록만 출력한다.
  - <h1> 여는 태그와 닫는 태그 개수가 다른 글은 건드리지 않고 '건너뜀'으로 보고한다.
  - 되돌리기 기능은 없다 — 적용 전 Blogger 설정 → 백업에서 콘텐츠를 받아 둘 것.

환경변수: BLOG_ID(= 돌봄상식 블로그 ID), BLOGGER_REFRESH_TOKEN, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET,
          APPLY("true" 일 때만 실제 수정)
종료 코드: 0 = 정상, 1 = 인증/블로그 불일치/수정 실패가 있음
"""

import os
import re
import sys
import time

import requests

BLOG_ID       = os.environ.get("BLOG_ID", "")
REFRESH_TOKEN = os.environ.get("BLOGGER_REFRESH_TOKEN", "")
CLIENT_ID     = os.environ.get("GOOGLE_CLIENT_ID", "")
CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
APPLY         = os.environ.get("APPLY", "false").strip().lower() == "true"

EXPECTED_URL_PART = "bumodolbom"        # 이 문자열이 블로그 주소에 없으면 중단
API = "https://www.googleapis.com/blogger/v3"
SLEEP_BETWEEN = 0.5

_H1_OPEN_RE  = re.compile(r"<h1(?=[\s>/])", re.I)
_H1_CLOSE_RE = re.compile(r"</h1\s*>", re.I)
_HERO_CSS_RE = re.compile(r"(\.hero\s+)h1(\s*\{)", re.I)


def convert(content):
    """(새 본문, 바뀐 H1 개수, 여는/닫는 태그 개수가 맞는지)를 돌려준다."""
    opens = len(_H1_OPEN_RE.findall(content))
    closes = len(_H1_CLOSE_RE.findall(content))
    if opens == 0 and closes == 0 and not _HERO_CSS_RE.search(content):
        return content, 0, True
    if opens != closes:
        return content, opens, False
    new = _H1_OPEN_RE.sub("<h2", content)
    new = _H1_CLOSE_RE.sub("</h2>", new)
    new = _HERO_CSS_RE.sub(r"\1h2\2", new)
    return new, opens, True


def get_access_token():
    resp = requests.post("https://oauth2.googleapis.com/token", data={
        "grant_type": "refresh_token", "refresh_token": REFRESH_TOKEN,
        "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET,
    })
    if resp.status_code == 200:
        return resp.json().get("access_token", "")
    print(f"❌ Token 발급 실패: {resp.text[:150]}")
    return ""


def list_items(kind, headers):
    """kind = 'posts' | 'pages'. 발행된(live) 항목을 모두 가져온다."""
    items, token = [], None
    while True:
        params = {"status": "live", "maxResults": 500, "fetchBodies": "true",
                  "fields": "nextPageToken,items(id,title,url,content)"}
        if token:
            params["pageToken"] = token
        resp = requests.get(f"{API}/blogs/{BLOG_ID}/{kind}", headers=headers, params=params)
        if resp.status_code != 200:
            raise RuntimeError(f"{kind} 목록 조회 실패({resp.status_code}): {resp.text[:150]}")
        data = resp.json()
        items += data.get("items", [])
        token = data.get("nextPageToken")
        if not token:
            return items


def patch_content(kind, item_id, content, headers):
    url = f"{API}/blogs/{BLOG_ID}/{kind}/{item_id}"
    for attempt in range(1, 4):
        resp = requests.patch(url, headers={**headers, "Content-Type": "application/json"},
                              json={"content": content})
        if resp.status_code in (200, 201):
            return True
        if resp.status_code == 429:
            wait = 30 * attempt
            print(f"   ⏳ 429 — {wait}초 대기 후 재시도 ({attempt}/3)")
            time.sleep(wait)
            continue
        print(f"   ❌ 수정 실패({resp.status_code}): {resp.text[:120]}")
        return False
    return False


def main():
    if not (BLOG_ID and REFRESH_TOKEN and CLIENT_ID and CLIENT_SECRET):
        print("❌ BLOG_ID / BLOGGER_REFRESH_TOKEN / GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET 환경변수가 필요합니다.")
        sys.exit(1)

    token = get_access_token()
    if not token:
        sys.exit(1)
    headers = {"Authorization": f"Bearer {token}"}

    info = requests.get(f"{API}/blogs/{BLOG_ID}", headers=headers, params={"fields": "name,url"})
    if info.status_code != 200:
        print(f"❌ 블로그 정보 조회 실패({info.status_code}): {info.text[:150]}")
        sys.exit(1)
    blog_url = info.json().get("url", "")
    print(f"📚 연결된 블로그: {info.json().get('name', '')} ({blog_url})")
    if EXPECTED_URL_PART not in blog_url:
        print(f"❌ 이 블로그 주소에 '{EXPECTED_URL_PART}' 가 없습니다. 돌봄상식 블로그 ID 가 아닙니다 — 아무것도 수정하지 않고 종료합니다.")
        sys.exit(1)

    print(f"🔧 모드: {'실제 수정(apply=true)' if APPLY else '미리 보기(apply=false, 수정하지 않음)'}")

    targets, skipped, total = [], [], 0
    for kind in ("posts", "pages"):
        items = list_items(kind, headers)
        total += len(items)
        print(f"   · {kind}: 발행된 {len(items)}개 조회")
        for it in items:
            new, n, ok = convert(it.get("content", ""))
            if not ok:
                skipped.append((kind, it))
            elif n > 0 or new != it.get("content", ""):
                targets.append((kind, it, new, n))

    print(f"\n대상: 전체 {total}개 중 H1이 있는 글/페이지 {len(targets)}개, 건너뜀 {len(skipped)}개\n")
    for kind, it, new, n in targets:
        print(f" - [{kind}] H1 {n}개 → H2 · {it.get('title', '')[:40]} · {it.get('url', '')}")
    for kind, it in skipped:
        print(f" ⚠️ 건너뜀(<h1> 여는/닫는 태그 개수 불일치) [{kind}] {it.get('title', '')[:40]} · {it.get('url', '')}")

    if not APPLY:
        print(f"\n미리 보기 끝 — 해당 {len(targets)}개. 이상이 없으면 apply=true 로 다시 실행하세요.")
        sys.exit(0)

    done, failed = 0, 0
    for kind, it, new, n in targets:
        if patch_content(kind, it["id"], new, headers):
            done += 1
            print(f" ✅ 수정 [{kind}] {it.get('title', '')[:40]}")
        else:
            failed += 1
        time.sleep(SLEEP_BETWEEN)

    print(f"\n수정 {done}개 · 실패 {failed}개 · 건너뜀 {len(skipped)}개")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
