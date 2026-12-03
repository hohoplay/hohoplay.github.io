#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/noindex_tour_details.py

[1회성] 관광공사 API로 자동 생성한 숫자 이름 상세 페이지(festival/detail/2760815.html 처럼 숫자.html)
중 '검색 제외' 표시가 빠진 옛 페이지에 noindex 를 넣는다.

배경: scripts/fetch_data.py 는 이 페이지들을 만들 때 <meta name="robots" content="noindex, follow"> 를 넣도록
되어 있다(애드센스 '가치가 별로 없는 콘텐츠' 지적 대응). 그런데 그 규칙이 생기기 전에 만들어진 옛 페이지는
다시 만들지 않아서 표시가 빠진 채 남아 있다. 이 스크립트는 그 빠진 페이지에만 같은 줄을 넣는다.

하는 일
  - festival/detail/ 안에서 파일 이름이 '숫자.html' 인 것만 대상으로 한다. (kids-0306.html 같은 아이랑 나들이 상세는 건드리지 않는다)
  - robots 메타가 아예 없는 페이지: <meta charset> 바로 아래에 <meta name="robots" content="noindex, follow"> 를 넣는다.
  - 이미 noindex 인 페이지: 그대로 둔다.
  - robots 메타가 있는데 noindex 가 아닌 페이지: 그 줄만 noindex, follow 로 바꾼다.
  - 본문·스타일·스크립트·줄바꿈 방식은 건드리지 않는다. 여러 번 실행해도 결과는 같다.
  - noindex, follow 이므로 페이지는 그대로 열리고, 지도에서 들어가는 것에도 영향이 없다(검색 결과에서만 빠진다).

사용법(저장소 루트에서):  python3 scripts/noindex_tour_details.py [--dry-run] [--root 경로]
"""
import os
import re
import sys

ROOT = os.getcwd()
if '--root' in sys.argv:
    ROOT = os.path.abspath(sys.argv[sys.argv.index('--root') + 1])
DRY = '--dry-run' in sys.argv

DETAIL = os.path.join(ROOT, 'festival', 'detail')
META = '<meta name="robots" content="noindex, follow">'
NAME_RE = re.compile(r'^\d+\.html$')
ROBOTS_RE = re.compile(r'<meta\s+name=["\']robots["\'][^>]*>', re.I)
CHARSET_RE = re.compile(r'<meta\s+charset=[^>]*>', re.I)
HEAD_RE = re.compile(r'<head\b[^>]*>', re.I)


def transform(text):
    """(새 텍스트, 상태) — 상태: 'already' / 'added' / 'replaced' / 'skip'"""
    m = ROBOTS_RE.search(text)
    if m:
        if 'noindex' in m.group(0).lower():
            return text, 'already'
        return text[:m.start()] + META + text[m.end():], 'replaced'
    nl = '\r\n' if '\r\n' in text else '\n'
    c = CHARSET_RE.search(text)
    if c:
        return text[:c.end()] + nl + META + text[c.end():], 'added'
    h = HEAD_RE.search(text)
    if h:
        return text[:h.end()] + nl + META + text[h.end():], 'added'
    return text, 'skip'


def main():
    if not os.path.isdir(DETAIL):
        print('festival/detail 폴더가 없습니다 — 할 일이 없습니다.')
        return
    count = {'already': 0, 'added': 0, 'replaced': 0, 'skip': 0}
    skipped = []
    for fn in sorted(os.listdir(DETAIL)):
        if not NAME_RE.match(fn):
            continue
        path = os.path.join(DETAIL, fn)
        with open(path, encoding='utf-8', newline='') as f:
            text = f.read()
        new, st = transform(text)
        count[st] += 1
        if st == 'skip':
            skipped.append(fn)
        elif st != 'already' and not DRY:
            with open(path, 'w', encoding='utf-8', newline='') as f:
                f.write(new)
    print(('[미리보기] ' if DRY else '') + '이미 검색 제외 %d · 새로 넣음 %d · 바꿈 %d · 건너뜀 %d'
          % (count['already'], count['added'], count['replaced'], count['skip']))
    if skipped:
        print('<head>를 찾지 못해 건너뜀:', skipped[:10])


main()
