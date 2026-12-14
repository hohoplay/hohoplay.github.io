#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
다크 모드를 쓰는 페이지의 <head> 맨 앞쪽에 '다크 모드 머리말'(짧은 코드 한 덩어리)을 넣는다.

왜 필요한가
  다크 모드를 켜 둔 방문자가 다른 페이지로 넘어갈 때, 그 페이지가 먼저 하얗게 그려졌다가 /theme.js 가 불러와진 뒤에야
  어두워진다(흰색이 잠깐 비침). 머리말이 있으면 다크 모드 방문자에게만 배경을 먼저 어둡게 깔고(본문은 변환이 끝날 때까지
  잠깐 숨김) /theme.js 를 일찍 불러와서 그 깜빡임이 없어진다. 라이트 모드·검색 로봇에게는 아무 영향이 없다.

하는 일
  - 대상 페이지(아래 TARGETS)의 <head> 에 <!-- HP_THEME_HEAD --> ~ <!-- /HP_THEME_HEAD --> 블록을 넣는다.
  - 이미 같은 블록이 있으면 건드리지 않고(커밋 없음), 예전 버전이면 새 것으로 바꾼다. 여러 번 실행해도 결과가 같다.
  - 대상이 아닌 페이지(축제 지도·장소 상세·축제 목록 등)는 손대지 않는다.
  - 새로 만들어지는 글(매거진·블로그)은 다음 실행 때 자동으로 같은 처리를 받는다(워크플로 "Inject Theme Head", 매일 1번 + 수동).
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

VER = '20261214b'
START = '<!-- HP_THEME_HEAD v1 -->'
END = '<!-- /HP_THEME_HEAD -->'
BLOCK = (
    START + '\n'
    '<script>try{if(localStorage.getItem("hp-theme")==="dark"){var d=document.documentElement;d.classList.add("hp-dark","hp-wait");'
    'var l=document.createElement("link");l.rel="stylesheet";l.href="/theme.css?v=' + VER + '";document.head.appendChild(l);'
    'setTimeout(function(){d.classList.remove("hp-wait");if(!window.__hpTheme)d.classList.remove("hp-dark")},2500)}}catch(e){}</script>\n'
    '<style>html.hp-wait{background:#0b1120}html.hp-wait body{visibility:hidden}</style>\n'
    '<script defer src="/theme.js?v=' + VER + '"></script>\n'
    + END + '\n'
)

# 다크 모드 대상 페이지 (theme.js 의 ALLOW 와 같은 범위)
TARGETS = [
    'index.html',
    'terms/index.html', 'privacy/index.html', 'about/index.html', 'partner/index.html', 'contact/index.html', 'guide/index.html',
    'blog/index.html', 'blog/posts/*.html', 'blog/magazine/*.html',
    'festival/index.html', 'festival/tools.html', 'festival/worldcup.html', 'festival/roulette.html', 'festival/pick.html',
    'festival/camping-worldcup.html', 'festival/today-outing.html', 'festival/today-game.html', 'festival/poster.html',
    'festival/plan-guide.html',
    'fortune/*.html', 'fortune/**/*.html', 'dream/*.html', 'dream/**/*.html',
    'game/index.html', 'quiz/index.html', 'vote/index.html',
    'mgame*.html', 'hoya-typing-rpg.html', 'hoho-typing-fps.html', 'hoho-tile-match.html', 'word-puzzle-dungeon.html',
    'jelly-pop-7.html', 'hoya-proverb-typing.html', 'hoho-run.html', 'hoho-racing.html', 'hoho-dash.html',
    'hoho-cherry-blossom-typing.html',
]

# 이전에 손으로 넣었던 2줄(terms/index.html)
OLD_MANUAL = re.compile(
    r'[ \t]*<!-- \[ADD\] 2026-12-14 다크 모드: 저장된 선택을 먼저 적용해 흰 화면 깜빡임 방지 -->\s*'
    r'<script>try\{if\(localStorage\.getItem\("hp-theme"\)==="dark"\)document\.documentElement\.classList\.add\("hp-dark"\)\}catch\(e\)\{\}</script>\s*'
    r'<link rel="stylesheet" href="/theme\.css\?v=20261214a">\s*')
BLOCK_RE = re.compile(r'\n' + re.escape(START).replace(r'v1', r'v\d+') + r'.*?' + re.escape(END) + r'\n', re.S)
HEAD_RE = re.compile(r'<head(\s[^>]*)?>', re.I)
CHARSET_RE = re.compile(r'<meta[^>]+charset[^>]*>', re.I)


def targets():
    seen = set()
    for pat in TARGETS:
        for fp in glob.glob(os.path.join(ROOT, pat), recursive=True):
            rel = os.path.relpath(fp, ROOT).replace(os.sep, '/')
            if os.path.isfile(fp) and rel not in seen:
                seen.add(rel)
                yield rel, fp


def patch(text):
    """새 텍스트를 돌려준다(바뀔 게 없으면 None, 머리말을 넣을 수 없으면 False)."""
    t = OLD_MANUAL.sub('', text)
    t = BLOCK_RE.sub('', t)
    m = HEAD_RE.search(t)
    if not m:
        return False
    pos = m.end()
    cs = CHARSET_RE.search(t, pos, pos + 1500)        # 문자 인코딩 선언 바로 뒤에 둔다(인코딩 선언은 앞쪽에 있어야 함)
    if cs:
        pos = cs.end()
    new = t[:pos] + '\n' + BLOCK + t[pos:]
    return None if new == text else new


def main():
    changed = skipped = failed = 0
    for rel, fp in sorted(targets()):
        with open(fp, encoding='utf-8', newline='') as f:     # 줄바꿈(CRLF/LF)을 그대로 보존
            text = f.read()
        new = patch(text)
        if new is False:
            print('머리말을 넣을 <head> 를 찾지 못함(건너뜀):', rel)
            failed += 1
        elif new is None:
            skipped += 1
        else:
            with open(fp, 'w', encoding='utf-8', newline='') as f:
                f.write(new)
            print('넣음/갱신:', rel)
            changed += 1
    print('완료 — 바뀐 페이지 %d · 이미 최신 %d · 건너뜀 %d' % (changed, skipped, failed))
    return 0


if __name__ == '__main__':
    sys.exit(main())
