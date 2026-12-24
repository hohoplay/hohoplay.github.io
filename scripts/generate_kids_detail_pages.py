# -*- coding: utf-8 -*-
"""
kids_places.json의 각 장소마다 /festival/detail/{contentid}.html 상세페이지를 생성한다.

사용법:
    python3 scripts/generate_kids_detail_pages.py [kids_places.json 경로] [출력 폴더] [템플릿 경로]
    (저장소 루트에서 실행하는 것을 기준으로 함 — data/, templates/, scripts/, festival/detail/
    가 모두 저장소 루트의 형제 폴더인 구조)

기본값(인자 없이 실행 시, 이 스크립트가 <저장소 루트>/scripts/ 안에 있다고 가정):
    kids_places.json 경로 = <저장소 루트>/data/kids_places.json
    출력 폴더            = <저장소 루트>/festival/detail
    템플릿 경로           = <저장소 루트>/templates/kids_detail_template.html

주의:
    - [FIX 2026-10-09] 예전 버전은 기본 경로가 이 스크립트가 있는 폴더(scripts/) 기준으로
      계산되어 있어서, data/·templates/·festival/ 이 scripts/의 형제 폴더인 실제 배포
      구조에서는 파일을 못 찾는 버그가 있었다. 저장소 루트 기준으로 고쳤다.
    - 축제 상세페이지(fetch_data.py가 생성)와 같은 폴더(festival/detail/)를 공유합니다.
      contentid가 서로 겹치지 않아야 합니다(축제는 TourAPI 숫자 contentid, 여기는 "kids-0001"
      형식이라 자연스럽게 안 겹칩니다).
    - 장소를 새로 추가/수정할 때마다 이 스크립트를 다시 실행하면 전체 상세페이지가 다시
      생성됩니다(이미 있는 파일도 덮어씀 — 내용이 바뀌었을 수 있으니 항상 전체 재생성).
    - templates/kids_detail_template.html 을 수정하면 디자인을 바꿀 수 있습니다.
    - [2026-10-09] 축제 상세페이지(fetch_data.py의 build_detail_page_html)와 같은 레이아웃
      (장소/이용요금/운영시간/전화번호/홈페이지 표 + 긴 설명)으로 맞췄다. kids_places.json에
      fee/hours/homepage/overview 필드가 있으면 그대로 쓰고, 없으면 축제 쪽과 동일하게
      "정보 없음"으로 표시한다 — 데이터가 아직 없는 장소도 페이지 생성 자체는 깨지지 않는다.
    - 광고 영역의 data-ad-slot="REPLACE_WITH_AD_SLOT_ID" 는 실제 AdSense 광고 단위 slot
      번호로 꼭 바꿔주세요. 채우지 않으면 광고가 표시되지 않습니다(에러는 안 남).
    - [2026-10-09] kids_places.json에 image 필드(TourAPI 공식 사진 URL)가 있으면 축제
      상세페이지와 동일하게 상단에 사진을 넣는다. image를 채우려면 scripts/fetch_kids_images.py
      를 먼저 실행해야 한다(이 스크립트 혼자서는 사진을 찾아오지 않음) — 없으면 그냥 사진
      영역 없이 생성된다.
    - [2026-10-09] "← 나들이 지도로 돌아가기" 링크에 이 장소의 좌표(lat/lng)와 contentid를
      쿼리 파라미터로 함께 실어 보낸다({{BACK_URL}}). festival/index.html이 이 파라미터를
      읽어서 돌아왔을 때 전국 지도가 아니라 그 장소 위치로 바로 이동하도록 festival/index.html
      쪽에도 짝을 이루는 코드를 같이 추가했다 — 둘 다 같이 배포해야 효과가 있다.
"""
import json
import re
import sys
import urllib.parse
import zlib
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
# [FIX] 2026-10-09: 이 스크립트가 scripts/ 폴더 안에 있을 때(zip으로 전달하는 실제 배포 구조:
# data/, templates/, scripts/, festival/detail/ 가 모두 저장소 루트의 형제 폴더) 과거에는
# 아래 기본 경로들이 SCRIPT_DIR(=scripts/) 기준으로 계산되어 scripts/kids_places.json,
# scripts/templates/... 처럼 실제로는 존재하지 않는 경로를 가리키는 버그가 있었다.
# REPO_ROOT(=scripts/의 부모 폴더, 즉 저장소 루트)를 기준으로 고쳤다 — 인자 없이 실행해도
# 저장소 루트에서 'python scripts/generate_kids_detail_pages.py'로 실행하면 정상 동작한다.
REPO_ROOT = SCRIPT_DIR.parent


# [ADD] 2026-11-20: 사진이 없는 장소는 유형별 일러스트(/data/placeholders/*.svg, "사진 준비 중")를 대신 넣는다.
# 유형 규칙은 festival/index.html 의 kidsPlaceholderCategory()와 같아야 한다(바꾸면 둘 다 바꿀 것).
PLACEHOLDER_RULES = [
    ("animal", r"동물|먹이주기|목장|농장|알파카|양떼|수달|곤충|파충류"),
    ("aqua", r"아쿠아|수족관|고래|해양|물고기|바다"),
    ("museum", r"박물관|미술관|전시|과학관|천문|기념관|문화관|도서관|갤러리|미디어아트|뮤지엄"),
    ("play", r"키즈카페|놀이터|놀이|랜드|볼풀|트램폴린|어드벤처"),
    ("exp", r"체험|만들기|공방|직업|교육관|안전"),
    ("nature", r"수목원|공원|숲|정원|산|해변|호수|계곡|둘레길|생태|습지|꽃|농원"),
]


def placeholder_category(p) -> str:
    text = (p.get("title") or "") + " " + (p.get("desc") or "")
    for name, rx in PLACEHOLDER_RULES:
        if re.search(rx, text):
            return name
    return "indoor" if p.get("placeType") == "실내" else ("outdoor" if p.get("placeType") in ("실외", "실내외") else "indoor")


def html_escape(s: str) -> str:
    return (
        (s or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


# [ADD] 2026-11-30: "🧸 이 근처 나들이픽"을 페이지를 열 때 자바스크립트(festival/nearby-pick.js)가 그리던 방식에서,
# 생성할 때 HTML 글자·링크로 미리 넣는 정적 방식으로 바꿨다(검색엔진이 스크롤 없이도 읽고, 장소끼리 내부 링크가 생김).
#  - 고르는 규칙은 nearby-pick.js 와 같다: 이 장소·같은 이름 제외 → 반경 10km(5곳이 안 차면 25km) 가까운 순 →
#    운영시간을 모르는 곳은 거리에 2km를 더해 뒤로 → 같은 좌표 최대 2곳 → 5곳이 전부 실내/실외면 마지막 자리를 반대 유형으로.
#  - 다른 점: "오늘 쉬는 곳 빼기"는 하지 않는다(만들 때의 요일로는 알 수 없음). 대신 안내 문구로 확인을 권한다.
#    지도에서 숨긴 장소(hidden)는 추천에서 뺀다.
#  - nearby-pick.js 파일은 그대로 둔다(지도의 "이 장소로 일정표" 시트, 캠핑장 월드컵 결과, 축제 상세페이지가 계속 쓴다).
NEARBY_MAX = 5
NEARBY_NEAR_KM = 10
NEARBY_FAR_KM = 25
NEARBY_UNKNOWN_PENALTY_KM = 2
NEARBY_PER_COORD = 2
# [ADD] 2026-11-30: 편의시설 "한마디로 정리하면" 문단 — 에디터에서 체크한 편의시설이 1개 이상일 때만 편의시설 박스 아래에 붙는다.
#   데이터에 있는 사실(체크한 시설 + 메모에서 알아볼 수 있는 조건)만 쓴다. 알아볼 수 없는 메모는 문단에서 빼고 박스에만 보인다.
AMEN_ITEMS = (
    ("nursingRoom", "수유실", False), ("diaperTable", "기저귀교환대", False), ("highChair", "유아의자", False),
    ("stroller", "유모차 대여", True), ("wheelchair", "휠체어 대여", True), ("foodCafe", "음식·카페", False),
)


def _has_batchim(word):
    for ch in reversed(str(word)):
        if "가" <= ch <= "힣":
            return (ord(ch) - 0xAC00) % 28 != 0
    return False


def _josa(word, with_b, without_b):
    return with_b if _has_batchim(word) else without_b


def _join_ko(names):
    names = list(names)
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return names[0] + _josa(names[0], "과 ", "와 ") + names[1]
    return ", ".join(names[:-1]) + " 그리고 " + names[-1]


def _amen_kind(note, rental):
    n = str(note or "")
    if "대여는 없" in n:
        return "norental"
    if "행사" in n:
        return "event"
    if "여성 전용" in n or "여성전용" in n:
        return "womenonly"
    if "여자화장실에만" in n:
        return "womenrestroom"
    if "남자화장실에도" in n:
        return "bothrestroom"
    if "아빠도" in n:
        return "dadok"
    if n.strip() == "무료":
        return "free"
    return ""


def amenity_summary(p, cid=""):
    """체크한 편의시설이 있으면 운영자 말투 정리글(HTML 문자열), 없으면 빈 문자열."""
    have = []   # (이름, 대여인가, 종류)
    for key, name, rental in AMEN_ITEMS:
        if p.get(key):
            have.append((name, rental, _amen_kind(p.get(key + "Note"), rental)))
    shown = [h for h in have if h[2] != "norental"]
    if not shown:
        return ""
    always = [h for h in shown if h[2] != "event"]   # 행사 기간에만 있는 시설은 첫 문장에서 빼고 아래에서 따로 말한다
    out = []
    if always:
        names = [h[0] for h in always]
        lst = _join_ko(names)
        last = names[-1]
        v = zlib.crc32(str(cid).encode("utf-8")) % 3
        if v == 0:
            out.append(f"여기는 {lst}{_josa(last, '을', '를')} 확인했어요.")
        elif v == 1:
            out.append(f"{lst}{_josa(last, '을', '를')} 확인한 곳이에요.")
        else:
            out.append(f"아이랑 쓸 수 있는 시설로는 {lst}{_josa(last, '이', '가')} 확인돼요.")

    def grp(kind):
        return [h for h in shown if h[2] == kind]

    def J(items):
        ns = [h[0] for h in items]
        return _join_ko(ns), ns[-1]

    g = grp("event")
    if g:
        j, l = J(g)
        out.append(f"{j}{_josa(l, '은', '는')} 행사 기간에만 설치돼요. 평소에 가면 없다고 보고 준비해 가세요.")
    g = grp("womenonly")
    if g:
        j, l = J(g)
        out.append(f"{j}{_josa(l, '은', '는')} 여성 전용일 수 있어요. 아빠와 둘이 간다면 미리 확인해 두세요.")
    g = grp("womenrestroom")
    if g:
        j, l = J(g)
        out.append(f"{j}{_josa(l, '은', '는')} 여자화장실에만 있어요. 아빠와 함께 간다면 참고하세요.")
    g = grp("dadok")
    if g:
        j, l = J(g)
        out.append(f"{j}{_josa(l, '은', '는')} 아빠도 들어갈 수 있어요.")
    g = grp("bothrestroom")
    if g:
        j, l = J(g)
        out.append(f"{j}{_josa(l, '은', '는')} 남자화장실에도 있어요.")
    g = grp("free")
    if g:
        rent = [h for h in g if h[1]]
        etc = [h for h in g if not h[1]]
        if rent:
            j, l = J(rent)
            out.append(f"{j}{_josa(l, '은', '는')} 무료로 빌릴 수 있어요.")
        if etc:
            j, l = J(etc)
            out.append(f"{j}{_josa(l, '은', '는')} 무료예요.")
    for name, rental, kind in have:
        if kind == "norental":
            out.append(f"{name}{_josa(name, '은', '는')} 없어요.")
    return " ".join(out)


# [ADD] 2026-11-30: 상세페이지 새 칸 — 이런 분께 추천 · 이곳 꿀팁 · 계절별 · 자주 묻는 질문(FAQ) · 이곳에서 둘러볼 곳.
#   원칙: 이 페이지의 데이터(장소 JSON·kids_notes.json·에디터에서 확인한 편의시설)에 있는 사실만 쓴다.
#   데이터가 없으면 그 칸은 만들지 않고, 목차도 그 페이지에 있는 칸만 보여 준다(모든 페이지가 같은 모양이 되지 않게).
#   "이곳이 특별한 이유"·"오해와 진실"은 근거 없이 만들면 틀릴 수 있어 넣지 않는다.
SECTION_SEASONS = (("spring", "🌸 봄"), ("summer", "☀️ 여름"), ("fall", "🍁 가을"), ("winter", "❄️ 겨울"))
SECTION_THEMES = {"foliage": "🍁 단풍", "cherry": "🌸 벚꽃", "winter": "❄️ 겨울", "seafood": "🦀 특산물"}
SECTION_PLACE_WHO = {
    "실내": "비 오는 날·추운 날·미세먼지가 심한 날에 실내에서 보내고 싶은 가족",
    "실외": "날씨 좋은 날 야외에서 시간을 보내고 싶은 가족",
    "실내외": "날씨에 따라 실내와 야외를 나눠 다니고 싶은 가족",
}
SECTION_TOC_LABELS = (
    ("pt-s1", "기본 정보"), ("pt-s2", "요금·운영시간"), ("pt-s3", "아이랑 갈 때 알아둘 점"),
    ("pt-rec", "이런 분께 추천"), ("pt-avoid", "이런 날은 패스"), ("pt-tips", "이곳 꿀팁"), ("pt-season", "계절별 가기 좋은 때"),
    ("pt-s4", "방문 전 체크리스트"), ("pt-faq", "자주 묻는 질문"), ("pt-photos", "사진"), ("pt-s5", "위치"),
    ("nearby-pick", "이곳에서 둘러볼 곳"),
)


def _sec_card(sec_id, heading, body):
    return ('  <div class="detail-card" id="%s">\n    <h2 class="pt-h2">0. %s</h2>\n%s  </div>\n\n' % (sec_id, heading, body))


def _sec_row(label, value_html):
    return ('      <div class="detail-row"><div class="detail-label">%s</div><div class="detail-value">%s</div></div>\n'
            % (label, value_html))


def _amen_always(p, key):
    """수유실 등이 '항상' 있다고 말할 수 있는지(행사 기간만·대여 없음은 제외)."""
    return bool(p.get(key)) and _amen_kind(p.get(key + "Note"), key in ("stroller", "wheelchair")) not in ("event", "norental")


def section_recommend(p, note):
    fit = str((note or {}).get("fitFor") or "").strip()
    who = []
    if str(p.get("costTag") or "") == "완전무료":
        who.append("입장료 부담 없이 다녀오고 싶은 가족 (요금 안내 기준 무료)")
    baby = [n for k, n in (("nursingRoom", "수유실"), ("diaperTable", "기저귀교환대")) if _amen_always(p, k)]
    if baby:
        who.append("아기용 시설이 필요한 가족 (확인된 시설: %s)" % ", ".join(baby))
    if _amen_always(p, "stroller"):
        who.append("유모차를 빌려서 편하게 다니고 싶은 가족")
    if _amen_always(p, "wheelchair"):
        who.append("휠체어 이용이 필요한 가족과 함께 가는 경우 (휠체어 대여 확인)")
    if not fit and not who:
        return ""                      # 쓸 내용이 없으면 칸을 만들지 않는다
    place_who = SECTION_PLACE_WHO.get(str(p.get("placeType") or "").strip())
    if place_who:
        who.append(place_who)
    body = ""
    if fit:
        body += '    <p class="detail-overview" style="margin:0 0 8px;word-break:keep-all">%s</p>\n' % html_escape(fit)
    if who:
        body += ('    <ul style="margin:6px 0 0;padding-left:20px;font-size:14px;line-height:1.8;color:#334155;word-break:keep-all">'
                 + "".join("<li>%s</li>" % html_escape(w) for w in who) + "</ul>\n")
    return _sec_card("pt-rec", "👍 이런 분께 추천", body)


try:
    import kids_avoid as _ka  # 같은 scripts/ 폴더 — '안 해도 되는 것·이런 날은 패스' 문장. 없으면 그 칸만 빠진다.
except Exception:  # noqa: BLE001
    _ka = None


def section_avoid(p, title):
    """[ADD] 2026-12-01: '이런 날은 패스 · 미리 알아둘 것' 칸 — 이 장소 데이터(휴관 요일·예약·입장 마감·실내외·요금·주차·연령)에 적힌 사실만 쓴다.
    쓸 말이 없으면 칸을 만들지 않는다. 예약 불필요·주차 무료 같은 말은 데이터에 있을 때만 나온다."""
    if _ka is None:
        return ""
    # [CHG] 2026-12-07: 같은 말이 한 페이지에 여러 번 나오지 않게 — 요금(2번 칸·핵심 표)·주차(3번 칸·핵심 표)는 거기서 한 번만 보여 주고,
    #   예약·나이 조건은 '자주 묻는 질문'으로 옮겼다. 실내 장소의 '비가 와도 괜찮아요'는 첫 화면 줄글에 이미 있어 뺐다.
    items = [t for _k, t in _ka.avoid_items(p) if _k in ("closed", "last", "rain")]
    if not items:
        return ""
    body = ('    <p class="detail-overview" style="margin:0 0 8px;word-break:keep-all"><b>%s, 우리 가족한테 맞을까요?</b> 가기 전에 헛걸음하기 쉬운 경우부터 짚어 볼게요.</p>\n'
            % html_escape(title))
    body += ('    <ul style="margin:6px 0 0;padding-left:20px;list-style:disc;font-size:14px;line-height:1.8;color:#334155;word-break:keep-all">'
             + "".join("<li>%s</li>" % html_escape(t) for t in items[:6]) + "</ul>\n")
    return _sec_card("pt-avoid", "🙅 이런 날은 패스", body)


# [ADD] 2026-12-08: "📷 사진" 칸 — 대표 사진(맨 위 1장) 말고 더 있는 사진을 "위치" 칸 바로 위에 좌우로 넘겨 보게 한다.
#   데이터: 장소의 "images"(주소 문자열 또는 {"url": ...} 목록). 대표 사진과 같은 주소·중복은 빼고 최대 4장. 없으면 칸을 만들지 않는다(기존 페이지 그대로).
PHOTO_MAX = 4

# [ADD] 2026-12-08: 한국관광공사 저작권 보호정책 — 사진은 tong.visitkorea.or.kr 주소를 그대로 불러 쓰므로(직접 링크) 정책 페이지도 함께 링크해야 한다.
#   출처 표기는 "한국관광공사, kto.visitkorea.or.kr" 형식(기관명+홈페이지 주소)으로 적는다. 사진은 공공누리 1유형·3유형만 쓰고(fetch_kids_photos.py),
#   3유형(변경 금지) 때문에 사진은 자르지 않고 원본 비율 그대로 보여 준다(object-fit:contain).
KTO_COPYRIGHT_URL = "https://knto.or.kr/helpdeskCopyrightguide"
KTO_CREDIT = "한국관광공사(kto.visitkorea.or.kr) 제공 · 공공누리 이용조건 적용"
KTO_POLICY_LINK = ('<a href="' + KTO_COPYRIGHT_URL + '" target="_blank" rel="noopener nofollow" '
                   'style="color:inherit;text-decoration:underline">저작권 보호정책</a>')


def photo_credit_html(p, label):
    """사진 출처 문구(HTML). 사진 주소로 출처를 나눈다 — visitkorea.or.kr = 한국관광공사, 한국관광콘텐츠랩(src=gallery) = 촬영자 표기,
    그 밖(직접 올린 /data/kids-photos/… 또는 외부 주소) = 에디터의 "사진 출처·촬영자"(photoCredit) 문구, 없으면 "호호플레이 제공".
    한국관광공사 사진이 하나라도 있으면 저작권 보호정책 링크를 붙인다. 사진이 하나도 없으면 빈 문자열."""
    urls = []
    if str(p.get("image") or "").strip():
        urls.append((str(p["image"]).strip(), "gallery" if p.get("imageSrc") == "gallery" else ""))
    for it in (p.get("images") if isinstance(p.get("images"), list) else []):
        d = it if isinstance(it, dict) else {"url": it}
        u = str(d.get("url") or "").strip()
        if u:
            urls.append((u, "gallery" if d.get("src") == "gallery" else ""))
    if not urls:
        return ""
    kto = any(("visitkorea.or.kr" in u.lower()) and g != "gallery" for u, g in urls)
    gal = any(g == "gallery" for _u, g in urls)
    own = any(("visitkorea.or.kr" not in u.lower()) and g != "gallery" for u, g in urls)
    parts = []
    if kto:
        parts.append(KTO_CREDIT)
    if gal:
        _by = str(p.get("imageBy") or "").strip() if p.get("imageSrc") == "gallery" else ""
        parts.append("한국관광콘텐츠랩(한국관광공사) 갤러리" + ((" · " + html_escape(_by)) if _by else ""))
    if own:
        parts.append(html_escape(str(p.get("photoCredit") or "").strip()) or "호호플레이 제공")
    out = label + ": " + " / ".join(parts)
    if kto or gal:
        out += " · " + KTO_POLICY_LINK
    return out


def _photo_key(u):
    return re.sub(r"^https?:", "", str(u or "").strip())


def section_photos(p, title):
    raw = p.get("images")
    if not isinstance(raw, list):
        return ""
    seen = {_photo_key(p.get("image"))}
    ph = []   # [(주소, 촬영자 또는 "", 갤러리 출처 여부)]
    for it in raw:
        d = it if isinstance(it, dict) else {"url": it}
        u = str(d.get("url") or "").strip()
        if not u.lower().startswith(("http://", "https://", "/")) or _photo_key(u) in seen:
            continue
        seen.add(_photo_key(u))
        ph.append((u, str(d.get("by") or "").strip(), d.get("src") == "gallery"))
        if len(ph) >= PHOTO_MAX:
            break
    if not ph:
        return ""
    t = html_escape(title)
    figs = ""
    for i, (u, by, gal) in enumerate(ph):
        cap = ""
        if gal:   # 한국관광콘텐츠랩 사진은 사진마다 촬영자를 적는다(©한국관광콘텐츠랩 · 촬영자)
            cap = ('<figcaption style="font-size:11.5px;color:#94a3b8;margin-top:4px;line-height:1.4">© 한국관광콘텐츠랩'
                   + (" · " + html_escape(by) if by else "") + '</figcaption>')
        # [CHG] 2026-12-08: 옆으로 넘기는 방식 → 세로 나열. 사진은 자르지 않고(object-fit:contain) 전체가 보이게 하고,
        #   누르면 festival/photo-viewer.js 가 확대해서 넘겨 보여 준다(data-pv). 높이를 미리 잡아 두어 레이아웃이 밀리지 않는다.
        figs += ('<figure style="margin:0">'
                 '<img data-pv="1" tabindex="0" src="%s" alt="%s 사진 %d" loading="lazy" decoding="async" '
                 'style="display:block;width:100%%;height:clamp(220px,62vw,340px);object-fit:contain;border-radius:12px;background:#f1f5f9;cursor:zoom-in">%s</figure>'
                 % (html_escape(u), t, i + 2, cap))
    src = photo_credit_html(p, "사진")
    body = ('    <div style="display:flex;flex-direction:column;gap:10px">'
            + figs + '</div>\n'
            '    <p class="pt-mynote-sub" style="margin-top:8px">사진을 누르면 크게 볼 수 있어요. %s</p>\n' % src)
    return _sec_card("pt-photos", "📷 사진", body)


def section_tips(note):
    tip = str((note or {}).get("tip") or "").strip()
    caution = str((note or {}).get("caution") or "").strip()
    rows = ""
    if tip:
        rows += _sec_row("관람 팁", html_escape(tip))
    if caution:
        rows += _sec_row("주의할 점", html_escape(caution))
    if not rows:
        return ""
    return _sec_card("pt-tips", "💡 이곳 꿀팁", '    <div class="pt-mynote">\n' + rows + '    </div>\n')


# [ADD] 2026-12-05: 장소 에디터의 "📅 가기 좋은 달"(months: [1~12] 숫자 배열 · anyMonth: True = 상관없음/연중)을 상세페이지에 보여 준다.
#   정한 것이 없으면 "" — 줄·질문을 만들지 않으므로 기존 페이지는 한 글자도 바뀌지 않는다. 연속한 달은 "5~6월", 12월→1월로 이어지면 "11~2월".
def month_text(p):
    ms = sorted({m for m in (p.get("months") or []) if isinstance(m, int) and not isinstance(m, bool) and 1 <= m <= 12})
    if not ms or len(ms) == 12:
        return ""
    has = set(ms)
    start = next((m for m in range(1, 13) if m in has and (12 if m == 1 else m - 1) not in has), ms[0])
    out, i = [], 0
    while i < 12:
        m = (start - 1 + i) % 12 + 1
        if m not in has:
            i += 1
            continue
        j = i
        while j + 1 < 12 and ((start - 1 + j + 1) % 12 + 1) in has:
            j += 1
        b = (start - 1 + j) % 12 + 1
        out.append(f"{m}월" if m == b else f"{m}~{b}월")
        i = j + 1
    return " · ".join(out)


def month_phrase(p):
    """표시용 문구: 상관없음(또는 12달 모두) → '연중 언제든 좋아요', 달을 정했으면 '5~6월', 아니면 ''."""
    if p.get("anyMonth") is True or len({m for m in (p.get("months") or []) if isinstance(m, int) and not isinstance(m, bool) and 1 <= m <= 12}) == 12:
        return "연중 언제든 좋아요"
    return month_text(p)


def section_season(p):
    seasons = [lbl for key, lbl in SECTION_SEASONS if key in (p.get("seasonTag") or [])]
    themes = [SECTION_THEMES[t] for t in (p.get("themes") or []) if t in SECTION_THEMES]
    mt = month_phrase(p)
    if not seasons and not themes and not mt:
        return ""
    rows = ""
    if mt:
        rows += _sec_row("가기 좋은 달", html_escape(mt))
    if seasons:
        rows += _sec_row("가기 좋은 계절", " · ".join(seasons))
    if themes:
        rows += _sec_row("계절 테마", " · ".join(themes))
    sub = ("호호플레이가 계절 분류로 표시한 정보예요. 다른 계절에는 운영이나 볼거리가 달라질 수 있어 방문 전 확인해 주세요." if (seasons or themes)
           else "호호플레이가 확인해 표시한 정보예요. 해마다 시기가 조금씩 달라질 수 있어 방문 전 확인해 주세요.")
    return _sec_card("pt-season", "🗓️ 계절별 가기 좋은 때",
                     '    <div class="pt-mynote">\n' + rows + '      <p class="pt-mynote-sub">' + sub + '</p>\n    </div>\n')


def section_faq(p, note, title, am_summary, fee, hours, cid=""):
    """[CHG] 2026-12-07: 요금·운영시간·주차·편의시설·가기 좋은 때는 위 칸(핵심 표·2번·3번·계절 칸)에 이미 있어 질문으로 다시 묻지 않는다.
    다른 칸에 없는 것만 묻는다 — ① 예약이 필요한지 ② 나이 제한·이용 조건. 둘 다 데이터에 없으면 칸(과 목차 항목)을 만들지 않는다."""
    qa = []
    t = html_escape(title)
    if _ka is not None:
        bk = next((x for k, x in _ka.avoid_items(p) if k == "booking"), "")
        if bk:
            qa.append((f"{t}{_josa(title, '은', '는')} 예약하고 가야 하나요?", html_escape(bk)))
    aw = str(p.get("ageWarning") or "").strip()
    if aw:
        qa.append(("나이 제한이나 이용 조건이 있나요?", html_escape(_np_short(aw, limit=160))))
    if not qa:
        return ""
    body = "".join(
        '    <div style="padding:10px 0;border-bottom:1px solid #f1f5f9">'
        '<div style="font-size:14px;font-weight:800;color:#111;line-height:1.5">Q. %s</div>'
        '<div style="font-size:14px;color:#334155;line-height:1.7;margin-top:4px;word-break:keep-all">A. %s</div></div>\n' % (q, a)
        for q, a in qa)
    return _sec_card("pt-faq", "❓ 자주 묻는 질문", body)


# [ADD] 2026-12-01: 세로 모바일(팝업창 포함) 첫 화면 — 핵심 요약표 · "이번 주말에 여기 어떠세요?" 줄글 · 부모 팁 카드.
#   원칙: 이 장소의 데이터(placeType·costTag·fee·hours·tel·parking·편의시설)에 적힌 사실만 쓴다.
#   데이터가 없는 줄·카드는 만들지 않는다(주차 편하다·접근성 좋다·버스 번호 같은 말은 쓰지 않는다).
#   한 줄 세로 배치(가로 2단 없음) → detail-sheet.js 하단 팝업(iframe)에서도 가로 스크롤이 생기지 않는다.
QUICK_STYLE = (
    "<style>"
    ".pq{margin:0 0 16px}"
    ".pq *{box-sizing:border-box;overflow-wrap:anywhere}"
    ".pq-btns{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px}"
    ".pq-btn{flex:1 1 120px;text-align:center;text-decoration:none;font-size:14px;font-weight:800;color:#1a73e8;background:#eef2ff;border-radius:12px;padding:11px 8px}"
    ".pq-card{background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:16px;margin:0 0 12px}"
    ".pq-h{font-size:15px;font-weight:800;color:#111;margin:0 0 8px}"
    ".pq-row{display:flex;gap:10px;padding:9px 0;border-bottom:1px solid #f1f5f9;font-size:14px;line-height:1.55}"
    ".pq-row:last-child{border-bottom:none}"
    ".pq-k{flex:0 0 64px;font-weight:800;color:#1a73e8}"
    ".pq-v{flex:1 1 auto;min-width:0;color:#334155}"
    ".pq-v a{color:#1a73e8;font-weight:700;text-decoration:none}"
    ".detail-overview,.detail-value,.pt-hello{overflow-wrap:anywhere}"
    ".pq-lead{font-size:14px;line-height:1.75;color:#475569;margin:0 0 6px;word-break:keep-all}"
    ".pq-prose{font-size:14.5px;line-height:1.8;color:#334155;margin:0;word-break:keep-all}"
    ".pq-tip{border-radius:14px;padding:14px 16px;margin:0 0 10px;font-size:14px;line-height:1.65;word-break:keep-all}"
    ".pq-tip b{display:block;font-size:14px;margin-bottom:3px}"
    ".pq-tip.t1{background:#eff6ff;color:#1e3a8a}.pq-tip.t2{background:#fdf2f8;color:#831843}.pq-tip.t3{background:#f0fdf4;color:#14532d}"
    "</style>"
)


def _am_only(p, keys, cid):
    """편의시설 중 keys 만 골라 amenity_summary 문장을 만든다(없으면 빈 문자열)."""
    q = {}
    for k in keys:
        if p.get(k):
            q[k] = p.get(k)
            q[k + "Note"] = p.get(k + "Note")
    return amenity_summary(q, cid) if q else ""


def _am_where(p, keys):
    """'어디에 있는지' 짧은 안내(데이터 글에 적힌 것만). 정해진 말투 표시 글이거나 길면 쓰지 않는다."""
    out = []
    for k in keys:
        n = str(p.get(k + "Note") or "").strip()
        if p.get(k) and n and not _amen_kind(n, False) and len(n) <= 30 and "," not in n and "행사" not in n:
            out.append(n)
    return " ".join("위치 안내: " + x + "." for x in out)


def build_quick(p, title, addr, tel, hours, fee, map_url, cid):
    esc = html_escape
    # ---- 핵심 요약표 ----
    rows = []
    h = re.sub(r"\s+", " ", str(hours or "")).strip()
    if h:
        short = h if len(h) <= 70 else (_ka._cut(h, 70) if _ka else h[:70] + "…")
        more = ' <a href="#pt-s2">전체 보기</a>' if short != h else ""
        rows.append(("⏰ 운영", esc(short) + more))
    ct = str(p.get("costTag") or "").strip()
    fe = re.sub(r"\s+", " ", str(fee or "")).strip()
    if ct == "완전무료":
        rows.append(("💰 요금", "무료 (요금 안내 기준)"))
    elif fe:
        short = fe if len(fe) <= 60 else (_ka._cut(fe, 60) if _ka else fe[:60] + "…")
        more = ' <a href="#pt-s2">전체 보기</a>' if short != fe else ""
        rows.append(("💰 요금", esc(short) + more))
    mt = month_phrase(p)
    if mt:
        rows.append(("🗓️ 추천 달", esc(mt)))
    pk = str(p.get("parking") or "").strip()
    if pk in ("free", "paid"):
        pkn = str(p.get("parkingNote") or "").strip()
        triv = (not pkn) or (_ka is not None and _ka._TRIVIAL_PK.match(pkn))
        txt = ("무료" if pk == "free" else "유료") + ("" if triv else " · " + (_ka._cut(pkn, 50) if _ka else pkn[:50]))
        rows.append(("🅿️ 주차", esc(txt)))
    # [CHG] 2026-12-05: 예전 "부모님 시선 팁" 칸(수유실·유모차·주차)은 아래 '편의시설' 카드·핵심 정보 표와 내용이 겹쳐 없앴다. 대신 이 표에 시설 이름만 한 줄로 보여 준다.
    _fac = [n for k, n in (("nursingRoom", "수유실"), ("diaperTable", "기저귀교환대"), ("highChair", "유아의자"), ("stroller", "유모차 대여"), ("wheelchair", "휠체어 대여")) if _amen_always(p, k)]
    if _fac:
        rows.append(("🍼 아이 시설", esc(" · ".join(_fac))))
    if p.get("walkTrail") is True:
        rows.append(("🥾 산책로", "산책로가 있는 곳이에요"))
    if addr:
        rows.append(("📍 위치", esc(addr)))
    if tel:
        rows.append(("📞 문의", f'<a href="tel:{esc(tel)}">{esc(tel)}</a>'))
    # [CHANGE] 2026-12-17: "⚡ 핵심 정보 한눈에" 카드는 화면에서 뺀다(대표님 요청). 같은 내용(요금·운영시간·주차·편의시설·위치·문의)은
    #   아래 번호 칸과 편의시설 박스에 이미 있다. rows 계산은 그대로 두고 카드만 만들지 않는다(되돌리려면 아래 한 줄을 지우고 위 블록을 되살리면 된다).
    table = ""
    btns = ""
    b = []
    if tel:
        b.append(f'<a class="pq-btn" href="tel:{esc(tel)}">📞 전화하기</a>')
    b.append(f'<a class="pq-btn" href="{esc(map_url)}" target="_blank" rel="noopener">🗺️ 지도에서 보기</a>')
    btns = '  <div class="pq-btns">' + "".join(b) + '</div>\n'

    # ---- "이번 주말에 여기 어떠세요?" 줄글(3~5문장, 데이터에서만) ----
    pt = str(p.get("placeType") or "").strip()
    _pick = _ka._pick if _ka else (lambda v, c, s: v[0])
    ko = {"실내": "실내에서 보낼 곳을", "실외": "야외에서 보낼 곳을", "실내외": "나들이 갈 곳을"}.get(pt, "나들이 갈 곳을")
    topic = esc(title) + _josa(title, "은", "는")
    sents = [_pick((f"아이랑 {ko} 찾고 있다면 {topic} 어떨까요?",
                    f"이번 주말 아이랑 {ko} 고민 중이라면 {topic} 어떠세요?",
                    f"주말에 아이랑 {ko} 찾는다면 {topic} 후보에 올려 보세요."), cid, "q1")]
    # [CHG] 2026-12-07: 요금·휴관 요일·시설·'운영시간 바뀔 수 있어요' 문장은 바로 아래 핵심 표와 2·3번 칸에 있어 줄글에서 뺐다(같은 말 반복 정리).
    if pt == "실내":
        sents.append("실내라서 비나 미세먼지가 있는 날에도 계획을 바꾸지 않아도 돼요.")
    elif pt == "실내외":
        sents.append("실내와 야외를 오가는 곳이라 날씨에 맞는 옷차림을 챙겨 가면 좋아요.")
    elif pt == "실외":
        sents.append("야외라서 날씨가 좋은 날에 맞춰 가는 편이 좋아요.")
    prose = ('  <div class="pq-card"><h2 class="pq-h">🌤️ 이번 주말에 여기 어떠세요?</h2>\n'
             f'    <p class="pq-prose">{" ".join(sents[:2])}</p>\n  </div>\n')

    return QUICK_STYLE + '\n<div class="pq">\n' + btns + prose + table + '</div>\n'

# [ADD] 2026-12-17: 홈페이지 주소 바로잡기 — "www.robopark.org" 처럼 http(s)://가 빠진 주소는 링크가 현재 페이지 기준 상대 경로로 열려 안 넘어가고,
#   "ttps://", "tp://" 같은 오타·"홈페이지 https://..." 앞말·"...새 창 열림" 뒷말·"›" 구분 기호가 섞인 주소도 링크가 깨졌다. 여기서 (href, 보이는 글자)로 정리한다.
_HP_HOST = re.compile(r"^(?:[\w](?:[\w\-]*[\w])?\.)+[A-Za-z]{2,}(?::\d+)?(?:[/?#]|$)")   # 한글 도메인(벗짚놀이터.shop)도 허용


def _clean_homepage(raw):
    s = re.sub(r"\s+", " ", str(raw or "")).strip()
    s = s.replace("새 창 열림", " ").replace("›", "/")
    s = re.sub(r"^\s*홈페이지\s*[:：]?\s*", "", s.strip())
    s = s.strip()
    if not s:
        return None
    s = s.split(" ")[0]
    m = re.match(r"^([A-Za-z]*)://", s)
    if m:
        letters = m.group(1).lower()
        scheme = "https" if letters.endswith("s") else "http"   # https / ttps → https, http / ttp / tp → http
        s = scheme + "://" + s[m.end():]
    else:
        s = "https://" + s.lstrip("/")
    host_part = s.split("://", 1)[1]
    if not _HP_HOST.match(host_part):
        return None
    return s, s


def build_homepage_value(homepage):
    """상세 표 '홈페이지' 칸의 HTML. 주소를 못 알아보면 링크 없이 글자만 보여 준다."""
    hp = str(homepage or "")
    if "<a " in hp.lower():
        # <a href="..."> 문자열은 그대로 두되 http(s)가 없는 href 만 https:// 를 붙인다.
        def _fix(m):
            q, url = m.group(1), m.group(2).strip()
            if re.match(r"^(?:https?:|mailto:|tel:|/|#)", url, re.I):
                return m.group(0)
            r = _clean_homepage(url)
            return f"href={q}{r[0] if r else url}{q}"
        return re.sub(r"href\s*=\s*([\"'])(.*?)\1", _fix, hp, flags=re.I)
    r = _clean_homepage(hp)
    if not r:
        return html_escape(hp.strip()) if hp.strip() else "정보 없음"
    href, txt = r
    return f'<a href="{html_escape(href)}" target="_blank" rel="noopener" class="detail-link">{html_escape(txt)}</a>'



def add_leads(html_out, p, title, addr, tel, homepage, hours):
    """[ADD] 2026-12-01: 목차 아래 기본 칸(기본 정보·요금·운영시간·알아둘 점·위치) 머리에 줄글 한두 문장을 붙인다. 데이터에 있는 사실만 쓴다."""
    esc = html_escape
    topic = esc(title) + _josa(title, "은", "는")
    ct = str(p.get("costTag") or "").strip()
    pt = str(p.get("placeType") or "").strip()
    cd = _ka.closed_days(str(hours or "")) if _ka else []

    # [CHG] 2026-12-07: 1번(주소·문의)·2번(요금·휴관·'바뀔 수 있어요')·3번(실내외) 머리말은 아래 칸의 내용을 그대로 되풀이해서 뺐다.
    #   위치 칸 머리말(지도 버튼 안내)만 남긴다.
    l5 = ["찾아가는 길은 아래 버튼으로 지도 앱에서 바로 열어 보세요."]
    for key, lines in (("5. 위치", l5),):
        if not lines:
            continue
        h = '<h2 class="pt-h2">%s</h2>' % key
        if h in html_out:
            html_out = html_out.replace(h, h + '\n    <p class="pq-lead">' + " ".join(lines) + '</p>', 1)
    return html_out


def finalize_sections(html_out):
    """섹션 번호를 위에서부터 다시 매기고, 목차(<ol>)를 이 페이지에 실제 있는 칸으로 다시 만든다."""
    cnt = [0]

    def _num(m):
        cnt[0] += 1
        return '<h2 class="pt-h2">%d. ' % cnt[0]

    html_out = re.sub(r'<h2 class="pt-h2">\d+\.\s', _num, html_out)
    present = []
    for sid, label in SECTION_TOC_LABELS:
        if sid == "nearby-pick":
            if 'class="np-list"' not in html_out:
                continue
        pos = html_out.find('id="%s"' % sid)
        if pos >= 0:
            present.append((pos, sid, label))
    present.sort()
    if any(sid == "nearby-pick" for _pos, sid, _l in present):
        cnt[0] += 1
        html_out = html_out.replace('<h2 class="np-title">🧸 이곳에서 둘러볼 곳</h2>',
                                    '<h2 class="np-title">%d. 🧸 이곳에서 둘러볼 곳</h2>' % cnt[0], 1)
    # [ADD] 2026-12-08: 축제 칸(nearby-fest)은 목차에 넣지 않는다(축제가 없으면 칸이 안 보이므로). 번호만 마지막으로 이어 붙인다.
    html_out = html_out.replace('data-n="__N__"', 'data-n="%d"' % (cnt[0] + 1))
    ol = "\n".join('      <li><a href="#%s">%s</a></li>' % (sid, label) for _pos, sid, label in present)
    html_out, n = re.subn(r'(<details class="detail-card pt-toc"[^>]*>\s*<summary>[^<]*</summary>\s*<ol>)(.*?)(</ol>)',
                          lambda m: m.group(1) + "\n" + ol + "\n    " + m.group(3), html_out, count=1, flags=re.S)
    return html_out


# [ADD] 2026-11-30: 호호매거진 최신 글 3개를 정적으로 넣는 함수(같은 폴더의 magazine_latest.py). 없으면 None → 예전 자바스크립트 방식 유지.
try:
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parent))
    from magazine_latest import apply as _mag_apply
except Exception:
    _mag_apply = None

NEARBY_BLOCK_RE = re.compile(r'<div id="nearby-pick"[^>]*></div>\s*<script src="/festival/nearby-pick\.js"[^>]*></script>')
NEARBY_STYLE = (
    "#nearby-pick .np-wrap{max-width:640px;margin:0 auto 16px;padding:0 20px;box-sizing:border-box}"
    "#nearby-pick .np-card{background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:20px}"
    "#nearby-pick .np-title{font-size:15px;font-weight:900;color:#1e293b;margin:0 0 4px}"
    "#nearby-pick .np-sub{font-size:12px;color:#94a3b8;line-height:1.5;margin:0 0 14px}"
    "#nearby-pick .np-list{display:flex;flex-direction:column;gap:10px;margin:0;padding:0;list-style:none}"
    "#nearby-pick .np-item{display:block;text-decoration:none;border:1px solid #e2e8f0;border-radius:12px;padding:12px 14px;background:#f8fafc;color:inherit}"
    "#nearby-pick .np-item:hover{border-color:#a5b4fc;background:#eef2ff}"
    "#nearby-pick .np-top{display:flex;align-items:flex-start;justify-content:space-between;gap:10px}"
    "#nearby-pick .np-name{font-size:14px;font-weight:800;color:#111;line-height:1.4;word-break:keep-all}"
    "#nearby-pick .np-dist{flex:0 0 auto;font-size:12px;font-weight:800;color:#4f46e5;white-space:nowrap;padding-top:1px}"
    "#nearby-pick .np-desc{font-size:12.5px;color:#475569;line-height:1.5;margin-top:4px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}"
    "#nearby-pick .np-info{font-size:12px;color:#334155;line-height:1.5;margin-top:4px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}"
    "#nearby-pick .np-k{display:inline-block;font-weight:800;color:#64748b;margin-right:6px}"
    "#nearby-pick .np-tags{display:flex;flex-wrap:wrap;gap:5px;margin-top:8px}"
    "#nearby-pick .np-tag{font-size:11px;font-weight:700;color:#475569;background:#e2e8f0;border-radius:999px;padding:2px 8px}"
    "#nearby-pick .np-tag.free{color:#047857;background:#d1fae5}"
    "#nearby-pick .np-tag.warn{color:#b45309;background:#fef3c7}"
)


def _np_coord(p):
    try:
        la, lo = float(p.get("lat")), float(p.get("lng"))
    except (TypeError, ValueError):
        return None
    if not (abs(la) < 1e9 and abs(lo) < 1e9) or la == 0 or lo == 0 or la != la or lo != lo:
        return None
    return la, lo


def _np_km(a, b):
    import math
    r, rad = 6371.0, math.pi / 180
    dla, dlo = (b[0] - a[0]) * rad, (b[1] - a[1]) * rad
    h = math.sin(dla / 2) ** 2 + math.cos(a[0] * rad) * math.cos(b[0] * rad) * math.sin(dlo / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(h)))


def _np_fmt(km):
    if km < 0.1:
        return "바로 근처"
    if km < 1:
        return f"{int(round(km * 10)) * 100}m"
    return f"{round(km * 10) / 10:.1f}km"


def nearby_picks(places, me):
    """(picks, radius) — picks 는 [(장소, km, 운영시간 아는지)] 거리순. 못 찾으면 ([], 0)."""
    mc = _np_coord(me)
    if not mc:
        return [], 0
    cands = []
    for q in places:
        if not q or q.get("contentid") == me.get("contentid") or not q.get("title") or q.get("title") == me.get("title"):
            continue
        if q.get("hidden"):
            continue
        qc = _np_coord(q)
        if not qc:
            continue
        hrs = str(q.get("hours") or "")
        known = bool(hrs.strip()) and not re.search(r"확인되지\s*않|확인\s*필요", hrs)
        km = _np_km(mc, qc)
        cands.append({"p": q, "km": km, "rank": km + (0 if known else NEARBY_UNKNOWN_PENALTY_KM), "known": known, "key": f"{qc[0]:.4f},{qc[1]:.4f}"})
    cands.sort(key=lambda c: (c["rank"], c["km"]))
    radius = NEARBY_NEAR_KM
    pool = [c for c in cands if c["km"] <= NEARBY_NEAR_KM]
    if len(pool) < NEARBY_MAX:
        radius = NEARBY_FAR_KM
        pool = [c for c in cands if c["km"] <= NEARBY_FAR_KM]
    seen, kept = {}, []
    for c in pool:
        seen[c["key"]] = seen.get(c["key"], 0) + 1
        if seen[c["key"]] <= NEARBY_PER_COORD:
            kept.append(c)
    pool = kept
    picks = pool[:NEARBY_MAX]
    if len(picks) == NEARBY_MAX:
        ind = sum(1 for c in picks if c["p"].get("placeType") == "실내")
        out = sum(1 for c in picks if c["p"].get("placeType") == "실외")
        want = "실외" if ind == NEARBY_MAX else ("실내" if out == NEARBY_MAX else None)
        if want:
            for c in pool[NEARBY_MAX:]:
                if c["p"].get("placeType") == want:
                    picks[NEARBY_MAX - 1] = c
                    break
    picks.sort(key=lambda c: c["km"])
    return picks, radius


NEARBY_INFO_LIMIT = 80   # 요금·운영시간 한 줄의 최대 글자 수(넘으면 자연스러운 끊김 자리에서 줄임)
_NP_CLOSED_RE = re.compile(r"연중\s*무휴|(?:매주\s*)?[월화수목금토일][월화수목금토일·,~\s]*요일\s*(?:정기\s*)?(?:휴관|휴무)")
_NP_CUT_SEPS = (" · ", ", ", "; ", " (", ". ", " / ", " | ")


def _np_short(text, closed_hint=False, limit=NEARBY_INFO_LIMIT):
    """요금·운영시간 문장을 카드에 맞게 줄인다. 줄이다가 잘린 '휴관/휴무' 정보는 뒤에 다시 붙인다(closed_hint=True)."""
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if not t:
        return ""
    if len(t) <= limit:
        return t
    cut = -1
    for sep in _NP_CUT_SEPS:
        i = t.rfind(sep, 20, limit)
        cut = max(cut, i)
    if cut < 0:
        i = t.rfind(" ", 20, limit)
        cut = i if i > 0 else limit
    out = t[:cut].rstrip(" ,;·./|")
    if out.count("(") > out.count(")"):
        out = out[:out.rfind("(")].rstrip(" ,;·./|")
    out += "…"
    if closed_hint:
        m = _NP_CLOSED_RE.search(t)
        if m and m.group(0) not in out:
            out += " · " + re.sub(r"\s+", " ", m.group(0))
    return out


def nearby_html(places, me, cid, extra=""):
    """정적 '이 근처 나들이픽' 블록(<div id="nearby-pick">…</div>). 고를 곳이 없으면 빈 칸(보이지 않음).
    extra: [ADD] 2026-12-24 같은 블록 아래에 이어 붙일 "함께 묶어 보기"(코스·실내 모음 링크) HTML. 없으면 예전과 똑같이 나온다."""
    picks, radius = nearby_picks(places, me)
    if not picks:
        if extra:
            return (f'<div id="nearby-pick" data-id="{html_escape(cid)}"><style>{NEARBY_STYLE}</style>'
                    '<div class="np-wrap">' + extra + '</div></div>')
        return f'<div id="nearby-pick" data-id="{html_escape(cid)}"></div>'
    sub = f'{html_escape(str(me.get("title") or ""))} 가까이에서 아이랑 가볼 만한 곳이에요. 운영시간·휴관일은 바뀔 수 있어 가기 전에 확인해 주세요.'
    if radius > NEARBY_NEAR_KM:
        sub += f" 가까운 곳이 적어서 {radius}km까지 넓혀 찾았어요."
    items = []
    for c in picks:
        q = c["p"]
        tags = []
        if q.get("placeType"):
            tags.append(f'<span class="np-tag">{html_escape(str(q["placeType"]))}</span>')
        cost = q.get("costTag")
        if cost == "완전무료":
            tags.append('<span class="np-tag free">무료</span>')
        elif cost == "유료":
            tags.append('<span class="np-tag">유료</span>')
        elif cost == "유료(일부 무료 조건 있음)":
            tags.append('<span class="np-tag">일부 무료</span>')
        else:
            tags.append('<span class="np-tag warn">요금 확인 필요</span>')
        if not c["known"]:
            tags.append('<span class="np-tag warn">운영시간 확인 필요</span>')
        desc = str(q.get("desc") or "").strip()
        fee_t = _np_short(q.get("fee"))
        hrs_t = _np_short(q.get("hours"), closed_hint=True)
        info = ""
        if fee_t:
            info += '<div class="np-info"><span class="np-k">요금</span>' + html_escape(fee_t) + '</div>'
        if hrs_t:
            info += '<div class="np-info"><span class="np-k">운영</span>' + html_escape(hrs_t) + '</div>'
        items.append(
            '<li><a class="np-item" href="/festival/detail/' + urllib.parse.quote(str(q["contentid"])) + '.html">'
            '<div class="np-top"><div class="np-name">' + html_escape(str(q["title"])) + '</div><div class="np-dist">' + _np_fmt(c["km"]) + '</div></div>'
            + ('<div class="np-desc">' + html_escape(desc) + '</div>' if desc else '')
            + info
            + '<div class="np-tags">' + "".join(tags) + '</div></a></li>'
        )
    return (
        f'<div id="nearby-pick" data-id="{html_escape(cid)}"><style>{NEARBY_STYLE}</style>'
        '<div class="np-wrap"><div class="np-card"><h2 class="np-title">🧸 이곳에서 둘러볼 곳</h2>'
        f'<p class="np-sub">{sub}</p><ul class="np-list">' + "".join(items) + '</ul></div>'
        + (('<div style="height:12px"></div>' + extra) if extra else '') + '</div></div>'
    )


# ────────────────────────────────────────────────────────────────────────
# [ADD] 2026-12-24: "📚 함께 묶어 보기" — 상세페이지에서 같은 지역 코스 글·시·도 실내 모음 페이지로 가는 정적 내부 링크.
#   - 저장소에 이미 있는 blog/kids-course/*.html(지역 코스 글)과 blog/indoor-kids/*.html(시·도 실내 모음)을 읽어서,
#     그 글이 /festival/detail/kids-NNNN.html 로 링크한 장소에만 만든다 → 실제로 그 글에 들어 있는 장소만, 없는 글로는 링크하지 않는다.
#   - 글을 못 읽거나 그 장소가 어느 글에도 없으면 아무것도 넣지 않는다(빈 칸·"정보 확인 중" 없음).
#   - 코스 글 제목·같은 코스의 다른 장소 이름은 장소마다 다르게 나온다(같은 문장 복붙이 되지 않게).
_COURSE_LINK_RE = re.compile(r'/festival/detail/(kids-\d+)\.html')


def _page_title(text):
    m = re.search(r"<title>(.*?)</title>", text, re.S)
    if not m:
        return ""
    t = re.split(r"\s+[-|]\s+", m.group(1).strip())[0].strip()
    return t


def load_course_links(repo_root):
    """{'course': {contentid: (url, title, [같은 글의 contentid…])}, 'indoor': {…}} — 못 읽으면 빈 딕셔너리."""
    out = {"course": {}, "indoor": {}}
    for key, folder in (("course", "kids-course"), ("indoor", "indoor-kids")):
        d = Path(repo_root) / "blog" / folder
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.html")):
            if f.name == "index.html":
                continue
            try:
                text = f.read_text(encoding="utf-8")
            except Exception:
                continue
            title = _page_title(text)
            ids = []
            for k in _COURSE_LINK_RE.findall(text):
                if k not in ids:
                    ids.append(k)
            if not title or len(ids) < 2:
                continue
            url = "/blog/" + folder + "/" + f.name
            for k in ids:
                out[key].setdefault(k, (url, title, ids))
    return out


def course_links_html(links, by_id, me):
    """장소 하나의 '함께 묶어 보기' 카드. 넣을 링크가 없으면 빈 문자열."""
    cid = str(me.get("contentid") or "")
    rows = []
    c = (links or {}).get("course", {}).get(cid)
    if c:
        url, title, ids = c
        others = [str(by_id[k].get("title") or "") for k in ids if k != cid and k in by_id and str(by_id[k].get("title") or "").strip()]
        if others:
            shown = others[:3]
            more = len(others) - len(shown)
            names = ", ".join(html_escape(n) for n in shown) + (f" 외 {more}곳" if more > 0 else "")
            rows.append(
                '<p class="np-sub" style="margin:0 0 10px;color:#475569;font-size:13px;line-height:1.7">'
                f'<a href="{html_escape(url)}" style="color:#4f46e5;font-weight:800;text-decoration:underline">{html_escape(title)}</a> '
                f'글에서 {html_escape(str(me.get("title") or ""))}{_josa(me.get("title") or "", "은", "는")} 같은 지역 코스로 묶여 있어요. 함께 묶인 곳: {names}.</p>'
            )
    r = (links or {}).get("indoor", {}).get(cid)
    if r:
        url, title, ids = r
        n = len([k for k in ids if k != cid])
        if n > 0:
            rows.append(
                '<p class="np-sub" style="margin:0;color:#475569;font-size:13px;line-height:1.7">'
                f'비가 오거나 미세먼지가 심한 날에는 <a href="{html_escape(url)}" style="color:#4f46e5;font-weight:800;text-decoration:underline">{html_escape(title)}</a> '
                f'모음에서 같은 시·도의 다른 실내 장소 {n}곳과 비교해 볼 수 있어요.</p>'
            )
    if not rows:
        return ""
    return '<div class="np-card" id="course-link"><h2 class="np-title">📚 함께 묶어 보기</h2>' + "".join(rows) + '</div>'


# ─────────────────────────────────────────────────────────────────────────────
# [ADD] 2026-12-17: 요금 표 + 이용요금 계산기 (요금·운영시간 칸 "이용요금" 줄 바로 아래)
#   - data/kids_fee_table.json (contentid → 성인·청소년·어린이 금액)에 있는 장소만 만든다. 그 파일에는 각 장소의 "fee" 문장에
#     적힌 금액만 옮겨 두었고, h(문장 지문)가 지금 fee 문장과 다르면(요금 문장이 바뀌면) 표를 만들지 않는다 → 오래된 금액이 남지 않는다.
#   - 표는 이용요금만(1인·2인·3인…), 계산기는 이용요금 + 주차요금 = 합계. 주차요금은 장소 데이터의 주차 정보(parking/parkingNote)를 쓴다.
#   - 계산 동작은 /festival/fee-calc.js 가 한다. 스크립트가 없어도 기본 구성(성인 1+어린이 1)의 합계가 글자로 보인다.
import hashlib as _hashlib

def _won(n):
    return f"{int(n):,}원"

def _fee_fp(fee):
    return _hashlib.sha1((fee or "").encode("utf-8")).hexdigest()[:10]

_PK_FLAT_AMT = re.compile(r"(\d{1,3}(?:,\d{3})+|\d{3,6})\s*원")
_PK_RATE_WORDS = re.compile(r"당|추가|초과|최대|이후|이내|무료|면제|기본|최초\s*\d|\d\s*시간|\d\s*분")

def _parking_info(p):
    """주차 상태 → (mode, amount, note). mode: free / paid-auto(안내 문구에 정액 하나) / paid / unknown"""
    st = (p.get("parking") or "").strip()
    note = re.sub(r"\s+", " ", str(p.get("parkingNote") or "")).strip()
    if st == "free":
        return "free", 0, note
    if st == "paid":
        amts = sorted({int(m.group(1).replace(",", "")) for m in _PK_FLAT_AMT.finditer(note)})
        if len(amts) == 1 and not _PK_RATE_WORDS.search(note):
            return "paid-auto", amts[0], note
        return "paid", 0, note
    return "unknown", 0, ""

def build_fee_block(p, ent, pk_ent=None):
    """요금 표 + 계산기 HTML. ent 가 없거나 요금 문장이 바뀌었으면 빈 문자열.
    ent["r"] (구민·시민 등 거주자 요금)가 있으면 표에 거주자 열을, 계산기에 "일반 / 거주자" 선택을 더한다."""
    fee = (p.get("fee") or "").strip()
    if not ent or not fee or ent.get("h") != _fee_fp(fee):
        return ""
    a, t, c = ent.get("a"), ent.get("t"), ent.get("c")
    if a is None:
        return ""
    la = html_escape(ent.get("la") or "성인")
    lt = html_escape(ent.get("lt") or "청소년")
    lc = html_escape(ent.get("lc") or "어린이")
    note = (ent.get("note") or "").strip()
    # [ADD] 2026-12-17: 거주자(구민·시민·군민) 요금. 값이 없는(None) 대상은 일반 요금과 같다고 본다.
    rr = ent.get("r") or None
    ra = rt = rc = None
    gl = html_escape(ent.get("gl") or "일반")
    rl = ""
    if rr and rr.get("label"):
        rl = html_escape(rr["label"])
        ra = a if rr.get("a") is None else rr["a"]
        rt = (None if t is None else (t if rr.get("t") is None else rr["t"]))
        rc = (None if c is None else (c if rr.get("c") is None else rr["c"]))
    has_r = bool(rl)

    def price_txt(v):
        return "무료" if v == 0 else _won(v)

    def row(k, n, v, rv=None):
        cell = f'<td class="fee-v">{price_txt(v)}</td>' + (f'<td class="fee-v fee-rv">{price_txt(rv)}</td>' if has_r else "")
        return f'<tr><td class="fee-n">{k}</td><td>{n}</td>{cell}</tr>'

    rows = [row("1인", f"{la} 1명", a, ra)]
    if t is not None:
        rows.append(row("1인", f"{lt} 1명", t, rt))
    if c is not None:
        rows.append(row("1인", f"{lc} 1명", c, rc))
    if c is not None:
        _ca = html_escape(ent.get("ca") or "성인")
        _cc = html_escape(ent.get("cc") or "어린이")
        if c == 0 and ent.get("fz"):
            # [ADD] 2026-12-17: 일정 나이 미만은 무료·그 이상은 같은 요금인 곳(예: 36개월 미만 무료·이상 4,000원) — 무료 영유아가 섞인 구성을 보여 준다.
            combos = [("2인", f"{_ca} 1 + {_cc} 1", 1, 1), ("3인", f"{_ca} 2 + {_cc} 1", 2, 1), ("4인", f"{_ca} 3 + {_cc} 1", 3, 1), ("5인", f"{_ca} 3 + {_cc} 2", 3, 2)]
        else:
            combos = [("2인", f"{_ca} 1 + {_cc} 1", 1, 1), ("3인", f"{_ca} 2 + {_cc} 1", 2, 1), ("4인", f"{_ca} 2 + {_cc} 2", 2, 2), ("5인", f"{_ca} 2 + {_cc} 3", 2, 3)]
        for lab, name, na, nc in combos:
            rows.append(row(lab, name, a * na + c * nc, (ra * na + rc * nc) if has_r else None))
    else:
        for n in (2, 3, 4):
            rows.append(row(f"{n}인", f"{html_escape(ent.get('ln') or '성인')} {n}명", a * n, (ra * n) if has_r else None))
    head = '<th>인원</th><th>구성</th>' + (f'<th>{gl}</th><th class="fee-rv">{rl}</th>' if has_r else '<th>이용요금</th>')
    table = (
        '    <div class="fee-box" id="fee-table">\n'
        '      <h3 class="fee-h">💰 인원별 이용요금 한눈에</h3>\n'
        + (f'      <p class="fee-basis">{html_escape(note)}</p>\n' if note else "")
        + f'      <table class="fee-tbl{" fee-tbl2" if has_r else ""}"><thead><tr>{head}</tr></thead><tbody>'
        + "".join(rows) + '</tbody></table>\n'
        '      <p class="fee-foot">위 이용요금 안내의 정가를 곱해 더한 값이에요. 무료·할인 대상(영유아·경로·단체 등)은 반영하지 않았어요. 연령 기준은 위 요금 안내를 확인해 주세요.'
        + ((f' {rl} 요금은 홈페이지·앱 등에서 미리 예매·결제해야 적용돼요.' if (rr or {}).get("kind") == "pre" else f' {rl} 요금은 거주 확인(신분증 등)이 필요할 수 있어요.') if has_r else '')
        + '</p>\n'
        '    </div>\n'
    )

    # 계산기
    mode, pk_amt, pk_note = _parking_info(p)
    da, dc = 1, (1 if (c is not None and not (c == 0 and ent.get("fz"))) else 0)
    admit = a * da + (c or 0) * dc
    park = pk_amt if mode in ("paid-auto",) else 0
    total = admit + park

    def step(key, label, price, rprice):
        unit = "무료" if price == 0 else _won(price)
        init = {"a": da, "t": 0, "c": dc}[key]
        dpr = f' data-pr="{int(rprice)}"' if has_r else ""
        return (
            f'<div class="fee-row" data-k="{key}" data-p="{int(price)}"{dpr}>'
            f'<div class="fee-who"><b>{label}</b><span>1명 <u class="fee-u">{unit}</u></span></div>'
            f'<div class="fee-step"><button type="button" class="fee-b" data-d="-1" aria-label="{label} 1명 줄이기">−</button>'
            f'<output class="fee-cnt" aria-live="polite">{init}</output>'
            f'<button type="button" class="fee-b" data-d="1" aria-label="{label} 1명 늘리기">+</button></div></div>'
        )
    steps = step("a", la, a, ra)
    if t is not None:
        steps += step("t", lt, t, rt)
    if c is not None:
        steps += step("c", lc, c, rc)
    seg = ""
    if has_r:
        seg = (f'<div class="fee-seg" role="group" aria-label="요금 대상 선택"><button type="button" class="fee-sb on" data-m="g">{gl}</button>'
               f'<button type="button" class="fee-sb" data-m="r">{rl}</button></div>\n      ')

    # [ADD] 2026-12-17: 주차 시간별 요금표가 있는 장소는 직접 입력 칸 대신 "주차 시간"을 골라 주차요금이 자동으로 합계에 들어가게 한다(주차 계산기 합침).
    pk_rate = None
    if _pk_valid(p, pk_ent):
        pk_rate = {k: int(pk_ent.get(k) or 0) for k in ("fm", "bm", "bf", "um", "uf", "mx")}
    if pk_rate is not None:
        _dm = 60
        park = _pk_fee(pk_rate, _dm)
        total = admit + park
        hopts = "".join(f'<option value="{h}"' + (" selected" if h == 1 else "") + f'>{h}시간</option>' for h in range(0, 24))
        mopts = "".join(f'<option value="{m}">{m}분</option>' for m in range(0, 60, 5))
        chips = '<button type="button" class="pk-chip" data-m="0">주차 안 해요</button>' + "".join(
            f'<button type="button" class="pk-chip" data-m="{m}">{_pk_dur_label(m)}</button>' for m in (30, 60, 120, 180, 240))
        park_html = (
            '<div class="fee-park fee-parkc"><div class="fee-who"><b>🅿️ 주차요금</b><span>주차 시간을 고르면 요금표대로 자동 계산해 합계에 더해요</span></div>'
            f'<div class="pk-chips">{chips}</div>'
            f'<div class="pk-sel"><label>시간 <select class="pk-h" aria-label="주차 시간(시간)">{hopts}</select></label>'
            f'<label>분 <select class="pk-m" aria-label="주차 시간(분)">{mopts}</select></label></div>'
            '<div class="pk-o-why"></div></div>'
        )
    elif mode == "free":
        park_html = ('<div class="fee-park"><div class="fee-who"><b>🅿️ 주차요금</b><span>' + (html_escape(pk_note) if pk_note else "주차 무료") + '</span></div>'
                     '<div class="fee-pfix">무료</div></div>')
    else:
        if mode == "paid-auto":
            hint = "안내 문구의 금액을 넣어 두었어요. 시간·차종에 따라 달라질 수 있어요" + (f" ({html_escape(pk_note[:60])})" if pk_note else "")
        elif mode == "paid":
            hint = "유료 주차장이에요. " + (f"안내: {html_escape(pk_note[:90])} · " if pk_note else "") + "예상 금액을 직접 입력해 보세요"
        else:
            hint = "주차 요금 정보가 확인되지 않아 0원으로 계산했어요. 아는 금액을 직접 입력해 보세요"
        park_html = (
            '<div class="fee-park"><div class="fee-who"><b>🅿️ 주차요금</b><span>' + hint + '</span></div>'
            f'<label class="fee-pin"><input type="text" inputmode="numeric" class="fee-pk" value="{park}" maxlength="7" aria-label="주차요금(원)"><i>원</i></label></div>'
        )
    calc = (
        f'    <div class="fee-box fee-calc" id="fee-calc" data-park="{"rate" if pk_rate is not None else ("fixed" if mode == "free" else "input")}"'
        + (" data-rate='" + json.dumps(pk_rate, separators=(",", ":")) + "'" if pk_rate is not None else "") + '>\n'
        '      <h3 class="fee-h">🧮 이용요금 계산기</h3>\n'
        '      <p class="fee-basis">' + ('인원과 주차 시간을 고르면 이용요금과 주차요금을 더해 합계를 보여 드려요.' if pk_rate is not None else '인원을 고르면 이용요금과 주차요금을 따로 더해 합계를 보여 드려요.') + '</p>\n'
        f'      {seg}{steps}\n'
        f'      {park_html}\n'
        '      <div class="fee-sum" aria-live="polite">'
        f'<div class="fee-line"><span>이용요금</span><b class="fee-o-admit">{_won(admit) if admit else "무료"}</b></div>'
        f'<div class="fee-line"><span>+ 주차요금</span><b class="fee-o-park">{_won(park) if park else ("무료" if (mode == "free" or pk_rate is not None) else "0원")}</b></div>'
        f'<div class="fee-line fee-total"><span>= 합계</span><b class="fee-o-total">{_won(total) if total else "무료"}</b></div>'
        '</div>\n'
        '      <p class="fee-foot">정가 기준 예상 금액이에요. 실제 요금은 방문 전 공식 안내에서 확인해 주세요.</p>\n'
        '    </div>\n'
    )
    return table + calc


# [ADD] 2026-12-17: "🎈 어떤 체험이 있나요?" 표 (무료 체험형 시설 등)
#   - data/kids_experience_table.json 에 있는 장소만 만든다. 그 파일은 각 장소의 소개 글(overview)·한 줄 설명(desc)에 적힌 내용만 옮겼고,
#     h(소개 글 지문)가 지금 글과 다르면 표를 만들지 않는다(글이 바뀌었는데 예전 표가 남는 일을 막는다).
#   - rows: [체험·공간, 어떤 활동인지, 대상·예약·참고]. 비어 있는 칸은 "–". 세 번째 칸이 전부 비어 있으면 그 열을 빼고 2열로 그린다.
def _exp_fp(p):
    return _hashlib.sha1((((p.get("overview") or "") + "|" + (p.get("desc") or "")).encode("utf-8"))).hexdigest()[:10]


def build_exp_block(p, ent):
    if not ent or ent.get("h") != _exp_fp(p):
        return ""
    rows = [r for r in (ent.get("rows") or []) if r and str(r[0]).strip()]
    if len(rows) < 2:
        return ""
    has3 = any(len(r) > 2 and str(r[2]).strip() for r in rows)
    has2 = any(len(r) > 1 and str(r[1]).strip() for r in rows)
    dash = '<span class="ex-dash">–</span>'
    body = ""
    for r in rows:
        nm = html_escape(str(r[0]).strip())
        wh = html_escape(str(r[1]).strip()) if len(r) > 1 and str(r[1]).strip() else ""
        who = html_escape(str(r[2]).strip()) if len(r) > 2 and str(r[2]).strip() else ""
        cells = f'<td class="ex-n" data-l="체험">{nm}</td>'
        if has2:
            cells += f'<td class="ex-w{"" if wh else " ex-e"}" data-l="활동">{wh or dash}</td>'
        if has3:
            cells += f'<td class="ex-x{"" if who else " ex-e"}" data-l="대상·예약">{who or dash}</td>'
        body += f"<tr>{cells}</tr>"
    head = "<th>체험·공간</th>" + ("<th>어떤 활동이에요?</th>" if has2 else "") + ("<th>대상·예약·참고</th>" if has3 else "")
    note = (ent.get("note") or "").strip()
    return (
        '    <div class="fee-box ex-box" id="exp-table">\n'
        '      <h3 class="fee-h">🎈 어떤 체험이 있나요?</h3>\n'
        '      <p class="fee-basis">소개 글에 적힌 내용을 표로 정리했어요.</p>\n'
        f'      <table class="fee-tbl ex-tbl"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>\n'
        + (f'      <p class="ex-note">💡 {html_escape(note)}</p>\n' if note else "")
        + '      <p class="fee-foot">소개 글에 적힌 내용만 옮겼어요. 운영 시간·예약·대상은 바뀔 수 있어 방문 전 확인해 주세요.</p>\n'
        '    </div>\n'
    )


# [ADD] 2026-12-17: 주차 시간별 요금표 + 주차요금 계산기 (이용요금이 무료이고 주차가 유료인 장소 등, 요금 표·계산기가 없는 장소의 "이용요금" 줄 아래)
#   - data/kids_parking_table.json 에 있는 장소만 만든다. 그 파일은 각 장소 parkingNote 에 적힌 요금 규칙(기본 시간·단위 시간·1일 최대 등)만 옮겼고,
#     h(parkingNote 지문)가 지금 문장과 다르면 표를 만들지 않는다.
#   - 요금 규칙: 최초 fm분 이내 0원 → 기본 bm분까지 bf원 → 이후 um분마다 uf원(올림) → 1일 최대 mx원을 넘지 않음. (festival/parking-calc.js 도 같은 식)
import math as _math

def _pk_fee(r, t):
    """주차 t분의 요금. r: fm/bm/bf/um/uf/mx"""
    if t <= 0:
        return 0
    if r.get("fm") and t <= r["fm"]:
        return 0
    f = r.get("bf", 0)
    if r.get("um") and t > r.get("bm", 0):
        f += _math.ceil((t - r.get("bm", 0)) / r["um"]) * r.get("uf", 0)
    if r.get("mx"):
        f = min(f, r["mx"])
    return f

def _pk_rule_text(r):
    parts = []
    flat = (r.get("bm", 0) >= 1440 and not r.get("um"))
    if r.get("fm"):
        parts.append(f"최초 {r['fm']}분 이내 무료")
    if flat:
        parts.append(f"1회(1일) {_won(r['bf'])}")
    else:
        if r.get("bm"):
            parts.append(f"최초 {r['bm']}분 " + (_won(r["bf"]) if r.get("bf") else "무료"))
        if r.get("um"):
            parts.append(f"이후 {r['um']}분당 {_won(r['uf'])}")
        if r.get("mx"):
            parts.append(f"1일 최대 {_won(r['mx'])}")
    return " · ".join(parts)

def _pk_dur_label(m):
    h, mm = divmod(m, 60)
    return (f"{h}시간" if h else "") + (f" {mm}분" if mm and h else (f"{mm}분" if mm else ""))

def _pk_valid(p, ent):
    """주차 요금표 데이터가 이 장소의 지금 parkingNote 와 맞는지(맞아야 표·계산에 쓴다)."""
    note = re.sub(r"\s+", " ", str(p.get("parkingNote") or "")).strip()
    return bool(ent and p.get("parking") == "paid" and note and ent.get("h") == _fee_fp(note))


def build_parking_block(p, ent, calc=True):
    # [CHANGE] 2026-12-17: calc=False 면 시간별 요금표만 만든다(이용요금 계산기가 있는 장소는 그 계산기 안에 주차 시간 선택을 합쳤다).
    note = re.sub(r"\s+", " ", str(p.get("parkingNote") or "")).strip()
    if not _pk_valid(p, ent):
        return ""
    r = {k: int(ent.get(k) or 0) for k in ("fm", "bm", "bf", "um", "uf", "mx")}
    flat = (r["bm"] >= 1440 and not r["um"])
    basis = _pk_rule_text(r)
    extra = (ent.get("note") or "").strip()
    # 표
    rows = []
    if flat:
        if r["fm"]:
            rows.append((f"{r['fm']}분 이내", "무료", False))
        rows.append(("입차 1회(하루)", _won(r["bf"]), False))
    else:
        capped = False
        for m in (30, 60, 90, 120, 180, 240, 360, 480):
            f = _pk_fee(r, m)
            is_cap = bool(r["mx"] and f >= r["mx"])
            rows.append((_pk_dur_label(m), (_won(f) if f else "무료"), is_cap))
            if is_cap:
                capped = True
                break
        if r["mx"] and not capped:
            rows.append(("하루 최대", _won(r["mx"]), True))
    body = "".join(
        f'<tr><td>{lab}</td><td class="fee-v">{v}' + (' <em class="pk-cap">최대 요금</em>' if cap else "") + '</td></tr>'
        for lab, v, cap in rows
    )
    table = (
        '    <div class="fee-box" id="pk-table">\n'
        '      <h3 class="fee-h">🅿️ 주차 시간별 요금표</h3>\n'
        f'      <p class="fee-basis">{html_escape(basis)}' + (f" · {html_escape(extra)}" if extra else "") + '</p>\n'
        '      <table class="fee-tbl"><thead><tr><th>주차 시간</th><th>주차요금</th></tr></thead><tbody>' + body + '</tbody></table>\n'
        + (f'      <p class="fee-foot">{html_escape(ent["src"])} 기준으로 계산한 값이에요. 요금은 바뀔 수 있어 방문 전 확인해 주세요.</p>\n' if ent.get("src") else
           f'      <p class="fee-foot">주차장 안내 문구({html_escape(note[:70])}{"…" if len(note) > 70 else ""})를 계산한 값이에요. 요금은 바뀔 수 있어 방문 전 확인해 주세요.</p>\n')
        + '    </div>\n'
    )
    if not calc:
        return table
    # 계산기 (기본 1시간)
    dflt = 60
    f0 = _pk_fee(r, dflt)
    rate = json.dumps({k: r[k] for k in ("fm", "bm", "bf", "um", "uf", "mx")}, separators=(",", ":"))
    hopts = "".join(f'<option value="{h}"' + (" selected" if h == 1 else "") + f'>{h}시간</option>' for h in range(0, 24))
    mopts = "".join(f'<option value="{m}">{m}분</option>' for m in range(0, 60, 5))
    chips = "".join(f'<button type="button" class="pk-chip" data-m="{m}">{_pk_dur_label(m)}</button>' for m in (30, 60, 120, 180, 240))
    calc = (
        f'    <div class="fee-box fee-calc" id="pk-calc" data-rate=\'{rate}\'>\n'
        '      <h3 class="fee-h">🧮 주차요금 계산기</h3>\n'
        '      <p class="fee-basis">주차할 시간을 고르면 기본 시간과 추가 요금, 1일 최대 요금까지 반영해 계산해요.</p>\n'
        f'      <div class="pk-chips">{chips}</div>\n'
        f'      <div class="pk-sel"><label>시간 <select class="pk-h" aria-label="주차 시간(시간)">{hopts}</select></label>'
        f'<label>분 <select class="pk-m" aria-label="주차 시간(분)">{mopts}</select></label></div>\n'
        '      <div class="fee-sum" aria-live="polite">'
        f'<div class="fee-line"><span class="pk-o-time">주차 {_pk_dur_label(dflt)}</span><b class="fee-o-total pk-o-fee">{_won(f0) if f0 else "무료"}</b></div>'
        '<div class="pk-o-why"></div></div>\n'
        '      <p class="fee-foot">추가 요금은 안내 문구의 단위 시간마다 올림해서 계산해요. 실제 요금은 현장 정산 기준이에요.</p>\n'
        '    </div>\n'
    )
    return table + calc

# [ADD] 2026-12-17: 시간제 이용요금 표 + 계산기 (키즈카페처럼 "1시간 8,000원, 초과 10분당 1,200원" 식으로 시간에 따라 요금이 달라지는 곳)
#   - data/kids_time_fee_table.json 에 있는 장소만 만든다. 각 장소 fee 문장에 적힌 금액만 옮겼고, h(fee 문장 지문)가 지금 문장과 다르면 만들지 않는다.
#   - sets: 평일/주말처럼 구분이 있으면 여러 개, t: 이용 시간별 어린이 1명 금액, ext: 시간을 넘길 때 um분마다 uf원, g: 보호자 1명, x: 추가 구매
#   - 계산 동작은 /festival/time-fee-calc.js 가 한다(같은 식). 스크립트가 없어도 기본 구성(어린이 1 + 보호자 1, 가장 짧은 시간)의 합계가 글자로 보인다.
def _tf_dur(m):
    h, mm = divmod(int(m), 60)
    return ((f"{h}시간" if h else "") + ((" " if h else "") + f"{mm}분" if mm else "")) or "0분"


def _tf_tier_label(tr):
    return tr.get("l") or _tf_dur(tr["m"])


def build_time_fee_block(p, ent):
    fee = (p.get("fee") or "").strip()
    if not ent or not fee or ent.get("h") != _fee_fp(fee):
        return ""
    sets = [s for s in (ent.get("sets") or []) if s.get("t")]
    if not sets:
        return ""
    kl = html_escape(ent.get("kl") or "어린이")
    g = ent.get("g") or None
    gl = html_escape(g["l"]) if g else ""
    gp = int(g["p"]) if g else 0
    xs = ent.get("x") or []
    note = (ent.get("note") or "").strip()
    multi = len(sets) > 1
    # 표
    head = '<th>이용 시간</th>' + f'<th>{kl} 1명</th>' + (f'<th>{kl} 1 + 보호자 1</th>' if g else "")
    body = ""
    for s in sets:
        for tr in s["t"]:
            lab = html_escape(((s.get("l") + " · ") if (multi and s.get("l")) else "") + _tf_tier_label(tr))
            row = f'<td class="fee-n tf-n">{lab}</td><td class="fee-v">{_won(tr["p"])}</td>'
            if g:
                row += f'<td class="fee-v">{_won(tr["p"] + gp)}</td>'
            body += f"<tr>{row}</tr>"
    foot = []
    exts = [s.get("ext") for s in sets if s.get("ext")]
    if exts:
        e0 = exts[0]
        nxs = any(tr.get("nx") for s in sets for tr in s["t"])
        foot.append(f"시간을 넘기면 {int(e0['um'])}분마다 {_won(e0['uf'])}이 더해져요" + (" (종일권 제외)" if nxs else "") + ".")
    if g:
        foot.append(f"보호자는 1명당 {_won(gp)}({gl})이에요.")
    elif ent.get("gn"):
        foot.append(html_escape(ent["gn"]))
    for x in xs:
        foot.append(f"추가로 {html_escape(x['l'])} {_won(x['p'])}을 살 수 있어요.")
    table = (
        '    <div class="fee-box" id="tfee-table">\n'
        '      <h3 class="fee-h">⏱️ 시간별 이용요금 한눈에</h3>\n'
        + (f'      <p class="fee-basis">{html_escape(note)}</p>\n' if note else "")
        + f'      <table class="fee-tbl"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>\n'
        + (f'      <p class="ex-note">💡 {" ".join(foot)}</p>\n' if foot else "")
        + '      <p class="fee-foot">안내된 정가를 계산한 값이에요. 할인·무료 대상은 반영하지 않았어요. 요금은 바뀔 수 있어 방문 전 확인해 주세요.</p>\n'
        '    </div>\n'
    )
    # 계산기 (기본: 첫 구분·가장 짧은 시간, 어린이 1 + 보호자 1)
    s0 = sets[0]
    t0 = s0["t"][0]
    kid0 = t0["p"]
    park_g = 1 if g else 0
    total0 = kid0 + gp * park_g
    data = {"s": [{"l": s.get("l") or "", "t": [{"m": int(tr["m"]), "p": int(tr["p"]), "l": tr.get("l") or "", "nx": 1 if tr.get("nx") else 0} for tr in s["t"]],
                   "e": ({"um": int(s["ext"]["um"]), "uf": int(s["ext"]["uf"])} if s.get("ext") else None)} for s in sets],
            "g": gp if g else 0, "x": [int(x["p"]) for x in xs]}
    dj = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    seg = ""
    if multi:
        seg = ('<div class="fee-seg" role="group" aria-label="요일 구분 선택">' + "".join(
            f'<button type="button" class="fee-sb tf-set{" on" if i == 0 else ""}" data-i="{i}">{html_escape(s.get("l") or "기본")}</button>' for i, s in enumerate(sets)) + '</div>\n      ')
    chips = "".join(f'<button type="button" class="pk-chip tf-tier{" on" if i == 0 else ""}" data-i="{i}">{html_escape(_tf_tier_label(tr))} · {_won(tr["p"])}</button>' for i, tr in enumerate(s0["t"]))

    def stepper(cls, label, sub, init):
        return (f'<div class="fee-row {cls}"><div class="fee-who"><b>{label}</b><span>{sub}</span></div>'
                f'<div class="fee-step"><button type="button" class="fee-b" data-d="-1" aria-label="{label} 줄이기">−</button>'
                f'<output class="fee-cnt" aria-live="polite">{init}</output>'
                f'<button type="button" class="fee-b" data-d="1" aria-label="{label} 늘리기">+</button></div></div>')
    rows = stepper("tf-kid", f"{kl}", "1명 요금은 위에서 고른 시간 기준이에요", 1)
    if any(s.get("ext") for s in sets):
        e0 = exts[0]
        rows += (f'<div class="fee-row tf-extrow"><div class="fee-who"><b>⏱️ 시간 초과</b><span class="tf-extsub">초과 {int(e0["um"])}분마다 {_won(e0["uf"])} (1명 기준)</span></div>'
                 '<div class="fee-step"><button type="button" class="fee-b" data-d="-1" aria-label="초과 시간 줄이기">−</button>'
                 '<output class="fee-cnt" aria-live="polite">0</output>'
                 '<button type="button" class="fee-b" data-d="1" aria-label="초과 시간 늘리기">+</button></div></div>')
    if g:
        rows += stepper("tf-g", f"{gl}", f"1명 {_won(gp)}", park_g)
    for i, x in enumerate(xs):
        rows += stepper(f"tf-x tf-x{i}", html_escape(x["l"]), f"{_won(x['p'])}", 0)
    ext_line = ""
    sumhtml = (
        '<div class="fee-line"><span class="tf-l-kid">' + kl + '</span><b class="tf-o-kid">' + _won(kid0) + '</b></div>'
        + ('<div class="fee-line"><span>+ ' + gl + '</span><b class="tf-o-g">' + _won(gp * park_g) + '</b></div>' if g else "")
        + ('<div class="fee-line"><span>+ 추가 구매</span><b class="tf-o-x">0원</b></div>' if xs else "")
        + f'<div class="fee-line fee-total"><span>= 합계</span><b class="tf-o-total">{_won(total0)}</b></div>'
    )
    calc = (
        f"    <div class=\"fee-box fee-calc\" id=\"tfee-calc\" data-tf='{html_escape(dj)}'>\n"
        '      <h3 class="fee-h">🧮 이용요금 계산기</h3>\n'
        '      <p class="fee-basis">이용 시간과 인원을 고르면 합계를 보여 드려요.</p>\n'
        f'      {seg}<div class="pk-chips tf-chips">{chips}</div>\n'
        f'      {rows}\n'
        f'      <div class="fee-sum" aria-live="polite">{sumhtml}</div>\n'
        '      <p class="fee-foot">정가 기준 예상 금액이에요. 실제 요금은 방문 전 공식 안내에서 확인해 주세요.</p>\n'
        '    </div>\n'
    )
    return table + calc


# [ADD] 2026-12-17: 운영 달력 — "📅 운영 달력"(오늘부터 7일씩, 운영/휴무 표시) 블록
#   - data/kids_hours_table.json 에 있는 장소만 만든다. 각 장소 hours 문장에 적힌 요일별 시간·휴관 규칙만 옮겼고,
#     h(hours 문장 지문)가 지금 문장과 다르면 만들지 않는다. 달력 그리기는 /festival/hours-week.js 가 한다(공휴일 표 포함).
#   - 스크립트가 없어도 "규칙 요약"과(계절별 시간이 없는 장소는) 요일별 표가 보인다.
_HW_KEYS = ("w", "ss", "d", "sc", "nx", "hc", "ex", "ho", "hh", "nth", "only")


def build_hours_block(p, ent):
    hours = (p.get("hours") or "").strip()
    if not ent or not hours or ent.get("h") != _fee_fp(hours) or not ent.get("w"):
        return ""
    data = {k: ent[k] for k in _HW_KEYS if k in ent and ent[k] not in (None, "", [], 0)}
    dj = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    names = "월화수목금토일"
    static = ""
    if not ent.get("ss"):
        cells = ""
        for i, hrs in enumerate(ent["w"]):
            if hrs:
                a, b = hrs.split("-")
                cells += f'<div class="wk-c o"><span class="dw">{names[i]}</span><span class="st">운영</span><span class="tm">{a}<br>{b}</span></div>'
            else:
                cells += f'<div class="wk-c c"><span class="dw">{names[i]}</span><span class="st">휴무</span></div>'
        static = cells
    note = (ent.get("n") or "").strip()
    return (
        f"    <div class=\"fee-box wk-box\" id=\"wk-cal\" data-wk='{html_escape(dj)}'>\n"
        '      <h3 class="fee-h">📅 운영 달력</h3>\n'
        '      <p class="wk-today" aria-live="polite"></p>\n'
        '      <div class="wk-nav"><button type="button" class="wk-prev" disabled aria-label="이전 주">◀</button><span class="wk-range">이번 주</span><button type="button" class="wk-next" aria-label="다음 주">▶</button></div>\n'
        f'      <div class="wk-grid">{static}</div>\n'
        f'      <p class="ex-note">📌 {html_escape(ent.get("sm") or "")}' + (f"<br>{html_escape(note)}" if note else "") + '</p>\n'
        '      <p class="fee-foot">정기 휴무 기준이에요. 임시 휴무·행사 일정은 반영되지 않아 방문 전 공식 안내를 꼭 확인해 주세요.</p>\n'
        '    </div>\n'
    )



# [ADD] 2026-12-18: 방문 전 체크리스트용 — 운영시간·요금 문구에서 휴관·입장마감·예약 문구를 원문 그대로 뽑는다(없으면 빈 문자열).
def _vc_clauses(text):
    """쉼표·마침표·세미콜론(괄호 밖)으로 나눈 조각 목록. 괄호 안은 쪼개지 않는다."""
    out, buf, depth = [], [], 0
    for ch in str(text or ""):
        if ch in "(（":
            depth += 1
        elif ch in ")）":
            depth = max(0, depth - 1)
        if depth == 0 and ch in ",.;，。":
            out.append("".join(buf)); buf = []
        else:
            buf.append(ch)
    out.append("".join(buf))
    return [c.strip() for c in out if c.strip()]


def _vc_strip_source(clause):
    """'(한국관광공사 구석구석 2026-10 기준, 방문 전 확인)' 같은 출처·안내 괄호는 지운다."""
    c = re.sub(r"\([^)]*(?:기준|방문 전|확인|출처)[^)]*\)", "", clause)
    return re.sub(r"\s{2,}", " ", c).strip(" ,.-")


def _vc_closed_text(hours):
    """운영시간 문구에서 휴관·연중무휴·상시 개방을 말하는 조각만 원문 그대로 뽑는다.
    휴관 표기가 괄호 안에만 있으면(예: '월~토 10:00~17:00 (일요일 휴관)') 괄호 안에서 뽑는다."""
    KEY = r"휴관|휴무|연중무휴|상시 개방"
    got = []

    def add(c):
        c = _vc_strip_source(c)
        if c and c not in got and len(c) <= 90 and "확인 필요" not in c and re.search(KEY, c) and not re.search(r"(?:되며|하며|이며|이고|하고|며|고|서)$", c):
            got.append(c)

    for c in _vc_clauses(hours):
        if not re.search(KEY, c):
            continue
        outside = re.sub(r"[(（][^)）]*[)）]", "", c)
        if re.search(KEY, outside):
            add(c)
        else:
            for g in re.findall(r"[(（]([^)）]*)[)）]", c):
                for sub in _vc_clauses(g):
                    add(sub)
    text = ", ".join(got[:2])
    return text if len(text) <= 120 else ""


def _vc_last_entry_text(hours):
    got = []
    for m in re.finditer(r"입장\s?마감[^,)]{0,16}|입장\s?\d{1,2}:\d{2}\s?까지|(?:발권|입장)은\s?\d{1,2}:\d{2}\s?까지", str(hours or "")):
        t = m.group(0).strip(" ,.;(")
        if t and t not in got:
            got.append(t)
    return " / ".join(got[:2])


# [ADD] 2026-12-18: 대표 장소에 공식·관광공사 자료로 확인한 연령/머무는 시간/유모차·편의/예약 요령을 kids_notes.json 새 필드로 넣는다.
#   새 필드(ages, stay, facility, book, src, verified)는 "우리 가족 체크" 카드에만 쓰고, 출처 문구 판정(_own_note/_tour_note)에는 넣지 않는다.
_VC_NEW_KEYS = ("ages", "stay", "facility", "book", "src", "verified")


def _note_vals(n):
    return [v for k, v in (n or {}).items() if k not in _VC_NEW_KEYS]


def _vc_verified_line(n):
    """연령·시간·편의·예약 새 필드가 있을 때만 '확인 시점·출처' 한 줄을 만든다."""
    if not any(str((n or {}).get(k) or "").strip() for k in ("ages", "stay", "facility", "book")):
        return ""
    ver = str((n or {}).get("verified") or "").strip()
    m = re.match(r"^(\d{4})-(\d{2})", ver)
    when = f"{m.group(1)}년 {int(m.group(2))}월" if m else ""
    src = str((n or {}).get("src") or "").strip()
    bits = []
    if when:
        bits.append(f"{when}에 확인")
    if src:
        bits.append(f"출처: {html_escape(src)}")
    if not bits:
        return ""
    return '      <p class="pt-mynote-sub">' + " · ".join(bits) + ". 운영 정보는 바뀔 수 있으니 방문 전 한 번 더 확인해 주세요.</p>\n"


def main():
    data_path = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT / "data" / "kids_places.json"
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else REPO_ROOT / "festival" / "detail"
    template_path = Path(sys.argv[3]) if len(sys.argv) > 3 else REPO_ROOT / "templates" / "kids_detail_template.html"

    with open(data_path, "r", encoding="utf-8") as f:
        places = json.load(f)
    # [ADD] 2026-12-24: 상세페이지 "함께 묶어 보기"(코스 글·실내 모음 링크)용 — 저장소의 blog/kids-course·blog/indoor-kids 를 읽는다.
    try:
        _course_links = load_course_links(REPO_ROOT)
    except Exception:
        _course_links = {"course": {}, "indoor": {}}
    _by_id = {str(_q.get("contentid")): _q for _q in places}
    _cl_n = 0
    _coord_count = {}   # [ADD] 2026-12-08: 같은 좌표에 몇 곳이 있는지(3곳 이상이면 지도 핀을 넣지 않는다)
    for _q in places:
        _k = (str(_q.get("lat")), str(_q.get("lng")))
        _coord_count[_k] = _coord_count.get(_k, 0) + 1

    with open(template_path, "r", encoding="utf-8") as f:
        template = f.read()

    # [ADD] 2026-11-26: 운영자가 직접 정리한 "추천 대상 / 주의할 점 / 가족 비용" (data/kids_notes.json, contentid → 필드).
    # 장소 데이터(요금·운영시간·소개)에서 확인되는 사실만 적는다. 파일이나 해당 장소 항목이 없으면 카드를 넣지 않는다.
    notes_path = data_path.parent / "kids_notes.json"
    notes = {}
    if notes_path.exists():
        with open(notes_path, "r", encoding="utf-8") as f:
            notes = json.load(f)

    # [ADD] 2026-12-18: 공식 자료가 없는 상업시설(키즈카페·체험농장 등)은 data/kids_noindex.json(contentid 목록)에 넣어
    #   색인에서 뺀다. 파일이 없거나 읽지 못하면 아무것도 바뀌지 않는다. 가족 체크 글(kids_notes.json)이 생기면 자동으로 풀린다.
    #   (같은 목록이 scripts/fetch_data.py 의 사이트맵 등록에도 쓰인다)
    noindex_ids = set()
    _ni_path = data_path.parent / "kids_noindex.json"
    if _ni_path.exists():
        try:
            with open(_ni_path, "r", encoding="utf-8") as f:
                _ni = json.load(f)
            if isinstance(_ni, list):
                noindex_ids = set(str(x) for x in _ni)
        except (OSError, ValueError):
            noindex_ids = set()

    # [ADD] 2026-12-17: 요금 표·계산기용 데이터(data/kids_fee_table.json). 없으면 표·계산기를 넣지 않는다.
    fee_tbl_path = data_path.parent / "kids_fee_table.json"
    fee_tbl = {}
    if fee_tbl_path.exists():
        try:
            with open(fee_tbl_path, "r", encoding="utf-8") as f:
                fee_tbl = (json.load(f) or {}).get("items", {}) or {}
        except Exception as _e:   # 파일이 깨져 있어도 페이지 생성은 계속한다
            print(f"[경고] kids_fee_table.json 을 읽지 못해 요금 표를 건너뜁니다: {_e}")
            fee_tbl = {}

    # [ADD] 2026-12-17: 시간제 이용요금 표·계산기 데이터(data/kids_time_fee_table.json). 없으면 넣지 않는다.
    tf_tbl_path = data_path.parent / "kids_time_fee_table.json"
    tf_tbl = {}
    if tf_tbl_path.exists():
        try:
            with open(tf_tbl_path, "r", encoding="utf-8") as f:
                tf_tbl = (json.load(f) or {}).get("items", {}) or {}
        except Exception as _e:
            print(f"[경고] kids_time_fee_table.json 을 읽지 못해 시간제 표를 건너뜁니다: {_e}")
            tf_tbl = {}

    # [ADD] 2026-12-17: 운영 달력 데이터(data/kids_hours_table.json). 없으면 넣지 않는다.
    hw_tbl_path = data_path.parent / "kids_hours_table.json"
    hw_tbl = {}
    if hw_tbl_path.exists():
        try:
            with open(hw_tbl_path, "r", encoding="utf-8") as f:
                hw_tbl = (json.load(f) or {}).get("items", {}) or {}
        except Exception as _e:
            print(f"[경고] kids_hours_table.json 을 읽지 못해 운영 달력을 건너뜁니다: {_e}")
            hw_tbl = {}

    # [ADD] 2026-12-17: "어떤 체험이 있나요?" 표 데이터(data/kids_experience_table.json). 없으면 넣지 않는다.
    exp_tbl_path = data_path.parent / "kids_experience_table.json"
    exp_tbl = {}
    if exp_tbl_path.exists():
        try:
            with open(exp_tbl_path, "r", encoding="utf-8") as f:
                exp_tbl = (json.load(f) or {}).get("items", {}) or {}
        except Exception as _e:
            print(f"[경고] kids_experience_table.json 을 읽지 못해 체험 표를 건너뜁니다: {_e}")
            exp_tbl = {}

    # [ADD] 2026-12-17: 주차 요금표·계산기용 데이터(data/kids_parking_table.json). 없으면 넣지 않는다.
    pk_tbl_path = data_path.parent / "kids_parking_table.json"
    pk_tbl = {}
    if pk_tbl_path.exists():
        try:
            with open(pk_tbl_path, "r", encoding="utf-8") as f:
                pk_tbl = (json.load(f) or {}).get("items", {}) or {}
        except Exception as _e:
            print(f"[경고] kids_parking_table.json 을 읽지 못해 주차 요금표를 건너뜁니다: {_e}")
            pk_tbl = {}

    out_dir.mkdir(parents=True, exist_ok=True)

    written = 0
    np_done = 0
    mg_done = 0
    mg_miss = 0
    np_miss = 0
    skipped = []
    for p in places:
        cid = p.get("contentid")
        title = p.get("title", "")
        addr = p.get("addr", "")
        desc = p.get("desc", "")
        tel = p.get("tel")
        fee = p.get("fee")
        hours = p.get("hours")
        homepage = p.get("homepage")
        overview = p.get("overview")
        image = p.get("image")
        lat = p.get("lat")
        lng = p.get("lng")

        if not cid or not title:
            skipped.append(p)
            continue

        canonical_url = f"https://hohoplaylab.com/festival/detail/{cid}.html"

        # [ADD] 2026-10-09: "← 나들이 지도로 돌아가기" 링크가 그냥 "/festival/"로만 가면
        # 지도가 항상 전국 기본 화면으로 리셋되는 문제가 있었다(예: 인천 장소를 보다가
        # 돌아가도 인천이 아니라 전국 지도가 뜸). 이 장소의 좌표(와 contentid)를 쿼리
        # 파라미터로 같이 실어 보내서, festival/index.html이 돌아왔을 때 그 위치로 바로
        # 이동하도록 한다(festival/index.html 쪽에도 이 파라미터를 읽는 코드가 있어야
        # 동작함 — 2026-10-09에 같이 추가함).
        back_params = [("id", cid)]
        if lat is not None and lng is not None:
            back_params.append(("lat", lat))
            back_params.append(("lng", lng))
        back_url = "/festival/?" + urllib.parse.urlencode(back_params)

        map_url = (
            "https://map.kakao.com/link/map/"
            + urllib.parse.quote(title)
            + f",{lat},{lng}"
            if lat is not None and lng is not None
            else "https://map.kakao.com/link/search/" + urllib.parse.quote(f"{addr} {title}")
        )
        map_link = (
            f'<a href="{map_url}" target="_blank" rel="noopener" class="detail-link">지도에서 보기 →</a>'
        )

        tel_value = html_escape(tel) if tel else "정보 없음"
        if tel:
            tel_value = f'<a href="tel:{html_escape(tel)}" class="detail-link">{html_escape(tel)}</a>'

        if homepage:
            # TourAPI 쪽(eventhomepage)은 <a href="...">...</a> HTML 문자열을 그대로 내려주는 경우가 많아 그 모양은 그대로 두고,
            # 순수 URL 문자열이면 주소를 바로잡은 뒤 링크로 감싼다(build_homepage_value).
            homepage_value = build_homepage_value(homepage)
        else:
            homepage_value = "정보 없음"

        # [ADD] 2026-11-02: 정보 확인일 — 장소 데이터에 checkedAt("YYYY-MM")이 있을 때만 "정보 확인" 줄을 보여준다.
        # 요금·운영시간은 자주 바뀌므로 "언제 기준인지"를 밝혀 두기 위한 것. 값이 없으면(아직 출처 날짜를
        # 확인하지 않은 장소) 줄 자체를 넣지 않는다 — 확인하지 않은 날짜를 적지 않는다.
        checked_row = ""
        _m = re.match(r"^(\d{4})-(\d{2})$", str(p.get("checkedAt") or "").strip())
        if _m:
            checked_row = (
                '    <div class="detail-row"><div class="detail-label">정보 확인</div><div class="detail-value">'
                f'{int(_m.group(1))}년 {int(_m.group(2))}월 기준 · 요금·운영시간은 바뀔 수 있어 방문 전 공식 안내를 확인해 주세요'
                '</div></div>\n'
            )

        # [CHG] 2026-12-19: 출처 문구를 "직접 조사해 작성"으로 분명히 함(사진만 한국관광공사 TourAPI, 일부 주차·이용 규칙 안내는 따로 표시).
        # [ADD] 2026-11-27: "정보 출처" 줄 — 운영자가 직접 조사한 정보와 공공기관(한국관광공사) 자료를 구분해 보여준다.
        # 요금·운영시간 카드 안에 넣어 눈에 띄게 하고(작은 회색 글씨 푸터와 별개), 확인일 줄 바로 아래에 붙는다.
        _src_lines = ["소개: 한국관광공사 등 공개 안내를 바탕으로 호호플레이가 다시 정리", "요금·운영시간: 운영처 안내 확인", "장소 선정·코스 구성·체크리스트: 호호플레이 정리"]
        _nv2 = notes.get(cid) or {}
        if any("한국관광공사 공공데이터 기준" in str(v) for v in _note_vals(_nv2)):
            _src_lines.append("주차·이용 규칙 등 일부 안내: 한국관광공사 공공데이터(TourAPI)")
        if any(str(v).strip() and "한국관광공사 공공데이터 기준" not in str(v) for v in _note_vals(_nv2)):
            _src_lines.append("우리 가족 체크: 호호플레이가 따로 정리")
        _src_html = "<br>".join(html_escape(x) for x in _src_lines)
        if image:
            # [CHG] 2026-12-08: 사진 출처는 사진 주소로 나눈다(한국관광공사 / 직접 올림·외부 = photoCredit) — photo_credit_html 참고.
            _photo_label = "사진" if (isinstance(p.get("images"), list) and p.get("images")) else "대표 사진"
            _src_html += "<br>" + photo_credit_html(p, _photo_label)
        checked_row += (
            '    <div class="detail-row"><div class="detail-label">정보 출처</div><div class="detail-value">'
            + _src_html
            + '</div></div>\n'
        )

        # [ADD] 2026-11-10: "방문 전 체크리스트" 카드. 운영시간·요금은 바뀔 수 있으므로 방문 전에 확인할 항목을
        # 정리해 보여 준다. 장소별로 다른 부분은 이 장소의 데이터(연락처 유무, 운영시간·요금 문구, 실내/실외)에서만
        # 만든다 — 데이터에 없는 사실(주차 가능 여부, 수유실 유무 등)은 적지 않고 "확인하세요"로만 안내한다.
        # [CHG] 2026-12-18: 모든 장소에 같은 문장("오늘 문 여는지…", "아이 동반 시설…", "실내/야외 장소예요…")이 반복돼
        #   복사 페이지처럼 보인다는 지적을 받아, 이 장소 데이터에 적힌 사실(휴관 요일·입장 마감·예약·연령 조건·주차)을
        #   그대로 뽑아 장소마다 다른 체크 항목을 만든다. 데이터에 없는 사실은 지어내지 않고,
        #   "아직 확인하지 못한 것" 한 줄에 모아 문의처만 안내한다.
        _cn = notes.get(cid) or {}
        _pk_set = str(p.get("parking") or "").strip() in ("free", "paid")   # [ADD] 2026-11-29 에디터에서 주차 무료/유료를 확인한 장소
        _has_amen = any(p.get(_k) for _k in ("nursingRoom", "diaperTable", "highChair", "stroller", "wheelchair", "foodCafe"))   # [CHG] 2026-12-07: 편의시설을 확인해 둔 곳은 '편의시설' 칸이 있어 일반 안내를 반복하지 않는다
        if tel and homepage:
            _contact = "위의 전화번호나 홈페이지로"
        elif tel:
            _contact = "위의 전화번호로"
        elif homepage:
            _contact = "위의 홈페이지에서"
        else:
            _contact = "지도 앱의 최근 후기나 공식 SNS에서"
        _items = []
        # 아래 "이런 날은 패스"(휴관 요일·입장 마감)와 "자주 묻는 질문"(예약·연령)에 이미 나오는 내용은 여기서 되풀이하지 않는다.
        try:
            _av = {_k for _k, _t in _ka.avoid_items(p)} if _ka else set()
        except Exception:   # noqa: BLE001
            _av = set()
        _closed = _vc_closed_text(hours)
        if "closed" not in _av:
            if _closed:
                _items.append(f"<li><b>쉬는 날</b> — {html_escape(_closed)}. 휴관일은 바뀔 수 있으니 방문 전에 한 번 더 확인하세요.</li>")
            else:
                _items.append(f"<li><b>쉬는 날·운영시간</b> — 안내에 휴관일이 분명히 적혀 있지 않아요. {_contact} 확인해 주세요.</li>")
        if "last" not in _av:
            _last = _vc_last_entry_text(hours)
            if _last:
                _items.append(f"<li><b>입장 마감</b> — {html_escape(_last)}. 마감 직전에 도착하면 못 들어갈 수 있어요.</li>")
        if any(k in str(hours or "") for k in ("임시휴관", "리모델링", "공사")):
            _items.append('<li class="vc-warn">⚠️ 운영시간에 임시휴관·공사 안내가 있어요. 재개 일정을 먼저 확인해 주세요.</li>')
        if _pk_set:
            _pk_word = "무료" if str(p.get("parking")).strip() == "free" else "유료"
            _pk_note = str(p.get("parkingNote") or "").strip()
            _pk_extra = ""
            if _pk_note and len(_pk_note) <= 80 and _pk_note not in ("무료 주차장 있음", "주차는 별도 요금"):
                _pk_extra = " " + html_escape(_pk_note) + ("" if _pk_note.endswith((".", "요")) else ".")
            _items.append(f"<li><b>주차</b> — {_pk_word} 주차장이 확인돼요.{_pk_extra} 요금·운영시간은 바뀔 수 있어요.</li>")
        _unknown = []
        if not _pk_set and not str(_cn.get("access") or "").strip():
            _unknown.append("주차·대중교통")
        if not str(_cn.get("rules") or "").strip() and not _has_amen and not str(_cn.get("facility") or "").strip():
            _unknown.append("유모차 대여·수유실 등 편의시설 정보")
        if _unknown:
            _items.append(f"<li><b>아직 확인하지 못한 것</b> — {', '.join(_unknown)}. 필요하면 {_contact} 미리 문의해 보세요.</li>")
        if not _items:
            _items.append(f"<li><b>방문 전</b> — 운영시간·휴관일은 바뀔 수 있어요. {_contact} 확인해 주세요.</li>")
        visit_check = (
            '<div class="detail-card visit-check">\n'
            '    <h2>✅ 방문 전 체크리스트</h2>\n'
            '    <ul>\n      ' + "\n      ".join(_items) + '\n    </ul>\n'
            '    <p class="vc-rain">🌧 비 오는 날이라면 <a href="/festival/" class="detail-link">아이랑 나들이 지도</a>에서 "실내만"을 켜고 대체 장소를 찾아보세요.</p>\n'
            '  </div>\n'
        )

        overview_text = overview or desc
        # [ADD] 2026-11-26: 소개 문단 안에서 "네이버 검색에는 …운영", "요금은 일반권…" 처럼 2번 섹션(요금·운영시간)을
        # 그대로 되풀이하는 문장만 뺀다. 요금이 한마디 섞인 일반 문장(예: "입장료가 저렴해…")은 건드리지 않는다.
        # 문단 나눔(줄바꿈)은 그대로 두고, 걸러 낸 뒤 남는 문장이 없으면 원문을 그대로 쓴다.
        if overview_text:
            _parts = re.split(r"(?<=[.!?])(\s+)", overview_text.strip())
            _dup = re.compile(r"네이버 검색에는|문화비소득공제|가족권|단체권")
            _out = []
            for _i in range(0, len(_parts), 2):
                _sent = _parts[_i]
                _sep = _parts[_i + 1] if _i + 1 < len(_parts) else ""
                if _sent.strip() and _dup.search(_sent):
                    continue
                _out.append(_sent + _sep)
            _joined = "".join(_out).strip()
            if _joined and _joined != overview_text.strip():
                overview_text = _joined
        overview_html = html_escape(overview_text) if overview_text else "설명 정보가 없습니다."

        # [ADD] TourAPI 키워드 검색(scripts/fetch_kids_images.py)으로 받아온 공식 사진이
        # 있으면 축제 상세페이지와 똑같은 모양(.detail-image)으로 넣고, 없으면 그 자리를
        # 통째로 비워 레이아웃이 깨지지 않게 한다 — fetch_data.py의 image_html 처리와 동일한 방식.
        if image:
            # [CHG] 2026-12-08: 대표 사진도 눌러서 크게 볼 수 있다(festival/photo-viewer.js). 확대 화면 아래에 보일 출처 문구를 숨김 칸에 담아 둔다.
            image_html = (f'<img src="{html_escape(image)}" alt="{html_escape(title)}" class="detail-image" data-pv="1" tabindex="0">'
                          f'<div id="pv-credit" hidden>{photo_credit_html(p, "사진")}</div>'
                          '<script src="/festival/photo-viewer.js?v=20261208" defer></script>')
        else:
            # 사진이 없으면 유형별 일러스트(이미지 안에 "사진 준비 중" 문구 포함)로 대신한다. 실제 장소 사진이 아니다.
            image_html = (
                f'<img src="/data/placeholders/{placeholder_category(p)}.svg" '
                f'alt="{html_escape(title)} 사진 준비 중" class="detail-image" '
                f'style="max-width:420px;margin:0 auto 20px;">'
            )

        # [ADD] 2026-11-12: 출처 표기. 장소 정보(이름·주소·설명·요금·운영시간)는 운영자가 직접 조사해 정리한 것이고,
        # 대표 사진은 TourAPI 키워드 검색으로 받아온 경우에만 한국관광공사 제공으로 표시한다(image가 있을 때만).
        # [FIX] 2026-11-27: 한국관광공사 공공데이터(TourAPI)로 채운 안내(주차·이용 규칙·팁)가 159곳 들어오면서 "네이버 플레이스·방문 후기"
        # 문구가 사실과 어긋났다. 출처를 (1) 운영자 직접 조사 (2) 한국관광공사 공공데이터 (3) 호호플레이가 따로 정리한 가족 체크 로 나눠 적는다.
        _nv = notes.get(cid) or {}
        _tour_marker = "한국관광공사 공공데이터 기준"
        _tour_note = any(_tour_marker in str(v) for v in _note_vals(_nv))
        _own_note = any(str(v).strip() and _tour_marker not in str(v) for v in _note_vals(_nv))
        source_note = "소개: 한국관광공사 등 공개 안내를 바탕으로 호호플레이가 다시 정리<br>요금·운영시간: 운영처 안내 확인<br>장소 선정·코스 구성·체크리스트: 호호플레이 정리"
        if _own_note:
            source_note = "소개: 공개 안내를 바탕으로 호호플레이가 다시 정리<br>요금·운영시간: 운영처 안내 확인<br>장소 선정·코스 구성·체크리스트: 호호플레이 정리"
        if _tour_note:
            source_note += "<br>주차·이용 규칙 등 일부 안내: 한국관광공사 공공데이터(TourAPI) 기준"
        if image:
            _pl = "사진" if (isinstance(p.get("images"), list) and p.get("images")) else "대표 사진"
            source_note += "<br>" + photo_credit_html(p, _pl)
        else:
            source_note += "<br>대표 이미지: 사진 준비 중이라 일러스트로 대신 표시합니다(실제 장소 사진이 아닙니다)"

        # [ADD] 2026-11-21: 새 상세페이지 구성(인사 → 사진 → 목차 → 섹션 → 최신 글 → 나들이픽).
        # 인사 문장은 이 장소의 데이터(지역·실내외·한 줄 설명)에서만 만든다 — 데이터에 없는 사실은 쓰지 않는다.
        # 제목 옆 빨간 문구(titleNote)는 마감일이 있는 시즌 행사처럼 JSON에 titleNote 가 직접 적힌 장소에만 붙는다.
        _theme_labels = {"foliage": "단풍", "cherry": "벚꽃", "winter": "겨울", "seafood": "특산물"}
        _themes = [_theme_labels[t] for t in (p.get("themes") or []) if t in _theme_labels]
        badge = "🧒 아이랑 갈만한 곳" + ("".join(f" · {t}" for t in _themes[:2]))
        _addr_tokens = str(addr or "").split()
        _region = " ".join(_addr_tokens[:2]) if len(_addr_tokens) >= 2 else (_addr_tokens[0] if _addr_tokens else "")
        _kind = {"실내": "실내", "실외": "야외", "실내외": "실내·야외"}.get(str(p.get("placeType") or "").strip(), "")
        if _region and _kind:
            greeting = f"{html_escape(_region)}에서 아이랑 가기 좋은 {_kind} 나들이 장소, <b>{html_escape(title)}</b> 정보를 정리했어요."
        elif _region:
            greeting = f"{html_escape(_region)}에 있는 나들이 장소, <b>{html_escape(title)}</b> 정보를 정리했어요."
        else:
            greeting = f"아이랑 가볼 만한 곳, <b>{html_escape(title)}</b> 정보를 정리했어요."
        if desc:
            greeting += f"<br>📌 {html_escape(desc)}"
        _tn = str(p.get("titleNote") or "").strip()
        title_note = f' <span class="pt-note">{html_escape(_tn)}</span>' if _tn else ""
        visit_check = visit_check.replace('<div class="detail-card visit-check">', '<div class="detail-card visit-check" id="pt-s4">', 1).replace("<h2>✅ 방문 전 체크리스트</h2>", '<h2 class="pt-h2">4. ✅ 방문 전 체크리스트</h2>', 1)

        # [ADD] 2026-11-26: "우리 가족에게 맞을까?" 블록 — 3번 섹션(아이랑 갈 때 알아둘 점) 안에 들어간다.
        my_notes = ""
        _n = notes.get(cid) or {}
        # [CHANGE] 2026-11-30: "추천 대상"·"관람 팁"·"주의할 점"은 새 칸(이런 분께 추천 · 이곳 꿀팁)으로 옮겼다 — 같은 글이 두 번 나오지 않게 이 카드에서는 뺀다.
        _rows = [(lbl, html_escape(str(_n.get(k) or "").strip())) for lbl, k in (("주차·교통", "access"), ("이용 규칙", "rules"), ("연령·이용 조건", "ages"), ("시간·운영 정보", "stay"), ("유모차·주차 등 편의", "facility"), ("예약 요령", "book"), ("가족 비용", "familyCost"))]
        _rows = [(lbl, txt) for lbl, txt in _rows if txt]
        # [ADD] 2026-11-29: 장소 에디터에서 확인한 주차(무료/유료 + 메모)가 있으면 '주차·교통' 행을 이것으로 바꾼다 → 주차 안내가 한 번만 나온다.
        _pk = str(p.get("parking") or "").strip()
        _pkn = str(p.get("parkingNote") or "").strip()
        if _pk in ("free", "paid"):
            _pk_html = ('<b style="color:#15803d">🆓 주차 무료</b>' if _pk == "free" else '<b style="color:#b45309">💳 주차 유료</b>') + (" · " + html_escape(_pkn) if (_pkn and not (_ka is not None and _ka._TRIVIAL_PK.match(_pkn))) else "")   # [FIX] 2026-12-07: 메모가 '주차 무료'뿐이면 "주차 무료 · 주차 무료"가 되던 것을 한 번만
            _idx = next((i for i, (l, _t) in enumerate(_rows) if l == "주차·교통"), None)
            if _idx is not None:
                _rows[_idx] = ("주차·교통", _pk_html)
            else:
                _pos = next((i + 1 for i, (l, _t) in enumerate(_rows) if l == "추천 대상"), 0)
                _rows.insert(_pos, ("주차·교통", _pk_html))
        if _rows:
            my_notes = (
                '    <div class="pt-mynote">\n'
                '      <div class="pt-mynote-h">🧭 호호플레이가 정리한 우리 가족 체크</div>\n'
                + "".join(
                    f'      <div class="detail-row"><div class="detail-label">{lbl}</div><div class="detail-value">{txt}</div></div>\n'
                    for lbl, txt in _rows
                )
                + ('      <p class="pt-mynote-sub">가족 비용은 성인 2명+아이 1명 기준으로 위의 요금 안내를 더한 값이에요. 요금은 바뀔 수 있어요.</p>\n' if any(l == "가족 비용" for l, _t in _rows) else "")
                + _vc_verified_line(_n)
                + '    </div>\n'
            )
        # [ADD] 2026-11-29: 장소 에디터에서 확인(체크)한 육아 편의시설(수유실·기저귀교환대·유아의자)만 보여 준다. 체크한 것이 없으면 카드 전체를 생략한다.
        _am = []
        for _k, _ic, _nm, _vb in (("nursingRoom", "🍼", "수유실", "있어요"), ("diaperTable", "🚼", "기저귀교환대", "있어요"), ("highChair", "🪑", "유아의자", "있어요"), ("stroller", "🛒", "유모차 대여", "가능해요"), ("wheelchair", "♿", "휠체어 대여", "가능해요"), ("foodCafe", "🍽️", "음식·카페", "있어요")):
            if p.get(_k):
                _t = str(p.get(_k + "Note") or "").strip()
                _am.append(
                    '      <div style="display:flex;gap:8px;align-items:flex-start;padding:7px 0;border-top:1px dashed #bbf7d0;font-size:14px;line-height:1.5">'
                    f'<b style="min-width:104px;color:#166534">{_ic} {_nm}</b><span style="color:#1e293b;word-break:keep-all">' + _vb + (" · " + html_escape(_t) if _t else "") + '</span></div>\n'
                )
        _am_sum = amenity_summary(p, cid) if _am else ""
        if _am:
            my_notes += (
                '    <div class="pt-amen" style="margin-top:12px;padding:12px 14px;background:#f0fdf4;border:1px solid #bbf7d0;border-radius:12px">\n'
                '      <div style="font-size:14px;font-weight:800;color:#111;margin-bottom:2px">👶 편의시설</div>\n'
                + "".join(_am)
                # [CHANGE] 2026-12-17: 편의시설 박스 안의 "💬 한마디로 정리하면" 문단은 화면에서 뺀다(대표님 요청).
                #   _am_sum(문장)은 아래 자주 묻는 질문(section_faq)에서 계속 쓰므로 계산은 그대로 둔다.
                + '      <div style="font-size:12px;color:#94a3b8;margin-top:8px;line-height:1.5">호호플레이가 확인한 시설만 보여드려요 · 방문 전 한 번 더 확인해 주세요</div>\n'
                '    </div>\n'
            )

        # [ADD] 2026-11-30: 새 칸들(데이터가 있는 것만).
        _sec_rec = section_recommend(p, _n)
        _sec_avoid = section_avoid(p, title)
        _sec_tips = section_tips(_n)
        _sec_season = section_season(p)
        _sec_faq = section_faq(p, _n, title, _am_sum, fee, hours, cid)

        # [ADD] 2026-12-17: 이용요금 표·계산기와 주차 요금표·계산기를 각각 데이터가 있을 때 넣는다(둘 다 있으면 이용요금 → 주차 순서).
        _fb = build_fee_block(p, fee_tbl.get(cid), pk_tbl.get(cid))
        # 이용요금 계산기가 있는 장소는 주차 계산기를 따로 두지 않고 그 계산기에 합쳤다(주차 시간별 요금표만 남긴다).
        _fee_html = _fb + ('' if _fb else build_time_fee_block(p, tf_tbl.get(cid))) + build_parking_block(p, pk_tbl.get(cid), calc=not _fb) + build_exp_block(p, exp_tbl.get(cid))
        html_out = (
            template.replace("{{TITLE}}", html_escape(title))
            .replace("{{ADDR}}", html_escape(addr))
            .replace("{{FEE}}", html_escape(fee) if fee else "정보 없음")
            .replace("{{FEE_BLOCK}}", _fee_html)
            .replace("{{HOURS}}", html_escape(hours) if hours else "정보 없음")
            .replace("{{HOURS_BLOCK}}", build_hours_block(p, hw_tbl.get(cid)))
            .replace("{{CHECKED_ROW}}", checked_row)
            .replace("{{TEL_VALUE}}", tel_value)
            .replace("{{HOMEPAGE_VALUE}}", homepage_value)
            .replace("{{OVERVIEW}}", overview_html)
            .replace("{{MY_NOTES}}", my_notes)
            .replace("{{VISIT_CHECK}}", _sec_rec + _sec_avoid + _sec_tips + _sec_season + visit_check + _sec_faq)
            .replace("{{MAP_LINK}}", map_link)
            .replace("{{DESC}}", html_escape(desc))
            .replace("{{CANONICAL_URL}}", canonical_url)
            .replace("{{IMAGE_HTML}}", image_html + build_quick(p, title, addr, tel, hours, fee, map_url, cid))
            .replace("{{SOURCE_NOTE}}", source_note)
            .replace("{{BACK_URL}}", html_escape(back_url))
            .replace("{{BADGE}}", badge)
            .replace("{{TITLE_NOTE}}", title_note)
            .replace("{{GREETING}}", greeting)
            .replace("{{CONTENTID}}", html_escape(cid))
        )

        # [CHG] 2026-12-07: 주소는 핵심 표(간단)와 1번 기본 정보(자세히)에 있다 — 위치 칸에서는 주소 문장을 빼고 지도 버튼만 둔다.
        html_out = re.sub(r'(<h2 class="pt-h2">5\. 위치</h2>\s*)<p style="[^"]*">[^<]*</p>\s*', r'\1', html_out, count=1)
        # [ADD] 2026-12-08: 위치 칸에 카카오 지도(핀 1개, 이미지 지도) — festival/detail-map.js 가 화면 근처에 왔을 때만 불러와 그린다.
        #   좌표가 없거나, 같은 좌표에 3곳 이상이 몰려 있는(구·군 중심 좌표일 수 있는) 장소는 엉뚱한 곳에 핀이 꽂힐 수 있어 지도를 넣지 않는다(버튼만).
        if lat is not None and lng is not None and _coord_count.get((str(lat), str(lng)), 0) < 3:
            _map_div = ('<div id="pt-map" data-lat="%s" data-lng="%s" data-title="%s" data-href="%s"></div>\n'
                        '    <script src="/festival/detail-map.js?v=20261208" defer></script>\n    '
                        % (html_escape(str(lat)), html_escape(str(lng)), html_escape(title), html_escape(map_url)))
            if ("<div>" + map_link + "</div>") in html_out:
                html_out = html_out.replace("<div>" + map_link + "</div>", _map_div + "<div>" + map_link + "</div>", 1)
        html_out = add_leads(html_out, p, title, addr, tel, homepage, hours)

        # [ADD] 2026-11-30: 템플릿의 "이 근처 나들이픽" 빈 칸(+nearby-pick.js 불러오는 줄)을 미리 만든 정적 5곳으로 바꾼다.
        #   템플릿 형태가 달라져 못 찾으면 그대로 둔다(그 경우엔 예전처럼 자바스크립트가 그린다).
        try:
            _cl_html = course_links_html(_course_links, _by_id, p)
        except Exception:
            _cl_html = ""
        if _cl_html:
            _cl_n += 1
        _np_new, _np_n = NEARBY_BLOCK_RE.subn(lambda _m: nearby_html(places, p, cid, _cl_html), html_out, count=1)
        if _np_n:
            html_out = _np_new
            np_done += 1
        else:
            np_miss += 1

        # [ADD] 2026-11-30: "📰 호호매거진 최신 글" 3개도 정적 링크로 바꾼다(글 목록은 scripts/magazine_latest.py 의 LATEST).
        #   magazine_latest.py 를 못 불러오거나 칸을 못 찾으면 그대로 둔다(그 경우엔 예전처럼 자바스크립트가 채운다).
        if _mag_apply is not None:
            try:
                _mg_new, _mg_ok = _mag_apply(html_out)
            except Exception:
                _mg_new, _mg_ok = html_out, False
            if _mg_ok:
                html_out = _mg_new
                mg_done += 1
            else:
                mg_miss += 1

        # [ADD] 2026-12-08: 추가 사진 칸을 "위치" 칸 바로 위에 넣는다(데이터에 images 가 있을 때만).
        _ph = section_photos(p, title)
        if _ph and '  <div class="detail-card" id="pt-s5">' in html_out:
            html_out = html_out.replace('  <div class="detail-card" id="pt-s5">', _ph + '  <div class="detail-card" id="pt-s5">', 1)

        # [ADD] 2026-12-08: "🎪 이 근처 진행·예정 축제" 칸 — "이곳에서 둘러볼 곳" 아래, 댓글 위. 축제는 날짜가 지나면 의미가 없어서 페이지에 박지 않고
        #   페이지를 열 때 /festival/nearby-fest.js 가 /data/festivals.json(매일 갱신)으로 계산한다. 여기서는 이 장소의 좌표·시도만 넘기는 빈 칸을 둔다.
        #   번호(data-n)는 finalize_sections 가 채운다. 댓글 칸 표시(템플릿 주석)를 못 찾으면 넣지 않는다(예전 페이지 모양 그대로).
        _fest_marker = "<!-- [2026-10-30] 댓글"
        if _fest_marker in html_out and 'id="nearby-fest"' not in html_out and str(p.get("lat") or "").strip() and str(p.get("lng") or "").strip():
            _fest_div = (
                '<div id="nearby-fest" data-lat="%s" data-lng="%s" data-sido="%s" data-title="%s" data-n="__N__"></div>\n'
                '<script src="/festival/nearby-fest.js?v=20261208" defer></script>\n'
                % (html_escape(str(p.get("lat")).strip()), html_escape(str(p.get("lng")).strip()),
                   html_escape(str(addr or "").split(" ")[0] if addr else ""), html_escape(title))
            )
            html_out = html_out.replace(_fest_marker, _fest_div + _fest_marker, 1)

        # [ADD] 2026-11-30: 섹션 번호와 목차를 이 페이지에 실제 있는 칸 기준으로 다시 만든다(나들이픽까지 들어간 뒤에 해야 함).
        html_out = finalize_sections(html_out)

        # [FIX] 2026-11-26: 지도에서 숨긴 장소(hidden)의 상세 페이지는 색인되지 않게 noindex 를 넣는다.
        #   (페이지를 다시 만들 때마다 noindex 가 사라지지 않도록 생성기에서 직접 넣음)
        # [ADD] 2026-12-11: 확인 시기(checkedAt)도 없고 "우리 가족 체크"(kids_notes.json) 글도 없는 장소는
        #   공공데이터를 옮긴 얇은 페이지라 색인 대상에서 뺀다. 확인 시기나 가족 체크 글이 생기면 다음 생성 때 자동으로 풀린다.
        #   (같은 조건이 scripts/fetch_data.py 의 사이트맵 등록에도 쓰인다)
        _thin = ((not p.get("checkedAt")) and (str(p.get("contentid")) not in notes)) or \
                (str(p.get("contentid")) in noindex_ids and str(p.get("contentid")) not in notes)
        if p.get("hidden") or _thin:
            canon_tag = f'<link rel="canonical" href="{canonical_url}">'
            if canon_tag in html_out and 'name="robots"' not in html_out:
                html_out = html_out.replace(canon_tag, canon_tag + '\n<meta name="robots" content="noindex,follow">', 1)

        out_path = out_dir / f"{cid}.html"
        with open(out_path, "w", encoding="utf-8", newline="") as f:
            f.write(html_out)
        written += 1

    print(f"생성 완료: {written}개")
    print(f"함께 묶어 보기(코스·실내 모음 링크) 삽입: {_cl_n}개")
    print(f"이 근처 나들이픽 정적 삽입: {np_done}개" + (f" (칸을 못 찾아 건너뜀 {np_miss}개)" if np_miss else ""))
    print(f"호호매거진 최신 글 정적 삽입: {mg_done}개" + (f" (건너뜀 {mg_miss}개)" if mg_miss else ""))
    if skipped:
        print(f"건너뜀(contentid/title 누락): {len(skipped)}개")


if __name__ == "__main__":
    main()
