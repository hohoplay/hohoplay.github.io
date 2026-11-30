#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""상세페이지의 "📰 호호매거진 최신 글" 3개를 정적 링크(글자)로 박아 넣는다. (2026-11-30)

예전에는 페이지를 열 때 festival/latest-posts.js 가 글 목록 서버(Worker)에서 최신 3개를 불러와 채웠다.
지금은 아래 LATEST 3개를 페이지 안에 그대로 써 넣는다(자바스크립트·서버 호출 없음 → 검색엔진이 글자로 읽음).

글을 바꾸고 싶을 때(새 매거진 글이 나왔을 때):
  1) 아래 LATEST 3줄(글 번호·제목·날짜)만 고친다. 글 번호 = /blog/magazine/<번호>.html 의 번호.
  2) Actions "Set Magazine Latest" 를 수동 실행하거나, 로컬에서  python scripts/magazine_latest.py  를 돌린다.
     (이미 만들어진 상세페이지 전체를 새 3개로 바꿔 준다. 여러 번 돌려도 결과는 같다.)
  kids-* 상세페이지는 scripts/generate_kids_detail_pages.py 가 다시 만들 때 이 파일을 읽어 같은 3개를 넣는다.

사용:  python scripts/magazine_latest.py            (festival/detail/*.html 전체)
       python scripts/magazine_latest.py --dry-run  (바뀔 파일 수만 보여 주고 저장 안 함)
표준 라이브러리만 쓴다.
"""
import glob
import html as htmllib
import os
import re
import sys

# (글 번호, 제목, 날짜) — 최신순. 2026-11-30 기준.
LATEST = [
    (73, '겨울철 실내 나들이 장소 비교: 2027년 2월 말까지 쓰는 유형별 확인표', '2026.11.28'),
    (70, '도로가 바뀌는 레이싱 게임의 설계: 차선 수와 점수 구간으로 읽기', '2026.11.26'),
    (69, '파밍·루팅·그라인딩 차이와 보상 구조: 코인 숫자로 계산해 보는 게임 성장', '2026.11.26'),
]

WRAP_STYLE = 'max-width:640px;margin:0 auto 16px;padding:0 20px;box-sizing:border-box;'

# 자바스크립트로 채우던 예전 모양(빈 칸 + latest-posts.js)
JS_FORM_RE = re.compile(
    r'<div style="max-width:640px;margin:0 auto 16px;padding:0 20px;box-sizing:border-box;">\s*'
    r'<div class="detail-card" id="latest-magazine"[^>]*></div>\s*</div>\s*'
    r'<script src="/festival/latest-posts\.js[^"]*"[^>]*></script>')
# 이 파일이 넣어 둔 정적 모양(다시 돌릴 때 새 3개로 바꾸기 위한 표시)
STATIC_RE = re.compile(r'<!--mag-static-->.*?<!--/mag-static-->', re.S)


def static_html():
    items = ''.join(
        '<li><a href="/blog/magazine/%d.html" class="detail-link">%s</a><span class="pt-sub">%s</span></li>'
        % (pid, htmllib.escape(title, quote=True), htmllib.escape(date))
        for pid, title, date in LATEST)
    return ('<!--mag-static--><div style="%s">\n'
            '  <div class="detail-card" id="latest-magazine"><h2 class="pt-h2">📰 호호매거진 최신 글</h2>'
            '<ul class="pt-links">%s</ul>'
            '<p style="margin:10px 0 0;"><a href="/blog/" class="detail-link">매거진 전체 보기 →</a></p></div>\n'
            '</div><!--/mag-static-->') % (WRAP_STYLE, items)


def apply(html):
    """html 안의 최신 글 칸을 정적 3개로 바꾼다. (새 html, 바뀌었는지) 를 돌려준다."""
    block = static_html()
    new, n = STATIC_RE.subn(lambda _m: block, html, count=1)
    if not n:
        new, n = JS_FORM_RE.subn(lambda _m: block, html, count=1)
    return new, bool(n) and new != html


def main():
    dry = '--dry-run' in sys.argv
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
    files = sorted(glob.glob(os.path.join(root, 'festival', 'detail', '*.html')))
    changed = same = none = 0
    for path in files:
        with open(path, 'r', encoding='utf-8') as fp:
            src = fp.read()
        if 'id="latest-magazine"' not in src:
            none += 1
            continue
        new, did = apply(src)
        if not did:
            same += 1
            continue
        changed += 1
        if not dry:
            with open(path, 'w', encoding='utf-8') as fp:
                fp.write(new)
    print('상세페이지 %d개 검사 — 최신 글 바꿈 %d개 / 이미 같음 %d개 / 해당 칸 없음 %d개%s'
          % (len(files), changed, same, none, ' (dry-run: 저장 안 함)' if dry else ''))


if __name__ == '__main__':
    main()
