# -*- coding: utf-8 -*-
"""
기존 글·페이지 본문에 남아 있는 <h1> 을 <h2> 로 바꾸는 1회성 스크립트.
- 이유: 블로거 테마가 글 제목에 H1을 쓰므로 본문의 H1까지 있으면 한 페이지에 H1이 2개가 된다(네이버 진단 경고).
- 새 글은 이미 수정된 create_post.py / create_knowledge.py 가 <h2> 로 만든다. 이 스크립트는 예전에 발행된 글만 정리한다.
- 기본은 미리보기(DRY RUN): 바꿀 글 목록만 출력하고 아무것도 수정하지 않는다.
- APPLY=true 로 실행해야 실제 수정(PATCH)한다. 본문 content만 바꾸고 제목·라벨·발행일·주소는 건드리지 않는다.
- 바꾸는 것: <h1 ...> → <h2 ...>, </h1> → </h2>, 본문 안 스타일의 '.hero h1{' → '.hero h2{'
"""
import os, re, sys, time, json
import urllib.request, urllib.parse, urllib.error

BLOG_ID       = os.environ.get("BLOG_ID", "")
REFRESH_TOKEN = os.environ.get("BLOGGER_REFRESH_TOKEN", "")
CLIENT_ID     = os.environ.get("GOOGLE_CLIENT_ID", "")
CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
APPLY = os.environ.get("APPLY", "false").lower() == "true"

_OPEN  = re.compile(r"<h1(?=[\s>])", re.I)
_CLOSE = re.compile(r"</h1\s*>", re.I)
_CSS   = re.compile(r"\.hero\s+h1(?=\s*\{)", re.I)

def fix_h1(html):
    n = len(_OPEN.findall(html))
    if not n:
        return html, 0
    html = _OPEN.sub("<h2", html)
    html = _CLOSE.sub("</h2>", html)
    html = _CSS.sub(".hero h2", html)
    return html, n

def http(url, data=None, method="GET", headers=None):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8") or "{}")

def token():
    body = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": REFRESH_TOKEN,
                                   "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET}).encode()
    return http("https://oauth2.googleapis.com/token", data=body, method="POST",
                headers={"Content-Type": "application/x-www-form-urlencoded"})["access_token"]

def run(kind, auth):
    """kind: 'posts' 또는 'pages'"""
    page, total, hit, done, fail = None, 0, 0, 0, 0
    base = f"https://www.googleapis.com/blogger/v3/blogs/{BLOG_ID}/{kind}"
    while True:
        q = {"fetchBodies": "true", "maxResults": "50", "status": "live",
             "fields": "nextPageToken,items(id,title,url,content)"}
        if page: q["pageToken"] = page
        res = http(base + "?" + urllib.parse.urlencode(q), headers=auth)
        for p in res.get("items", []):
            total += 1
            new, n = fix_h1(p.get("content", ""))
            if not n:
                continue
            hit += 1
            print(f"  · [{kind}] {p['title'][:40]} — H1 {n}개 → H2  ({p.get('url','')})")
            if APPLY:
                try:
                    http(f"{base}/{p['id']}", data=json.dumps({"content": new}).encode("utf-8"),
                         method="PATCH", headers={**auth, "Content-Type": "application/json"})
                    done += 1
                except urllib.error.HTTPError as e:
                    fail += 1
                    print(f"    ❌ 수정 실패 {e.code}: {e.read().decode('utf-8','ignore')[:150]}")
                time.sleep(0.5)
        page = res.get("nextPageToken")
        if not page: break
    print(f"  → {kind}: 검사 {total}개 · 해당 {hit}개" + (f" · 수정 {done}개 · 실패 {fail}개" if APPLY else " (미리보기라 수정 없음)"))
    return fail

def main():
    if not (BLOG_ID and REFRESH_TOKEN and CLIENT_ID and CLIENT_SECRET):
        print("❌ BLOG_ID / BLOGGER_REFRESH_TOKEN / GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET 필요"); sys.exit(1)
    auth = {"Authorization": f"Bearer {token()}"}
    print("▶ 모드:", "실제 수정(APPLY)" if APPLY else "미리보기(DRY RUN) — 수정하지 않음")
    fail = run("posts", auth) + run("pages", auth)
    print("\n✅ 완료")
    if fail: sys.exit(1)

if __name__ == "__main__":
    main()
