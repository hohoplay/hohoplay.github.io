#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
나들이 도구 5개 페이지의 상단 메뉴를 '메인 페이지(index.html)의 상단 메뉴'와 똑같이 맞추는 festival 전용 메뉴 동기화 (여러 번 실행해도 안전).

  대상: festival/worldcup.html · camping-worldcup.html · pick.html · roulette.html · poster.html
  추가(2026-11-12): festival/index.html(아이랑 나들이 지도)에는 상단 메뉴(①)만 넣는다. 도구 탭·리모콘은 지도 화면과 겹쳐 넣지 않는다.

  ① 상단 헤더(HOHO PLAY · 아이랑 · 플레이하기 · 약관·정책 · 🔍 검색 돋보기 — 그룹은 index.html 을 따라감)
       원본 = 메인 페이지 index.html 의 <nav>. 이걸 읽어서 대상 페이지의 <!-- HN_START --> ~ <!-- HN_END --> 구간에 다시 써 넣는다.
       메인 페이지는 메뉴를 버튼+자바스크립트(navigateTo 등)로 열지만 festival 페이지에는 그 함수가 없으므로,
       버튼은 같은 주소로 가는 일반 링크(<a href>)로 바꿔서 넣는다(모양·항목·순서는 그대로).
       🔍 돋보기는 festival 페이지에서는 넣지 않는다(SHOW_SEARCH = False). 켜려면 True 로 바꾸면 메인 페이지 검색창(/#sb-wrap)으로 가는 돋보기가 들어간다.
       → 메인 페이지 메뉴를 바꿔 올리면(index.html 이 올라올 때 자동 실행) 5개 페이지 헤더도 똑같이 바뀐다.
       이 페이지들은 Tailwind 를 쓰지 않으므로, 헤더에 쓰인 클래스만 옮긴 CSS 를 <head> 의
       <!-- HN_CSS_START --> ~ <!-- HN_CSS_END --> 구간에 같이 넣는다.
  ② 헤더 아래 도구 탭(월드컵·캠핑장 월드컵·오늘 어디 갈까?·룰렛·축제 포스터)과 「← 아이랑 나들이 지도 / 🏠 홈」 줄
       (<!-- FZ_NAV_START --> ~ <!-- FZ_NAV_END -->). 처음 실행할 때 기존 상단 링크 줄을 이것으로 바꾼다.
  ③ 우하단 리모콘 버튼 지도·포스터·맨 위·홈 (<!-- FZ_REMOTE_START --> ~ <!-- FZ_REMOTE_END -->).
       '오늘 어디 갈까?'(pick.html)에 있던 옛 리모콘은 이것으로 합친다.

  ④ (SHOW_SEARCH = True 일 때만) 🔍 돋보기가 메인 페이지 검색창으로 이동했을 때 고정 헤더(높이 80px)에 가려지지 않도록,
       index.html 의 '.sb-wrap' 규칙에 scroll-margin-top: 96px 한 줄만 보정한다(이미 있으면 건드리지 않음).

  ⑤ [ADD] 2026-12-24 <head> 의 NAV_BOOT 블록 — 상단 메뉴 모양을 바꾸는 nav-mega.js 와 벨 bell.js 를 페이지가 뜨자마자 불러와 "옛 모양 → 새 모양" 깜빡임을 없앤다
       (5개 도구 페이지에만 넣는다. 블록 내용은 sync_site_nav.py 의 boot_block() 이 한 곳에서 정한다. festival/index.html·map.html·오늘의 기운 페이지는 sync_site_nav.py 가 맞춘다).

  이미 들어간 구간은 새 내용으로 교체하므로 몇 번을 돌려도 결과가 같다.
  원본 메뉴를 못 찾거나 변환하지 못하는 항목이 있으면 아무 파일도 건드리지 않고 오류로 끝낸다.

사용법:  python3 scripts/sync_festival_nav.py          (실제로 고침)
         python3 scripts/sync_festival_nav.py --dry     (고치지 않고 결과만 보여줌)
"""
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sync_site_nav import ensure_boot  # noqa: E402  [ADD] 2026-12-24 상단 메뉴 깜빡임 방지 블록(NAV_BOOT) — 내용은 sync_site_nav.py 한 곳에서만 정한다

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = 'index.html'
PAGE_URL = {'index': '/game/', 'about': '/about/', 'fortune': '/fortune/', 'guide': '/blog/#faq', 'blog': '/blog/',
            'terms': '/terms/', 'privacy': '/privacy/', 'copyright': '/copyright/', 'partner': '/partner/'}
SEARCH_URL = '/#sb-wrap'
SHOW_SEARCH = False   # True 로 바꾸면 🔍 돋보기를 festival 5개 페이지 헤더에 다시 넣는다(기본: 넣지 않음)
TOGGLE_JS = """function toggleMenu() {
    var menu = document.getElementById('mobile-menu');
    var overlay = document.getElementById('menu-overlay');
    var bar1 = document.getElementById('bar1');
    var bar2 = document.getElementById('bar2');
    var bar3 = document.getElementById('bar3');
    if (!menu) return;
    var isOpen = !menu.classList.contains('hidden');
    if (isOpen) {
        menu.classList.add('hidden');
        if (overlay) overlay.style.display = 'none';
        if (bar1) bar1.style.transform = '';
        if (bar2) bar2.style.opacity = '1';
        if (bar3) bar3.style.transform = '';
    } else {
        menu.classList.remove('hidden');
        if (overlay) overlay.style.display = 'block';
        if (bar1) bar1.style.transform = 'translateY(8px) rotate(45deg)';
        if (bar2) bar2.style.opacity = '0';
        if (bar3) bar3.style.transform = 'translateY(-8px) rotate(-45deg)';
    }
}"""
# (파일, 아이콘, 탭 이름, 기존 상단바 종류)
PAGES = [
    ('worldcup.html',         '🏆', '나들이 월드컵',          'topbar'),
    ('camping-worldcup.html', '⛺', '캠핑장 월드컵',          'topbar'),
    ('pick.html',             '🧭', '오늘 어디 갈까?',        'pk'),
    ('roulette.html',         '🎡', '나들이·캠핑장·숲 룰렛', 'topbar'),
    ('poster.html',           '🎪', '축제 포스터',            'pz'),
]
DIR = 'festival'
# [ADD] 2026-12-12: 도구 탭 줄에 들어갈 전체 목록 — 어느 페이지에서 봐도 똑같이 (도구 모음 + 도구 5개 + 일정표 만들기).
#   예전에는 도구 5개만 만들어서, 도구 모음 페이지에만 있던 '도구 모음'·'일정표 만들기' 탭이 다른 페이지에선 사라졌다.
# [ADD] 2026-12-19: '코스 추천 안내'(휴무일·날씨 반영 설명 페이지) 탭을 일정표 만들기 옆에 추가
TAB_ITEMS = [('tools.html', '🧰', '도구 모음')] + [(f, ic, nm) for f, ic, nm, _k in PAGES] + [('plan-guide.html', '🗓️', '일정표 만들기'), ('course-guide.html', '🌦️', '코스 추천 안내')]
# 도구 탭 줄(FZ_NAV)만 맞춰 주는 페이지(헤더·리모콘은 각 페이지가 따로 가짐)
TAB_ONLY_PAGES = ['tools.html', 'plan-guide.html', 'course-guide.html']
# [ADD] 2026-12-14: 상단 메뉴(헤더)만 맞춰 주는 페이지 — 도구 탭·리모콘 없이 공통 헤더만(오늘의 기운 맞춤 나들이)
HN_ONLY_PAGES = ['today-outing.html', 'today-game.html']

HN_CSS = r'''<!-- HN_CSS_START -->
<style>
  /* 호호 매거진 등과 같은 상단 메뉴 마크업이 Tailwind 없이도 똑같이 보이도록, 그 마크업의 클래스만 옮긴 CSS */
  nav.hn-std { font-family: -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Malgun Gothic", "Noto Sans KR", sans-serif; line-height: 1.5; text-align: left; }
  nav.hn-std *, nav.hn-std *::before, nav.hn-std *::after { box-sizing: border-box; border: 0 solid #e5e7eb; }
  nav.hn-std a { color: inherit; text-decoration: none; }
  nav.hn-std button { font-family: inherit; font-size: 100%; background: transparent; border: 0; padding: 0; margin: 0; cursor: pointer; color: inherit; }
  nav.hn-std svg { display: block; vertical-align: middle; }
  nav.hn-std div, nav.hn-std span { margin: 0; }
  nav.hn-std.sticky { position: sticky; } nav.hn-std.top-0 { top: 0; } nav.hn-std.z-50 { z-index: 50; }
  nav.hn-std .z-50 { z-index: 50; }
  nav.hn-std.bg-white\/80 { background-color: rgba(255,255,255,.8); }
  nav.hn-std.backdrop-blur-md { -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px); }
  nav.hn-std.border-b { border-bottom-width: 1px; }
  nav.hn-std.shadow-sm { box-shadow: 0 1px 2px 0 rgba(0,0,0,.05); }
  nav.hn-std .max-w-7xl { max-width: 80rem; } nav.hn-std .mx-auto { margin-left: auto; margin-right: auto; }
  nav.hn-std .px-4 { padding-left: 16px; padding-right: 16px; } nav.hn-std .px-2 { padding-left: 8px; padding-right: 8px; }
  nav.hn-std .py-1 { padding-top: 4px; padding-bottom: 4px; } nav.hn-std .py-2 { padding-top: 8px; padding-bottom: 8px; }
  nav.hn-std .py-2\.5 { padding-top: 10px; padding-bottom: 10px; } nav.hn-std .py-3 { padding-top: 12px; padding-bottom: 12px; }
  nav.hn-std .py-4 { padding-top: 16px; padding-bottom: 16px; } nav.hn-std .pb-1 { padding-bottom: 4px; } nav.hn-std .pt-1 { padding-top: 4px; }
  nav.hn-std .flex { display: flex; } nav.hn-std .flex-col { flex-direction: column; } nav.hn-std .block { display: block; }
  nav.hn-std .hidden { display: none; } nav.hn-std .relative { position: relative; } nav.hn-std .absolute { position: absolute; }
  nav.hn-std .justify-between { justify-content: space-between; } nav.hn-std .justify-center { justify-content: center; } nav.hn-std .items-center { align-items: center; }
  nav.hn-std .gap-1 { gap: 4px; } nav.hn-std .gap-1\.5 { gap: 6px; } nav.hn-std .gap-2 { gap: 8px; } nav.hn-std .gap-3 { gap: 12px; }
  nav.hn-std .space-x-2 > :not([hidden]) ~ :not([hidden]) { margin-left: 8px; }
  nav.hn-std .space-y-1 > :not([hidden]) ~ :not([hidden]) { margin-top: 4px; }
  nav.hn-std .h-20 { height: 80px; } nav.hn-std .h-12 { height: 48px; } nav.hn-std .h-10 { height: 40px; } nav.hn-std .h-0\.5 { height: 2px; }
  nav.hn-std .w-12 { width: 48px; } nav.hn-std .w-10 { width: 40px; } nav.hn-std .w-6 { width: 24px; } nav.hn-std .w-40 { width: 160px; } nav.hn-std .w-44 { width: 176px; } nav.hn-std .w-48 { width: 192px; } nav.hn-std .w-52 { width: 208px; } nav.hn-std .w-56 { width: 224px; } nav.hn-std .w-60 { width: 240px; } nav.hn-std .w-64 { width: 256px; } nav.hn-std .w-full { width: 100%; }
  nav.hn-std .left-0 { left: 0; } nav.hn-std .right-0 { right: 0; } nav.hn-std .top-full { top: 100%; } nav.hn-std .mt-2 { margin-top: 8px; } nav.hn-std .my-2 { margin-top: 8px; margin-bottom: 8px; }
  nav.hn-std .bg-white { background-color: #fff; } nav.hn-std .bg-indigo-600 { background-color: #4f46e5; } nav.hn-std .bg-slate-700 { background-color: #334155; } nav.hn-std .bg-indigo-50 { background-color: #eef2ff; }
  nav.hn-std .text-white { color: #fff; } nav.hn-std .text-indigo-600 { color: #4f46e5; } nav.hn-std .text-violet-500 { color: #8b5cf6; }
  nav.hn-std .text-slate-400 { color: #94a3b8; } nav.hn-std .text-slate-500 { color: #64748b; } nav.hn-std .text-slate-600 { color: #475569; } nav.hn-std .text-slate-700 { color: #334155; }
  nav.hn-std .text-2xl { font-size: 24px; line-height: 32px; } nav.hn-std .text-sm { font-size: 14px; line-height: 20px; } nav.hn-std .text-xs { font-size: 12px; line-height: 16px; }
  nav.hn-std .font-black { font-weight: 900; } nav.hn-std .font-bold { font-weight: 700; } nav.hn-std .text-left { text-align: left; }
  nav.hn-std .uppercase { text-transform: uppercase; } nav.hn-std .tracking-tighter { letter-spacing: -.05em; }
  nav.hn-std .rounded-xl { border-radius: 12px; } nav.hn-std .rounded-2xl { border-radius: 16px; }
  nav.hn-std .border { border-width: 1px; } nav.hn-std .border-t { border-top-width: 1px; } nav.hn-std .border-slate-100 { border-color: #f1f5f9; }
  nav.hn-std .shadow-lg { box-shadow: 0 10px 15px -3px rgba(0,0,0,.1), 0 4px 6px -4px rgba(0,0,0,.1); }
  nav.hn-std .shadow-xl { box-shadow: 0 20px 25px -5px rgba(0,0,0,.1), 0 8px 10px -6px rgba(0,0,0,.1); }
  nav.hn-std .shadow-indigo-200 { box-shadow: 0 20px 25px -5px rgba(199,210,254,1), 0 8px 10px -6px rgba(199,210,254,1); }
  nav.hn-std .opacity-0 { opacity: 0; } nav.hn-std .invisible { visibility: hidden; }
  nav.hn-std .transition { transition: color .15s, background-color .15s, border-color .15s, opacity .15s, box-shadow .15s, transform .15s; }
  nav.hn-std .transition-all { transition: all .15s; } nav.hn-std .duration-200 { transition-duration: .2s; } nav.hn-std .duration-300 { transition-duration: .3s; }
  nav.hn-std .hover\:bg-indigo-50:hover { background-color: #eef2ff; } nav.hn-std .hover\:bg-slate-100:hover { background-color: #f1f5f9; } nav.hn-std .hover\:bg-slate-50:hover { background-color: #f8fafc; }
  nav.hn-std .hover\:text-indigo-600:hover { color: #4f46e5; } nav.hn-std .hover\:text-slate-600:hover { color: #475569; }
  nav.hn-std .group:hover .group-hover\:opacity-100 { opacity: 1; } nav.hn-std .group:hover .group-hover\:visible { visibility: visible; }
  @media (min-width: 640px) { nav.hn-std .sm\:gap-3 { gap: 12px; } nav.hn-std .sm\:px-6 { padding-left: 24px; padding-right: 24px; } }
  @media (min-width: 768px) { nav.hn-std .md\:flex { display: flex; } nav.hn-std .md\:hidden { display: none; } }
  @media (min-width: 1024px) { nav.hn-std .lg\:px-8 { padding-left: 32px; padding-right: 32px; } }
</style>
<!-- HN_CSS_END -->
'''

FZ_CSS = '''<!-- FZ_CSS_START -->
<style>
  .fz-nav { margin: 0 0 14px; padding: 12px 0 0; }
  .fz-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; font-size: 14px; font-weight: 700; }
  .fz-row a { color: #4f46e5; text-decoration: none; }
  .fz-tabs { display: flex; gap: 8px; margin-top: 10px; overflow-x: auto; -webkit-overflow-scrolling: touch; padding-bottom: 4px; scrollbar-width: thin; }
  .fz-tab { flex: 0 0 auto; display: inline-block; white-space: nowrap; padding: 8px 14px; border-radius: 999px; border: 1px solid #e2e8f0; background: #fff; color: #475569; font-size: 13px; font-weight: 800; line-height: 1.2; text-decoration: none; }
  .fz-tab:hover { background: #eef2ff; color: #3730a3; }
  .fz-tab[aria-current="page"] { background: #4338ca; border-color: #4338ca; color: #fff; }
  .fz-remote { position: fixed; right: 16px; bottom: 16px; z-index: 40; display: flex; flex-direction: column; gap: 10px; }
  .fz-rbtn { width: 54px; height: 54px; border-radius: 50%; background: #fff; box-shadow: 0 4px 14px rgba(0,0,0,.2); display: flex; flex-direction: column; align-items: center; justify-content: center; text-decoration: none; color: #333; font-size: 20px; line-height: 1; border: none; padding: 0; cursor: pointer; font-family: inherit; }
  .fz-rbtn .lb { font-size: 9px; font-weight: 700; margin-top: 2px; color: #555; }
  .fz-rbtn:hover { background: #eef2ff; }
  html body { padding-bottom: 120px; }
  @media (max-width: 640px) { .fz-remote { right: 12px; bottom: 12px; gap: 7px; } .fz-rbtn { width: 46px; height: 46px; font-size: 16px; } }
</style>
<!-- FZ_CSS_END -->
'''


def read(path):
    with open(path, encoding='utf-8', newline='') as fp:
        return fp.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8', newline='') as fp:
        fp.write(text)


def load_source():
    """메인 페이지(index.html)에서 상단 메뉴(<nav>)를 읽어, festival 페이지용 HN 블록을 만든다."""
    p = os.path.join(ROOT, SOURCE)
    if not os.path.exists(p):
        sys.exit('원본 메뉴 페이지가 없습니다: %s' % SOURCE)
    ref = read(p).replace('\r\n', '\n')
    try:
        a = ref.index('<nav class="bg-white/80')
        b = ref.index('</nav>', a) + len('</nav>')
    except ValueError:
        sys.exit('index.html 에서 상단 메뉴를 찾지 못했습니다(구조가 바뀐 듯). 아무것도 고치지 않았습니다.')
    nav = ref[a:b]
    ov = re.search(r'<div id="menu-overlay"[^\n]*</div>', ref)
    if not ov or 'id="mobile-menu"' not in nav or 'id="menu-btn"' not in nav:
        sys.exit('index.html 상단 메뉴 구조가 예상과 다릅니다(모바일 메뉴/오버레이). 아무것도 고치지 않았습니다.')
    # 로고: onclick 이 걸린 <div> → 일반 링크 <a href="/">
    nav, n = re.subn(r'<div class="([^"]*?)\s*cursor-pointer" onclick="location\.href=\'/\'">([\s\S]*?</span>)\s*</div>',
                     lambda m: '<a href="/" class="%s">%s\n            </a>' % (m.group(1).strip(), m.group(2)), nav, count=1)
    if n != 1:
        sys.exit('index.html 로고 부분을 변환하지 못했습니다. 아무것도 고치지 않았습니다.')
    # 메뉴 버튼(자바스크립트로 이동) → 같은 주소로 가는 일반 링크. 햄버거(toggleMenu())만 버튼으로 둔다.
    bad = []

    def conv(m):
        attrs, label = m.group(1), m.group(2)
        oc = re.search(r'onclick="([^"]*)"', attrs)
        if not oc:
            return m.group(0)                      # 드롭다운 제목 버튼 등: 그대로
        act = oc.group(1).strip()
        if act == 'toggleMenu()':
            return m.group(0)                      # 햄버거: 그대로
        url = None
        mm = re.fullmatch(r"(?:toggleMenu\(\);\s*)?(?:navigateTo|mobileNav)\('(\w+)'\)", act)
        if mm:
            url = PAGE_URL.get(mm.group(1), '/%s/' % mm.group(1))
        else:
            mm = re.fullmatch(r"(?:toggleMenu\(\);\s*)?location\.href\s*=\s*'([^']+)'", act)
            if mm:
                url = mm.group(1)
            elif act == 'shFocusBar()':
                url = SEARCH_URL
        if not url:
            bad.append(act)
            return m.group(0)
        a2 = re.sub(r'\s*onclick="[^"]*"', '', attrs)
        a2 = re.sub(r'\s*type="button"', '', a2)
        c = re.search(r'class="([^"]*)"', a2)
        if c and not re.search(r'(^|\s)(block|flex)(\s|$)', c.group(1)):
            a2 = a2.replace(c.group(0), 'class="block %s"' % c.group(1), 1)
        return '<a href="%s"%s>%s</a>' % (url, a2, label)

    nav = re.sub(r'<button((?:\s[^>]*)?)>([\s\S]*?)</button>', conv, nav)
    left = [x for x in re.findall(r'onclick="([^"]*)"', nav) if x.strip() != 'toggleMenu()']
    if bad or left:
        sys.exit('변환하지 못한 메뉴 동작이 있습니다: %s. 아무것도 고치지 않았습니다.' % sorted(set(bad + left)))
    # [2026-11-12] 메인 메뉴에 새 Tailwind 클래스가 생기면(예: 드롭다운 너비 w-48) 이 CSS 에 없어 모양이 달라진다. 미리 알려준다.
    _css = HN_CSS
    _used = set()
    for _m in re.finditer(r'class="([^"]*)"', nav):
        _used.update(_m.group(1).split())
    _miss = [c for c in sorted(_used) if c != 'cursor-pointer' and re.sub(r'([:/.\[\]%])', r'\\\1', c) not in _css and ('.' + c) not in _css]
    if _miss:
        print('  ※ 경고: 메인 메뉴에 쓰인 클래스가 HN_CSS 에 없습니다(모양이 달라질 수 있음): %s' % ', '.join(_miss))
    if not SHOW_SEARCH:
        # 🔍 돋보기(주석 + 링크)를 빼고, 오른쪽 묶음에는 햄버거만 남긴다
        nav, n = re.subn(r'[ \t]*<!-- 검색 바로가기 아이콘 -->\s*<a href="%s"[^>]*>[\s\S]*?</a>\s*' % re.escape(SEARCH_URL), '', nav, count=1)
        if n != 1 or SEARCH_URL in nav:
            sys.exit('index.html 에서 돋보기 아이콘을 찾지 못했습니다. 아무것도 고치지 않았습니다.')
    nav = nav.replace('<nav class="bg-white/80', '<nav class="hn-std bg-white/80', 1)
    return '<!-- HN_START -->\n' + nav + '\n' + ov.group(0) + '\n<script>\n' + TOGGLE_JS + '\n</script>\n<!-- HN_END -->'


def fz_nav(cur):
    t = []
    for f, ic, nm in TAB_ITEMS:
        a = ' aria-current="page"' if f == cur else ''
        t.append('<a class="fz-tab" href="/festival/%s"%s>%s %s</a>' % (f, a, ic, html.escape(nm)))
    return ('<!-- FZ_NAV_START -->\n<nav class="fz-nav" aria-label="나들이 도구 메뉴">\n'
            # [REMOVE] 2026-12-12: '← 아이랑 나들이 지도 / 🏠 홈' 줄 삭제 — 상단 메뉴·하단 탭바·우하단 리모콘에 같은 이동이 있어 중복
            '  <div class="fz-tabs">' + ''.join(t) + '</div>\n</nav>\n'
            '<script>(function(){try{var a=document.querySelector(".fz-tab[aria-current]");if(a&&a.parentNode){a.parentNode.scrollLeft=Math.max(0,a.offsetLeft-16);}}catch(e){}})();</script>\n'
            '<!-- FZ_NAV_END -->')


def fz_remote(cur):
    b = ['<!-- FZ_REMOTE_START -->\n<div class="fz-remote" id="fzRemote">',
         '  <a class="fz-rbtn" href="/festival/" aria-label="아이랑 나들이 지도로 가기"><span>🗺️</span><span class="lb">지도</span></a>']
    if cur != 'poster.html':
        b.append('  <a class="fz-rbtn" href="/festival/poster.html" aria-label="축제 포스터로 가기"><span>🎪</span><span class="lb">포스터</span></a>')
    b.append('  <button type="button" class="fz-rbtn" id="fzTopBtn" aria-label="맨 위로 올라가기" onclick="try{window.scrollTo({top:0,behavior:\'smooth\'})}catch(e){window.scrollTo(0,0)}"><span>⬆️</span><span class="lb">맨 위</span></button>')
    b.append('  <a class="fz-rbtn" href="/" aria-label="홈으로 가기"><span>🏠</span><span class="lb">홈</span></a>')
    b.append('</div>\n<!-- FZ_REMOTE_END -->')
    return '\n'.join(b)


def strip(s, keys):
    for k in keys:
        s = re.sub(r'\s*<!-- %s_START -->[\s\S]*?<!-- %s_END -->' % (k, k), '', s)
    return s


def process(s, fname, kind, hn_block):
    """한 페이지의 새 텍스트를 만든다. 못 고치면 (None, 이유)."""
    if s.count('</head>') != 1 or s.count('<body>') != 1:
        return None, '</head> 또는 <body> 위치가 예상과 다름'
    # ② 도구 탭: 이미 있으면 그 자리를 교체, 없으면 기존 상단 링크 줄을 이것으로 바꾼다
    pat_mark = re.compile(r'<!-- FZ_NAV_START -->[\s\S]*?<!-- FZ_NAV_END -->')
    if pat_mark.search(s):
        s = pat_mark.sub(lambda m: fz_nav(fname), s, count=1)
    else:
        pat = {'topbar': r'<div class="topbar">[\s\S]*?</div>', 'pk': r'<div class="pk-top">[\s\S]*?</div>', 'pz': r'<div class="pz-top">[\s\S]*?</div>'}[kind]
        found = re.findall(pat, s)
        if len(found) != 1:
            return None, '기존 상단 링크 줄을 찾지 못함'
        s = re.sub(pat, lambda m: fz_nav(fname), s, count=1)
    # 옛 pick 리모콘은 공통 리모콘으로 합친다
    if kind == 'pk':
        s = re.sub(r'<div class="pk-remote" id="pkRemote">[\s\S]*?</div>\s*', '', s, count=1)
    # ①③ 헤더·리모콘·CSS 는 지우고 새로 넣는다
    s = strip(s, ('HN_CSS', 'HN', 'FZ_CSS', 'FZ_REMOTE'))
    s = s.replace('</head>', HN_CSS + FZ_CSS + '</head>', 1)
    s = s.replace('<body>', '<body>\n' + hn_block + '\n' + fz_remote(fname), 1)
    # [ADD] 2026-12-24 상단 메뉴가 "옛 모양 → 새 모양"으로 바뀌는 깜빡임 방지: <head> 에 NAV_BOOT 블록(nav-mega.js·bell.js 를 바로 불러옴)을 넣거나 맞춘다. 이미 있으면 같은 자리에서 내용만 맞춘다.
    s, _ = ensure_boot(s, force=True)
    return s, None


MAP_PAGE = 'map.html'          # festival/map.html (2026-11-27: 지도 페이지가 index에서 map.html로 이동. index.html은 통합 페이지) — 아이랑 나들이 지도(상단 메뉴만 동기화)
MAP_CSS = '''<!-- HN_MAP_CSS_START -->
<style>
  /* 지도 화면 위에 고정 메뉴(높이 80px)가 붙으므로, 지도·목록 패널 높이에서 그만큼 뺀다 */
  @media (min-width: 769px) {
    .map-wrapper { height: calc(100vh - 80px); height: calc(100dvh - 80px); }
    .today-panel { height: calc(100vh - 80px); height: calc(100dvh - 80px); }
  }
  /* 모바일: 왼쪽에서 열리는 목록 서랍이 메뉴(z-index 50) 밑으로 들어가 닫기 버튼이 가려지지 않게 메뉴 아래에서 시작 */
  @media (max-width: 768px) {
    .today-panel { top: 80px; height: calc(100vh - 80px); height: calc(100dvh - 80px); }
  }
</style>
<!-- HN_MAP_CSS_END -->
'''


def process_map(s, hn_block):
    """festival/index.html: 상단 메뉴(HN)와 높이 보정 CSS 만 넣는다. 못 고치면 (None, 이유)."""
    if s.count('</head>') != 1 or len(re.findall(r'(?m)^<body>\s*$', s)) != 1:
        return None, '</head> 또는 <body> 위치가 예상과 다름'
    s = strip(s, ('HN_CSS', 'HN', 'HN_MAP_CSS'))
    s = s.replace('</head>', HN_CSS + MAP_CSS + '</head>', 1)
    s = re.sub(r'(?m)^<body>[ \t]*$', lambda m: '<body>\n' + hn_block, s, count=1)
    return s, None


def process_hn_only(s, hn_block):
    """헤더(HN)와 헤더 CSS 만 넣는다(도구 탭·리모콘 없음). 못 고치면 (None, 이유)."""
    if s.count('</head>') != 1 or s.count('<body>') != 1:
        return None, '</head> 또는 <body> 위치가 예상과 다름'
    s = strip(s, ('HN_CSS', 'HN'))
    s = s.replace('</head>', HN_CSS + '</head>', 1)
    s = s.replace('<body>', '<body>\n' + hn_block, 1)
    return s, None


def fix_home_anchor(dry):
    """메인 페이지 검색 바(.sb-wrap)가 /#sb-wrap 으로 열릴 때 고정 헤더에 가려지지 않게 한 줄만 보정한다."""
    if not SHOW_SEARCH:
        return                                   # 돋보기를 쓰지 않으면 메인 페이지는 건드리지 않는다
    p = os.path.join(ROOT, SOURCE)
    text = read(p)
    m = re.search(r'\.sb-wrap\s*\{([^}]*)\}', text)
    if not m:
        print('  index.html: .sb-wrap 규칙을 찾지 못해 검색 위치 보정은 건너뜀')
        return
    if 'scroll-margin-top' in m.group(1):
        print('  index.html: 검색 위치 보정 이미 있음')
        return
    body = m.group(1).rstrip()
    if not body.endswith(';'):
        body += ';'
    new_rule = '.sb-wrap {' + body + ' scroll-margin-top: 96px; }'
    print('  index.html: 검색 위치 보정(.sb-wrap scroll-margin-top) 추가')
    if not dry:
        write(p, text[:m.start()] + new_rule + text[m.end():])


def main():
    dry = '--dry' in sys.argv
    hn_block = load_source()
    changed = skipped = 0
    for fname, _ic, _nm, kind in PAGES:
        path = os.path.join(ROOT, DIR, fname)
        if not os.path.exists(path):
            print('  %s: 파일이 없어 건너뜀' % fname)
            skipped += 1
            continue
        old = read(path)
        new, why = process(old, fname, kind, hn_block)
        if new is None:
            print('  %s: 건드리지 않음 (%s)' % (fname, why))
            skipped += 1
            continue
        if new != old:
            changed += 1
            print('  %s: 헤더·도구 탭·리모콘 동기화' % fname)
            if not dry:
                write(path, new)
        else:
            print('  %s: 이미 최신' % fname)
    # 아이랑 나들이 지도(festival/index.html): 상단 메뉴만
    mpath = os.path.join(ROOT, DIR, MAP_PAGE)
    if os.path.exists(mpath):
        old = read(mpath)
        new, why = process_map(old, hn_block)
        if new is None:
            print('  %s: 건드리지 않음 (%s)' % (MAP_PAGE, why))
            skipped += 1
        elif new != old:
            changed += 1
            print('  %s: 상단 메뉴 동기화' % MAP_PAGE)
            if not dry:
                write(mpath, new)
        else:
            print('  %s: 이미 최신' % MAP_PAGE)
    # [ADD] 2026-12-14: 헤더만 맞추는 페이지(오늘의 기운 맞춤 나들이)
    for fname in HN_ONLY_PAGES:
        hpath = os.path.join(ROOT, DIR, fname)
        if not os.path.exists(hpath):
            print('  %s: 파일이 없어 건너뜀' % fname)
            skipped += 1
            continue
        old = read(hpath)
        new, why = process_hn_only(old, hn_block)
        if new is None:
            print('  %s: 건드리지 않음 (%s)' % (fname, why))
            skipped += 1
        elif new != old:
            changed += 1
            print('  %s: 상단 메뉴 동기화' % fname)
            if not dry:
                write(hpath, new)
        else:
            print('  %s: 이미 최신' % fname)
    # 도구 모음·일정표 만들기 페이지: 도구 탭 줄(FZ_NAV)만 같은 내용으로 맞춘다
    pat_mark = re.compile(r'<!-- FZ_NAV_START -->[\s\S]*?<!-- FZ_NAV_END -->')
    for fname in TAB_ONLY_PAGES:
        tpath = os.path.join(ROOT, DIR, fname)
        if not os.path.exists(tpath):
            continue
        old = read(tpath)
        if not pat_mark.search(old):
            print('  %s: 도구 탭 자리(FZ_NAV)를 찾지 못해 건너뜀' % fname)
            continue
        new = pat_mark.sub(lambda m: fz_nav(fname), old, count=1)
        if new != old:
            changed += 1
            print('  %s: 도구 탭 동기화' % fname)
            if not dry:
                write(tpath, new)
        else:
            print('  %s: 이미 최신' % fname)
    fix_home_anchor(dry)
    print('대상 %d개 중 %d개 수정, %d개 건너뜀%s' % (len(PAGES) + 1 + len(HN_ONLY_PAGES), changed, skipped, ' (dry-run: 실제로는 고치지 않음)' if dry else ''))


if __name__ == '__main__':
    main()
