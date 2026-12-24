# -*- coding: utf-8 -*-
"""
data/kids_places.json의 실내/실내외 장소를 시/도 단위로 모아
"비오는날 아이랑 실내 OOO" 검색 유입용 지역별 목록 페이지를 생성한다.

사용법:
    python3 scripts/generate_indoor_region_pages.py [kids_places.json 경로] [출력 폴더] [sitemap.xml 경로]
    (저장소 루트에서 실행하는 것을 기준으로 함 — data/, blog/, scripts/ 가 모두
    저장소 루트의 형제 폴더인 구조)

기본값(인자 없이 실행 시, 이 스크립트가 <저장소 루트>/scripts/ 안에 있다고 가정):
    kids_places.json 경로 = <저장소 루트>/data/kids_places.json
    출력 폴더            = <저장소 루트>/blog/indoor-kids
    sitemap.xml 경로      = <저장소 루트>/sitemap.xml

하는 일:
    1. kids_places.json에서 placeType이 "실내" 또는 "실내외"인 장소만 추려서
       주소 첫 단어(시/도) 기준으로 묶는다. "강원도"/"강원특별자치도", "대구"/"대구광역시"처럼
       표기가 다른 동일 지역은 REGION_ALIASES로 하나로 합친다.
    2. 데이터가 있는 시/도마다 /blog/indoor-kids/{slug}.html 정적 페이지를 생성한다.
       - "비오는날 아이랑 실내 {지역}" 류의 실제 검색어를 타이틀/설명에 반영
       - 각 장소는 기존 상세페이지(festival/detail/{contentid}.html)로 링크
       - 디자인은 festival/detail/kids-0001.html과 같은 카드 스타일을 재사용
       - festival/kids-course/ 지역(구/군 단위) 페이지와 경로가 겹치지 않도록
         blog/indoor-kids/ 라는 새 폴더를 씀(시/도 단위로 더 넓은 검색어를 노림)
    3. 생성된 페이지 URL을 sitemap.xml에 추가한다(이미 있으면 lastmod만 오늘 날짜로 갱신).
       sitemap-check 워크플로가 blog/ 밖 새 파일만 경고하므로, 이 스크립트가 sitemap도
       직접 갱신해야 새 페이지가 누락 경고 없이 바로 반영된다.

    4. [ADD] 2026-11-30: 각 지역 페이지에 지역 통합 섹션을 넣는다 — 목차 · 한눈에 보기 · 이런 분께 추천 · 방문 전 꿀팁 ·
       날씨·계절별 · 자주 묻는 질문 · 호호매거진 최신 글(scripts/magazine_latest.py의 LATEST) · 다른 지역·코스 링크.
       서울은 서울 데이터만, 대구는 대구 데이터만으로 계산하고, 데이터가 없는 칸은 만들지 않는다.
       매거진 최신 글을 바꿨다면 이 스크립트를 다시 돌려야 지역 페이지에도 반영된다(Actions "Build Indoor Region Pages").

    5. [ADD] 2026-12-01: 각 장소 카드에 '이런 날은 패스 / 미리 알아두세요' 한 줄(최대 2문장)을, 꿀팁에 '안 해도 되는 것' 2줄을 넣는다.
       문장은 scripts/kids_avoid.py 가 장소 데이터(휴관 요일·예약·입장 마감·실내외·요금·주차·연령)에서만 만든다(없으면 그 줄만 빠진다).
       주차 문장은 에디터에서 확인한 parking(무료/유료)·parkingNote 가 있는 장소에만 나온다.

주의:
    - 장소가 바뀔 때마다(실내 태그 수정, 신규 추가) 이 스크립트를 다시 실행하면 전체 지역
      페이지가 다시 생성됩니다(이미 있는 파일도 덮어씀 — 내용이 바뀌었을 수 있으니 항상 전체
      재생성).
    - REGION_SLUGS에 없는 시/도(예: 광주광역시·충청남도 — 이번 데이터에는 없음)는 데이터가
      생겨도 자동으로 매핑되므로 별도 수정 없이 바로 페이지가 생성됩니다.
    - [CHG] 2026-11-30: 장소가 INDEX_MIN_PLACES 곳 이상인 지역은 검색 허용(index),
      그보다 적은 지역은 noindex 로 둔다. sitemap 은 scripts/sync_sitemap.py 가 noindex 가 아닌 페이지만 올린다.
    - [FIX] 2026-11-26: 이 목록 페이지는 noindex 이고 내용이 얇아서 광고 코드를 넣지 않는다
      (remove_ads_from_thin_pages.py 로 걷어 낸 것을 재생성이 되살리지 않도록 템플릿에서 뺌).
      (옛 안내: data-ad-slot="REPLACE_WITH_AD_SLOT_ID" 는 실제 AdSense 광고 단위 slot
      번호로 꼭 바꿔주세요. 채우지 않으면 광고가 표시되지 않습니다(에러는 안 남).
"""
import json
import re
import sys
import zlib
from pathlib import Path
from datetime import date

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kids_images as ki  # noqa: E402  (공식 사진 조각)
try:
    import kids_avoid as _ka  # noqa: E402  (같은 scripts/ 폴더 — '안 해도 되는 것·이런 날은 패스' 문장. 없으면 그 줄만 빠진다)
except Exception:  # noqa: BLE001
    _ka = None

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent

SITE_BASE = "https://hohoplaylab.com"

# [ADD] 2026-11-30: 장소가 이 수 이상인 지역 페이지는 검색 허용(index), 그보다 적어 내용이 얇은 지역은 noindex 로 둔다.
#   장소가 늘어 기준을 넘으면 다음 생성 때 자동으로 검색 허용으로 바뀐다. 전부 허용하려면 0, 전부 막으려면 큰 수(9999)로 바꾼다.
#   [CHG] 2026-11-30: 대표님 결정으로 전부 검색 허용(0). 다시 막으려면 9999, 얇은 지역만 막으려면 18 정도로 바꾼다.
INDEX_MIN_PLACES = 0
ROBOTS_INDEX = "index,follow,max-image-preview:large"
ROBOTS_NOINDEX = "noindex,follow"

# 주소 첫 토큰이 다르게 표기된 동일 지역을 하나로 합친다
REGION_ALIASES = {
    "강원도": "강원특별자치도",
    "대구": "대구광역시",
    # [FIX] 2026-11-26: 주소 첫 단어가 줄임말·새 이름이라 건너뛰던 지역을 합친다(전북 24곳 등)
    "서울": "서울특별시",
    "대전": "대전광역시",
    "전북특별자치도": "전라북도",
    "전남광주통합특별시": "전라남도",
}

# 정규화된 지역명 -> (URL 슬러그, 표시용 짧은 이름)
# 기존 /blog/kids-course/ 페이지들의 슬러그(gyeonggi, incheon, busan, sejong, daegu,
# chungbuk, seoul, gangwon, gyeongbuk, daejeon, jeju 등)와 동일한 표기를 그대로 쓴다.
REGION_SLUGS = {
    "서울특별시": ("seoul", "서울"),
    "부산광역시": ("busan", "부산"),
    "대구광역시": ("daegu", "대구"),
    "인천광역시": ("incheon", "인천"),
    "광주광역시": ("gwangju", "광주"),
    "대전광역시": ("daejeon", "대전"),
    "울산광역시": ("ulsan", "울산"),
    "세종특별자치시": ("sejong", "세종"),
    "경기도": ("gyeonggi", "경기"),
    "강원특별자치도": ("gangwon", "강원"),
    "충청북도": ("chungbuk", "충북"),
    "충청남도": ("chungnam", "충남"),
    "전라북도": ("jeonbuk", "전북"),
    "전라남도": ("jeonnam", "전남"),
    "경상북도": ("gyeongbuk", "경북"),
    "경상남도": ("gyeongnam", "경남"),
    "제주특별자치도": ("jeju", "제주"),
}

PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<meta name="description" content="{description}">
<link rel="canonical" href="{canonical}">
<meta name="robots" content="{robots}">
<meta property="og:type" content="article">
<meta property="og:title" content="{og_title}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="https://hohoplaylab.com/data/og-home.png">
<meta name="twitter:card" content="summary">
<link rel="icon" href="/favicon.svg">
<style>
  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{ font-family: -apple-system, sans-serif; background: #f8fafc; margin: 0; }}
  .wrap {{ max-width: 640px; margin: 0 auto; padding: 24px 20px 60px; }}
  .back-row {{ display:flex; align-items:center; justify-content:space-between; margin-bottom:16px; }}
  .back-link {{ color:#1a73e8; font-weight:700; text-decoration:none; font-size:14px; }}
  .home-link {{ color:#1a73e8; font-weight:700; text-decoration:none; font-size:14px; }}
  .badge {{ display:inline-block; font-size:11px; font-weight:800; color:#1a73e8; background:#eef2ff; padding:4px 10px; border-radius:999px; margin-bottom:10px; }}
  h1 {{ font-size:22px; font-weight:800; color:#111; margin: 0 0 8px; }}
  .intro {{ font-size:14px; color:#475569; line-height:1.7; margin-bottom:20px; }}
  .count-note {{ font-size:13px; color:#94a3b8; margin-bottom:20px; }}
  .place-card {{ background:#fff; border:1px solid #e2e8f0; border-radius:14px; padding:16px 18px; margin-bottom:12px; text-decoration:none; display:block; }}
  .place-thumb {{ display:block; width:100%; aspect-ratio:16/9; object-fit:cover; border-radius:10px; background:#f1f5f9; margin:0 0 10px; }}
  .place-name {{ font-size:16px; font-weight:800; color:#111; margin-bottom:6px; }}
  .place-type {{ display:inline-block; font-size:11px; font-weight:700; color:#0ea5e9; background:#f0f9ff; padding:2px 8px; border-radius:999px; margin-bottom:8px; }}
  .place-row {{ font-size:13px; color:#64748b; line-height:1.6; }}
  .place-row b {{ color:#334155; }}
  .place-desc {{ font-size:13px; color:#475569; line-height:1.6; margin-top:8px; }}
  .place-skip {{ font-size:12.5px; color:#9a3412; background:#fff7ed; border-radius:8px; padding:7px 10px; line-height:1.6; margin-top:8px; }}
  .place-skip b {{ color:#7c2d12; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="back-row">
    <a href="/festival/" class="back-link">← 나들이 지도로 돌아가기</a>
    <a href="/" class="home-link">🏠 홈</a>
  </div>
  <span class="badge">☔ 비 오는 날에도 OK</span>
  <h1>{h1}</h1>
  <div class="intro">{intro}</div>
  <div class="count-note">총 {count}곳</div>

{toc}
{overview}

{list_h2}
{place_cards}
{extra}

  <p style="font-size:11px; color:#94a3b8; text-align:center; margin-top:24px; line-height:1.6;">
    위치 정보는 지역 중심 좌표를 기준으로 안내되며, 실제 방문 전 정확한 주소와 운영시간을 확인해주세요.<br>
    정보 출처: 이용자 제보
  </p>
</div>
<div id="site-footer"><nav aria-label="사이트 정보" style="padding:24px 16px;text-align:center;font-size:13px;line-height:2;color:#64748b"><a href="/about/" style="color:#475569;text-decoration:none">호호플레이 소개</a> · <a href="/privacy/" style="color:#475569;text-decoration:none">개인정보처리방침</a> · <a href="/terms/" style="color:#475569;text-decoration:none">이용약관</a> · <a href="/copyright/" style="color:#475569;text-decoration:none">저작권·콘텐츠 정책</a> · <a href="/contact/" style="color:#475569;text-decoration:none">문의하기</a></nav></div>
<script>
    fetch('/footer.html')
        .then(res => res.text())
        .then(html => {{
            const footerEl = document.getElementById('site-footer');
            footerEl.innerHTML = html;
            footerEl.querySelectorAll('script').forEach(function (oldScript) {{
                const newScript = document.createElement('script');
                if (oldScript.src) newScript.src = oldScript.src;
                newScript.textContent = oldScript.textContent;
                oldScript.parentNode.replaceChild(newScript, oldScript);
            }});
        }})
        .catch(function () {{ /* 푸터 로드 실패해도 목록페이지 표시엔 영향 없음 */ }});
</script>
<script src="/festival/nav-remote.js?v=20261127a" defer></script>
<script src="/festival/detail-sheet.js?v=20261130a" defer></script>
</body>
</html>
"""

PLACE_CARD_TEMPLATE = """  <a href="/festival/detail/{contentid}.html" class="place-card">
{thumb}    <div class="place-name">{title}</div>
    <span class="place-type">{type_label}</span>
    <div class="place-row"><b>장소</b>&nbsp; {addr}</div>
{fee_row}{hours_row}    <div class="place-desc">{desc}</div>
{skip_row}  </a>
"""


def html_escape(s):
    return (
        (s or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def region_of(addr):
    token = (addr or "").split()[0] if addr else ""
    return REGION_ALIASES.get(token, token)


def type_label_of(place_type):
    return "☔ 실내+야외" if place_type == "실내외" else "☔ 실내"


def build_place_card(p):
    fee = p.get("fee")
    hours = p.get("hours")
    fee_row = (
        f'    <div class="place-row"><b>이용요금</b>&nbsp; {html_escape(fee)}</div>\n' if fee else ""
    )
    hours_row = (
        f'    <div class="place-row"><b>운영시간</b>&nbsp; {html_escape(hours)}</div>\n' if hours else ""
    )
    desc = p.get("desc") or ""
    # [ADD] 2026-11-10: 공식 사진(image)이 있으면 카드 맨 위에 넣는다 (scripts/kids_images.py)
    _th = ki.card_thumb(p)
    # [ADD] 2026-12-01: 장소 데이터에 적힌 사실로 만든 '이런 날은 패스 / 미리 알아두세요' 한 줄(최대 2문장). 쓸 말이 없으면 줄 자체를 만들지 않는다.
    skip_row = ""
    _note = _ka.card_note(p) if _ka is not None else None
    if _note:
        _label, _lines = _note
        skip_row = '    <div class="place-skip"><b>🙅 %s</b> %s</div>\n' % (_label, " ".join(html_escape(x) for x in _lines))
    return PLACE_CARD_TEMPLATE.format(
        thumb=('    ' + _th + '\n') if _th else '',
        contentid=p["contentid"],
        title=html_escape(p.get("title", "")),
        type_label=type_label_of(p.get("placeType")),
        addr=html_escape(p.get("addr", "")),
        fee_row=fee_row,
        hours_row=hours_row,
        desc=html_escape(desc),
        skip_row=skip_row,
    )


# ── 지역 통합 섹션(목차·한눈에·추천·꿀팁·날씨별·FAQ·매거진·다른 지역) ──
# [ADD] 2026-11-30: 아이랑 나들이 상세페이지처럼 지역 페이지에도 읽을거리를 둔다.
#   서울은 서울 데이터만, 대구는 대구 데이터만으로 계산한다. 모든 숫자·장소 이름은 장소 데이터에서 다시 계산하고,
#   데이터가 없는 칸은 만들지 않는다(목차도 그 페이지에 있는 칸만 보여 준다).
try:
    import magazine_latest as _ml  # 같은 scripts/ 폴더. 없으면 매거진 칸만 빠진다.
except Exception:  # noqa: BLE001
    _ml = None

_S_H2 = "font-size:19px;font-weight:900;color:#1e293b;margin:34px 0 10px;scroll-margin-top:16px"
_S_P = "margin:0 0 10px;font-size:14px;color:#334155;line-height:1.8"
_S_NOTE = "margin:8px 0 0;font-size:12px;color:#94a3b8;line-height:1.6"
_S_BOX = "margin:0 0 10px;padding:12px 14px;background:#fff;border:1px solid #e2e8f0;border-radius:12px"
_CAT_RULES = (
    ("박물관·전시관", ("박물관", "미술관", "전시", "아트", "뮤지엄", "갤러리", "기념관")),
    ("과학·체험관", ("과학", "천문", "수학", "로봇", "체험", "에듀", "탐험", "발명")),
    ("도서관·책", ("도서관", "책", "북")),
    ("키즈카페·놀이", ("키즈", "놀이", "플레이", "트램펄린", "짐", "볼풀", "파크", "랜드", "월드")),
    ("수족관·동물", ("수족관", "아쿠아", "동물", "아쿠아리움", "펫")),
)
_MON_CUT = re.compile(r"월요일(에도|도)\s*(운영|개관)|월요일\s*정상\s*운영")
_MON_RE = re.compile(r"월요일[^.;/]{0,12}(휴관|휴무)|(휴관|휴무)[^.;/]{0,6}월요일|월\s*정기휴무|매주\s*월요일")


def _names(lst, n=3, link=True):
    out = []
    for x in lst[:n]:
        t = html_escape(x.get("title") or "")
        if link and x.get("contentid"):
            out.append(f'<a href="/festival/detail/{html_escape(str(x["contentid"]))}.html" style="color:#4f46e5;font-weight:600">{t}</a>')
        else:
            out.append(t)
    return ", ".join(out)


def _is_closed_mon(p):
    if _ka is not None:   # 요일을 정확히 읽는 판정(매월 셋째 주·월~목 범위 같은 안내는 단정하지 않는다)
        return "월" in _ka.closed_days(p.get("hours"))
    h = _MON_CUT.sub("", p.get("hours") or "")
    return bool(_MON_RE.search(h))


def _needs_booking(p):
    txt = " ".join(str(p.get(k) or "") for k in ("hours", "fee", "desc"))
    pos = len(re.findall("예약", txt))
    neg = len(re.findall(r"예약\s*(불필요|없이)", txt))
    return pos > neg


def _category_of(p):
    t = re.sub(r"\s+", "", p.get("title") or "")
    for label, kws in _CAT_RULES:
        if any(k in t for k in kws):
            return label
    return None


def _sub_area(addr):
    toks = (addr or "").split()
    return toks[1] if len(toks) > 1 and toks[1][-1] in "시군구" and len(toks[1]) > 1 else None


def _q(text):
    """섹션 첫 줄에 두는 질문형 도입."""
    return f'<p style="{_S_P}"><b>{html_escape(text)}</b></p>'


def _table(head, rows, min_w=420):
    h = "".join(f'<th style="{_TH}">{html_escape(c)}</th>' for c in head)
    b = "".join("<tr>" + "".join(f'<td style="{_TD}">{c}</td>' for c in r) + "</tr>" for r in rows)
    return (f'<div style="overflow-x:auto;margin:0 0 12px"><table style="border-collapse:collapse;width:100%;min-width:{min_w}px;font-size:13px;line-height:1.6">'
            f"<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>")


def _course_links(slug):
    """blog/kids-course/<slug>-*.html (시·군·구 코스 글)이 있으면 (제목, 주소) 목록."""
    out = []
    for f in sorted((REPO_ROOT / "blog" / "kids-course").glob(f"{slug}-*.html")):
        try:
            m = re.search(r"<title>([^<]*)</title>", f.read_text(encoding="utf-8"))
        except OSError:
            continue
        t = re.sub(r"\s*[-|]\s*HOHO PLAY.*$", "", (m.group(1) if m else f.stem)).strip()
        out.append((t, f"/blog/kids-course/{f.name}"))
    return out


def build_region_sections(region_name, places, grouped):
    """(toc_html, overview_html, extra_html, list_heading) 를 돌려준다. places 는 이 지역 장소(정렬 전)."""
    esc = html_escape
    slug, short = REGION_SLUGS[region_name]
    lst = sorted(places, key=lambda p: p.get("title", ""))
    n = len(lst)
    n_in = sum(1 for x in lst if x.get("placeType") == "실내")
    n_mix = n - n_in
    free = [x for x in lst if _is_free(x)]
    mon = [x for x in lst if _is_closed_mon(x)]
    book = [x for x in lst if _needs_booking(x)]
    fee_unknown = [x for x in lst if x.get("costTag") == "확인 필요"]
    last_in = [x for x in lst if re.search(r"입장\s*마감|마지막\s*입장|입장마감", x.get("hours") or "")]
    nurse = [x for x in lst if x.get("nursingRoom")]
    diaper = [x for x in lst if x.get("diaperTable")]
    reps = pick_representatives(lst)
    areas = {}
    for x in lst:
        a = _sub_area(x.get("addr"))
        if a:
            areas.setdefault(a, []).append(x)
    area_rank = sorted(areas.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    cats = {}
    for x in lst:
        c = _category_of(x)
        if c:
            cats.setdefault(c, []).append(x)
    seasons = [(lbl, [x for x in lst if key in (x.get("seasonTag") or [])])
               for key, lbl in (("spring", "🌸 봄"), ("summer", "☀️ 여름"), ("fall", "🍁 가을"), ("winter", "❄️ 겨울"))]
    seasons = [(l, v) for l, v in seasons if v]

    secs = []  # (id, label, html)

    # 1) 한눈에 보기
    glance = [["실내", f"{n_in}곳"], ["실내+야외", f"{n_mix}곳"], ["입장료 없음", f"{len(free)}곳"],
              ["월요일 휴관 안내", f"{len(mon)}곳"], ["예약 안내가 있는 곳", f"{len(book)}곳"]]
    html1 = _q(f"{short}에서 비 오는 날 어디로 가야 할지 막막하신가요?") + _table(["구분", "장소 수"], glance, 260)
    html1 += f'<p style="{_S_P}">{esc(short)}에는 비 오는 날에도 갈 수 있는 실내·실내+야외 나들이 장소가 모두 <b>{n}곳</b> 있어요.'
    if reps:
        html1 += f' 사진·소개·운영시간이 갖춰진 곳으로는 {_names(reps, 3)} 등이 있어요.'
    html1 += "</p>"
    if area_rank:
        top = ", ".join(f"{esc(a)} {len(v)}곳" for a, v in area_rank[:5])
        html1 += f'<p style="{_S_P}">시·군·구별로는 {top}{" 순" if len(area_rank) > 1 else ""}이에요.</p>'
    html1 += (f'<p style="{_S_NOTE}">입장료·월요일 휴관·예약 숫자는 장소 정보에 적힌 안내문을 기준으로 센 것이라 실제와 다를 수 있어요. 방문 전에 공식 안내로 한 번 더 확인해 주세요.</p>')
    secs.append(("ik-overview", f"{short} 실내 나들이 한눈에 보기", html1))

    # 2) 장소 목록은 본문에서 따로 넣는다(번호만 예약)
    secs.append(("ik-list", f"{short} 실내 나들이 장소 {n}곳", None))

    # 3) 이런 분께 추천
    rec = []
    if free:
        rec.append(["입장료 부담을 줄이고 싶은 분", f"입장료 없는 {len(free)}곳 중에서: {_names(free, 3)}"])
    for label, v in sorted(cats.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:3]:
        rec.append([f"{label} 좋아하는 아이", f"{len(v)}곳 — {_names(v, 3)}"])
    rec.append(["날씨 걱정 없이 다녀오고 싶은 분", f"실내 {n_in}곳" + (f", 실내+야외 {n_mix}곳은 야외 구간 운영 여부 확인" if n_mix else "")])
    if nurse or diaper:
        parts = []
        if nurse:
            parts.append(f"수유실 확인 {len(nurse)}곳({_names(nurse, 2, link=False)})")
        if diaper:
            parts.append(f"기저귀 교환대 확인 {len(diaper)}곳({_names(diaper, 2, link=False)})")
        rec.append(["영유아와 함께 가는 분", " · ".join(parts)])
    html3 = _q("우리 아이한테는 어디가 맞을까요?") + _table(["이런 분께", "이 지역에서는"], rec, 320)
    html3 += f'<p style="{_S_NOTE}">유형은 장소 이름에 들어 있는 낱말(박물관·도서관·키즈 등)로 나눈 것이라 이름만으로 알기 어려운 곳은 빠질 수 있어요. 시설은 호호플레이가 확인한 곳만 적었어요.</p>'
    secs.append(("ik-rec", "이런 분께 추천", html3))

    # 4) 꿀팁
    tips = []
    if mon:
        tips.append(f"월요일에 쉬는 곳으로 안내된 곳이 {len(mon)}곳이에요({_names(mon, 4, link=False)}{' 등' if len(mon) > 4 else ''}). 월요일에 가신다면 먼저 확인하세요.")
    if book:
        tips.append(f"예약 안내가 있는 곳이 {len(book)}곳이에요({_names(book, 4, link=False)}{' 등' if len(book) > 4 else ''}). 필수인지 권장인지는 장소마다 달라요.")
    if last_in:
        tips.append(f"입장 마감 시간이 따로 안내된 곳이 {len(last_in)}곳이에요. 문 닫는 시간보다 이른 경우가 있어 오후에는 마감 시간을 확인하세요.")
    if fee_unknown:
        tips.append(f"요금이 '확인 필요'로 남아 있는 곳이 {len(fee_unknown)}곳이에요. 현장 요금은 공식 안내를 확인해 주세요.")
    tips.append("주차 요금과 체험·프로그램 비용은 입장료와 따로인 곳이 많아요.")
    if n_mix:
        tips.append(f"실내+야외 {n_mix}곳은 비가 오면 야외 구간이 닫히거나 미끄러울 수 있어요.")
    # [ADD] 2026-12-01: '안 해도 되는 것' 2줄 — 이 지역 데이터(실내·무료·실내+야외 곳 수)에서 만든다. 지역마다 다른 두 줄이 고르게 나오도록 지역 이름으로 시작점을 돌린다.
    avoid = []
    if n_in:
        avoid.append(f"비 오는 날 일기예보를 보며 장소를 다시 고르지 않아도 돼요. 실내 {n_in}곳은 비가 와도 그대로 이용할 수 있어요.")
    if free:
        avoid.append(f"입장료 때문에 망설이지 않아도 돼요. 입장료 없는 곳이 {len(free)}곳 있어요({_names(free, 3, link=False)}).")
    if n_mix:
        avoid.append(f"실내+야외 {n_mix}곳은 비 오는 날 야외까지 다 보겠다고 욕심내지 마세요. 건물 안 위주로만 보세요.")
    if len(avoid) > 2:
        st = zlib.crc32(slug.encode("utf-8")) % len(avoid)
        avoid = [avoid[st], avoid[(st + 1) % len(avoid)]]
    _LI = "margin:0 0 6px;font-size:14px;color:#334155;line-height:1.7"
    html4 = _q(f"{short} 실내 나들이, 가기 전에 뭘 확인해야 헛걸음을 줄일 수 있을까요?")
    if avoid:
        html4 += (f'<p style="{_S_P};margin-bottom:4px"><b>🙅 안 해도 되는 것</b></p>'
                  '<ul style="margin:0 0 10px;padding-left:20px;list-style:disc">'
                  + "".join(f'<li style="{_LI}">{t}</li>' for t in avoid) + "</ul>")
        html4 += f'<p style="{_S_P};margin-bottom:4px"><b>✅ 꼭 확인할 것</b></p>'
    html4 += '<ul style="margin:0 0 6px;padding-left:20px;list-style:disc">' + "".join(
        f'<li style="{_LI}">{t}</li>' for t in tips) + "</ul>"
    secs.append(("ik-tips", "방문 전 꿀팁", html4))

    # 5) 날씨·계절별
    wrows = [
        ["비가 많이 오는 날", f"실내 {n_in}곳을 먼저 보세요." + (f" 실내+야외 {n_mix}곳은 야외 구간이 있어요." if n_mix else ""), "야외 구간 운영 여부"],
        ["미세먼지가 심한 날", "실내 장소를 먼저 고르고, 실내+야외는 실내 시설만 이용할 수 있는지 확인하세요." if n_mix else "실내 장소 중에서 고르세요.", "마스크 안내·야외 체험 운영"],
        ["한파·무더위", f"냉난방이 되는 실내 {n_in}곳 위주로 고르세요." if n_in else "실내+야외 장소는 야외 구간 운영 여부를 확인하세요.", "이동 거리, 대기 줄 길이"],
    ]
    html5 = _q("날씨가 안 좋은 날엔 뭘 보고 골라야 할까요?") + _table(["상황", "이렇게 골라 보세요", "확인할 점"], wrows, 340)
    if seasons:
        html5 += f'<p style="{_S_P}"><b>계절 분류가 있는 곳</b> — ' + " / ".join(f"{l} {_names(v, 3, link=False)}" for l, v in seasons) + "</p>"
        html5 += f'<p style="{_S_NOTE}">호호플레이가 계절 분류로 표시한 정보예요. 다른 계절에는 운영이나 볼거리가 달라질 수 있어요.</p>'
    secs.append(("ik-weather", "날씨·계절별로 고르기", html5))

    # 6) FAQ
    faqs = [(f"{short}에서 비 오는 날 갈 수 있는 실내 장소는 몇 곳인가요?",
             f"호호플레이 지도에 올라 있는 장소 중 {short}의 실내는 {n_in}곳, 실내와 야외를 함께 쓰는 곳은 {n_mix}곳으로 모두 {n}곳이에요.")]
    if free:
        faqs.append((f"{short}에서 입장료가 없는 실내 장소는 어디인가요?", f"{n}곳 중 입장료 없는 곳은 {len(free)}곳이에요. 예: {_names(free, 4, link=False)}. 장소마다 체험·주차 비용은 따로 있을 수 있어요."))
    if mon:
        faqs.append((f"{short}에서 월요일에 쉬는 실내 장소가 있나요?", f"월요일 휴관으로 안내된 곳이 {len(mon)}곳이에요({_names(mon, 4, link=False)}{' 등' if len(mon) > 4 else ''}). 공휴일에는 달라질 수 있어 방문 전 확인이 안전해요."))
    if book:
        faqs.append((f"{short} 실내 장소는 예약이 필요한가요?", f"예약 안내가 있는 곳이 {len(book)}곳이에요. 나머지 곳도 체험 프로그램은 예약이 필요할 수 있으니 공식 안내를 확인해 주세요."))
    if area_rank:
        faqs.append((f"{short}에서 실내 장소가 가장 많은 곳은 어디인가요?", ", ".join(f"{a} {len(v)}곳" for a, v in area_rank[:3]) + f" 순으로 많아요(지도에 올라 있는 {short} 실내 장소 기준)."))
    if n_mix:
        faqs.append(("'실내+야외' 장소는 비 오는 날 가도 되나요?", "건물 안 전시·체험과 야외 공간을 함께 쓰는 곳이라 비가 와도 실내 시설은 이용할 수 있는 경우가 많아요. 다만 야외 구간은 닫히거나 위험할 수 있으니 방문 전에 확인해 주세요."))
    faqs.append(("정보는 어디서 가져오고 얼마나 자주 확인하나요?", "한국관광공사 TourAPI(공공데이터포털) 등 공개된 안내를 바탕으로 호호플레이가 다시 정리한 내용이에요. 요금·운영시간은 바뀔 수 있으니 방문 전 공식 안내로 한 번 더 확인해 주세요."))
    html6 = "".join(f'<div style="{_S_BOX}"><p style="margin:0 0 4px;font-weight:800;color:#1e293b;font-size:14px">Q. {esc(q)}</p><p style="margin:0;color:#475569;font-size:14px;line-height:1.7">{esc(a)}</p></div>' for q, a in faqs)
    secs.append(("ik-faq", "자주 묻는 질문", html6))

    # 7) 호호매거진 최신 글
    if _ml is not None and getattr(_ml, "LATEST", None):
        items = "".join(
            f'<li style="margin:0 0 6px"><a href="/blog/magazine/{int(pid)}.html" style="color:#4f46e5;font-weight:700;text-decoration:none">{esc(title)}</a> <span style="font-size:12px;color:#94a3b8">{esc(dt)}</span></li>'
            for pid, title, dt in _ml.LATEST)
        html7 = (f'<ul style="margin:0 0 8px;padding-left:20px;list-style:disc;font-size:14px;line-height:1.7">{items}</ul>'
                 f'<p style="margin:0"><a href="/blog/" style="color:#4f46e5;font-weight:700;text-decoration:none;font-size:14px">매거진 전체 보기 →</a></p>')
        secs.append(("ik-mag", "호호매거진 최신 글", html7))

    # 8) 다른 지역·함께 보면 좋은 페이지
    chips = []
    for r in INDEX_ORDER:
        if r == region_name or r not in grouped:
            continue
        s2, sh2 = REGION_SLUGS[r]
        chips.append(f'<a href="/blog/indoor-kids/{s2}.html" style="display:inline-block;margin:0 6px 8px 0;padding:7px 12px;background:#fff;border:1px solid #e2e8f0;border-radius:999px;font-size:13px;font-weight:700;color:#334155;text-decoration:none">{esc(sh2)} {len(grouped[r])}곳</a>')
    html8 = f'<p style="{_S_P}">다른 시·도의 실내 나들이 장소도 볼 수 있어요.</p><div>{"".join(chips)}</div>'
    links = [(f"🗺️ 나들이 지도에서 {short} 장소 보기(실내·야외 전체)", f"/festival/?region={slug}"),
             ("☔ 전국 실내 나들이 모음", "/blog/indoor-kids/")]
    courses = _course_links(slug)
    if courses:
        links += [(f"🧭 {t}", u) for t, u in courses]
    html8 += '<ul style="margin:6px 0 0;padding-left:20px;list-style:disc;font-size:14px;line-height:1.9">' + "".join(
        f'<li><a href="{u}" style="color:#4f46e5;font-weight:700;text-decoration:none">{esc(t)}</a></li>' for t, u in links) + "</ul>"
    secs.append(("ik-more", "다른 지역·함께 보면 좋은 페이지", html8))

    # 번호 붙이고 목차·본문 조립
    toc_items = "".join(f'<li style="margin:0 0 4px"><a href="#{sid}" style="color:#4f46e5;text-decoration:none;font-weight:700">{i}. {esc(label)}</a></li>' for i, (sid, label, _h) in enumerate(secs, 1))
    toc = (f'<details open style="{_S_BOX}"><summary style="cursor:pointer;font-weight:900;color:#1e293b;font-size:15px">📑 목차</summary>'
           f'<ol style="margin:10px 0 0;padding-left:0;list-style:none;font-size:14px;line-height:1.8">{toc_items}</ol></details>')
    parts = {}
    for i, (sid, label, h) in enumerate(secs, 1):
        parts[sid] = (i, label, h)
    def sec_html(sid):
        i, label, h = parts[sid]
        return f'<section id="{sid}"><h2 style="{_S_H2}">{i}. {esc(label)}</h2>\n{h}\n</section>'
    overview = sec_html("ik-overview")
    li, llabel, _ = parts["ik-list"]
    list_h2 = f'<h2 id="ik-list" style="{_S_H2}">{li}. {esc(llabel)}</h2>'
    extra = "\n".join(sec_html(sid) for sid, _l, _h in secs if sid not in ("ik-overview", "ik-list"))
    return toc, overview, list_h2, extra


def build_page(region_name, places, grouped=None):
    slug, short_name = REGION_SLUGS[region_name]
    places_sorted = sorted(places, key=lambda p: p.get("title", ""))
    cards_html = "".join(build_place_card(p) for p in places_sorted)
    title = f"비오는날 아이랑 실내 {short_name} - 아이랑 나들이 지도 | HOHO PLAY"
    description = (
        f"{short_name} 지역 비 오는 날에도 갈 수 있는 아이랑 실내 나들이 장소 "
        f"{len(places_sorted)}곳을 모았습니다. 주소, 이용요금, 운영시간을 한눈에 확인하세요."
    )
    h1 = f"{short_name} 아이랑 갈만한 실내 나들이 장소"
    # [CHANGE] 2026-12-01: 소개문을 "~모았어요" 설명체 한 줄에서 질문으로 시작하는 줄글(데이터에서만)로 바꿨다.
    _n = len(places_sorted)
    _free = [x for x in places_sorted if _is_free(x)]
    _mon = [x for x in places_sorted if _is_closed_mon(x)]
    _reps = pick_representatives(places_sorted)
    _s = [f"이번 주말에 비가 온다면 {html_escape(short_name)}에서 아이랑 어디로 갈까요? 실내·실내+야외 나들이 장소를 {_n}곳 모았어요."]
    if _free:
        _s.append(f"요금 안내 기준으로 입장료가 없는 곳이 {len(_free)}곳이에요.")
    if _mon:
        _s.append(f"월요일에 쉬는 것으로 안내된 곳이 {len(_mon)}곳이라 월요일에는 미리 확인하세요.")
    if _reps:
        _s.append(f"처음이라면 {_names(_reps, 3)}부터 눈여겨보세요.")
    _s.append("장소를 누르면 요금·운영시간 등 자세한 정보를 볼 수 있어요.")
    intro = " ".join(_s)
    canonical = f"{SITE_BASE}/blog/indoor-kids/{slug}.html"
    # [ADD] 2026-11-30: 지역 통합 섹션(목차·한눈에·추천·꿀팁·날씨별·FAQ·매거진·다른 지역)
    toc, overview, list_h2, extra = build_region_sections(region_name, places_sorted, grouped or {region_name: places_sorted})
    return canonical, PAGE_TEMPLATE.format(
        robots=ROBOTS_INDEX if len(places_sorted) >= INDEX_MIN_PLACES else ROBOTS_NOINDEX,
        toc=toc,
        overview=overview,
        list_h2=list_h2,
        extra=extra,
        title=html_escape(title),
        description=html_escape(description),
        canonical=canonical,
        og_title=html_escape(title),
        h1=html_escape(h1),
        intro=intro,
        count=len(places_sorted),
        place_cards=cards_html,
    )


def update_sitemap(sitemap_path, new_urls, today_str):
    if not sitemap_path.exists():
        print(f"경고: {sitemap_path} 가 없어서 sitemap 갱신을 건너뜁니다.")
        return
    content = sitemap_path.read_text(encoding="utf-8")
    for url in new_urls:
        block_pattern = re.compile(
            r"  <url>\s*<loc>" + re.escape(url) + r"</loc>.*?</url>\n",
            re.DOTALL,
        )
        new_block = (
            "  <url>\n"
            f"    <loc>{url}</loc>\n"
            f"    <lastmod>{today_str}</lastmod>\n"
            "    <changefreq>weekly</changefreq>\n"
            "    <priority>0.6</priority>\n"
            "  </url>\n"
        )
        if block_pattern.search(content):
            content = block_pattern.sub(new_block, content)
        else:
            content = content.replace("</urlset>", new_block + "</urlset>")
    sitemap_path.write_text(content, encoding="utf-8", newline="")


INDEX_ORDER = ["서울특별시", "경기도", "인천광역시", "강원특별자치도", "대전광역시", "세종특별자치시",
               "충청북도", "충청남도", "대구광역시", "경상북도", "경상남도", "광주광역시",
               "전라북도", "전라남도", "부산광역시", "울산광역시", "제주특별자치도"]


# ── 목록 페이지 하단 안내(표·기준·FAQ) ──
# [ADD] 2026-11-27: 지도 페이지 하단처럼 목록 페이지에도 읽을거리를 둔다. 숫자는 모두 데이터에서 다시 계산한다.
GUIDE_START = "<!-- INDOOR_GUIDE_START -->"
GUIDE_END = "<!-- INDOOR_GUIDE_END -->"
_TH = "padding:8px 10px;border:1px solid #e2e8f0;background:#f1f5f9;text-align:left;font-weight:800;color:#1e293b"
_TD = "padding:8px 10px;border:1px solid #e2e8f0;vertical-align:top"
_H2 = "font-size:20px;font-weight:900;color:#1e293b;margin:32px 0 8px"


def _is_free(p):
    return p.get("costTag") == "완전무료"


_REP_SKIP = ("에비뉴", "백화점", "호텔", "파라다이스", "공항")


def _rep_similar(a, b):
    ta, tb = re.sub(r"\s+", "", a.get("title") or ""), re.sub(r"\s+", "", b.get("title") or "")
    if ta in tb or tb in ta:
        return True
    ka = {ta[i:i + 4] for i in range(len(ta) - 3)}
    return any(tb[i:i + 4] in ka for i in range(len(tb) - 3))


def pick_representatives(lst, n=3):
    """시·도 대표 장소: 사진·소개글·운영시간이 갖춰진 곳 중 입장료 없는 곳을 앞에, 소개글이 충실한 순. 같은 시설은 겹치지 않게."""
    full = [x for x in lst if x.get("image") and len(x.get("overview") or "") >= 80 and x.get("hours")]
    pool = full if len(full) >= n else ([x for x in lst if x.get("image")] or list(lst))
    pool = [x for x in pool if not any(w in (x.get("title") or "") for w in _REP_SKIP)] or pool
    pool = sorted(pool, key=lambda x: (0 if x.get("costTag") == "완전무료" else 1, -len(x.get("overview") or ""), str(x.get("contentid"))))
    chosen = []
    for x in pool:
        if len(chosen) >= n:
            break
        if not any(_rep_similar(x, c) for c in chosen):
            chosen.append(x)
    return chosen


def build_index_guide(grouped):
    """grouped: {시·도 정식 이름: [장소…]} (실내·실내외만, 숨김 제외). 안내 구간 HTML을 만든다."""
    esc = html_escape
    rows = []
    for r in INDEX_ORDER:
        lst = grouped.get(r)
        if not lst:
            continue
        slug, short = REGION_SLUGS[r]
        n_in = sum(1 for x in lst if x.get("placeType") == "실내")
        n_mix = sum(1 for x in lst if x.get("placeType") == "실내외")
        reps = " · ".join(
            f'<a href="/festival/detail/{esc(str(x.get("contentid")))}.html" style="color:#4f46e5;font-weight:600">{esc(x.get("title") or "")}</a>'
            for x in pick_representatives(lst))
        rows.append((short, slug, n_in, n_mix, len(lst), sum(1 for x in lst if _is_free(x)), reps))
    total = sum(r[4] for r in rows)
    t_in = sum(r[2] for r in rows)
    t_mix = sum(r[3] for r in rows)
    t_free = sum(r[5] for r in rows)
    top3 = sorted(rows, key=lambda r: (-r[4], r[0]))[:3]
    low = sorted(rows, key=lambda r: (r[4], r[0]))[:3]
    top3_txt = ", ".join(f"{r[0]} {r[4]}곳" for r in top3)
    low_txt = ", ".join(f"{r[0]} {r[4]}곳" for r in low)
    free_top = sorted(rows, key=lambda r: (-r[5], r[0]))[:3]
    free_top_txt = ", ".join(f"{r[0]} {r[5]}곳" for r in free_top)
    ym = date.today().strftime("%Y.%m")

    def table(head, body_rows, min_w=480):
        h = "".join(f'<th style="{_TH}">{esc(c)}</th>' for c in head)
        b = "".join("<tr>" + "".join(f'<td style="{_TD}">{c}</td>' for c in r) + "</tr>" for r in body_rows)
        return (f'<div style="overflow-x:auto;margin:0 0 14px"><table style="border-collapse:collapse;width:100%;min-width:{min_w}px;font-size:14px;line-height:1.6">'
                f"<thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>")

    t1 = table(["시·도", "실내", "실내+야외", "합계", "입장료 없음", "대표 장소(누르면 상세 정보)"],
               [[f'<a href="/blog/indoor-kids/{r[1]}.html" style="color:#4f46e5;font-weight:700">{esc(r[0])}</a>', f"{r[2]}곳", f"{r[3]}곳", f"{r[4]}곳", f"{r[5]}곳", r[6]] for r in rows]
              + [["<b>전국</b>", f"<b>{t_in}곳</b>", f"<b>{t_mix}곳</b>", f"<b>{total}곳</b>", f"<b>{t_free}곳</b>", ""]], min_w=760)
    t2 = table(["상황", "이렇게 골라 보세요", "확인할 점"], [
        ["비가 많이 오는 날", f"실내 {t_in}곳 중에서 고르세요. 실내+야외 {t_mix}곳은 야외 구간이 있어요.", "야외 구간이 닫히거나 미끄러운지, 비 올 때 운영하는지"],
        ["미세먼지가 심한 날", "실내 장소를 먼저 보고, 실내+야외는 실내 시설만 이용할 수 있는지 확인하세요.", "마스크 착용 안내, 야외 체험 운영 여부"],
        ["입장료 부담을 줄이고 싶을 때", f"입장료가 없는 {t_free}곳 중에서 고르세요(많은 순: {free_top_txt}).", "체험·주차·식사 비용은 따로 들 수 있어요"],
        ["영유아와 함께 갈 때", "운영시간이 짧거나 예약이 필요한 곳은 피하고, 시·도 페이지에서 요금·운영시간을 먼저 보세요.", "유모차·수유실 같은 시설 정보는 없는 곳이 많아 전화 확인이 안전해요"],
        ["장소가 적은 지역에 살 때", f"{low_txt}처럼 적은 지역은 이웃 시·도 페이지나 지도의 '실내만 보기'로 범위를 넓혀 보세요.", "이동 시간(차로 1시간 이내인지)"],
    ])
    faqs = [
        ("비 오는 날 갈 수 있는 실내 장소는 전국에 몇 곳인가요?",
         f"호호플레이 지도에 올라 있는 장소 중 실내로 분류된 곳이 {t_in}곳, 실내와 야외를 함께 쓰는 곳이 {t_mix}곳으로, 이 모음에는 합쳐서 {total}곳이 있어요."),
        ("'실내+야외' 장소는 비 오는 날 가도 되나요?",
         "건물 안 전시·체험과 야외 공간을 함께 쓰는 곳이라 비가 와도 실내 시설은 이용할 수 있는 경우가 많아요. 다만 야외 구간은 닫히거나 위험할 수 있으니 방문 전에 운영 여부를 확인해 주세요."),
        ("입장료가 없는 실내 장소는 어디인가요?",
         f"{total}곳 중 입장료가 없는 곳은 {t_free}곳이에요. 시·도별로는 {free_top_txt}으로 많아요. 위 표 1에서 시·도 페이지로 들어가면 장소마다 요금을 볼 수 있어요."),
        ("실내 장소가 가장 많은 지역은 어디인가요?",
         f"{top3_txt} 순으로 많아요. 반대로 {low_txt}는 장소가 적어 이웃 지역과 함께 보는 편이 좋아요."),
        ("정보는 어디서 가져오고 얼마나 자주 확인하나요?",
         "한국관광공사 TourAPI(공공데이터포털) 등 공개된 안내를 바탕으로 호호플레이가 다시 정리한 내용이고, 하루 최대 3회 자동으로 확인해 바뀐 내용이 있을 때 업데이트해요. 요금·운영시간은 바뀔 수 있으니 방문 전 공식 안내로 한 번 더 확인해 주세요."),
    ]
    faq_html = "".join(
        f'<div style="margin:0 0 10px;padding:12px 14px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px">'
        f'<p style="margin:0 0 4px;font-weight:800;color:#1e293b">Q. {esc(q)}</p><p style="margin:0;color:#475569">{esc(a)}</p></div>' for q, a in faqs)
    return (
        f'<section id="indoor-guide" style="margin-top:32px;color:#334155;font-size:15px;line-height:1.8">\n'
        f'<h2 style="{_H2}">비 오는 날 아이랑 갈 곳, 어떻게 고르나요?</h2>\n'
        f'<p>이 모음의 {total}곳은 아이랑 나들이 지도에 올라 있는 장소 중 유형이 실내({t_in}곳)이거나 실내+야외({t_mix}곳)인 곳이에요. '
        f'입장료가 없는 곳은 {t_free}곳이고, 가장 많은 지역은 {top3_txt}이에요. 아래 표로 지역별 규모를 보고, 마음에 드는 시·도 페이지로 들어가거나 대표 장소를 눌러 보세요. 대표 장소는 사진·소개·운영시간이 갖춰진 곳 가운데 입장료 없는 곳을 먼저 골랐어요.</p>\n'
        f'<p style="margin:14px 0 6px;font-weight:800;color:#1e293b">표 1. 시·도별 실내 나들이 장소 수</p>\n{t1}\n'
        f'<h2 style="{_H2}">상황별로 고르는 기준</h2>\n'
        f'<p style="margin:14px 0 6px;font-weight:800;color:#1e293b">표 2. 상황별 장소 고르는 방법</p>\n{t2}\n'
        f'<h2 style="{_H2}">실내라도 헛걸음하지 않으려면</h2>\n'
        f'<ul style="margin:0 0 12px;padding-left:20px;list-style:disc">'
        f'<li style="margin:0 0 6px">쉬는 요일을 먼저 확인하세요. 박물관·전시관 중에는 월요일에 쉬는 곳이 많고, 공휴일 휴관은 장소마다 달라요.</li>'
        f'<li style="margin:0 0 6px">예약이 필요한 체험관은 비 오는 날 일찍 마감되기 쉬워요. 방문 전에 예약 여부를 확인해 주세요.</li>'
        f'<li style="margin:0 0 6px">입장 마감 시간은 문 닫는 시간보다 이른 경우가 있어요. 오후에 간다면 마감 시간을 확인하세요.</li>'
        f'<li style="margin:0 0 6px">주차 요금과 체험 비용은 입장료와 따로인 곳이 많아요.</li></ul>\n'
        f'<h2 style="{_H2}">데이터 기준과 갱신</h2>\n'
        f'<p>장소 정보는 한국관광공사 TourAPI(공공데이터포털)와 호호플레이가 고른 곳을 공개된 안내로 확인해 정리한 내용이에요(기준 {ym}). 숨김 처리한 장소는 이 모음에서 빼고, '
        f'시·도별 숫자는 데이터가 바뀔 때마다 다시 계산해요. 공식 자료로 확인하지 못한 항목은 추측하지 않고 "확인 필요"로 표시해요.</p>\n'
        f'<h2 style="{_H2}">자주 묻는 질문</h2>\n{faq_html}\n'
        f'</section>'
    )


def update_index(out_dir, written, grouped=None):
    """blog/indoor-kids/index.html 의 지역 카드와 '총 N곳'·'N개 시·도' 숫자를 데이터에서 다시 계산해 맞춘다."""
    idx = out_dir / "index.html"
    if not idx.exists():
        return
    html = idx.read_text(encoding="utf-8")
    by_region = {r: (slug, cnt) for r, slug, cnt in written}
    cards = []
    for r in INDEX_ORDER:
        if r not in by_region:
            continue
        slug, cnt = by_region[r]
        short = REGION_SLUGS[r][1]
        cards.append(
            f'<li><a class="region-card" href="/blog/indoor-kids/{slug}.html"><div class="region-name">{short} 실내 나들이</div>'
            f'<div class="region-count">장소 {cnt}곳</div></a></li>'
        )
    total = sum(c for _, _, c in written)
    n_regions = len(cards)
    html, k1 = re.subn(r'(<ul class="region-grid">\n).*?(\n</ul>)', lambda m: m.group(1) + "\n".join(cards) + m.group(2), html, count=1, flags=re.S)
    html = re.sub(r"실내 나들이 장소 \d+곳을 전국 \d+개 시·도별로", f"실내 나들이 장소 {total}곳을 전국 {n_regions}개 시·도별로", html)
    html = re.sub(r"전국 \d+개 시·도, 총 \d+곳", f"전국 {n_regions}개 시·도, 총 {total}곳", html)
    if grouped:
        block = f"{GUIDE_START}\n{build_index_guide(grouped)}\n{GUIDE_END}"
        si, ei = html.find(GUIDE_START), html.find(GUIDE_END)
        if si != -1 and ei != -1:
            html = html[:si] + block + html[ei + len(GUIDE_END):]
        elif html.count('<section class="tip-box">') == 1:
            html = html.replace('<section class="tip-box">', block + '\n<section class="tip-box">', 1)
    if "/festival/nav-remote.js" not in html and html.count("</body>") == 1:
        html = html.replace("</body>", '<script src="/festival/nav-remote.js?v=20261127a" defer></script>\n</body>', 1)
    if "/festival/detail-sheet.js" not in html and html.count("</body>") == 1:
        html = html.replace("</body>", '<script src="/festival/detail-sheet.js?v=20261130a" defer></script>\n</body>', 1)
    idx.write_text(html, encoding="utf-8", newline="")
    print(f"목록 페이지 갱신: {n_regions}개 시·도, 총 {total}곳 (카드 영역 교체 {k1}건)")


def main():
    data_path = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT / "data" / "kids_places.json"
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else REPO_ROOT / "blog" / "indoor-kids"
    sitemap_path = Path(sys.argv[3]) if len(sys.argv) > 3 else REPO_ROOT / "sitemap.xml"

    with open(data_path, "r", encoding="utf-8") as f:
        places = json.load(f)

    grouped = {}
    unmapped_regions = set()
    for p in places:
        if p.get("placeType") not in ("실내", "실내외"):
            continue
        # [FIX] 2026-11-26: 숨김 처리한 장소는 목록에서 뺀다 (지도·월드컵과 같은 기준)
        if p.get("hidden"):
            continue
        region = region_of(p.get("addr", ""))
        if region not in REGION_SLUGS:
            unmapped_regions.add(region)
            continue
        grouped.setdefault(region, []).append(p)

    out_dir.mkdir(parents=True, exist_ok=True)
    today_str = date.today().isoformat()
    new_urls = []
    written = []
    for region_name, region_places in sorted(grouped.items()):
        canonical, html_out = build_page(region_name, region_places, grouped)
        slug = REGION_SLUGS[region_name][0]
        out_path = out_dir / f"{slug}.html"
        with open(out_path, "w", encoding="utf-8", newline="") as f:
            f.write(html_out)
        new_urls.append(canonical)
        written.append((region_name, slug, len(region_places)))

    update_index(out_dir, written, grouped)

    # [CHG] 2026-11-12: 시/도별 실내 목록은 noindex,follow 라서 sitemap에는 올리지 않는다.
    #   (sync_sitemap.py 도 noindex 페이지를 sitemap에서 제외한다) update_sitemap()은 더 이상 호출하지 않음.

    print(f"생성 완료: {len(written)}개 지역 페이지")
    for region_name, slug, cnt in written:
        print(f"  - {region_name} -> blog/indoor-kids/{slug}.html ({cnt}곳)")
    if unmapped_regions:
        print(f"매핑 안 된 지역(건너뜀): {sorted(unmapped_regions)}")


if __name__ == "__main__":
    main()
