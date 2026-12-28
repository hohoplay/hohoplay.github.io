# -*- coding: utf-8 -*-
"""
generate_community_posts.py

Cloudflare Worker(D1 DB)에 저장된 커뮤니티 게시글(공지사항/업데이트/게임소개)을
불러와서, 게시글마다 진짜 정적 HTML 페이지(blog/posts/{id}.html)를 생성합니다.

GitHub Pages는 완전한 정적 호스팅이라 서버가 요청마다 새로 렌더링해줄 수 없기
때문에, 이 스크립트를 GitHub Actions로 주기적으로 돌려서 "빌드 타임에 미리
정적 페이지를 만들어두는" 방식으로 크롤러 노출 문제를 해결합니다.

이 스크립트가 하는 일:
1. Worker API에서 전체 게시글 목록 + 각 게시글 상세 내용을 가져온다
2. blog/posts/{id}.html 정적 페이지를 생성한다 (매 실행마다 전체 글을 항상 최신
   템플릿/공통 헤더로 다시 렌더링한다 — 게시글 '내용'은 등록 후 바뀌지 않지만, 상단
   메뉴 같은 공통 헤더나 템플릿은 나중에 바뀔 수 있어서, 그때도 이미 만들어진 과거
   글들이 자동으로 최신 상태를 따라가게 하기 위함. 내용이 실제로 안 바뀐 글은
   렌더링 결과도 바이트 단위로 동일해서 git에는 diff가 안 남는다. 삭제된 글은
   정리 단계에서 함께 제거)
3. blog/index.html 안의 "최근 게시글" 정적 폴백 섹션(HOHO PLAY BBS 패널 내부, BBS 톤으로
   스타일링됨)을 최신 12개로 갱신한다
4. sitemap.xml에 새로 생긴 게시글 URL을 추가한다 (중복 추가하지 않음)
5. 호호 매거진 글을 제목 [태그]·키워드로 자동 분류(나들이·육아/게임/운세/웹 이야기/뉴스·이슈)해서
   목록의 분류 칩, 분류별 페이지(blog/magazine/<슬러그>/), 글 화면의 분류 배지·관련 링크에 반영한다

실행 환경: GitHub Actions (Python 3.11+, requests 필요)
"""

import json
import os
import re
import sys
import html as html_lib
from datetime import datetime, timezone, timedelta
from urllib.parse import quote

WORKER_API = "https://old-rain-16f7.lyh0929mm.workers.dev"
SITE_ROOT = "https://hohoplaylab.com"
REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
POSTS_DIR = os.path.join(REPO_ROOT, "blog", "posts")
TEMPLATE_PATH = os.path.join(REPO_ROOT, "templates", "community_post_template.html")
BLOG_INDEX_PATH = os.path.join(REPO_ROOT, "blog", "index.html")
# [ADD] 2026-10-19: footer.html에 "최신 소식"(공지사항·업데이트·호호 매거진 최신 3개) 칸을
# 추가하면서 생김. footer.html은 모든 페이지가 fetch('/footer.html')로 받아 그 자리에
# outerHTML로 통째로 갈아끼우는 "공용 조각 파일"이라, 자바스크립트로 그때그때 최신글을
# 불러오는 방식은 쓸 수 없다(outerHTML로 끼워 넣은 <script>는 브라우저가 실행해주지 않음 —
# innerHTML/outerHTML로 삽입된 스크립트는 원래 동작 안 하는 게 표준 동작이라, footer.html
# 맨 아래 있던 기존 footerNav() 스크립트도 사실 지금까지 전 페이지에서 똑같이 실행 안 되고
# 있었던 것으로 보임. 이 스크립트가 이미 매 실행마다 전체 글을 최신순으로 불러오고 있으므로,
# blog/index.html의 COMMUNITY_STATIC_LIST와 완전히 같은 방식 — 마커 사이를 매 실행마다
# 정적 HTML로 다시 채워 넣는 방식 — 으로 footer.html도 같이 최신화한다.
FOOTER_PATH = os.path.join(REPO_ROOT, "footer.html")
SITEMAP_PATH = os.path.join(REPO_ROOT, "sitemap.xml")

# [FIX] 2026-09-21: "호호 매거진" 카테고리가 이 목록에 없어서, 매거진 글들이
# blog/posts/{id}.html 정적 페이지도, sitemap.xml 등록도, blog/index.html
# 정적 폴백 목록 반영도 전혀 안 되고 있었음(Worker API 조회 자체가 카테고리별로
# 이 목록을 순회하는 방식이라, 목록에 없으면 애초에 안 불러와짐). "매거진 글도
# 커뮤니티 전체 목록에 섞여서 노출되는 게 의도"라는 기존 설계와도 어긋나던
# 상태라 추가함.
CATEGORIES = ["공지사항", "업데이트", "게임소개", "호호 매거진"]

# [ADD] 2026-10-06: 공지사항/업데이트는 운영 알림성 글로 보통 분량이 짧고 반복적이라,
# AdSense 품질 심사에서 "얇은 콘텐츠"로 잡히기 쉬움(실제로 blog/posts/2,3,4,6,17,18,19.html
# 7개가 이 문제로 수동으로 noindex 처리된 적 있음). 앞으로는 이 스크립트가 글을 생성하는
# 시점에 카테고리만 보고 자동으로 noindex를 넣어서, 매번 수동으로 찾아 고칠 필요가 없게 한다.
NOINDEX_CATEGORIES = {"공지사항", "업데이트"}

# [ADD] 2026-12-26: 공지사항·업데이트 글에서 지울 댓글 칸(💬 댓글 박스)과 댓글 스크립트(loadComments·submitComment 및 맨 아래 호출)
_COMMENT_BOX_RE = re.compile(
    r'[ \t]*<div style="padding:20px;background:#fff;border:1px solid #f1f5f9;border-radius:20px;margin-top:24px">\s*'
    r'<div[^>]*>💬 댓글</div>.*?<div id="cmt-list"[^>]*>\s*<div[^>]*>[^<]*</div>\s*</div>\s*</div>[ \t]*\n?',
    re.S,
)
_COMMENT_JS_RE = re.compile(r'[ \t]*async function loadComments\(\).*?\n {8}loadComments\(\);[ \t]*\n', re.S)

# [ADD] 2026-09-21: 매거진 카테고리 전체 글 목록을, ?board=magazine 같은
# 쿼리스트링이 아니라 실제 정적 파일이 있는 주소로도 제공하기 위해 추가.
# 이 슬러그는 한 번 정해지면 이후 매거진 글이 계속 늘어나도 파일 안의 목록
# 내용만 매 실행마다 최신화될 뿐, 주소(파일 경로) 자체는 절대 바뀌지 않는다.
# 공유 링크나 구글 색인이 계속 유효하게 쌓이도록 하기 위함.
#
# [FIX] 2026-09-21(같은 날 두 번째 수정): 처음엔 슬러그에 "만든 날짜"(260921)를
# 그대로 못박아 board-magazine-260921 로 만들었는데, 이러면 방문자가 사이트
# 메뉴로 "호호 매거진"을 클릭했을 때도 주소창에 이 날짜 붙은 기술적인 문자열이
# 그대로 보이게 된다 — 일반 방문자에게는 부자연스러움. 운영 첫날이라 색인/공유가
# 거의 없는 지금 시점에, 사람이 봐도 자연스러운 슬러그(magazine)로 교체한다.
# (참고: blog/index.html의 라이브 화면에서 쓰는 board slug 매핑도 이미
# BOARD_NAME_TO_SLUG = {'호호 매거진': 'magazine'} 로 되어 있어서 일치시킴.)
# 예전 주소(OLD_MAGAZINE_ARCHIVE_SLUG)로 들어오는 기존 링크/북마크/색인이
# 갑자기 404가 되지 않도록, build_magazine_archive_redirect()가 그 자리에
# 새 주소로 안내하는 정적 리다이렉트 페이지를 남겨둔다.
MAGAZINE_CATEGORY = "호호 매거진"
OLD_MAGAZINE_ARCHIVE_SLUG = "board-magazine-260921"
OLD_MAGAZINE_ARCHIVE_DIR = os.path.join(REPO_ROOT, "blog", OLD_MAGAZINE_ARCHIVE_SLUG)
OLD_MAGAZINE_ARCHIVE_URL = f"{SITE_ROOT}/blog/{OLD_MAGAZINE_ARCHIVE_SLUG}/"

MAGAZINE_ARCHIVE_SLUG = "magazine"
MAGAZINE_ARCHIVE_DIR = os.path.join(REPO_ROOT, "blog", MAGAZINE_ARCHIVE_SLUG)
MAGAZINE_ARCHIVE_URL = f"{SITE_ROOT}/blog/{MAGAZINE_ARCHIVE_SLUG}/"

# [ADD] 2026-09-21: "매거진 페이지도 상단메뉴·푸터가 있어야 다른 페이지랑 어울려
# 보인다"는 지적을 반영. index.html/footer.html에 있는 실제 헤더·푸터 마크업을
# 그대로 가져오되, 이 페이지는 index.html의 SPA(navigateTo)가 아니라 /blog/magazine/
# 라는 독립된 정적 파일이라는 점만 다르게 처리한다:
#  - about/guide/blog/terms/privacy/copyright/fortune 은 index.html의 navigateTo()에서도
#    이미 "진짜 폴더 주소로 이동"하는 REAL_URL_PAGES라, 그냥 <a href="/xxx/">로 바로 연결.
#  - '파트너'만 index.html 안에서 fetch로 불러오는 SPA 전용 화면이라 실제 폴더 주소가
#    없음 — index.html의 다른 정적 페이지(footer.html 등)에서 쓰는 것과 같은 방식으로,
#    sessionStorage에 표시해두고 루트(index.html)로 보내면 index.html이 열리자마자
#    자동으로 그 화면을 띄워준다(index.html의 renderInitialPage()가 이미 지원).
#  - 문의(Contact)는 index.html의 모달(openInquiryModal)까지 통째로 가져오면 무거워지니,
#    같은 목적지인 메일 링크로 단순화.
#  - 이 페이지는 /blog/<슬러그>/ 처럼 루트에서 한 단계 더 들어간 위치라 상대경로
#    "index.html"이 아니라 반드시 절대경로 "/index.html"로 이동해야 한다(안 그러면
#    /blog/magazine/index.html 자기 자신으로 되돌아가버림).
SITE_HEADER_HTML = """<nav class="bg-white/80 backdrop-blur-md border-b sticky top-0 z-50 shadow-sm">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div class="flex justify-between h-20 items-center">
            <a href="/" class="flex items-center gap-3">
                <div class="w-12 h-12 bg-indigo-600 rounded-2xl flex items-center justify-center text-white font-black shadow-indigo-200 shadow-xl" style="font-size:13px;letter-spacing:-0.5px;line-height:1">HOHO<br>PLAY</div>
                <span class="text-2xl font-black tracking-tighter uppercase"><span class="text-indigo-600">HOHO</span><span class="text-violet-500"> PLAY</span></span>
            </a>
            <div class="hidden md:flex space-x-2 items-center">
                    <div class="relative group">
                        <button class="text-slate-600 hover:text-indigo-600 font-bold transition text-sm flex items-center gap-1 px-2 py-1">\U0001F5FA️ 아이랑 <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5"><path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7"/></svg></button>
                        <div class="absolute left-0 top-full mt-2 w-48 bg-white rounded-2xl shadow-xl border border-slate-100 py-2 opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-200 z-50">
                            <a href="/festival/" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">아이랑 나들이 지도 2.0</a>
                            <a href="/festival/worldcup.html" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">나들이 월드컵</a>
                            <a href="/festival/camping-worldcup.html" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">캠핑장 월드컵</a>
                            <a href="/festival/pick.html" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">오늘 어디 갈까?</a>
                            <a href="/festival/roulette.html" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">나들이·캠핑장·숲 룰렛</a>
                            <a href="/festival/poster.html" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">축제 포스터</a>
                            <a href="/blog/magazine/" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-indigo-600 bg-indigo-50 transition">호호 매거진</a>
                        </div>
                    </div>
                    <div class="relative group">
                        <button class="text-slate-600 hover:text-indigo-600 font-bold transition text-sm flex items-center gap-1 px-2 py-1">\U0001F3AE 플레이하기 <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5"><path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7"/></svg></button>
                        <div class="absolute left-0 top-full mt-2 w-40 bg-white rounded-2xl shadow-xl border border-slate-100 py-2 opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-200 z-50">
                            <a href="/game/" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">전체게임</a>
                            <a href="/vote/" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">익명투표</a>
                            <a href="/quiz/" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">상식테스트</a>
                            <a href="/fortune/" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">운세 2.0</a>
                        </div>
                    </div>
                    <div class="relative group">
                        <button class="text-slate-400 hover:text-slate-600 font-bold transition text-sm flex items-center gap-1 px-2 py-1">약관·정책 <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5"><path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7"/></svg></button>
                        <div class="absolute right-0 top-full mt-2 w-44 bg-white rounded-2xl shadow-xl border border-slate-100 py-2 opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-200 z-50">
                            <a href="/about/" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">소개</a>
                            <a href="/terms/" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">이용약관</a>
                            <a href="/privacy/" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">개인정보처리방침</a>
                            <a href="/blog/" class="block w-full text-left px-4 py-2.5 text-sm font-bold text-slate-600 hover:bg-indigo-50 hover:text-indigo-600 transition">고객센터</a>
                        </div>
                    </div>
                </div>
            <div class="flex items-center gap-2 sm:gap-3">
                <button id="menu-btn" onclick="toggleMenu()" class="md:hidden flex flex-col justify-center items-center w-10 h-10 gap-1.5 rounded-xl hover:bg-slate-100 transition">
                    <span id="bar1" class="block w-6 h-0.5 bg-slate-700 transition-all duration-300"></span>
                    <span id="bar2" class="block w-6 h-0.5 bg-slate-700 transition-all duration-300"></span>
                    <span id="bar3" class="block w-6 h-0.5 bg-slate-700 transition-all duration-300"></span>
                </button>
            </div>
        </div>
    </div>
    <div id="mobile-menu" class="hidden md:hidden bg-white border-t shadow-lg">
        <div class="px-4 py-4 space-y-1">

                <div class="text-xs font-bold text-slate-400 px-4 pt-1 pb-1">\U0001F5FA️ 아이랑</div>
                <a href="/festival/" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-700 hover:bg-indigo-50 hover:text-indigo-600 transition">아이랑 나들이 지도 2.0</a>
                <a href="/festival/worldcup.html" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-700 hover:bg-indigo-50 hover:text-indigo-600 transition">나들이 월드컵</a>
                <a href="/festival/camping-worldcup.html" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-700 hover:bg-indigo-50 hover:text-indigo-600 transition">캠핑장 월드컵</a>
                <a href="/festival/pick.html" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-700 hover:bg-indigo-50 hover:text-indigo-600 transition">오늘 어디 갈까?</a>
                <a href="/festival/roulette.html" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-700 hover:bg-indigo-50 hover:text-indigo-600 transition">나들이·캠핑장·숲 룰렛</a>
                <a href="/festival/poster.html" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-700 hover:bg-indigo-50 hover:text-indigo-600 transition">축제 포스터</a>
                <a href="/blog/magazine/" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-indigo-600 bg-indigo-50 transition">호호 매거진</a>

                <div class="border-t my-2"></div>
                <div class="text-xs font-bold text-slate-400 px-4 pt-1 pb-1">\U0001F3AE 플레이하기</div>
                <a href="/game/" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-700 hover:bg-indigo-50 hover:text-indigo-600 transition">전체게임</a>
                <a href="/vote/" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-700 hover:bg-indigo-50 hover:text-indigo-600 transition">익명투표</a>
                <a href="/quiz/" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-700 hover:bg-indigo-50 hover:text-indigo-600 transition">상식테스트</a>
                <a href="/fortune/" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-700 hover:bg-indigo-50 hover:text-indigo-600 transition">운세 2.0</a>

                <div class="border-t my-2"></div>
                <a href="/about/" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-500 hover:bg-slate-50 transition text-sm">소개</a>
                <a href="/terms/" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-500 hover:bg-slate-50 transition text-sm">이용약관</a>
                <a href="/privacy/" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-500 hover:bg-slate-50 transition text-sm">개인정보처리방침</a>
                <a href="/blog/" class="block w-full text-left px-4 py-3 rounded-xl font-bold text-slate-500 hover:bg-slate-50 transition text-sm">고객센터</a>
            </div>
    </div>
</nav>
<div id="menu-overlay" onclick="toggleMenu()" style="display:none;position:fixed;top:0;left:0;width:100%;height:100%;z-index:40;background:rgba(0,0,0,0.3);"></div>"""

# [CHANGE] 2026-11-10: 푸터 통일 — 매거진 목록 페이지가 옛 푸터를 통째로 박아 넣고 있어 다른 페이지와
# 모양이 달랐음. 이제 모든 페이지와 같이 /footer.html 을 불러와 그 자리에 끼워 넣는다
# (footer.html 은 PC용·모바일용 분리형, Tailwind 비의존).
SITE_FOOTER_HTML = """<div id="footer-placeholder"><nav aria-label="사이트 정보" style="padding:24px 16px;text-align:center;font-size:13px;line-height:2;color:#64748b"><a href="/about/" style="color:#475569;text-decoration:none">호호플레이 소개</a> · <a href="/privacy/" style="color:#475569;text-decoration:none">개인정보처리방침</a> · <a href="/terms/" style="color:#475569;text-decoration:none">이용약관</a> · <a href="/copyright/" style="color:#475569;text-decoration:none">저작권·콘텐츠 정책</a> · <a href="/contact/" style="color:#475569;text-decoration:none">문의하기</a></nav></div>
<script>
fetch('/footer.html')
    .then(function (r) { return r.text(); })
    .then(function (html) { var el = document.getElementById('footer-placeholder'); if (el) { el.outerHTML = html; } });
</script>
<script>
function toggleMenu() {
    var menu = document.getElementById('mobile-menu');
    var overlay = document.getElementById('menu-overlay');
    var bar1 = document.getElementById('bar1');
    var bar2 = document.getElementById('bar2');
    var bar3 = document.getElementById('bar3');
    var isOpen = !menu.classList.contains('hidden');
    if (isOpen) {
        menu.classList.add('hidden');
        if (overlay) overlay.style.display = 'none';
        bar1.style.transform = '';
        bar2.style.opacity = '1';
        bar3.style.transform = '';
    } else {
        menu.classList.remove('hidden');
        if (overlay) overlay.style.display = 'block';
        bar1.style.transform = 'translateY(8px) rotate(45deg)';
        bar2.style.opacity = '0';
        bar3.style.transform = 'translateY(-8px) rotate(-45deg)';
    }
}
function goPartner() {
    location.href = '/partner/';
}
</script>"""

KST = timezone(timedelta(hours=9))


# [ADD] 2026-09-21: "매거진 글 개별 주소도 /blog/posts/{id}.html이 아니라
# /blog/magazine/{id}.html 처럼 매거진 밑에 있어야 하지 않냐"는 요청을 반영.
# 카테고리에 따라 글이 저장되는 폴더·주소가 갈라진다: 매거진 글은
# blog/magazine/{id}.html, 그 외(공지사항/업데이트/게임소개)는 기존과 동일하게
# blog/posts/{id}.html. 한 글의 카테고리가 나중에 바뀔 수도 있으므로(writer.html
# 수정 기능), generate_post_pages()는 "지금 카테고리 기준 정답 위치"에 없으면 새로
# 만들고, "틀린(예전) 위치"에 파일이 남아있으면 정리한다 — 그래야 카테고리를
# 매거진 ↔ 다른 카테고리로 바꿔도 주소가 계속 맞게 따라간다.
def post_output_dir(post):
    return MAGAZINE_ARCHIVE_DIR if post.get("category") == MAGAZINE_CATEGORY else POSTS_DIR


def post_output_rel(post):
    """로그·설명용 상대 경로 문자열 (예: 'blog/magazine/10.html')."""
    slug = MAGAZINE_ARCHIVE_SLUG if post.get("category") == MAGAZINE_CATEGORY else "posts"
    return f"blog/{slug}/{post['id']}.html"


def post_output_url(post):
    """사이트맵·canonical 등에 쓰는 전체 URL."""
    slug = MAGAZINE_ARCHIVE_SLUG if post.get("category") == MAGAZINE_CATEGORY else "posts"
    return f"{SITE_ROOT}/blog/{slug}/{post['id']}.html"


def fetch_json(url):
    import urllib.request
    # Cloudflare가 기본 파이썬 User-Agent(Python-urllib/x.x)를 자동으로 봇 요청으로
    # 인식해 403으로 차단하는 경우가 있어, 일반 브라우저처럼 보이는 User-Agent를 명시함.
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        },
    )
    with urllib.request.urlopen(req, timeout=15) as res:
        return json.loads(res.read().decode("utf-8"))


def fetch_all_posts():
    """카테고리별로 목록을 가져와 하나로 합친다 (id 기준 중복 제거).

    [FIX] 2026-10-16: "호호 매거진" 카테고리 글(id 35)이 Worker DB엔 정상 저장돼
    있는데도 blog/magazine/35.html이 끝내 생성되지 않고 /blog/magazine/ 목록에도
    안 뜨는 사고가 있었다. 원인을 역산해보니, 이 run의 "전체 게시글 N개 확인" 숫자가
    정확히 공지사항+업데이트+게임소개 카테고리 글 수의 합과 일치했다 — "호호 매거진"
    카테고리만 이 fetch에서 실패했는데도 아래 except가 그냥 ⚠️ 경고만 stderr에 찍고
    조용히 continue해버려서, 그 카테고리 글 전체가 통째로 빠진 채 "신규 0개"로
    정상 종료된 것처럼 보였다(로그를 한 줄 한 줄 다 펼쳐보지 않으면 못 알아챔).
    더 나쁜 건, current_ids에서 그 카테고리 글이 통째로 빠지면 바로 아래
    generate_post_pages()의 "삭제된 글 정리" 로직이 "서버에서 삭제된 글"로 오인해서
    이미 있던 정적 페이지까지 지워버릴 수 있다는 점 — 한 번의 일시적 네트워크
    실패가 멀쩡한 글들을 통째로 날려버릴 수 있는 구조였다.
    그래서: (1) 요청 하나가 실패하면 짧게 몇 번 재시도하고, (2) 그래도 끝내 실패하면
    조용히 넘어가지 않고 Actions를 확실하게 빨간 실패로 띄운다 — 일시적 네트워크
    문제라면 다음 재실행(또는 다음 자동 스케줄)에서 정상적으로 전체가 다시 반영되고,
    "일부만 가져온 채로 계속 진행"하는 일은 없게 한다.
    """
    import time

    seen = {}
    failed_categories = []
    for cat in CATEGORIES:
        url = f"{WORKER_API}/posts?category={quote(cat)}"
        data = None
        last_err = None
        for attempt in range(3):
            try:
                data = fetch_json(url)
                break
            except Exception as e:
                last_err = e
                if attempt < 2:
                    time.sleep(2)
        if data is None:
            print(f"::error::{cat} 목록 조회 실패(3회 재시도 후에도 실패): {last_err}", file=sys.stderr)
            failed_categories.append(cat)
            continue
        for p in data.get("posts", []):
            seen[p["id"]] = p

    if failed_categories:
        print(
            "::error::일부 카테고리 조회가 끝내 실패해 전체 게시글 목록이 불완전합니다 "
            f"({', '.join(failed_categories)}). 이 상태로 계속 진행하면 해당 카테고리의 "
            "기존 정적 페이지가 '삭제된 글'로 오인되어 지워질 위험이 있어 여기서 중단합니다. "
            "— 다시 실행(workflow_dispatch)하거나 다음 자동 스케줄을 기다려주세요."
        )
        sys.exit(1)

    # 최신순 정렬
    return sorted(seen.values(), key=lambda p: p["created_at"], reverse=True)


def fetch_post_detail(post_id):
    url = f"{WORKER_API}/posts/{post_id}"
    data = fetch_json(url)
    return data.get("post")


def format_date(ms_timestamp):
    dt = datetime.fromtimestamp(ms_timestamp / 1000, tz=KST)
    return dt.strftime("%Y.%m.%d")


_TAG_RE = re.compile(r"<[^>]+>")


_PARA_RE = re.compile(r"<p\b[^>]*>(.*?)</p>", re.I | re.S)


def _clean_text(s):
    """태그를 지우고 HTML 엔티티(&amp; 등)를 풀고 공백을 하나로 합친 평문."""
    return re.sub(r"\s+", " ", html_lib.unescape(_TAG_RE.sub("", s or ""))).strip()


# [FIX] 2026-11-10: 매거진 목록 미리보기와 글 메타 설명이 "제목 + 본문"으로 시작해 제목이
# 한 번 더 반복돼 보였다(본문이 <h1>/<h2>제목으로 시작하기 때문). 문단(<p>)만 이어서 쓰면
# 제목·소제목이 빠지고, <p>가 없는 글(공지사항 등 평문)은 맨 앞에 제목이 그대로 반복될 때만 잘라낸다.
# 같은 함수가 목록 미리보기(plain_text_excerpt)와 글의 메타 설명(render_post_html)을 같이 만든다.
# [ADD] 2026-11-26: 매거진 글 맨 위에 "최종 수정: 2026년 11월 26일"처럼 날짜만 적은 문단을 두는
# 글이 늘어, 목록 미리보기와 메타 설명이 날짜로 시작하는 문제가 생겼다. 날짜만 있는 문단은
# 미리보기에서 건너뛴다("📅 수정일 2026.11.22 · 사례로 든 행사는…"처럼 뒤에 내용이 이어지면 그대로 둠).
_DATE_ONLY_PARA_RE = re.compile(
    r"^\W*(?:최종\s*)?(?:수정일?|업데이트)\s*[:：]?\s*\d{4}\s*[.\-년]\s*\d{1,2}\s*[.\-월]\s*\d{1,2}\s*일?\W*$"
)


def summary_text(content, title=""):
    paras = [_clean_text(m) for m in _PARA_RE.findall(content or "")]
    paras = [p for p in paras if not _DATE_ONLY_PARA_RE.match(p)]
    text = " ".join(p for p in paras if p)
    if len(text) < 40:
        text = _clean_text(content)
        t = (title or "").strip()
        if t and text.startswith(t):
            text = text[len(t):].lstrip(" :-–—").strip() or text
    return text


# [ADD] 2026-10-17: 매거진 목록 페이지에 글마다 3줄 미리보기를 보여달라는 요청으로
# 추가. render_post_html()이 메타 설명용으로 앞 80자만 쓰던 것과 같은 방식(태그
# 제거 + 공백 정리)이지만, 여기선 화면에 직접 보여주는 미리보기라 더 넉넉히 자른다.
# 실제 "3줄"은 글자 수가 아니라 화면 폭에 따라 달라지므로, 여기서는 3줄을 채우고도
# 남을 만큼만(200자) 잘라서 넘기고 정확히 3줄로 자르는 건 CSS(-webkit-line-clamp:3)에
# 맡긴다.
def plain_text_excerpt(content, length=200, title=""):
    return summary_text(content, title)[:length]


# [ADD] 2026-11-30: 매거진 목록 미리보기에 "한줄요약"을 대신 보여달라는 요청.
# 글 본문 맨 위에 "📌 한줄요약" 라벨 뒤에 한 문장을 적은 박스를 두는 글이 많다(박스 모양은
# <p>/<div>/<strong> 등 글마다 달라서, 모양이 아니라 "라벨 글자 + 그 바로 뒤 첫 문단"으로 찾는다).
# 한줄요약이 있으면 라벨("한줄요약") 글자는 빼고 📌 이모지와 요약 문장만 보여주고,
# 없으면 예전처럼 본문 앞부분(plain_text_excerpt)을 그대로 쓴다.
# 목록 미리보기에만 쓰고, 글의 메타 설명(description)은 건드리지 않는다.
_ONELINE_LABEL_RE = re.compile(r"(?:📌\s*)?한\s*줄\s*요\s*약")
_ONELINE_STOP_RE = re.compile(r"</p>|</div>|<p\b|<div\b|<ul\b|<ol\b|<li\b|<h[1-6]\b|<table\b|<br\b|</li>|</blockquote>|<blockquote\b", re.I)
_ONELINE_MAX = 300


def one_line_summary(content, label_re=None):
    """본문에서 '한줄요약' 박스의 문장만 뽑아 돌려준다. 없거나 너무 짧으면 빈 문자열.
    label_re를 주면 '한줄요약' 대신 그 라벨(예: '결론 먼저') 바로 뒤 첫 문단을 뽑는다."""
    text = content or ""
    for m in (label_re or _ONELINE_LABEL_RE).finditer(text):
        # 문장 속에 우연히 들어간 "한줄요약이 있으면…" 같은 말은 라벨이 아니다 —
        # 라벨은 태그 바로 뒤에서 시작하고, 바로 뒤에 태그 또는 ':' '-' 구분 기호가 온다.
        if not re.search(r"(?:>|^)\s*$", text[:m.start()]):
            continue
        if not re.match(r"\s*(?:<|[:：\-–—])", text[m.end():]):
            continue
        tail = text[m.end():]
        # 라벨이 든 태그가 닫힐 때까지(</p> </div> </strong> 등)는 라벨의 일부로 본다.
        close = re.match(r"((?:\s*</(?:strong|b|span|em|i|h[1-6]|p|div|dt|th|summary)>)+)", tail, re.I)
        same = tail
        if close:
            tail = tail[close.end():]
            same = ""          # 라벨 태그가 닫혔으니 같은 줄 뒤쪽 글자는 요약이 아니다
        else:
            # 라벨 바로 뒤가 같은 문단 안의 글자("한줄요약: 문장")이면 그 글자가 요약이다.
            lead = re.match(r"\s*[:：\-–—]\s*([^<]{8,})", tail)
            if lead:
                same = lead.group(1)
            else:
                same = ""
        if same:
            body = _clean_text(same)
        else:
            # 라벨 뒤의 여는 태그(<p ...>, <div ...>, <span ...>)는 건너뛰고 첫 문단 글자를 모은다.
            rest = tail
            while True:
                om = re.match(r"\s*<(?:p|div|span|strong|b|em|i)\b[^>]*>", rest, re.I)
                if not om:
                    break
                rest = rest[om.end():]
            sm = _ONELINE_STOP_RE.search(rest)
            chunk = rest[:sm.start()] if sm else rest[:600]
            body = _clean_text(chunk)
        body = body.lstrip(":：-–— ").strip()
        if len(body) >= 8:
            if len(body) > _ONELINE_MAX:
                body = body[:_ONELINE_MAX].rstrip() + "…"
            return body
    return ""


# [ADD] 2026-12-17: 목록 미리보기에 "결론이 먼저" 보이게 해달라는 요청.
# 호호 매거진 글은 맨 위에 "📌 결론 먼저" 박스(라벨 + 결론 문단)를 둔다. 예전에는 글 맨 앞
# 문단("📅 수정일 … 기준일 …" 같은 메모, 도입 문장)이 그대로 미리보기가 돼서 결론이 안 보였다.
# 이제 "결론 먼저" 박스가 있으면 그 결론 문단을 미리보기로 쓰고, 없으면 예전처럼
# 한줄요약 → 본문 앞부분 순서로 대신한다. 글의 메타 설명(description)은 건드리지 않는다.
_CONCLUSION_LABEL_RE = re.compile(r"(?:📌\s*)?결\s*론\s*먼\s*저")


def list_preview(content, title=""):
    """매거진 목록 미리보기 문구: '📌 결론 먼저' 박스의 결론 → 한줄요약 → 본문 앞부분 순서."""
    concl = one_line_summary(content, _CONCLUSION_LABEL_RE)
    if concl:
        return "📌 " + concl
    one = one_line_summary(content)
    if one:
        return "📌 " + one
    return plain_text_excerpt(content, title=title)


# ───────────────────────────────────────────────────────────────────────────
# [ADD] 2026-11-10: 호호 매거진 글 자동 분류(카테고리).
# 매거진 글이 늘면서 "나들이·육아 / 게임 / 운세 / 웹 이야기 / 뉴스·이슈" 같은 주제별
# 묶음이 필요해졌다. writer.html이나 Worker(D1)에는 손대지 않고, 3시간마다 도는 이
# 생성기가 글을 가져올 때마다 아래 규칙으로 분류해서 목록 페이지·글 화면·관련 링크에
# 함께 반영한다(분류 정보는 어디에도 저장하지 않고 매번 계산 — 규칙을 고치면 기존 글에도
# 다음 실행 때 그대로 반영됨).
#  분류 순서:
#   1) LANE_OVERRIDE에 글 id가 있으면 그 분류(키워드가 틀렸을 때 강제로 고치는 용도)
#   2) 제목 맨 앞 [태그] — 예: "[뉴스] ...", "[게임 상식] ...", "[나들이] ..." (LANE_TITLE_TAGS)
#   3) 제목(키워드당 5점)과 본문(키워드당 최대 3점)의 키워드 점수가 가장 높은 분류
#   4) 어느 분류에도 점수가 약하면(LANE_NEWS_MIN_SCORE 미만) 뉴스·이슈로 분류
# 글이 하나도 없는 분류는 화면(칩)에도, 페이지로도 만들지 않는다.
# ───────────────────────────────────────────────────────────────────────────
MAGAZINE_LANES = [
    # (슬러그, 이름, 이모지, 분류 페이지 소개 문장)
    ("outing", "나들이·육아", "🎪", "아이와 함께 떠나는 나들이와 축제, 외출 준비와 동선 계획을 다룬 글을 모았습니다."),
    ("game", "게임", "🎮", "웹게임과 타자·퍼즐·러닝 같은 장르의 역사와 규칙, 게임 상식을 다룬 글을 모았습니다."),
    ("fortune", "운세", "🔮", "오늘의 운세와 타로, 꿈해몽, MBTI 해석이 어떻게 만들어지는지 풀어 쓴 글을 모았습니다."),
    ("web", "웹 이야기", "🌐", "회원가입 없는 서비스, 개인정보와 쿠키처럼 웹 서비스의 원리를 쉽게 풀어 쓴 글을 모았습니다."),
    ("news", "뉴스·이슈", "📰", "게임·운세·나들이와 관련된 소식과 화제의 이슈를 짧게 정리한 글을 모았습니다."),
]
LANE_BY_SLUG = {lane[0]: lane for lane in MAGAZINE_LANES}
LANE_ORDER = [lane[0] for lane in MAGAZINE_LANES]

# 제목 맨 앞 [태그]로 분류를 직접 정하는 규칙. 비교할 때는 공백을 지우고 소문자로 바꾼다
# ("[게임 상식]" → "게임상식", "[MBTI]" → "mbti").
LANE_TITLE_TAGS = {
    "news": {"뉴스", "이슈", "속보", "소식", "뉴스·이슈"},
    "outing": {"나들이", "육아", "축제", "여행", "외출", "나들이·육아"},
    "game": {"게임", "게임상식", "게임공략", "공략"},
    "fortune": {"운세", "타로", "꿈해몽", "사주", "궁합", "mbti"},
    "web": {"웹", "웹이야기", "서비스", "프라이버시", "개인정보"},
}

# 키워드는 소문자로 적는다(제목·본문도 소문자로 바꿔서 비교).
LANE_KEYWORDS = {
    "outing": ("나들이", "축제", "아이와", "아이랑", "육아", "영유아", "유아", "유모차", "외출", "야외",
               "가족 여행", "가족여행", "주말", "체험", "아이 동반", "자녀", "부모", "키즈"),
    "game": ("게임", "타자", "퍼즐", "레이싱", "사천성", "마작", "러닝", "낱말", "십자말", "리듬",
             "공략", "미니게임", "콘솔", "오락실", "스도쿠"),
    "fortune": ("운세", "타로", "사주", "궁합", "꿈해몽", "꿈풀이", "해몽", "mbti", "별자리", "만세력",
                "명리", "점성"),
    "web": ("개인정보", "프라이버시", "쿠키", "회원가입", "웹 서비스", "웹서비스", "사용자 경험",
            "보안", "투명성", "트래킹", "광고 차단", "비회원", "로그인"),
}

# 키워드 분류가 마음에 안 드는 글만 여기에 {글 id: '분류 슬러그'}로 적으면 그 분류로 고정된다.
LANE_OVERRIDE = {}

LANE_NEWS_MIN_SCORE = 4

# 분류 페이지(/blog/magazine/<슬러그>/)를 검색에 노출할지. 기본은 False(noindex,follow):
# 목록만 있는 페이지라 "가치 낮은 콘텐츠"로 잡히지 않게, 방문자 이동용으로만 두고 검색엔진에는
# 글 페이지만 노출한다. True로 바꾸면 sitemap 등록·광고 코드까지 매 실행에 자동 적용된다.
LANE_PAGE_INDEXABLE = False


def lane_url(slug):
    return f"/blog/{MAGAZINE_ARCHIVE_SLUG}/{slug}/"


def lane_abs_url(slug):
    return f"{SITE_ROOT}{lane_url(slug)}"


def lane_dir(slug):
    return os.path.join(MAGAZINE_ARCHIVE_DIR, slug)


def classify_magazine_post(post):
    """호호 매거진 글 하나의 분류 슬러그(outing/game/fortune/web/news)를 돌려준다."""
    override = LANE_OVERRIDE.get(post.get("id"))
    if override in LANE_BY_SLUG:
        return override
    title = (post.get("title") or "").strip()
    m = re.match(r"\[([^\]]+)\]", title)
    if m:
        tag = re.sub(r"\s+", "", m.group(1)).lower()
        for slug in LANE_ORDER:
            if tag in LANE_TITLE_TAGS.get(slug, ()):
                return slug
    title_l = title.lower()
    body_l = _clean_text(post.get("content")).lower()
    best_slug, best_score = None, 0
    for slug in LANE_ORDER:
        score = 0
        for kw in LANE_KEYWORDS.get(slug, ()):
            if kw in title_l:
                score += 5
            score += min(body_l.count(kw), 3)
        if score > best_score:  # 동점이면 LANE_ORDER에서 앞선 분류가 이김
            best_slug, best_score = slug, score
    if best_slug is None or best_score < LANE_NEWS_MIN_SCORE:
        return "news"
    return best_slug


def build_lane_badge_html(lane):
    """글 제목 위 카테고리 줄에 붙는 분류 배지(분류 페이지로 연결). 분류가 없으면 빈 문자열."""
    if lane not in LANE_BY_SLUG:
        return ""
    slug, name, emoji, _intro = LANE_BY_SLUG[lane]
    return (
        f'<a href="{lane_url(slug)}" class="inline-block bg-slate-100 text-slate-600 text-xs font-bold px-3 py-1 rounded-full" '
        f'style="text-decoration:none">{emoji} {html_lib.escape(name)}</a>'
    )


def build_lane_notice_html(lane, content):
    """운세 분류 글 본문 아래에 자동으로 붙는 안내 박스(재미·참고용, 중요한 결정 금지).
    /fortune/ 의 '운세 이용 안내'와 같은 취지의 문구. 글 본문에 이미 같은 id의 박스가 있으면 건너뜀."""
    if lane != "fortune" or 'id="fortune-notice"' in (content or ""):
        return ""
    return (
        '<aside id="fortune-notice" aria-label="운세 콘텐츠 안내" style="margin-top:32px;padding:16px 18px;'
        'border:1px solid #e2e8f0;border-radius:14px;background:#f8fafc;font-size:13px;line-height:1.75;color:#475569">'
        '<div style="font-size:14px;font-weight:800;color:#334155;margin-bottom:6px">ℹ️ 운세 콘텐츠 안내</div>'
        '이 글은 운세·타로·꿈해몽·MBTI 해석을 전통적인 풀이와 문화의 관점에서 소개하는 읽을거리로, 재미와 참고를 위한 내용이에요. '
        '앞으로 일어날 일을 예측하거나 결과를 보장하지 않아요. 건강·금전·투자·법률·진로처럼 중요한 결정은 '
        '이 글이 아니라 전문가 상담과 확인된 정보로 하시길 권해요. 호호플레이 운세 기능이 입력값을 어떻게 다루는지는 '
        '<a href="/fortune/" style="color:#4f46e5;font-weight:700;text-decoration:underline">운세 이용 안내</a>와 '
        '<a href="/privacy/" style="color:#4f46e5;font-weight:700;text-decoration:underline">개인정보처리방침</a>에서 확인할 수 있어요.'
        '</aside>'
    )


# ───────────────────────────────────────────────────────────────────────────
# [ADD] 2026-10-27: 호호 매거진 글 하단 "함께 보면 좋은 페이지" 박스.
# 매거진 글 본문에는 게임·운세·나들이로 넘어가는 링크가 없어서(메뉴 제외) 색인되는 페이지끼리
# 서로 이어지지 않았다. 글 주제에 맞는 공략/운세/꿈해몽/나들이/다른 매거진 글 링크를 글 하단에
# 자동으로 붙인다. 이 생성기가 3시간마다 모든 글을 다시 렌더링하므로, 기존 글에도 자동 반영된다.
#  - 글 id별로 직접 정한 목록(MAGAZINE_RELATED_MAP)이 있으면 그걸 쓰고,
#  - 새로 올린 글(목록에 없는 id)은 제목 키워드로 자동 선택(_related_keys_by_title)한다.
#  - "m:숫자"는 다른 매거진 글(이번 실행에 실제로 존재하는 글만 표시, 자기 자신은 제외).
#  - 링크 대상은 전부 색인되는 페이지(공략·운세·꿈해몽·나들이·소개·개인정보)로만 구성.
# ───────────────────────────────────────────────────────────────────────────
RELATED_LINK_CATALOG = {
    "g_rpg":     ("game", "/guides/hoya-typing-rpg-guide.html", "호호타자RPG 공략", "웨이브당 비석 16개와 보스 타수 계산, 성장 카드 우선순위와 코인 사용 기준을 정리한 공략입니다."),
    "g_proverb": ("game", "/guides/hoya-proverb-typing-guide.html", "호호속담 공략", "10라운드 점수식과 길이별 라운드 전략, 연습 루틴을 담은 공략입니다."),
    "g_cherry":  ("game", "/guides/hoho-cherry-blossom-typing-guide.html", "호호벚꽃타자 공략", "SHIELD 3칸을 지키는 방법과 CHAIN 10 피버, 보스 보너스 계산을 다룬 공략입니다."),
    "g_fps":     ("game", "/guides/hoho-typing-fps-guide.html", "호호타자FPS 공략", "CHAIN 배율별 점수표와 보스 등장 점수 일정, 코어 보스 처리 순서를 정리한 공략입니다."),
    "g_racing":  ("game", "/guides/hoho-racing-guide.html", "호호레이싱 공략", "점수 구간별 차선 확장과 트럭 경고 대응, 체력·방패 관리법을 담은 공략입니다."),
    "g_run":     ("game", "/guides/hoho-run-guide.html", "HOHO RUN 공략", "높이 구간별 장애물과 화염구, 상점 비용과 부활 티켓 사용 시점을 정리한 공략입니다."),
    "g_tile":    ("game", "/guides/hoho-tile-match-guide.html", "호호사천성 공략", "AI 단계별 속도와 공격 비용, 통찰·결계재편 사용 기준을 계산한 공략입니다."),
    "g_jelly":   ("game", "/guides/jelly-pop-7-guide.html", "JELLY POP 7 공략", "조합 개수별 젤리당 점수와 CHAIN CAST 사이클, 2인 대결 요령을 다룬 공략입니다."),
    "g_dash":    ("game", "/guides/hoho-dash-guide.html", "HOHO DASH 공략", "거리 구간별 STAGE 변화와 아이템 판단 기준, 상점 업그레이드 순서를 정리한 공략입니다."),
    "g_dungeon": ("game", "/guides/word-puzzle-dungeon-guide.html", "낱말퍼즐 던전 공략", "풀이 5단계 순서와 교차 칸으로 후보를 거르는 법, 힌트를 쓸 위치를 설명한 공략입니다."),
    "hub":       ("game", "/guides/index.html", "게임공략 모음", "호호플레이 게임 10종의 완벽 공략을 한곳에 모은 목록입니다."),
    "mini":      ("game", "/guides/minigames-guide.html", "미니게임 10종 공략", "사다리·동전 던지기부터 두더지 잡기까지 미니게임 10종의 공략을 한 페이지에 모았습니다."),
    "game":      ("game", "/game/", "전체 게임", "설치·가입 없이 무료로 즐기는 호호플레이 게임 모음입니다."),
    "fortune":   ("fortune", "/fortune/", "오늘의 운세 · 타로 · MBTI", "오늘의 운세와 타로, MBTI 조합 풀이를 무료로 볼 수 있습니다."),
    "festival":  ("kids", "/festival/", "아이랑 나들이 지도", "전국 축제와 아이랑 가볼 만한 곳을 지도에서 찾아보세요."),
    "about":     ("info", "/about/", "호호플레이 소개", "호호플레이가 어떤 서비스인지 소개합니다."),
    "privacy":   ("info", "/privacy/", "개인정보처리방침", "호호플레이가 어떤 정보를 어떻게 다루는지 확인할 수 있습니다."),
}
RELATED_KIND_LABEL = {
    "game": "🎮 게임", "fortune": "🔮 운세", "kids": "🎪 아이랑 나들이",
    "mag": "📖 호호 매거진", "info": "ℹ️ 안내",
}
MAGAZINE_RELATED_MAP = {
    10: ["hub", "game", "m:35", "m:11"],
    11: ["hub", "game", "m:10", "mini"],
    12: ["g_rpg", "hub", "m:11"],
    13: ["g_rpg", "g_cherry", "g_fps", "g_proverb"],
    14: ["g_racing", "g_dash", "m:21", "game"],
    15: ["g_run", "g_dash", "m:21", "m:10"],
    16: ["g_tile", "g_jelly", "m:20", "hub"],
    20: ["g_jelly", "g_tile", "g_dungeon", "m:22"],
    21: ["g_dash", "g_run", "m:15", "m:14"],
    22: ["g_dungeon", "g_jelly", "m:20", "hub"],
    23: ["g_cherry", "g_fps", "m:13", "game"],
    24: ["g_rpg", "g_dash", "m:15", "game"],
    27: ["fortune", "m:29", "m:28"],
    28: ["fortune", "m:31", "m:27"],
    29: ["fortune", "m:27", "m:28", "m:37"],
    30: ["fortune", "m:32", "m:41"],
    31: ["fortune", "m:32", "m:28"],
    32: ["fortune", "m:41", "m:30", "m:31"],
    34: ["about", "hub", "fortune", "festival"],
    35: ["game", "hub", "mini", "m:38"],
    36: ["festival", "m:39", "game", "fortune"],
    37: ["fortune", "m:29", "m:28", "m:32"],
    38: ["g_cherry", "g_jelly", "mini", "m:35"],
    39: ["festival", "m:36", "game"],
    40: ["privacy", "about", "m:34", "game"],
    41: ["fortune", "m:32", "m:30"],
}
RELATED_BOX_MAX = 4


LANE_DEFAULT_LINKS = {
    "outing": ["festival"],
    "game": ["hub", "game"],
    "fortune": ["fortune"],
    "web": ["about", "privacy"],
    "news": ["hub", "game"],
}


def _related_keys_by_title(title, lane=None):
    """목록(MAGAZINE_RELATED_MAP)에 없는 새 매거진 글: 제목 키워드로 관련 링크를 고른다.
    lane(분류 슬러그)을 넘기면 그 분류에 맞는 기본 링크를 붙이고, 엉뚱한 hub/game 링크는 붙이지 않는다."""
    t = title or ""
    keys = []

    def add(*ks):
        for k in ks:
            if k not in keys:
                keys.append(k)

    if "꿈" in t:
        add("fortune")
    if any(w in t for w in ("운세", "사주", "궁합", "타로", "MBTI", "mbti", "별자리")):
        add("fortune")
    if any(w in t for w in ("나들이", "축제", "아이와", "아이랑", "육아", "체험")):
        add("festival")
    if "레이싱" in t:
        add("g_racing")
    if "사천성" in t or "마작" in t:
        add("g_tile")
    if "타자" in t or "타이핑" in t:
        add("g_rpg", "g_cherry", "g_fps", "g_proverb")
    if "낱말" in t or "십자말" in t:
        add("g_dungeon")
    if any(w in t for w in ("숫자 퍼즐", "2048", "스도쿠")):
        add("g_jelly")
    if any(w in t for w in ("러닝", "달리기", "점프", "플랫폼")):
        add("g_dash", "g_run")
    if any(w in t for w in ("개인정보", "프라이버시", "쿠키")):
        add("privacy")
    if any(w in t for w in ("미니게임", "사다리", "룰렛", "주사위")):
        add("mini")
    if lane in LANE_DEFAULT_LINKS:
        add(*LANE_DEFAULT_LINKS[lane])
    elif not keys:
        # 어떤 키워드도 안 맞으면 사이트 전체를 이어주는 기본 묶음
        add("hub", "game", "fortune", "festival")
    else:
        add("hub", "game")
    return keys


def _same_lane_keys(pid, lane, post_lanes, magazine_titles, count=2):
    """같은 분류의 다른 매거진 글 'm:id' 목록. id 순서로 줄을 세워 자기 다음 글부터 돌아가며
    고르기 때문에, 분류 안의 글들이 서로 골고루 링크를 받는다."""
    ids = sorted(i for i, l in post_lanes.items() if l == lane and i in magazine_titles)
    if pid not in ids or len(ids) < 2:
        return []
    pos = ids.index(pid)
    out = []
    for step in range(1, len(ids)):
        out.append(f"m:{ids[(pos + step) % len(ids)]}")
        if len(out) >= count:
            break
    return out


def _auto_related_keys(post, lane, magazine_titles, post_lanes):
    """새로 올린 글(직접 정한 목록 없음)의 관련 링크: 분류에 맞는 안내 페이지 + 같은 분류의 다른 글."""
    keys = _related_keys_by_title(post.get("title", ""), lane)
    mags = _same_lane_keys(post.get("id"), lane, post_lanes, magazine_titles) if lane else []
    if not mags:
        return keys
    return keys[: RELATED_BOX_MAX - len(mags)] + mags


def build_related_box_html(post, magazine_titles, post_lanes=None):
    """호호 매거진 글 하단 '함께 보면 좋은 페이지' 박스 HTML. 매거진이 아니면 빈 문자열."""
    if post.get("category") != MAGAZINE_CATEGORY:
        return ""
    pid = post.get("id")
    post_lanes = post_lanes or {}
    lane = post_lanes.get(pid)
    keys = MAGAZINE_RELATED_MAP.get(pid)
    if keys is None:
        keys = _auto_related_keys(post, lane, magazine_titles, post_lanes)
    items = []
    for k in keys:
        if k.startswith("m:"):
            try:
                mid = int(k[2:])
            except ValueError:
                continue
            if mid == pid or mid not in magazine_titles:
                continue  # 자기 자신이거나 이번 실행에 없는(삭제된) 글은 건너뜀
            items.append(("mag", f"/blog/{MAGAZINE_ARCHIVE_SLUG}/{mid}.html",
                          magazine_titles[mid], "호호 매거진의 관련 글입니다."))
        elif k in RELATED_LINK_CATALOG:
            items.append(RELATED_LINK_CATALOG[k])
    items = items[:RELATED_BOX_MAX]
    if not items:
        return ""
    rows = []
    for kind, href, title, desc in items:
        rows.append(
            f'<a href="{html_lib.escape(href)}" style="display:block;padding:12px 14px;border:1px solid #e2e8f0;'
            f'border-radius:12px;background:#f8fafc;text-decoration:none">'
            f'<span style="display:inline-block;font-size:11px;font-weight:800;color:#4f46e5;background:#eef2ff;'
            f'padding:2px 9px;border-radius:999px">{RELATED_KIND_LABEL[kind]}</span>'
            f'<div style="font-size:14px;font-weight:800;color:#1e293b;margin-top:6px;line-height:1.45;word-break:keep-all">{html_lib.escape(title)}</div>'
            f'<div style="font-size:12.5px;color:#64748b;margin-top:2px;line-height:1.55;word-break:keep-all">{html_lib.escape(desc)}</div>'
            f'</a>'
        )
    # [ADD] 2026-11-10: 같은 분류 글 전체로 가는 링크(분류 페이지) + 매거진 전체 링크
    lane_footer = ""
    if lane in LANE_BY_SLUG:
        slug, name, emoji, _intro = LANE_BY_SLUG[lane]
        lane_footer = (
            '<div style="margin-top:14px;padding-top:12px;border-top:1px solid #f1f5f9;font-size:13px;color:#64748b">'
            f'<a href="{lane_url(slug)}" style="color:#4f46e5;font-weight:800;text-decoration:none">{emoji} {html_lib.escape(name)} 글 더 보기 →</a>'
            f' <span style="color:#cbd5e1">·</span> '
            f'<a href="/blog/{MAGAZINE_ARCHIVE_SLUG}/" style="color:#64748b;font-weight:700;text-decoration:none">호호 매거진 전체</a>'
            '</div>'
        )
    return (
        '<aside aria-label="함께 보면 좋은 페이지" style="margin-top:36px;padding:18px;border:1px solid #e2e8f0;'
        'border-radius:16px;background:#fff">'
        '<div style="font-size:15px;font-weight:900;color:#1e293b;margin-bottom:12px">🔗 함께 보면 좋은 페이지</div>'
        '<div style="display:grid;gap:10px">' + "".join(rows) + '</div>' + lane_footer + '</aside>'
    )


_BACK_TO_COMMUNITY_RE = re.compile(
    r"[ \t]*<(a|button)\b[^>]*>(?:(?!</\1>).)*?커뮤니티 전체로 돌아가기(?:(?!</\1>).)*?</\1>[ \t]*\n?", re.S
)


def render_post_html(template, post, magazine_titles=None, post_lanes=None):
    # [FIX] 2026-09-21: post["content"]를 html_lib.escape()로 감싸고 있었음 — writer.html이
    # 실제 <h1>/<h2>/<p>/<ul><li>/<strong> 등 진짜 HTML 태그로 저장한 본문을 여기서 다시
    # 이스케이프하면, 브라우저에는 제목·문단·목록이 아니라 "<h1>...</h1>" 글자가 그대로
    # 노출된다(실제로 blog/posts/10.html에서 이 증상이 확인됨). blog/index.html의 실시간
    # 화면(viewCommunityPost)은 이미 예전에 같은 이유로 이스케이프를 제거했는데, 정적 페이지를
    # 만드는 이 함수는 그때 같이 안 고쳐져 있었음. writer.html은 관리자 키로 보호된 대표님
    # 전용 도구라 공개 사용자가 임의로 글을 못 올리므로, 여기서도 이스케이프 없이 그대로
    # HTML로 해석해서 넣는다.
    content_html = post["content"]

    # excerpt(메타 설명 등에 쓰임)는 원래 raw content의 첫 줄을 그대로 잘라 썼는데, 그 줄이
    # "<h1>...</h1>" 같은 태그째로 시작하는 경우가 많아 메타 설명에 "&lt;h1&gt;..."이 그대로
    # 노출되는 문제가 있었음 — 태그를 먼저 제거하고, 문단 사이 줄바꿈도 공백 하나로 합친
    # 순수 텍스트에서 잘라낸다(줄바꿈을 안 합치면 자른 80자 안에 실제 개행문자가 섞여
    # <meta ... content="..."> 속성값 한 줄이 깨지는 문제가 있었음).
    plain_text = summary_text(post["content"], post["title"])
    excerpt = plain_text[:80] if plain_text else post["title"]

    html_out = template
    html_out = html_out.replace("{{POST_ID}}", str(post["id"]))
    html_out = html_out.replace("{{CATEGORY}}", html_lib.escape(post["category"]))
    html_out = html_out.replace("{{TITLE}}", html_lib.escape(post["title"]))
    html_out = html_out.replace("{{AUTHOR}}", html_lib.escape(post["author"]))
    html_out = html_out.replace("{{DATE}}", format_date(post["created_at"]))
    html_out = html_out.replace("{{EXCERPT}}", html_lib.escape(excerpt))
    html_out = html_out.replace("{{CONTENT_HTML}}", content_html)
    # [ADD] 2026-10-27: 매거진 글 하단 관련 링크 박스(템플릿의 {{RELATED_HTML}} 자리, 매거진 외 카테고리는 빈 문자열)
    # [ADD] 2026-11-10: 자동 분류 결과(post_lanes)를 글 화면에 반영 — 제목 위 분류 배지({{LANE_HTML}}),
    # 운세 분류 글의 안내 박스, 같은 분류 글 링크가 든 관련 링크 박스. 매거진이 아닌 글은 모두 빈 문자열.
    lane = (post_lanes or {}).get(post["id"]) if post.get("category") == MAGAZINE_CATEGORY else None
    html_out = html_out.replace("{{LANE_HTML}}", build_lane_badge_html(lane))
    html_out = html_out.replace(
        "{{RELATED_HTML}}",
        build_lane_notice_html(lane, post["content"]) + build_related_box_html(post, magazine_titles or {}, post_lanes),
    )
    # [ADD] 2026-09-21: 글 카테고리에 따라 실제 파일 위치(주소)가 blog/posts/ 또는
    # blog/magazine/ 로 갈라지게 되어, 템플릿이 canonical/og:url 태그에 쓸 수 있도록
    # 이 글의 "진짜 전체 주소"를 넘겨준다. (템플릿에 {{POST_URL}}이 없으면 그냥
    # 무시되니 안전함 — 아직 실제 템플릿 파일을 못 받아서, 있다면 이걸로 채워질
    # 자리를 미리 준비만 해둔 것.)
    html_out = html_out.replace("{{POST_URL}}", post_output_url(post))

    # [ADD] 2026-11-15: 매거진 글에서는 SNS 공유 버튼과 댓글 영역을 뺀다(대표님 요청).
    # 템플릿의 HH_SOCIAL_START ~ HH_SOCIAL_END 구간(카카오 SDK, 공유·댓글 화면, 관련 스크립트)을
    # 통째로 지운다. 공지·업데이트 등 다른 카테고리 글은 그대로 두고 표시 주석만 지운다.
    # 템플릿에 이 표시가 없으면(옛 템플릿) 아무것도 지우지 않고 로그만 남긴다.
    social_re = re.compile(r'[ \t]*<!-- HH_SOCIAL_START\b[^>]*-->.*?<!-- HH_SOCIAL_END -->[ \t]*\n?', re.S)
    # [ADD] 2026-12-18: 매거진 글에서는 제목 위 조회수(👁)를 뺀다(대표님 요청). 템플릿은 그대로 두고
    # 조회수 표시(<span id="page-view-count">)와 숫자를 채우는 스크립트(page-view-num)만 지운다.
    # 공지사항·업데이트·게임소개 글은 그대로 둔다.
    view_span_re = re.compile(r'[ \t]*<span id="page-view-count"[^>]*>.*?</span></span>[ \t]*\n?', re.S)
    view_script_re = re.compile(r'[ \t]*<script>(?:(?!</script>).)*?page-view-num(?:(?!</script>).)*?</script>[ \t]*\n?', re.S)
    if post.get("category") == MAGAZINE_CATEGORY:
        # [ADD] 2026-11-26: 매거진 글 하단의 "← 커뮤니티 전체로 돌아가기" 링크를 뺀다(대표님 요청).
        # 템플릿(templates/community_post_template.html)은 건드리지 않고, 링크 글자를 가진 <a>/<button>만 지운다.
        html_out, back_removed = _BACK_TO_COMMUNITY_RE.subn("", html_out)
        if back_removed == 0:
            print(f"⚠️ {post['id']}: '커뮤니티 전체로 돌아가기' 링크를 못 찾았습니다 (이미 없거나 템플릿 문구가 다름).", file=sys.stderr)
        html_out, view_removed = view_span_re.subn("", html_out)
        html_out, view_script_removed = view_script_re.subn("", html_out)
        if view_removed == 0 or view_script_removed == 0:
            print(f"⚠️ {post['id']}: 조회수 표시/스크립트를 못 찾았습니다 (이미 없거나 템플릿이 다름).", file=sys.stderr)
        html_out, removed = social_re.subn("", html_out)
        if removed == 0:
            print(
                f"⚠️ {post['id']}: 템플릿에 HH_SOCIAL 표시가 없어 공유·댓글 영역을 빼지 못했습니다 (템플릿 확인 필요).",
                file=sys.stderr,
            )
    else:
        # [ADD] 2026-12-26: 공지사항·업데이트 글에서는 댓글 칸(입력창·목록)과 댓글 불러오기/등록 스크립트를 뺀다
        # (대표님 요청). 공유 버튼은 그대로 둔다. 제목 위 조회수(👁)는 화면에서만 숨긴다 — 조회수 집계
        # (Worker 호출)는 그대로라 숫자는 계속 쌓인다. 템플릿은 건드리지 않고 생성 시점에만 처리하며,
        # 못 찾으면 조용히 넘어가지 않고 로그를 남긴다.
        if post.get("category") in NOINDEX_CATEGORIES:
            html_out, box_removed = _COMMENT_BOX_RE.subn("", html_out)
            html_out, js_removed = _COMMENT_JS_RE.subn("", html_out)
            if box_removed != 1 or js_removed != 1:
                print(
                    f"⚠️ {post['id']}: 댓글 칸 제거가 완전하지 않습니다 (칸 {box_removed}곳, 스크립트 {js_removed}곳 제거 — 템플릿 확인 필요).",
                    file=sys.stderr,
                )
            _vc_old = '<span id="page-view-count" style="display:inline-flex;'
            if html_out.count(_vc_old) == 1:
                html_out = html_out.replace(_vc_old, '<span id="page-view-count" style="display:none;')
            else:
                print(f"⚠️ {post['id']}: 조회수 표시를 숨기지 못했습니다 (템플릿 확인 필요).", file=sys.stderr)
        html_out = re.sub(r'[ \t]*<!-- HH_SOCIAL_(?:START\b[^>]*|END) -->[ \t]*\n?', "", html_out)

    # [ADD] 2026-10-06: 공지사항/업데이트 글은 생성 시점에 canonical 태그 바로 다음 줄에
    # noindex 메타 태그를 자동으로 끼워넣는다. follow는 유지해서(noindex,follow) 검색엔진이
    # 이 페이지 자체는 색인하지 않지만, 페이지 안의 다른 링크(다른 글, 메뉴 등)는 계속
    # 따라가게 한다. canonical 줄을 못 찾으면(템플릿 변경 등) 조용히 건너뛰지 않고 로그를
    # 남겨서 Actions 화면에서 바로 알 수 있게 한다.
    if post.get("category") in NOINDEX_CATEGORIES:
        # [ADD] 2026-10-27: 색인에서 뺀 짧은 글(공지·업데이트)에는 애드센스 로더도 넣지 않는다
        # ("가치가 별로 없는 콘텐츠" 대응 — 본문이 짧은 페이지에 광고 코드가 있으면 불리).
        html_out = re.sub(
            r'[ \t]*<script\b[^>]*pagead2\.googlesyndication\.com/pagead/js/adsbygoogle\.js[^>]*>\s*</script>[ \t]*\n?',
            "",
            html_out,
        )
        canonical_line = f'<link rel="canonical" href="{post_output_url(post)}">'
        if canonical_line in html_out:
            html_out = html_out.replace(
                canonical_line,
                canonical_line + '\n    <meta name="robots" content="noindex,follow">',
                1,
            )
        else:
            print(
                f"⚠️ {post['id']}: canonical 태그를 못 찾아 noindex를 추가하지 못했습니다 (템플릿 확인 필요).",
                file=sys.stderr,
            )

    return html_out


def generate_post_pages(posts):
    os.makedirs(POSTS_DIR, exist_ok=True)
    os.makedirs(MAGAZINE_ARCHIVE_DIR, exist_ok=True)
    template = open(TEMPLATE_PATH, encoding="utf-8").read()

    def collect_ids(directory):
        ids = set()
        if not os.path.isdir(directory):
            return ids
        for f in os.listdir(directory):
            if f == "index.html" or not f.endswith(".html"):
                continue  # index.html(아카이브 목록)이나 .html이 아닌 파일은 글 파일이 아니므로 제외
            stem = f[: -len(".html")]
            if stem.isdigit():
                ids.add(int(stem))
        return ids

    existing_posts_ids = collect_ids(POSTS_DIR)
    existing_magazine_ids = collect_ids(MAGAZINE_ARCHIVE_DIR)
    current_ids = {p["id"] for p in posts}

    new_count = 0
    updated_count = 0
    # [ADD] 2026-10-17: 매거진 목록 페이지(build_magazine_archive_page)에 보여줄
    # 3줄 미리보기용 — 어차피 아래에서 글마다 fetch_post_detail()로 본문을 이미
    # 받아오고 있어서, 매거진 목록을 만들 때 같은 본문을 또 fetch하지 않도록
    # 여기서 한 번만 받아온 걸 모아뒀다가 넘겨준다.
    post_excerpts = {}
    # [ADD] 2026-10-27: 매거진 글 하단 관련 링크 박스에서 쓰는 {id: 제목} (이번 실행에 실제 존재하는 매거진 글만)
    magazine_titles = {p["id"]: p["title"] for p in posts if p.get("category") == MAGAZINE_CATEGORY}
    # [ADD] 2026-11-10: 분류(post_lanes)는 "같은 분류의 다른 글"을 글마다 링크해야 해서, 글을 하나씩
    # 렌더링하기 전에 본문을 전부 먼저 받아 분류부터 끝낸다(글당 fetch 횟수는 예전과 같다).
    details = {}
    for p in posts:
        d = fetch_post_detail(p["id"])
        if d:
            details[p["id"]] = d
    post_lanes = {
        p["id"]: classify_magazine_post(details.get(p["id"]) or p)
        for p in posts if p.get("category") == MAGAZINE_CATEGORY
    }
    for p in posts:
        target_dir = post_output_dir(p)
        target_path = os.path.join(target_dir, f"{p['id']}.html")
        # [ADD] 카테고리가 바뀐 글 처리: "지금 카테고리 기준으로는 틀린" 예전 위치에
        # 파일이 남아있으면(예: 매거진 → 다른 카테고리로 바뀌었는데 blog/magazine/에
        # 옛 파일이 남아있는 경우, 또는 그 반대) 지워서 주소가 카테고리를 계속
        # 따라가게 한다.
        other_dir = MAGAZINE_ARCHIVE_DIR if target_dir is POSTS_DIR else POSTS_DIR
        other_path = os.path.join(other_dir, f"{p['id']}.html")
        if os.path.exists(other_path):
            os.remove(other_path)
            other_rel = "blog/posts" if other_dir is POSTS_DIR else f"blog/{MAGAZINE_ARCHIVE_SLUG}"
            print(f"  - {other_rel}/{p['id']}.html 삭제 (카테고리 변경으로 주소 이동됨)")

        # [FIX] 2026-10-12: 예전에는 target_path가 이미 있으면 "게시글 내용은 불변"이란
        # 이유로 재생성을 아예 건너뛰었다. 하지만 글 '내용'은 안 바뀌어도 모든 글이
        # 공유하는 상단 메뉴(SITE_HEADER_HTML)나 템플릿 자체는 나중에 바뀔 수 있는데,
        # 그 경우 이미 만들어진 과거 글들은 영원히 그 시점의 옛날 메뉴를 보여주는 채로
        # 멈춰 있었다 — 실제로 상단 메뉴에 "아이랑 나들이 지도"/"꿈해몽 사전" 링크를
        # 나중에 추가했는데, blog/magazine/ 아카이브 목록(매번 다시 그려짐)에는
        # 반영됐지만 그 전에 이미 생성돼 있던 blog/magazine/27.html 같은 개별 글
        # 페이지에는 반영되지 않는 문제로 발견됨. 이제 매번 실행할 때마다 모든 글을
        # 항상 최신 템플릿/헤더로 다시 렌더링한다 — 글 내용이 실제로 그대로면 렌더링
        # 결과도 바이트 단위로 동일하므로 git 커밋에는 변화가 없고, 헤더/템플릿을
        # 고친 뒤 다음 자동 실행(3시간 주기) 때 기존 글들에도 자동으로 반영된다.
        was_existing = os.path.exists(target_path)
        detail = details.get(p["id"])
        if not detail:
            continue
        post_excerpts[p["id"]] = list_preview(detail.get("content", ""), title=detail.get("title", ""))
        html_out = render_post_html(template, detail, magazine_titles, post_lanes)
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(html_out)
        if was_existing:
            updated_count += 1
        else:
            new_count += 1
            lane_note = f" → 분류: {LANE_BY_SLUG[post_lanes[p['id']]][1]}" if p["id"] in post_lanes else ""
            print(f"  + {post_output_rel(p)} 생성 ({detail['title']}){lane_note}")

    # 삭제된 게시글의 정적 파일 정리 (두 폴더 다 확인)
    removed_count = 0
    for rid in existing_posts_ids - current_ids:
        path = os.path.join(POSTS_DIR, f"{rid}.html")
        if os.path.exists(path):
            os.remove(path)
            removed_count += 1
            print(f"  - blog/posts/{rid}.html 삭제 (원본 게시글 삭제됨)")
    for rid in existing_magazine_ids - current_ids:
        path = os.path.join(MAGAZINE_ARCHIVE_DIR, f"{rid}.html")
        if os.path.exists(path):
            os.remove(path)
            removed_count += 1
            print(f"  - blog/{MAGAZINE_ARCHIVE_SLUG}/{rid}.html 삭제 (원본 게시글 삭제됨)")

    return new_count, removed_count, updated_count, post_excerpts, post_lanes


# 커뮤니티 페이지가 처음 열렸을 때 기본으로 보여주는 탭(= window.onload의 switchBoard 기본값과
# 반드시 일치시켜야, 정적 콘텐츠 → 자바스크립트 실시간 콘텐츠로 바뀔 때 내용이 안 튄다).
PAST_LIST_SIZE = 10  # 실시간 화면의 PAST_LIST_SIZE와 동일하게 맞춤
FOOTER_LATEST_SIZE = 3  # footer.html "최신 소식" 칸에 보여줄 개수


def update_blog_index_static_list(posts):
    """blog/index.html의 커뮤니티 피드 자리를 정적 텍스트로 채워 넣는다.

    실시간 화면과 완전히 같은 모양(카테고리 배지 → 최신 글 1개는 본문까지 통째로
    → 그 아래 지난 글 목록)으로 렌더링한다. 이건 자바스크립트가 데이터를 불러오기
    '전'에 이미 페이지 소스에 존재하는 정적 텍스트라, 크롤러가 자바스크립트 실행
    없이도 최신 글 본문을 그대로 읽을 수 있다. 자바스크립트가 로드되면 이 자리를
    같은 모양으로 다시 그려 넣으며 공유·댓글 UI를 덧붙인다(내용이 이미 같으므로
    화면이 튀지 않는다).
    """
    if not os.path.exists(BLOG_INDEX_PATH):
        print("⚠️ blog/index.html을 찾을 수 없어 정적 목록 갱신을 건너뜁니다.", file=sys.stderr)
        return

    html_content = open(BLOG_INDEX_PATH, encoding="utf-8").read()

    # [FIX] 2026-09-21: 커뮤니티 정적 목록(크롤러가 보는 첫 화면 + JS 로드 전 화면)에는
    # "호호 매거진" 글을 안 섞는다. 매거진은 /blog/magazine/ 라는 자기 전용 목록
    # 페이지가 따로 있어서, 여기 커뮤니티 목록에도 똑같이 섞여 나오면 같은 글이
    # 두 군데(커뮤니티의 짧은 미리보기 vs 매거진 전용 목록)에 다른 모습으로 중복
    # 노출된다는 지적을 반영. (blog/index.html의 실시간 화면 쪽 getBoardFilteredPosts()도
    # 같은 날 같은 이유로 동일하게 고쳐서, 정적 폴백 → 실시간 전환 시 내용이 안 튄다.)
    posts = [p for p in posts if p.get("category") != MAGAZINE_CATEGORY]

    if not posts:
        items_html = ""
    else:
        latest = posts[0]
        detail = fetch_post_detail(latest["id"])
        if detail:
            # [FIX] 2026-09-21: html_lib.escape()로 감싸고 있었음 — render_post_html()과 같은
            # 이유로, writer.html이 진짜 HTML 태그로 저장한 본문을 여기서 다시 이스케이프하면
            # blog/index.html 정적 폴백(크롤러가 보는 첫 화면)에 "<h1>...</h1>" 글자가 그대로
            # 노출된다. 실시간 화면(viewCommunityPost, blog/index.html 안의 JS)은 이미
            # 이스케이프 없이 post.content.replace(/\n/g,'<br>')만 쓰고 있으므로, 여기서도
            # 그것과 완전히 동일하게 맞춘다(정적 폴백 → JS 렌더링 전환 시 내용이 안 튀어야 함).
            content_html = detail["content"].replace("\n", "<br>")
            title_escaped = html_lib.escape(detail["title"])
            author_escaped = html_lib.escape(detail["author"])
            category_escaped = html_lib.escape(detail["category"])
            latest_html = (
                f'<span style="display:inline-block;background:#eef2ff;color:#4f46e5;'
                f'font-size:11px;font-weight:800;padding:4px 12px;border-radius:9999px;'
                f'margin-bottom:10px">{category_escaped}</span>'
                f'<h2 style="font-size:22px;font-weight:900;color:#1e293b;margin:8px 0 6px">{title_escaped}</h2>'
                f'<p style="color:#94a3b8;font-size:13px;margin-bottom:20px">'
                f'{author_escaped} · {format_date(detail["created_at"])}</p>'
                f'<div style="color:#334155;font-size:14px;line-height:1.9;margin-bottom:24px">'
                f'{content_html}</div>'
            )
        else:
            latest_html = ""

        past = posts[1:1 + PAST_LIST_SIZE]
        past_items = ""
        for p in past:
            p_title = html_lib.escape(p["title"])
            p_author = html_lib.escape(p["author"])
            p_category = html_lib.escape(p["category"])
            past_items += (
                f'<a href="/blog/posts/{p["id"]}.html" class="bbs-post" style="display:block;text-decoration:none">'
                f'<div class="bbs-post-title">{p_title}</div>'
                f'<div class="bbs-post-meta">'
                f'<span>{p_category}</span>'
                f'<span>{format_date(p["created_at"])}</span>'
                f'<span>👤 {p_author}</span>'
                f'</div>'
                f'</a>\n                                '
            )

        past_html = ""
        if past_items:
            past_html = (
                '<div style="margin-top:32px;padding-top:24px;border-top:1px solid #e2e8f0">'
                '<div style="font-size:12px;font-weight:900;color:#94a3b8;letter-spacing:.05em;'
                f'margin-bottom:12px">📋 지난 글</div>'
                f'<div>{past_items}</div>'
                '</div>'
            )

        items_html = latest_html + past_html

    start_marker = "<!-- COMMUNITY_STATIC_LIST_START -->"
    end_marker = "<!-- COMMUNITY_STATIC_LIST_END -->"

    count = html_content.count(start_marker)
    if count == 0:
        print("⚠️ blog/index.html에서 정적 목록 마커를 찾지 못했습니다. 수동 확인이 필요합니다.", file=sys.stderr)
        return

    pattern = re.compile(re.escape(start_marker) + r".*?" + re.escape(end_marker), re.DOTALL)
    replacement = f"{start_marker}\n                                {items_html}{end_marker}"
    new_html, n_subs = pattern.subn(replacement, html_content)

    with open(BLOG_INDEX_PATH, "w", encoding="utf-8") as f:
        f.write(new_html)
    shown_count = (1 if posts else 0) + (len(past) if posts else 0)
    print(f"  ✓ blog/index.html 정적 목록 갱신 완료 (최신글+지난글 {shown_count}개, {n_subs}곳 반영)")


# [ADD] 2026-10-19: footer.html "최신 소식" 칸 — 공지사항/업데이트/호호 매거진을 합쳐서
# 최신 생성일순 3개만(게임소개는 제외) 보여준다. posts는 fetch_all_posts()가 이미
# created_at 기준 내림차순으로 정렬해서 넘겨주므로 필터링 후 앞에서 3개만 자르면 된다.
FOOTER_LATEST_CATEGORIES = {"공지사항", "업데이트", MAGAZINE_CATEGORY}

_CATEGORY_BADGE_COLOR = {
    "공지사항": "#f59e0b",
    "업데이트": "#4f46e5",
    MAGAZINE_CATEGORY: "#ec4899",
}


FOOTER_SUMMARY_MAX = 140  # footer "최신 소식"의 호호 매거진 요약 줄 최대 글자 수(화면에서는 2줄까지만 보임)
# [ADD] 2026-11-30: 마우스를 올리면 제목에 밑줄(웹게임 10종 카드와 같은 효과). 이 스타일은 마커 사이에 같이 써서 모든 페이지에 적용된다
#   (footer.html 의 <style> 이나 Tailwind 에 기대지 않는다).
FOOTER_HOVER_STYLE = '<style id="hpf-news-hover">.hpf-news a:hover .hpf-nt{text-decoration:underline;text-underline-offset:3px}</style>'


def update_footer_latest(posts, post_excerpts=None):
    """footer.html의 FOOTER_LATEST_START~END 마커 사이를 최신글 3개로 갱신한다.

    [ADD] 2026-11-30: 호호 매거진 글에는 제목 아래에 "📌 한줄요약"(없으면 본문 앞부분 — 매거진 목록과 같은 문구,
    post_excerpts)을 2줄까지 보여 준다. 공지사항·업데이트는 예전처럼 제목 한 줄만 보여 준다.
    """
    if not os.path.exists(FOOTER_PATH):
        print("⚠️ footer.html을 찾을 수 없어 최신 소식 갱신을 건너뜁니다.", file=sys.stderr)
        return

    html_content = open(FOOTER_PATH, encoding="utf-8").read()

    latest = [p for p in posts if p.get("category") in FOOTER_LATEST_CATEGORIES][:FOOTER_LATEST_SIZE]

    if not latest:
        items_html = '<li style="color:#64748b">아직 소식이 없습니다.</li>'
    else:
        items = []
        for p in latest:
            title = html_lib.escape(p["title"])
            category = html_lib.escape(p["category"])
            color = _CATEGORY_BADGE_COLOR.get(p["category"], "#94a3b8")
            url = post_output_url(p)
            title_span = ('<span class="hpf-nt" style="display:block;font-size:13px;overflow:hidden;'
                          'text-overflow:ellipsis;white-space:nowrap">' + title + '</span>')
            summary = ""
            if p.get("category") == MAGAZINE_CATEGORY and post_excerpts:
                summary = " ".join(str(post_excerpts.get(p["id"]) or "").split())
                if len(summary) > FOOTER_SUMMARY_MAX:
                    summary = summary[:FOOTER_SUMMARY_MAX].rstrip(" ,.·") + "…"
            if summary:
                body_span = (
                    '<span style="min-width:0;flex:1">' + title_span
                    + '<span style="display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;'
                    'font-size:12px;line-height:1.6;color:#94a3b8;margin-top:2px;white-space:normal">'
                    + html_lib.escape(summary) + '</span></span>'
                )
            else:
                body_span = title_span.replace("display:block;", "", 1)
            items.append(
                '<li><a href="' + url + '" style="display:flex;align-items:baseline;gap:8px;'
                'text-decoration:none;overflow:hidden" class="hover:text-white transition">'
                '<span style="flex:none;font-size:11px;font-weight:800;color:' + color + '">'
                + category + '</span>'
                + body_span +
                '</a></li>'
            )
        items_html = FOOTER_HOVER_STYLE + "".join(items)

    start_marker = "<!-- FOOTER_LATEST_START -->"
    end_marker = "<!-- FOOTER_LATEST_END -->"

    if start_marker not in html_content:
        print("⚠️ footer.html에서 최신 소식 마커를 찾지 못했습니다. 수동 확인이 필요합니다.", file=sys.stderr)
        return

    pattern = re.compile(re.escape(start_marker) + r".*?" + re.escape(end_marker), re.DOTALL)
    replacement = f"{start_marker}{items_html}{end_marker}"
    new_html, n_subs = pattern.subn(replacement, html_content)

    with open(FOOTER_PATH, "w", encoding="utf-8") as f:
        f.write(new_html)
    print(f"  ✓ footer.html 최신 소식 갱신 완료 ({len(latest)}개, {n_subs}곳 반영)")


# [ADD] 2026-10-27: 매거진 "목록" 페이지(build_magazine_archive_page)는 /footer.html 을 불러오지 않아,
# footer.html 에 들어있는 모바일 햄버거 2열(compact) 스타일이 적용되지 않았다. update_nav_menu.py 가
# 이 파일에 직접 끼워 넣어도 이 페이지는 3시간마다 통째로 다시 써지기 때문에 매번 사라졌다
# (그래서 "호호 매거진 햄버거 메뉴만 안 바뀜"). 근본 해결로 이 생성기가 매번 같은 블록을 넣는다.
# footer.html 의 <style id="mm-compact"> 와 규칙이 같다(767px 이하에서만 적용). f-string 밖의 일반
# 문자열이라 CSS 중괄호를 그대로 쓴다.
MM_COMPACT_STYLE = """<style id="mm-compact">
  @media (max-width: 767px) {
    #mobile-menu > div, #game-mobile-menu > div { display: grid !important; grid-template-columns: 1fr 1fr; gap: 2px 8px !important; padding: 6px 14px 10px !important; }
    #mobile-menu > div > *, #game-mobile-menu > div > * { margin: 0 !important; min-width: 0; }
    #mobile-menu > div > div, #game-mobile-menu > div > div { grid-column: 1 / -1; }
    #mobile-menu > div > div.border-t, #game-mobile-menu > div > div[style*="border-top"] { margin: 4px 0 !important; }
    #mobile-menu a, #mobile-menu button, #game-mobile-menu a { padding: 9px 12px !important; line-height: 1.3 !important; font-size: 14px !important; }
  }
</style>
"""


# [ADD] 2026-11-10: 매거진 목록 페이지(/blog/magazine/)와 분류 페이지(/blog/magazine/<슬러그>/)가
# 같은 뼈대를 쓰도록 공통 템플릿으로 뺐다. 토큰(%%...%%)을 .replace()로 채우는 방식이라
# CSS/JS의 중괄호를 따로 이스케이프할 필요가 없다.
ARCHIVE_PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="ko">
<head>
<script async src="https://www.googletagmanager.com/gtag/js?id=G-VGTXTM4R91"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
  gtag('config', 'G-VGTXTM4R91');
</script>
<meta charset="UTF-8">
<!-- HP_THEME_HEAD v1 -->
<script>try{if(localStorage.getItem("hp-theme")==="dark"){var d=document.documentElement;d.classList.add("hp-dark","hp-wait");var l=document.createElement("link");l.rel="stylesheet";l.href="/theme.css?v=20261214b";document.head.appendChild(l);setTimeout(function(){d.classList.remove("hp-wait");if(!window.__hpTheme)d.classList.remove("hp-dark")},2500)}}catch(e){}</script>
<style>html.hp-wait{background:#0b1120}html.hp-wait body{visibility:hidden}</style>
<script defer src="/theme.js?v=20261214b"></script>
<!-- /HP_THEME_HEAD -->
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>%%DOC_TITLE%%</title>
<meta name="description" content="%%DESC%%">
<link rel="canonical" href="%%CANONICAL%%">
%%ROBOTS_META%%<meta property="og:title" content="%%DOC_TITLE%%">
<meta property="og:description" content="%%DESC%%">
<meta property="og:url" content="%%CANONICAL%%">
<link rel="icon" href="/favicon.svg">
%%ADS_SCRIPT%%<script src="https://cdn.tailwindcss.com"></script>
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;700;900&display=swap');
body { font-family: 'Noto Sans KR', sans-serif; }
.post-list { list-style: none; padding: 0; margin: 0; }
.post-item { display: block; padding: 16px 0; border-bottom: 1px solid #f1f5f9; text-decoration: none; color: inherit; }
.post-title { font-size: 16px; font-weight: 800; color: #1e293b; margin-bottom: 6px; transition: color .15s; }
/* [ADD] 2026-12-17: 글자에 마우스를 올리면 제목 색이 바뀐다(고객센터 목록·웹게임 카드와 같은 색: 라이트 #4f46e5 / 다크 #9590ea).
   다크 규칙은 theme.css 의 .post-title(!important)보다 우선하도록 :hover 를 붙여 이 페이지 안에 둔다. */
.post-item:hover .post-title { color: #4f46e5; }
html.hp-dark .post-item:hover .post-title { color: #9590ea !important; }
.rp-card b { transition: color .15s; }
.rp-card:hover b { color: #4f46e5; }
html.hp-dark .rp-card:hover b { color: #9590ea !important; }
.post-excerpt {
    font-size: 13px; color: #64748b; line-height: 1.5; margin: 0 0 8px;
    display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden;
}
.post-meta { font-size: 12px; color: #94a3b8; }
.post-meta span { margin-right: 10px; }
.empty { color: #94a3b8; font-size: 14px; padding: 40px 0; text-align: center; list-style: none; }
.back-link { display: inline-block; margin-top: 28px; color: #4f46e5; font-weight: 700; text-decoration: none; font-size: 14px; }
.lane-chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 16px 0 6px; }
.lane-chip { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; border-radius: 999px; border: 1px solid #e2e8f0; background: #fff; color: #475569; font-size: 13px; font-weight: 700; text-decoration: none; }
.lane-chip span { font-size: 11px; color: #94a3b8; font-weight: 800; }
.lane-chip.on { background: #4f46e5; border-color: #4f46e5; color: #fff; }
.lane-chip.on span { color: #c7d2fe; }
.pager { display: flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: 6px; margin: 28px 0 8px; }
.pager a, .pager span { display: inline-flex; align-items: center; justify-content: center; min-width: 38px; height: 38px; padding: 0 12px; border-radius: 10px; border: 1px solid #e2e8f0; background: #fff; color: #475569; font-size: 14px; font-weight: 700; text-decoration: none; }
.pager a:hover { border-color: #4f46e5; color: #4f46e5; }
.pager .cur { background: #4f46e5; border-color: #4f46e5; color: #fff; }
.pager .gap { border: none; background: transparent; min-width: 20px; padding: 0; color: #94a3b8; }
.lane-badge { display: inline-block; font-size: 11px; font-weight: 800; color: #4f46e5; background: #eef2ff; padding: 1px 9px; border-radius: 999px; margin-right: 10px; }
.related-pages { margin: 34px 0 6px; }
.rp-title { font-size: 15px; font-weight: 900; color: #1e293b; margin: 0 0 10px; }
.rp-grid { display: grid; grid-template-columns: 1fr; gap: 10px; }
@media (min-width: 640px) { .rp-grid { grid-template-columns: repeat(3, 1fr); } }
.rp-card { display: block; padding: 14px 16px; border: 1px solid #e2e8f0; border-radius: 16px; background: #fff; text-decoration: none; color: inherit; transition: border-color .15s, box-shadow .15s; }
.rp-card:hover { border-color: #818cf8; box-shadow: 0 6px 18px rgba(79,70,229,.10); }
.rp-card b { display: block; font-size: 14.5px; font-weight: 900; color: #312e81; margin-bottom: 4px; }
.rp-card span { display: block; font-size: 12.5px; line-height: 1.5; color: #64748b; word-break: keep-all; }
/* [ADD] 2026-12-17: 목록(왼쪽) + 오른쪽 칸(추천 매거진·함께 보면 좋은 페이지). 좁은 화면(1024px 미만)에서는 목록 아래로 내려간다.
   색은 기존 .rp-card/.rp-title 를 그대로 써서 다크 모드(theme.css)도 따로 손볼 필요가 없다. */
.mm-layout { display: block; }
.mm-side { margin-top: 8px; }
.rp-block { margin: 30px 0 6px; }
.mm-side .rp-card b { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
@media (min-width: 1024px) {
    .mm-layout { display: grid; grid-template-columns: minmax(0, 1fr) 320px; gap: 36px; align-items: start; }
    .mm-side { position: sticky; top: 96px; margin-top: 0; max-height: calc(100vh - 112px); overflow-y: auto; scrollbar-width: none; }
    .mm-side::-webkit-scrollbar { display: none; }
    .rp-block:first-child { margin-top: 0; }
    .mm-side .rp-grid { grid-template-columns: 1fr; }
}
</style>
%%MM_STYLE%%</head>
<body class="bg-slate-50 text-slate-900 min-h-screen flex flex-col">
%%HEADER%%
<main class="flex-grow max-w-5xl mx-auto w-full px-4 py-10">
<div class="mm-layout">
<div class="mm-main">
<h1 style="font-size:1.6rem;font-weight:900;margin-bottom:6px">%%H1%%</h1>
<p class="intro">%%INTRO%%</p>
%%CHIPS%%
<ul class="post-list">
%%ITEMS%%
</ul>
%%PAGER%%
%%BACK%%
</div>

<!-- [CHANGE] 2026-12-17: 목록 아래에 있던 "함께 보면 좋은 페이지"를 오른쪽 칸으로 옮기고 "추천 매거진 5개"를 위에 더했다.
     (2026-11-30: 호호픽 같은 자바스크립트 블록 없이 정적 HTML 진짜 <a> 로만 둔다는 원칙은 그대로) -->
<aside class="mm-side" aria-label="추천 글과 관련 페이지">
%%ASIDE%%
</aside>
</div>
</main>
%%FOOTER%%
</body>
</html>"""

ADSENSE_LOADER_TAG = (
    '<!-- [ADD] 2026-10-10: 애드센스 광고 코드가 개별 글(community_post_template.html)에는\n'
    '     있는데 이 매거진 "목록" 페이지에는 빠져있었음 — 애드센스 품질 심사에서\n'
    '     "광고 코드가 누락되었거나 불완전한 경우"로 잡힐 수 있어 개별 글과 동일하게 추가. -->\n'
    '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-7990191075290055" crossorigin="anonymous"></script>\n'
)


def _lane_chips_html(counts, total, current=None):
    """매거진 목록 위의 분류 칩. 글이 있는 분류만 보여주고, current는 현재 보고 있는 분류(강조)."""
    if not total:
        return ""

    def chip(label, n, href, on):
        cls = "lane-chip on" if on else "lane-chip"
        cur = ' aria-current="page"' if on else ""
        return f'<a class="{cls}" href="{href}"{cur}>{label} <span>{n}</span></a>'

    parts = [chip("전체", total, f"/blog/{MAGAZINE_ARCHIVE_SLUG}/", current is None)]
    for slug, name, emoji, _intro in MAGAZINE_LANES:
        n = counts.get(slug, 0)
        if n:
            parts.append(chip(f"{emoji} {html_lib.escape(name)}", n, lane_url(slug), current == slug))
    # [ADD] 2026-12-12: 게임공략 모음으로 가는 바로가기 칩(상단 메뉴에서 게임공략을 뺀 대신 매거진 안에서 찾을 수 있게 한다).
    #   분류가 아니라 /guides/ 로 가는 링크라서 글 수는 붙이지 않는다.
    parts.append('<a class="lane-chip" href="/guides/index.html">🎮 게임공략 모음 →</a>')
    return '<nav class="lane-chips" aria-label="호호 매거진 분류">' + "".join(parts) + "</nav>"


def _archive_items_html(magazine_posts, post_excerpts, post_lanes, with_badge, empty_text):
    if not magazine_posts:
        return f'<li class="empty">{empty_text}</li>'
    rows = []
    for p in magazine_posts:
        title = html_lib.escape(p["title"])
        author = html_lib.escape(p["author"])
        excerpt = html_lib.escape(post_excerpts.get(p["id"], ""))
        excerpt_html = f'<p class="post-excerpt">{excerpt}</p>' if excerpt else ""
        badge = ""
        lane = post_lanes.get(p["id"])
        if with_badge and lane in LANE_BY_SLUG:
            _slug, name, emoji, _intro = LANE_BY_SLUG[lane]
            badge = f'<span class="lane-badge">{emoji} {html_lib.escape(name)}</span>'
        rows.append(
            f'<li><a class="post-item" href="/blog/{MAGAZINE_ARCHIVE_SLUG}/{p["id"]}.html">'
            f'<div class="post-title">{title}</div>'
            f'{excerpt_html}'
            f'<div class="post-meta">{badge}<span>{format_date(p["created_at"])}</span>'
            f'<span>👤 {author}</span></div>'
            f'</a></li>'
        )
    return "\n".join(rows)


# [ADD] 2026-12-17: 목록 오른쪽 칸 "추천 매거진" — 조회수 순위가 아니라 운영자가 고른 글이다(그래서 이름도 '인기'가 아니라 '추천').
# 글 번호를 순서대로 적으면 된다(1번째가 맨 위). 없어졌거나 매거진이 아닌 글 번호는 자동으로 건너뛰고,
# 하나도 없으면 이 칸 자체를 숨긴다. 고른 기준: 검색으로 찾는 주제인가 / 한 번 읽으면 쓸모가 남는 글인가 /
# 직접 센 숫자·양식 같은 자료가 들어 있는가 / 분류가 한쪽으로 쏠리지 않는가.
FEATURED_MAGAZINE_IDS = [55, 56, 60, 67, 27]

RELATED_PAGES_HTML = (
    '<section class="rp-block" aria-label="관련 페이지">\n'
    '<h2 class="rp-title">🔗 함께 보면 좋은 페이지</h2>\n'
    '<div class="rp-grid">\n'
    '<a class="rp-card" href="/festival/"><b>🗺️ 아이랑 나들이 지도</b><span>전국 축제와 아이랑 가볼 만한 곳을 지도에서 찾아보세요.</span></a>\n'
    '<a class="rp-card" href="/festival/tools.html"><b>🧰 도구 모음</b><span>월드컵·룰렛·코스 추천으로 오늘 어디 갈지 정해 보세요.</span></a>\n'
    '<a class="rp-card" href="/festival/poster.html"><b>🎪 축제 포스터</b><span>지금 가볼 만한 전국 축제를 사진으로 보세요.</span></a>\n'
    '</div>\n'
    '</section>'
)


def _archive_aside_html(magazine_posts, post_lanes):
    """목록 오른쪽 칸: 추천 매거진(위) + 함께 보면 좋은 페이지(아래)."""
    by_id = {p["id"]: p for p in magazine_posts}
    cards = []
    for pid in FEATURED_MAGAZINE_IDS:
        p = by_id.get(pid)
        if not p:
            continue
        lane = post_lanes.get(pid)
        label = ""
        if lane in LANE_BY_SLUG:
            _slug, name, emoji, _intro = LANE_BY_SLUG[lane]
            label = f"{emoji} {html_lib.escape(name)} · "
        cards.append(
            f'<a class="rp-card" href="/blog/{MAGAZINE_ARCHIVE_SLUG}/{pid}.html">'
            f'<b>{len(cards) + 1}. {html_lib.escape(p["title"])}</b>'
            f'<span>{label}{format_date(p["created_at"])}</span></a>'
        )
    featured = ""
    if cards:
        featured = ('<section class="rp-block" aria-label="추천 매거진">\n'
                    '<h2 class="rp-title">⭐ 추천 매거진</h2>\n<div class="rp-grid">\n'
                    + "\n".join(cards) + '\n</div>\n</section>\n')
    return featured + RELATED_PAGES_HTML


def _render_archive_page(*, doc_title, desc, canonical, noindex, h1, intro, chips_html, items_html, back_html, pager_html="", aside_html=""):
    page = ARCHIVE_PAGE_TEMPLATE
    # 검색에 안 나오게 한 페이지에는 robots 메타를 넣고 광고 코드는 뺀다(공지·업데이트 글과 같은 원칙).
    robots_meta = '<meta name="robots" content="noindex,follow">\n' if noindex else ""
    ads_script = "" if noindex else ADSENSE_LOADER_TAG
    for token, value in (
        ("%%DOC_TITLE%%", html_lib.escape(doc_title)),
        ("%%DESC%%", html_lib.escape(desc)),
        ("%%CANONICAL%%", canonical),
        ("%%ROBOTS_META%%", robots_meta),
        ("%%ADS_SCRIPT%%", ads_script),
        ("%%H1%%", h1),
        ("%%INTRO%%", intro),
        ("%%CHIPS%%", chips_html),
        ("%%ITEMS%%", items_html),
        ("%%PAGER%%", pager_html),
        ("%%BACK%%", back_html),
        ("%%ASIDE%%", aside_html),
        ("%%MM_STYLE%%", MM_COMPACT_STYLE),
        ("%%HEADER%%", SITE_HEADER_HTML),
        ("%%FOOTER%%", SITE_FOOTER_HTML),
    ):
        page = page.replace(token, value)
    return page


# [ADD] 2026-11-26: 매거진 글이 10개를 넘으면 한 페이지에 10개씩 나눠 보여준다(대표님 요청).
# 1페이지는 기존 주소(/blog/magazine/)를 그대로 쓰고, 2페이지부터는 /blog/magazine/page/2/ 처럼
# 폴더형 정적 페이지로 만든다(번호 링크가 진짜 <a>라 검색 로봇도 따라갈 수 있다).
# 2페이지부터는 noindex,follow + 광고 코드 없음 — 목록만 있는 페이지가 검색·광고 심사에서
# 얇은 페이지로 보이지 않게 하고, sitemap 자동 추가 대상에서도 빠진다(sync_sitemap.py는 noindex를 건너뜀).
# [CHANGE] 2026-11-30: 한 페이지 글 수를 10개 → 25개로 늘림(대표님 요청: 45개 글이 5페이지로 나뉘던 것을
# 2페이지로). 글이 50개를 넘으면 자동으로 3페이지가 된다. 줄어서 필요 없어진 예전 페이지
# 폴더(page/3~5 등)는 _prune_extra_pages()가 다음 실행 때 지운다.
MAGAZINE_PAGE_SIZE = 25


def _page_path(base_url, n):
    """base_url('/blog/magazine/' 또는 '/blog/magazine/game/')의 n페이지 사이트 내 주소."""
    return base_url if n == 1 else f"{base_url}page/{n}/"


def _pager_html(base_url, page, total_pages):
    if total_pages <= 1:
        return ""
    # 현재 페이지 앞뒤 2개와 처음·끝만 보여주고 나머지는 … 로 줄인다.
    shown = sorted({1, total_pages} | {n for n in range(page - 2, page + 3) if 1 <= n <= total_pages})
    parts = []
    if page > 1:
        parts.append(f'<a href="{_page_path(base_url, page - 1)}" rel="prev" aria-label="이전 페이지">‹ 이전</a>')
    prev_n = 0
    for n in shown:
        if n - prev_n > 1:
            parts.append('<span class="gap">…</span>')
        if n == page:
            parts.append(f'<span class="cur" aria-current="page">{n}</span>')
        else:
            parts.append(f'<a href="{_page_path(base_url, n)}">{n}</a>')
        prev_n = n
    if page < total_pages:
        parts.append(f'<a href="{_page_path(base_url, page + 1)}" rel="next" aria-label="다음 페이지">다음 ›</a>')
    return '<nav class="pager" aria-label="페이지 이동">' + "".join(parts) + "</nav>"


def _prune_extra_pages(base_dir, total_pages):
    """total_pages보다 큰 번호의 예전 페이지 폴더(base_dir/page/N/)를 지운다(글이 줄었을 때)."""
    page_root = os.path.join(base_dir, "page")
    if not os.path.isdir(page_root):
        return
    for name in sorted(os.listdir(page_root)):
        d = os.path.join(page_root, name)
        if not (name.isdigit() and os.path.isdir(d)) or int(name) <= max(total_pages, 1):
            continue
        idx = os.path.join(d, "index.html")
        if os.path.exists(idx):
            os.remove(idx)
        try:
            os.rmdir(d)
        except OSError:
            pass
    try:
        os.rmdir(page_root)  # 비었을 때만 지워짐
    except OSError:
        pass


def _write_paginated_archive(*, base_dir, base_url, canonical_root, doc_title, desc, noindex, h1, intro,
                             chips_html, list_posts, post_excerpts, post_lanes, with_badge, empty_text, back_html, aside_html=""):
    """목록(list_posts)을 MAGAZINE_PAGE_SIZE개씩 나눠 base_dir(1페이지)와 base_dir/page/N/(2페이지~)에 쓴다.
    쓴 페이지 수를 돌려준다."""
    total_pages = max(1, -(-len(list_posts) // MAGAZINE_PAGE_SIZE))
    for page in range(1, total_pages + 1):
        chunk = list_posts[(page - 1) * MAGAZINE_PAGE_SIZE: page * MAGAZINE_PAGE_SIZE]
        title = doc_title if page == 1 else f"{page}페이지 - {doc_title}"
        page_desc = desc if page == 1 else f"{desc} ({page}페이지)"
        html_page = _render_archive_page(
            doc_title=title,
            desc=page_desc,
            canonical=canonical_root + _page_path(base_url, page),
            noindex=noindex or page > 1,
            h1=h1,
            intro=intro,
            chips_html=chips_html,
            items_html=_archive_items_html(chunk, post_excerpts, post_lanes, with_badge, empty_text),
            back_html=back_html,
            pager_html=_pager_html(base_url, page, total_pages),
            aside_html=aside_html,
        )
        out_dir = base_dir if page == 1 else os.path.join(base_dir, "page", str(page))
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(html_page)
    _prune_extra_pages(base_dir, total_pages)
    return total_pages


def _sorted_magazine_posts(posts):
    magazine_posts = [p for p in posts if p.get("category") == MAGAZINE_CATEGORY]
    magazine_posts.sort(key=lambda p: (p["created_at"], p["id"]), reverse=True)
    return magazine_posts


def build_magazine_archive_page(posts, post_excerpts=None, post_lanes=None):
    """호호 매거진 카테고리 글 전체를 모은 정적 목록 페이지(blog/magazine/index.html)를 만든다.
    개별 글과 달리 이 페이지는 "목록"이라 새 매거진 글이 올라올 때마다 내용이 계속 바뀌어야
    하므로 매 실행마다 통째로 다시 써서 덮어쓴다. 파일 경로(=주소)는 MAGAZINE_ARCHIVE_SLUG로
    고정되어 있어 안 바뀐다.

    post_excerpts: {post_id: 3줄 미리보기용 평문 일부} — generate_post_pages()가 각 글
    본문을 fetch하는 김에 함께 뽑아둔 걸 그대로 받는다(여기서 다시 fetch하지 않음).
    post_lanes: {post_id: 분류 슬러그} — 목록 위 분류 칩과 글마다 붙는 분류 배지에 쓴다.
    """
    os.makedirs(MAGAZINE_ARCHIVE_DIR, exist_ok=True)
    post_excerpts = post_excerpts or {}
    post_lanes = post_lanes or {}
    magazine_posts = _sorted_magazine_posts(posts)
    counts = {}
    for p in magazine_posts:
        lane = post_lanes.get(p["id"])
        if lane in LANE_BY_SLUG:
            counts[lane] = counts.get(lane, 0) + 1

    # [CHG] 2026-11-26: 10개씩 페이지로 나누고, 하단의 "← 커뮤니티 전체로 돌아가기" 링크는 뺐다.
    total_pages = _write_paginated_archive(
        base_dir=MAGAZINE_ARCHIVE_DIR,
        base_url=f"/blog/{MAGAZINE_ARCHIVE_SLUG}/",
        canonical_root=SITE_ROOT,
        doc_title="호호 매거진 - 호호플레이(HOHO PLAY) 커뮤니티",
        desc="호호플레이(HOHO PLAY) 호호 매거진 게시글을 모아봅니다.",
        noindex=False,
        h1="📖 호호 매거진",
        intro="호호플레이(HOHO PLAY)의 호호 매거진 게시글을 모아봅니다.",
        chips_html=_lane_chips_html(counts, len(magazine_posts)),
        list_posts=magazine_posts,
        post_excerpts=post_excerpts,
        post_lanes=post_lanes,
        with_badge=True,
        empty_text="아직 등록된 호호 매거진 글이 없습니다.",
        back_html="",
        aside_html=_archive_aside_html(magazine_posts, post_lanes),
    )
    summary = ", ".join(f"{LANE_BY_SLUG[s][1]} {counts[s]}" for s in LANE_ORDER if counts.get(s))
    print(f"  ✓ blog/{MAGAZINE_ARCHIVE_SLUG}/index.html 갱신 완료 (매거진 글 {len(magazine_posts)}개"
          + (f" · 분류: {summary}" if summary else "") + f" · {total_pages}페이지)")
    return counts


def build_magazine_lane_pages(posts, post_excerpts=None, post_lanes=None):
    """분류별 목록 페이지(blog/magazine/<슬러그>/index.html)를 만든다. 글이 하나도 없는
    분류는 만들지 않고, 예전에 만들어둔 페이지가 있으면 지운다(분류 규칙이 바뀌거나 글이 삭제된 경우).
    글이 있는 분류의 슬러그 목록을 돌려준다(sitemap 등록에 사용)."""
    post_excerpts = post_excerpts or {}
    post_lanes = post_lanes or {}
    magazine_posts = _sorted_magazine_posts(posts)
    counts = {}
    for p in magazine_posts:
        lane = post_lanes.get(p["id"])
        if lane in LANE_BY_SLUG:
            counts[lane] = counts.get(lane, 0) + 1

    active = []
    for slug, name, emoji, intro in MAGAZINE_LANES:
        lane_posts = [p for p in magazine_posts if post_lanes.get(p["id"]) == slug]
        out_dir = lane_dir(slug)
        out_path = os.path.join(out_dir, "index.html")
        if not lane_posts:
            _prune_extra_pages(out_dir, 0)
            if os.path.exists(out_path):
                os.remove(out_path)
                try:
                    os.rmdir(out_dir)
                except OSError:
                    pass
                print(f"  - blog/{MAGAZINE_ARCHIVE_SLUG}/{slug}/index.html 삭제 (이 분류의 글이 없음)")
            continue
        os.makedirs(out_dir, exist_ok=True)
        _write_paginated_archive(
            base_dir=out_dir,
            base_url=lane_url(slug),
            canonical_root=SITE_ROOT,
            doc_title=f"{name} - 호호 매거진 - 호호플레이(HOHO PLAY) 커뮤니티",
            desc=intro,
            noindex=not LANE_PAGE_INDEXABLE,
            h1=f"{emoji} {html_lib.escape(name)}",
            intro=f"{html_lib.escape(intro)} (글 {len(lane_posts)}개)",
            chips_html=_lane_chips_html(counts, len(magazine_posts), slug),
            list_posts=lane_posts,
            post_excerpts=post_excerpts,
            post_lanes=post_lanes,
            with_badge=False,
            empty_text="아직 이 분류의 글이 없습니다.",
            back_html=f'<a class="back-link" href="/blog/{MAGAZINE_ARCHIVE_SLUG}/">← 호호 매거진 전체 보기</a>',
            aside_html=_archive_aside_html(magazine_posts, post_lanes),
        )
        active.append(slug)
    print(f"  ✓ 매거진 분류 페이지 {len(active)}개 갱신 ({', '.join(LANE_BY_SLUG[s][1] for s in active)})")
    return active


def build_magazine_archive_redirect():
    """[ADD] 2026-09-21: 매거진 아카이브 슬러그를 board-magazine-260921 → magazine 으로
    바꾸면서, 예전 주소로 들어오는 기존 링크/북마크/검색 색인이 갑자기 404가 되지
    않도록 옛 주소 자리에 정적 리다이렉트 페이지를 남겨둔다. GitHub Pages는 정적
    호스팅이라 서버 단에서 진짜 301 리다이렉트를 걸 방법이 없으므로, 대신
    meta refresh(방문자용)와 canonical 태그(검색엔진용)로 "진짜 주소는 여기"라고
    알려주는 방식을 쓴다."""
    os.makedirs(OLD_MAGAZINE_ARCHIVE_DIR, exist_ok=True)
    page = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>호호 매거진 - 호호플레이(HOHO PLAY) 커뮤니티</title>
<link rel="canonical" href="{MAGAZINE_ARCHIVE_URL}">
<meta http-equiv="refresh" content="0; url={MAGAZINE_ARCHIVE_URL}">
<meta name="robots" content="noindex">
</head>
<body>
<p>이 페이지는 <a href="{MAGAZINE_ARCHIVE_URL}">{MAGAZINE_ARCHIVE_URL}</a>(으)로 주소가 바뀌었습니다.</p>
</body>
</html>"""
    out_path = os.path.join(OLD_MAGAZINE_ARCHIVE_DIR, "index.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"  ✓ blog/{OLD_MAGAZINE_ARCHIVE_SLUG}/index.html → {MAGAZINE_ARCHIVE_URL} 리다이렉트 페이지 생성")


def _remove_sitemap_url(content, url):
    """sitemap.xml 문자열(content)에서 <loc>이 url인 <url>...</url> 블록 하나를 제거한다.
    없으면 그대로(변경 없음, removed=False) 돌려준다. 여러 마이그레이션(슬러그 변경,
    카테고리 변경에 따른 개별 글 주소 이동)에서 공통으로 쓰는 헬퍼."""
    if url not in content:
        return content, False
    pattern = re.compile(
        r"[ \t]*<url>\s*<loc>" + re.escape(url) + r"</loc>.*?</url>\n?",
        re.DOTALL,
    )
    new_content, n = pattern.subn("", content)
    return new_content, n > 0


def migrate_magazine_sitemap_entry():
    """[ADD] 2026-09-21: sitemap.xml에 이미 등록돼 있을 수 있는 예전 슬러그
    (board-magazine-260921) 항목을 제거한다. 새 슬러그(magazine) 등록은
    update_sitemap()이 기존 로직 그대로(MAGAZINE_ARCHIVE_URL 기준) 처리한다.
    이미 제거된 상태에서 다시 실행해도(멱등) 아무 일도 하지 않는다."""
    if not os.path.exists(SITEMAP_PATH):
        return
    content = open(SITEMAP_PATH, encoding="utf-8").read()
    new_content, removed = _remove_sitemap_url(content, OLD_MAGAZINE_ARCHIVE_URL)
    if removed:
        with open(SITEMAP_PATH, "w", encoding="utf-8") as f:
            f.write(new_content)
        print(f"  ✓ sitemap.xml에서 예전 매거진 주소({OLD_MAGAZINE_ARCHIVE_URL}) 항목 제거")


def update_sitemap(posts, active_lane_slugs=()):
    if not os.path.exists(SITEMAP_PATH):
        print("⚠️ sitemap.xml을 찾을 수 없어 건너뜁니다.", file=sys.stderr)
        return

    content = open(SITEMAP_PATH, encoding="utf-8").read()
    added = 0
    removed = 0

    for p in posts:
        url = post_output_url(p)
        # [ADD] 2026-09-21: 이 글이 예전엔(카테고리가 지금과 달라서) 다른 주소로
        # sitemap에 등록돼 있었을 수 있다 — 특히 매거진 글은 이번에 /blog/posts/{id}.html
        # → /blog/magazine/{id}.html 로 주소가 바뀌었으므로, 그 예전 주소가 남아있으면
        # 지운다. 카테고리가 안 바뀐 대다수 글은 old_url == url 이라 그냥 아무 일도 없다.
        old_url = f"{SITE_ROOT}/blog/posts/{p['id']}.html" if post_output_dir(p) is MAGAZINE_ARCHIVE_DIR else f"{SITE_ROOT}/blog/{MAGAZINE_ARCHIVE_SLUG}/{p['id']}.html"
        if old_url != url:
            content, did_remove = _remove_sitemap_url(content, old_url)
            if did_remove:
                removed += 1
                print(f"  ✓ sitemap.xml에서 예전 글 주소({old_url}) 항목 제거 → {url}")

        # [ADD] 2026-10-06: 공지사항/업데이트(noindex 대상)는 sitemap에 올리지 않는다.
        # 이미 올라가 있던 과거 항목(blog/posts/2,3,4,6,17,18,19.html 등 수동으로 noindex만
        # 처리하고 sitemap 정리는 미처 못했던 글들)도 다음 실행 때 자동으로 제거되어, 더
        # 이상 수동으로 sitemap을 손볼 필요가 없어진다.
        if p.get("category") in NOINDEX_CATEGORIES:
            content, did_remove = _remove_sitemap_url(content, url)
            if did_remove:
                removed += 1
                print(f"  ✓ sitemap.xml에서 비색인 대상 글 주소({url}) 제거 (category={p['category']})")
            continue

        if url in content:
            continue
        entry = (
            f"  <url>\n"
            f"    <loc>{url}</loc>\n"
            f"    <changefreq>monthly</changefreq>\n"
            f"    <priority>0.5</priority>\n"
            f"  </url>\n"
        )
        content = content.replace("</urlset>", entry + "</urlset>")
        added += 1

    # [ADD] 2026-09-21: 호호 매거진 목록 페이지(고정 주소) 등록. 이미 등록돼 있으면
    # (재실행 시) 위 게시글 URL과 동일한 패턴으로 중복 추가하지 않는다.
    if MAGAZINE_ARCHIVE_URL not in content:
        entry = (
            f"  <url>\n"
            f"    <loc>{MAGAZINE_ARCHIVE_URL}</loc>\n"
            f"    <changefreq>weekly</changefreq>\n"
            f"    <priority>0.6</priority>\n"
            f"  </url>\n"
        )
        content = content.replace("</urlset>", entry + "</urlset>")
        added += 1

    # [ADD] 2026-11-10: 매거진 분류 페이지. 기본(LANE_PAGE_INDEXABLE=False)은 noindex라 sitemap에 올리지 않고,
    # 예전에 올라가 있었다면(설정을 바꾼 경우) 지운다. True일 때는 글이 있는 분류만 등록한다.
    for slug in LANE_ORDER:
        url = lane_abs_url(slug)
        if LANE_PAGE_INDEXABLE and slug in active_lane_slugs:
            if url not in content:
                content = content.replace("</urlset>", (
                    f"  <url>\n    <loc>{url}</loc>\n    <changefreq>weekly</changefreq>\n"
                    f"    <priority>0.5</priority>\n  </url>\n</urlset>"))
                added += 1
        else:
            content, did_remove = _remove_sitemap_url(content, url)
            if did_remove:
                removed += 1
                print(f"  ✓ sitemap.xml에서 매거진 분류 페이지({url}) 제거")

    if added > 0 or removed > 0:
        with open(SITEMAP_PATH, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  ✓ sitemap.xml 갱신: {added}개 추가, {removed}개 예전 주소 제거")
    else:
        print("  · sitemap.xml 변경 없음 (신규 게시글 없음)")


def main():
    print("커뮤니티 게시글 동기화 시작...")
    posts = fetch_all_posts()
    print(f"전체 게시글 {len(posts)}개 확인")

    new_count, removed_count, updated_count, post_excerpts, post_lanes = generate_post_pages(posts)
    update_blog_index_static_list(posts)
    update_footer_latest(posts, post_excerpts)
    build_magazine_archive_page(posts, post_excerpts, post_lanes)
    active_lanes = build_magazine_lane_pages(posts, post_excerpts, post_lanes)
    build_magazine_archive_redirect()
    migrate_magazine_sitemap_entry()
    update_sitemap(posts, active_lanes)

    print(f"완료: 신규 {new_count}개, 재렌더링 {updated_count}개(내용 그대로면 git diff 없음), 삭제 {removed_count}개")


if __name__ == "__main__":
    main()
