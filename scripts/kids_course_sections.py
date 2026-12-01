#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""아이랑 나들이 코스 글(blog/kids-course/<시도>-<시군구>.html)에 새 칸을 넣고 댓글을 뺀다. (2026-11-30)

넣는 것 (모두 그 코스에 들어 있는 장소의 데이터에서 계산 — 데이터가 없는 칸은 만들지 않는다)
  - 본문 맨 위 목차(소제목 이동 링크)
  - "이런 분께 추천"(입장료·유형별·야외·영유아 시설) / "방문 전 꿀팁"(예약·입장 마감·요금 확인 필요·야외)
  - "이 코스, 이런 때는 맞지 않아요"(비 오는 날·쉬는 요일·예약·입장 마감·연령·주차) + 코스 소개 아래 질문형 도입 (scripts/kids_avoid.py 사용, 2026-12-01)
  - "호호매거진 최신 글" 3개 / "함께 보면 좋은 페이지"(같은 시·도 다른 코스, 시·도 실내 장소 모음)
빼는 것
  - 맨 아래 "💬 댓글" 칸과 댓글을 불러오는 스크립트(공유 버튼·조회수는 그대로)
고치는 것
  - 장소 링크를 누르면 지도 페이지처럼 아래에서 위로 올라오는 팝업(festival/detail-sheet.js)이 뜨게 스크립트 한 줄을 넣는다

이미 있는 칸(코스 한눈에 보기·장소별 카드·추천 동선·하루 일정·FAQ)과 제목·설명·H1·구조는 건드리지 않는다.
이 파일이 넣는 칸은 <!--kt:v1--> <!--kx:v1--> <!--ky:v1--> 표시 안에만 있어서, 여러 번 돌려도 결과는 같다.
(코스 글을 다시 만들거나 한눈에 보기·동선·FAQ 칸을 새로 쓴 뒤에는 한 번 더 돌려 주세요.)

사용:  python scripts/kids_course_sections.py            (blog/kids-course/*.html 전체)
       python scripts/kids_course_sections.py --dry-run  (바뀔 파일 수만 보여 주고 저장 안 함)
필요한 파일: data/kids_places.json, scripts/generate_indoor_region_pages.py, scripts/kids_avoid.py, scripts/kids_images.py,
             scripts/magazine_latest.py (없으면 매거진 칸만 빠진다)
"""
import glob
import html as htmllib
import json
import os
import re
import zlib
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import generate_indoor_region_pages as g  # noqa: E402  (월요일 휴관·예약·유형 판정 함수를 같이 쓴다)

try:
    import magazine_latest as ml  # noqa: E402
except Exception:  # noqa: BLE001
    ml = None

try:
    import kids_avoid as av  # noqa: E402  ('안 해도 되는 것·이런 날은 패스' 문장 — 없으면 그 칸만 빠진다)
except Exception:  # noqa: BLE001
    av = None

COURSE_DIR = os.path.join(ROOT, "blog", "kids-course")
INDOOR_DIR = os.path.join(ROOT, "blog", "indoor-kids")
esc = lambda s: htmllib.escape(s or "", quote=True)  # noqa: E731

H2 = "font-size:20px;font-weight:900;color:#1e293b;margin:32px 0 8px"
LI = "margin:0 0 6px"
UL = "margin:0 0 12px;padding-left:20px;list-style:disc"
A = "color:#4f46e5;font-weight:700;text-decoration:none"
BOX = "margin:0 0 14px;padding:12px 14px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px"

KT_RE = re.compile(r"<!--kt:v1-->.*?<!--/kt:v1-->", re.S)
KX_RE = re.compile(r"<!--kx:v1-->.*?<!--/kx:v1-->", re.S)
KY_RE = re.compile(r"<!--ky:v1-->.*?<!--/ky:v1-->", re.S)
CONTENT_OPEN = '<div class="space-y-4 text-slate-700 leading-relaxed" style="white-space:pre-wrap">'
TAIL_ANCHOR = '<div style="margin-top:32px;padding-top:20px;border-top:1px solid #f1f5f9;display:flex'
PLACE_H2_RE = re.compile(r'<h2[^>]*>\s*\d+\.\s*<a href="/festival/detail/(kids-\d+)\.html"')


def one_line(s):
    # 본문 칸이 white-space:pre-wrap 이라 줄바꿈이 그대로 보인다 → 한 줄로 이어 붙인다.
    return re.sub(r"\s*\n\s*", "", s)


def names(lst, n=3, link=True):
    return g._names(lst, n, link)


def table(head, rows, min_w=320):
    return one_line(g._table(head, rows, min_w))


def area_of(page):
    m = re.search(r"<title>([^<]*)</title>", page)
    t = m.group(1) if m else ""
    return re.sub(r"\s*아이랑 나들이 추천 코스.*$", "", t).strip()


def course_places(page, by_id):
    ids = []
    for cid in PLACE_H2_RE.findall(page):
        if cid not in ids:
            ids.append(cid)
    return [by_id[i] for i in ids if i in by_id]


def build_avoid(area, places):
    """'이 코스, 이런 때는 맞지 않아요' 칸 — 코스에 들어 있는 장소의 데이터에서만 만든다. 쓸 말이 없는 줄은 만들지 않는다."""
    if av is None or not places:
        return "", None
    outdoor = [p for p in places if p.get("placeType") == "실외"]
    mixed = [p for p in places if p.get("placeType") == "실내외"]
    rows = []
    if outdoor or mixed:
        bits = []
        if outdoor:
            bits.append(f"야외 {len(outdoor)}곳({names(outdoor, 3)})")
        if mixed:
            bits.append(f"실내+야외 {len(mixed)}곳({names(mixed, 3)})")
        rows.append(["비 오는 날·미세먼지 심한 날", "이 코스를 그대로 따라가면 맞지 않아요. " + " · ".join(bits) + "은 순서를 바꾸거나 실내 장소만 골라 가세요."])
    else:
        rows.append(["비 오는 날·미세먼지 심한 날", "걱정하지 않아도 돼요. 이 코스는 모두 실내 장소예요."])
    by_day = {}
    for p in places:
        for d in av.closed_days(p.get("hours")):
            by_day.setdefault(d, []).append(p)
    for d, v in sorted(by_day.items(), key=lambda kv: (-len(kv[1]), "월화수목금토일".index(kv[0])))[:2]:
        rows.append([f"{d}요일에 가는 일정", f"{len(v)}곳({names(v, 3)})이 쉬는 날로 안내돼요. 이 요일은 피하세요."])
    book = [p for p in places if av.needs_booking(p)]
    if book:
        rows.append(["예약 없이 즉흥으로 가는 일정", f"예약 안내가 있는 곳이 {len(book)}곳({names(book, 3)})이에요. 예약 여부를 먼저 확인하지 않으면 맞지 않을 수 있어요."])
    last_in = [p for p in places if re.search(r"입장\s*마감|마지막\s*입장", p.get("hours") or "")]
    if last_in:
        rows.append(["늦은 오후에 출발하는 일정", f"입장 마감이 따로 안내된 곳이 {len(last_in)}곳이에요. 문 닫는 시간만 믿고 늦게 가면 못 들어갈 수 있어요."])
    aged = [p for p in places if p.get("ageWarning")]
    if aged:
        rows.append(["아주 어린 아기·연령이 걸리는 가족", " / ".join(f"{esc(p.get('title') or '')}: {esc(av._cut(p['ageWarning'], 60))}" for p in aged[:2])])
    paid = [p for p in places if p.get("parking") == "paid"]
    free_pk = [p for p in places if p.get("parking") == "free"]
    if paid or free_pk:
        bits = []
        if paid:
            bits.append(f"주차 유료로 확인된 곳 {names(paid, 3, link=False)}")
        if free_pk:
            bits.append(f"무료로 확인된 곳 {names(free_pk, 3, link=False)}")
        rows.append(["자차로 이동하는 일정", " · ".join(bits) + ". 나머지 장소의 주차 요금은 방문 전에 확인하세요."])
    q = f'<p style="margin:0 0 8px;font-size:14px;color:#334155;line-height:1.8"><b>{esc(area)} 코스, 우리 가족한테 맞을지 먼저 따져 볼까요?</b></p>'
    html = (f'<h2 id="kc-avoid" style="{H2}">{esc(area)} 이 코스, 이런 때는 맞지 않아요</h2>' + q +
            table(["이런 때", "이 코스는"], rows, 320) +
            '<p style="margin:-4px 0 12px;font-size:12px;color:#94a3b8;line-height:1.6">장소 정보에 적힌 안내를 기준으로 정리했어요. 휴관일·예약·요금은 바뀔 수 있으니 방문 전에 공식 안내를 확인해 주세요.</p>')
    return html, ("kc-avoid", "이 코스, 이런 때는 맞지 않아요")


def build_mid(area, places):
    n = len(places)
    free = [p for p in places if g._is_free(p)]
    outdoor = [p for p in places if p.get("placeType") == "실외"]
    book = [p for p in places if g._needs_booking(p)]
    last_in = [p for p in places if re.search(r"입장\s*마감|마지막\s*입장", p.get("hours") or "")]
    fee_unknown = [p for p in places if p.get("costTag") == "확인 필요"]
    nurse = [p for p in places if p.get("nursingRoom")]
    diaper = [p for p in places if p.get("diaperTable")]
    cats = {}
    for p in places:
        if p.get("placeType") == "실외":  # 야외 장소는 아래 '야외' 줄에서 따로 보여 준다
            continue
        c = g._category_of(p)
        if c:
            cats.setdefault(c, []).append(p)

    rec = []
    if free:
        rec.append(["입장료 부담을 줄이고 싶은 분", f"입장료 없는 {len(free)}곳: {names(free, 3)}"])
    for label, v in sorted(cats.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:3]:
        rec.append([f"{label} 좋아하는 아이", f"{len(v)}곳 — {names(v, 3)}"])
    if outdoor:
        rec.append(["야외에서 뛰어놀게 하고 싶은 분", f"야외 {len(outdoor)}곳: {names(outdoor, 3)}"])
    if nurse or diaper:
        parts = []
        if nurse:
            parts.append(f"수유실 확인 {len(nurse)}곳({names(nurse, 2, link=False)})")
        if diaper:
            parts.append(f"기저귀 교환대 확인 {len(diaper)}곳({names(diaper, 2, link=False)})")
        rec.append(["영유아와 함께 가는 분", " · ".join(parts)])

    out = ""
    toc = []
    av_html, av_toc = build_avoid(area, places)
    if av_html:
        out += av_html
        toc.append(av_toc)
    if rec:
        out += (f'<h2 id="kc-rec" style="{H2}">{esc(area)} 이런 분께 추천</h2>' + table(["이런 분께", "이 코스에서는"], rec) +
                f'<p style="margin:-4px 0 12px;font-size:12px;color:#94a3b8;line-height:1.6">유형은 장소 이름의 낱말(박물관·도서관·키즈 등)로 나눈 것이고, 시설은 호호플레이가 확인한 곳만 적었어요.</p>')
        toc.append(("kc-rec", "이런 분께 추천"))
    tips = []
    if book:
        tips.append(f"예약 안내가 있는 곳이 {len(book)}곳이에요({names(book, 4, link=False)}{' 등' if len(book) > 4 else ''}). 필수인지 권장인지는 장소마다 달라요.")
    if last_in:
        tips.append(f"입장 마감 시간이 따로 안내된 곳이 {len(last_in)}곳이에요. 문 닫는 시간보다 이른 경우가 있어 오후에는 마감 시간을 확인하세요.")
    if fee_unknown:
        tips.append(f"요금이 '확인 필요'로 남아 있는 곳이 {len(fee_unknown)}곳이에요({names(fee_unknown, 3, link=False)}). 현장 요금은 공식 안내를 확인해 주세요.")
    if outdoor:
        tips.append(f"야외 {len(outdoor)}곳은 비가 오거나 미세먼지가 심한 날에는 상황을 보고 순서를 바꾸세요.")
    tips.append("주차 요금과 체험·프로그램 비용은 입장료와 따로인 곳이 많아요.")
    out += (f'<h2 id="kc-tips" style="{H2}">{esc(area)} 방문 전 꿀팁</h2><ul style="{UL}">' +
            "".join(f'<li style="{LI}">{t}</li>' for t in tips) + "</ul>")
    toc.append(("kc-tips", "방문 전 꿀팁"))
    return f"<!--kx:v1-->{out}<!--/kx:v1-->", toc


def build_lead(area, places, has_avoid):
    """'이번 주말에 이 코스 어떠세요?' 줄글 + 눈여겨볼 3곳. 장소 데이터(유형·요금·휴관 요일)에 있는 사실만 쓴다."""
    n = len(places)
    free = [p for p in places if g._is_free(p)]
    outdoor = [p for p in places if p.get("placeType") in ("실외", "실내외")]
    by_day = {}
    for p in places:
        for d in av.closed_days(p.get("hours")) if av else []:
            by_day.setdefault(d, []).append(p)
    v = zlib.crc32(area.encode("utf-8")) % 3
    s1 = (f"이번 주말, {area}에서 아이랑 어디부터 갈지 고민이세요?",
          f"주말에 {area}에서 아이랑 나들이를 계획 중이세요?",
          f"{area}에서 아이랑 하루를 보낼 곳을 찾고 계신가요?")[v]
    sents = [f"{s1} 이 코스는 {n}곳을 묶었어요."]
    if free:
        sents.append(f"요금 안내 기준으로 입장료가 없는 곳이 {len(free)}곳이라 비용 부담을 줄일 수 있어요.")
    if outdoor:
        sents.append(f"야외·실내+야외 장소가 {len(outdoor)}곳 섞여 있어서 날씨를 보고 순서를 정하는 게 좋아요.")
    else:
        sents.append("모두 실내 장소라 비 오는 날에도 계획을 바꾸지 않아도 돼요.")
    if by_day:
        d, lst = sorted(by_day.items(), key=lambda kv: (-len(kv[1]), "월화수목금토일".index(kv[0])))[0]
        sents.append(f"{d}요일에 쉬는 곳이 {len(lst)}곳이니 그날은 피해서 가세요.")
    if has_avoid:
        sents.append(f'헛걸음하기 쉬운 경우는 아래 <a href="#kc-avoid" style="{A}">이 코스, 이런 때는 맞지 않아요</a>에서 먼저 짚어 드려요.')
    html = (f'<h2 style="{H2}">🌤️ 이번 주말에 {esc(area)} 코스 어떠세요?</h2>'
            f'<p style="margin:0 0 10px;font-size:14px;color:#334155;line-height:1.8;word-break:keep-all">{" ".join(sents[:5])}</p>')
    # 눈여겨볼 3곳 — 한 줄씩(유형·요금·쉬는 요일만)
    rows = []
    for p in places[:3]:
        bits = [x for x in (p.get("placeType") or "").split()]
        if g._is_free(p):
            bits.append("입장료 없음")
        cd = av.closed_days(p.get("hours")) if av else []
        if cd:
            bits.append(av.day_label(cd) + " 휴관 안내")
        tail = (" — " + " · ".join(esc(b) for b in bits)) if bits else ""
        rows.append(f'<li style="{LI}">{names([p], 1)}{tail}</li>')
    if rows:
        html += (f'<p style="margin:0 0 4px;font-size:13px;font-weight:800;color:#1e293b">먼저 눈여겨볼 곳</p>'
                 f'<ul style="{UL}">' + "".join(rows) + "</ul>")
    return one_line(html)


def other_courses(slug_prefix, self_name):
    res = []
    for f in sorted(glob.glob(os.path.join(COURSE_DIR, slug_prefix + "-*.html"))):
        if os.path.basename(f) == self_name:
            continue
        try:
            t = re.search(r"<title>([^<]*)</title>", open(f, encoding="utf-8").read())
        except OSError:
            continue
        label = re.sub(r"\s*[-|]\s*HOHO PLAY.*$", "", t.group(1) if t else os.path.basename(f)).strip()
        res.append((label, "/blog/kids-course/" + os.path.basename(f)))
    return res


def build_tail(area, slug_prefix, self_name):
    out = ""
    toc = []
    if ml is not None and getattr(ml, "LATEST", None):
        items = "".join(
            f'<li style="{LI}"><a href="/blog/magazine/{int(pid)}.html" style="{A}">{esc(title)}</a> <span style="font-size:12px;color:#94a3b8">{esc(dt)}</span></li>'
            for pid, title, dt in ml.LATEST)
        out += (f'<h2 id="kc-mag" style="{H2}">호호매거진 최신 글</h2><ul style="{UL}">{items}</ul>'
                f'<p style="margin:0 0 12px"><a href="/blog/" style="{A};font-size:14px">매거진 전체 보기 →</a></p>')
        toc.append(("kc-mag", "호호매거진 최신 글"))
    links = [(f"🧭 {t}", u) for t, u in other_courses(slug_prefix, self_name)[:4]]  # 같은 시·도 코스는 최대 4개
    if os.path.exists(os.path.join(INDOOR_DIR, slug_prefix + ".html")):
        label = area.split()[0]
        links.append((f"☔ {label} 실내 나들이 장소 모음", f"/blog/indoor-kids/{slug_prefix}.html"))
    if links:
        out += (f'<h2 id="kc-more" style="{H2}">함께 보면 좋은 페이지</h2><ul style="{UL}">' +
                "".join(f'<li style="{LI}"><a href="{u}" style="{A}">{esc(t)}</a></li>' for t, u in links) + "</ul>")
        toc.append(("kc-more", "함께 보면 좋은 페이지"))
    if not out:
        return "", []
    return f"<!--ky:v1-->{out}<!--/ky:v1-->", toc


def tag_h2(page, regex, hid):
    """본문 소제목(h2) 하나에 id 를 붙인다(이미 있으면 그대로)."""
    if f'id="{hid}"' in page:
        return page
    pat = re.compile(r"<h2 style=(\"[^\"]*\")>(" + regex + r")</h2>")
    return pat.sub(lambda m: f'<h2 id="{hid}" style={m.group(1)}>{m.group(2)}</h2>', page, count=1)


def remove_comments(page):
    """맨 아래 댓글 칸과 댓글 스크립트를 뺀다. (공유 버튼·조회수 스크립트는 그대로)"""
    out = page
    start_tag = '<div style="padding:20px;background:#fff;border:1px solid #f1f5f9;border-radius:20px;margin-top:24px">'
    i = out.find(start_tag)
    if i != -1 and "💬 댓글" in out[i:i + 400]:
        depth, pos = 0, i
        for m in re.finditer(r"<(/?)div\b", out[i:]):
            depth += -1 if m.group(1) else 1
            if depth == 0:
                end = out.find(">", i + m.start()) + 1
                out = out[:i].rstrip(" \t") + out[end:]
                break
    a = out.find("        const COMMENTS_API")
    m = re.compile(r"\n {8}loadComments\(\);\n").search(out, a) if a != -1 else None  # 맨 바깥 호출(들여쓰기 8칸)만
    if a != -1 and m:
        keep = "        const INQUIRY_GAME_NAME = '커뮤니티 게시글';\n\n" if "INQUIRY_GAME_NAME" in out[a:m.start()] else ""
        out = out[:a] + keep + out[m.end():].lstrip("\n")
    return out


SHEET_TAG = '<script src="/festival/detail-sheet.js?v=20261130a" defer></script>\n'


def ensure_sheet_script(page):
    """장소 링크(/festival/detail/…)를 누르면 지도 페이지처럼 아래에서 위로 올라오는 팝업(바텀시트)이 뜨게 한다."""
    if "/festival/detail-sheet.js" in page or page.count("</body>") != 1:
        return page
    return page.replace("</body>", SHEET_TAG + "</body>", 1)


def apply(page, fname, by_id):
    if CONTENT_OPEN not in page:
        return page
    out = ensure_sheet_script(remove_comments(page))
    area = area_of(out)
    places = course_places(out, by_id)
    slug_prefix = fname.split("-")[0]

    # 기존 소제목에 이동용 id
    out = tag_h2(out, r"[^<]*코스 한눈에 보기", "kc-glance")
    out = tag_h2(out, r"[^<]*아이랑 갈만한 곳 \d+곳", "kc-places")
    out = tag_h2(out, r"[^<]*추천 동선과 방문 요령", "kc-route")
    out = tag_h2(out, r"[^<]*하루 일정 잡기", "kc-day")
    # FAQ 는 <!--kg:v1--> 안의 첫 소제목
    if 'id="kc-faq"' not in out:
        a = out.find("<!--kg:v1-->")
        if a != -1:
            m = re.compile(r"<h2 style=(\"[^\"]*\")>").search(out, a)
            if m:
                out = out[:m.start()] + f'<h2 id="kc-faq" style={m.group(1)}>' + out[m.end():]

    # 본문 칸(추천·꿀팁) — 추천 동선 앞(없으면 하루 일정·FAQ 앞)
    out = KX_RE.sub("", out)
    mid_html, mid_toc = build_mid(area, places) if places else ("", [])
    if mid_html:
        for anchor in ("<!--kr:v1-->", "<!--ko:v1-->", "<!--kg:v1-->", TAIL_ANCHOR):
            k = out.find(anchor)
            if k != -1:
                out = out[:k] + mid_html + out[k:]
                break

    # 본문 칸(매거진·함께 보면 좋은 페이지) — 맨 아래 버튼 줄 앞
    out = KY_RE.sub("", out)
    tail_html, tail_toc = build_tail(area, slug_prefix, fname)
    if tail_html:
        k = out.find(TAIL_ANCHOR)
        if k != -1:
            out = out[:k] + tail_html + out[k:]

    # 목차 — 첫 문단 바로 뒤
    out = KT_RE.sub("", out)
    labels = (("kc-glance", "코스 한눈에 보기"), ("kc-places", "장소별 안내"), ("kc-avoid", "이 코스, 이런 때는 맞지 않아요"), ("kc-rec", "이런 분께 추천"),
              ("kc-tips", "방문 전 꿀팁"), ("kc-route", "추천 동선과 방문 요령"), ("kc-day", "하루 일정 잡기"),
              ("kc-faq", "자주 묻는 질문"), ("kc-mag", "호호매거진 최신 글"), ("kc-more", "함께 보면 좋은 페이지"))
    present = [(i, lb) for i, lb in labels if f'id="{i}"' in out]
    if len(present) >= 3:
        li = "".join(f'<li style="margin:0 0 4px"><a href="#{i}" style="{A}">{n}. {esc(lb)}</a></li>' for n, (i, lb) in enumerate(present, 1))
        toc = (f'<!--kt:v1--><style>html{{scroll-behavior:smooth}}[id^="kc-"]{{scroll-margin-top:72px}}</style>'
               f'<details open style="{BOX}"><summary style="cursor:pointer;font-weight:900;color:#1e293b;font-size:15px">📑 목차</summary>'
               f'<ol style="margin:10px 0 0;padding-left:0;list-style:none;font-size:14px;line-height:1.8">{li}</ol></details>')
        if places:   # 질문형 도입 + 줄글 — 코스 소개 바로 아래 (장소 데이터에서만 만든다)
            toc += build_lead(area, places, 'id="kc-avoid"' in out)
        toc += '<!--/kt:v1-->'
        c = out.find(CONTENT_OPEN) + len(CONTENT_OPEN)
        p_end = out.find("</p>", c)
        if p_end != -1:
            p_end += len("</p>")
            out = out[:p_end] + toc + out[p_end:]
    return out


def main():
    dry = "--dry-run" in sys.argv
    with open(os.path.join(ROOT, "data", "kids_places.json"), encoding="utf-8") as f:
        by_id = {p["contentid"]: p for p in json.load(f)}
    files = [p for p in sorted(glob.glob(os.path.join(COURSE_DIR, "*.html"))) if not p.endswith("index.html")]
    changed = same = skipped = 0
    for path in files:
        with open(path, encoding="utf-8") as f:
            page = f.read()
        out = apply(page, os.path.basename(path), by_id)
        if out == page:
            same += 1
            if CONTENT_OPEN not in page:
                skipped += 1
            continue
        changed += 1
        if not dry:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(out)
    print("코스 글 %d개 / 수정 %d개 / 변경 없음 %d개(구조가 달라 건너뜀 %d개)" % (len(files), changed, same, skipped))
    return 0


if __name__ == "__main__":
    sys.exit(main())
