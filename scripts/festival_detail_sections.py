#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
축제·행사 상세페이지(festival/detail/{숫자}.html, "새 구조 + 목차" 페이지)에
아이랑 나들이 상세페이지(kids-*)에 적용한 것과 같은 정적 칸을 넣는 후처리 스크립트.

  1) 📰 호호매거진 최신 글 3개  → scripts/magazine_latest.py 의 LATEST 를 정적 HTML 로 고정
  2) 🧸 이곳에서 둘러볼 곳       → 근처 아이랑 나들이 장소를 정적 HTML 로 고정(요금·운영시간 줄 포함)
                                    (festival/nearby-pick.js 가 열 때 채우던 칸을 대신한다. 같은 계산식을 쓴다)
  3) ❓ 자주 묻는 질문            → 이 페이지에 이미 있는 값(기간·요금·프로그램·주최·문의·아이랑 포인트)만 질문 형태로 묶는다
  3-1) 🌤️ 이번 주말에 여기 어떠세요? 줄글 + ⚡ 핵심 정보 한눈에 + 전화·지도 버튼 → 사진 아래, 목차 위(진행 중·예정 행사만. 끝난 행사는 넣지 않고, 이미 있으면 걷어낸다)
  4) 번호·목차 다시 정리          → 그 페이지에 실제 있는 칸만 목차에 나오고 번호가 순서대로 다시 매겨진다

원칙: 이 페이지에 이미 적힌 사실만 쓴다. 값이 없으면 그 질문(칸)은 만들지 않는다. 지어낸 문장 없음.
      "이런 분께 추천·이곳 꿀팁·계절별·편의시설 한마디"는 축제 데이터(TourAPI)에 근거가 없어 넣지 않는다.
      <meta name="robots"> 등 head 는 건드리지 않는다(축제 페이지의 기존 설정 그대로).

여러 번 실행해도 결과가 같다(이미 정적이면 건너뜀). 새로 생긴 축제 페이지는 다시 실행하면 같은 모양이 된다.
  python3 scripts/festival_detail_sections.py [--dry-run]
"""
import html as _html
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

DETAIL_DIR = REPO_ROOT / "festival" / "detail"
PLACES_PATH = REPO_ROOT / "data" / "kids_places.json"

# 번호가 붙는 칸의 제목(<h2 class="pt-h2">N. 제목</h2>) — 어느 칸이든 같은 규칙으로 읽는다.
H2_NUM_RE = re.compile(r'<h2 class="pt-h2">(\d+)\.\s*([^<]*)</h2>')
TOC_RE = re.compile(r'(<details class="detail-card pt-toc"[^>]*>\s*<summary>[^<]*</summary>\s*<ol>)(.*?)(</ol>)', re.S)
CARD_ID_RE = re.compile(r'<div class="detail-card[^"]*" id="(pt-[A-Za-z0-9_-]+)">\s*<h2 class="pt-h2">(\d+)\.\s*([^<]*)</h2>')
ROW_RE = re.compile(r'<div class="detail-row"><div class="detail-label">([^<]*)</div><div class="detail-value">(.*?)</div></div>', re.S)
LOCATION_CARD_RE = re.compile(r'  <div class="detail-card" id="pt-s\d+">\s*<h2 class="pt-h2">\d+\.\s*위치</h2>')
NEARBY_MOUNT_RE = re.compile(r'\s*<script>window\.addEventListener\("load",function\(\)\{try\{if\(window\.HohoNearbyPick\)\{.*?\}\}catch\(e\)\{\}\}\);</script>', re.S)
MOUNT_LAT_RE = re.compile(r'lat:\s*(-?[0-9.]+)\s*,\s*lng:\s*(-?[0-9.]+)')
H1_RE = re.compile(r'<h1[^>]*>(.*?)</h1>', re.S)

_gen = None          # generate_kids_detail_pages 모듈(근처 나들이픽 계산식 재사용)
_places = None


def _load_gen():
    global _gen
    if _gen is None:
        import generate_kids_detail_pages as g
        _gen = g
    return _gen


def _load_places():
    global _places
    if _places is None:
        try:
            _places = json.loads(PLACES_PATH.read_text(encoding="utf-8"))
        except Exception:
            _places = []
    return _places


def _text(raw):
    """HTML 조각 → 보이는 글자(태그 제거, 엔티티 복원, 공백 정리)."""
    t = re.sub(r"<[^>]+>", " ", raw or "")
    return re.sub(r"\s+", " ", _html.unescape(t)).strip()


def _rows(page):
    out = {}
    for lab, val in ROW_RE.findall(page):
        out.setdefault(_text(lab), _text(val))
    return out


def _esc(s):
    return _html.escape(s, quote=False)


def _no_info(v):
    return (not v) or v in ("정보 없음", "-", "해당 없음")


# ----------------------------------------------------------------------------- 자주 묻는 질문
def faq_html(page, title):
    g = _load_gen()
    rows = _rows(page)
    qa = []

    period = rows.get("기간", "")
    hours = rows.get("운영시간", "")
    if period:
        a = f"기간은 {period}이에요."
        if not _no_info(hours):
            a += " 운영시간: " + g._np_short(hours, limit=100)
        qa.append((f"{title}{g._josa(title, '은', '는')} 언제 열리나요?", a))

    fee = rows.get("이용요금", "")
    if not _no_info(fee):
        qa.append(("입장료나 이용요금은 얼마인가요?", g._np_short(fee, limit=140)))

    m = re.search(r'<div class="detail-card" id="pt-s\d+"><h2 class="pt-h2">\d+\.\s*프로그램</h2><div class="detail-overview">(.*?)</div></div>', page, re.S)
    if m:
        heads = []
        for line in _html.unescape(m.group(1)).splitlines():
            mm = re.match(r"^\s*\d+\.\s*(.{2,40}?)\s*$", line)
            if mm and mm.group(1) not in heads:
                heads.append(mm.group(1))
        if len(heads) >= 2:
            last = heads[:4][-1]
            qa.append(("어떤 프로그램이 있나요?", "소개된 프로그램은 " + ", ".join(heads[:4]) + (" 등이에요." if len(heads) > 4 else g._josa(last, "이에요.", "예요."))))

    sponsors, tel = rows.get("주최/주관", ""), rows.get("대표번호", "")
    parts = []
    if not _no_info(sponsors):
        uniq = []
        for s in [x.strip() for x in sponsors.split(" / ")]:
            if s and s not in uniq:
                uniq.append(s)
        parts.append("주최·주관은 " + " / ".join(uniq) + "예요.")
    if not _no_info(tel):
        parts.append("대표번호는 " + tel + "예요.")
    if parts:
        qa.append(("문의는 어디로 하면 되나요?", " ".join(parts)))

    m = re.search(r'<div class="kid-points"><b>[^<]*</b><ul>(.*?)</ul></div>', page, re.S)
    if m:
        pts = [_text(x) for x in re.findall(r"<li>(.*?)</li>", m.group(1), re.S)]
        pts = [p for p in pts if p]
        if pts:
            qa.append(("아이랑 가도 괜찮을까요?", " ".join(pts[:2])))

    place = rows.get("장소", "")
    if not _no_info(place) and len(qa) < 5:
        qa.append(("어디에서 열리나요?", place))

    qa = qa[:5]
    if len(qa) < 2:
        return ""
    body = "".join(
        '    <div style="padding:10px 0;border-bottom:1px solid #f1f5f9">'
        '<div style="font-size:14px;font-weight:800;color:#111;line-height:1.5">Q. ' + _esc(q) + '</div>'
        '<div style="font-size:14px;color:#334155;line-height:1.7;margin-top:4px;word-break:keep-all">A. ' + _esc(a) + '</div></div>\n'
        for q, a in qa)
    body += ('    <p style="font-size:12px;color:#94a3b8;line-height:1.6;margin:8px 0 0">이 페이지에 정리된 정보를 질문 형태로 다시 묶었어요. '
             '행사 일정·요금은 바뀔 수 있어 방문 전 공식 안내에서 한 번 더 확인해 주세요.</p>\n')
    return ('  <div class="detail-card" id="pt-faq">\n    <h2 class="pt-h2">0. ❓ 자주 묻는 질문</h2>\n' + body + '  </div>\n\n')


# ----------------------------------------------------------------------------- 번호·목차
def finalize(page):
    """번호를 위에서부터 다시 매기고, 목차를 이 페이지에 실제 있는 칸 기준으로 다시 만든다."""
    cnt = [0]

    def _num(m):
        cnt[0] += 1
        return '<h2 class="pt-h2">%d. %s</h2>' % (cnt[0], m.group(2))

    page = H2_NUM_RE.sub(_num, page)
    items = []
    for m in CARD_ID_RE.finditer(page):
        label = re.sub(r"^[^\w가-힣]+", "", m.group(3)).strip()
        items.append((m.start(), m.group(1), label))
    has_nearby = 'class="np-list"' in page and '<h2 class="np-title">' in page
    if has_nearby:
        cnt[0] += 1
        page = re.sub(r'<h2 class="np-title">(?:\d+\.\s*)?([^<]*)</h2>', lambda m: '<h2 class="np-title">%d. %s</h2>' % (cnt[0], m.group(1)), page, count=1)
        pos = page.find('id="nearby-pick"')
        items.append((pos, "nearby-pick", "이곳에서 둘러볼 곳"))
    items.sort()
    ol = "".join('<li><a href="#%s">%s</a></li>' % (sid, label) for _p, sid, label in items)
    page, n = TOC_RE.subn(lambda m: m.group(1) + ol + m.group(3), page, count=1)
    return page


# ----------------------------------------------------------------------------- 첫 화면 줄글 + 요약표 (진행 중·예정 행사)
FL_RE = re.compile(r"[ \t]*<!--fl:v1-->.*?<!--/fl:v1-->\n?", re.S)
PERIOD_RE = re.compile(r"📅\s*(\d{4})\.(\d{2})\.(\d{2})\s*~\s*(\d{4})\.(\d{2})\.(\d{2})")
TOC_OPEN_RE = re.compile(r'[ \t]*<details class="detail-card pt-toc"')
MAP_HREF_RE = re.compile(r'<a href="(https://map\.kakao\.com/link/map/[^"]+)"')
FL_STYLE = (
    "<style>"
    ".fl{margin:0 0 16px}.fl *{box-sizing:border-box;overflow-wrap:anywhere}"
    ".fl-btns{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px}"
    ".fl-btn{flex:1 1 120px;text-align:center;text-decoration:none;font-size:14px;font-weight:800;color:#1a73e8;background:#eef2ff;border-radius:12px;padding:11px 8px}"
    ".fl-card{background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:16px;margin:0 0 12px}"
    ".fl-h{font-size:15px;font-weight:800;color:#111;margin:0 0 8px}"
    ".fl-p{font-size:14.5px;line-height:1.8;color:#334155;margin:0;word-break:keep-all}"
    ".fl-row{display:flex;gap:10px;padding:9px 0;border-bottom:1px solid #f1f5f9;font-size:14px;line-height:1.55}"
    ".fl-row:last-child{border-bottom:none}.fl-k{flex:0 0 64px;font-weight:800;color:#1a73e8}"
    ".fl-v{flex:1 1 auto;min-width:0;color:#334155}.fl-v a{color:#1a73e8;font-weight:700;text-decoration:none}"
    "</style>"
)


def _today_kst():
    from datetime import datetime, timedelta, timezone
    return datetime.now(timezone(timedelta(hours=9))).strftime("%Y%m%d")


def _md(y, m, d):
    return "%d월 %d일" % (int(m), int(d))


def lead_html(page, title, today):
    """진행 중·예정 행사 첫 화면 블록. 이 페이지에 적힌 값(기간·운영시간·요금·장소·문의·프로그램 이름)만 쓴다."""
    mp = PERIOD_RE.search(page)
    if not mp:
        return ""
    y1, m1, d1, y2, m2, d2 = mp.groups()
    start, end = y1 + m1 + d1, y2 + m2 + d2
    if end < today:                       # 끝난 행사는 넣지 않는다
        return ""
    g = _load_gen()
    rows = _rows(page)
    josa = g._josa
    from datetime import date
    span = (date(int(y2), int(m2), int(d2)) - date(int(y1), int(m1), int(d1))).days

    place = rows.get("장소", "")
    addr_head = " ".join(re.split(r"\s+", place.split("·")[0].strip())[:2]) if not _no_info(place) else ""
    hours = rows.get("운영시간", "")
    fee = rows.get("이용요금", "")
    tel = rows.get("대표번호", "")

    # ---- 줄글 ----
    if start == end:
        when = f"{_md(y1, m1, d1)} 하루 열려요."
    elif span >= 150:
        when = f"{_md(y1, m1, d1)}부터 {_md(y2, m2, d2)}까지 길게 이어지는 행사예요."
    else:
        when = f"{_md(y1, m1, d1)}부터 {_md(y2, m2, d2)}까지 열려요."
    topic = _esc(title) + josa(title, "은", "는")
    v = sum(ord(c) for c in title) % 3
    where = _esc(addr_head)
    if where:
        s1 = (f"이번 주말, 아이랑 {where}에서 즐길 행사를 찾고 계신가요?",
              f"{where} 쪽으로 아이랑 나들이를 계획 중이세요?",
              f"주말에 아이랑 {where} 근처 행사를 찾고 있다면 어떠세요?")[v]
    else:
        s1 = ("이번 주말, 아이랑 갈 행사를 찾고 계신가요?", "주말에 아이랑 볼 만한 행사를 찾고 계세요?", "아이랑 나들이 갈 행사를 고민 중이세요?")[v]
    sents = [f"{s1} {topic} {when}"]
    f_txt = fee.strip()
    if not _no_info(f_txt):
        if "무료" in f_txt and len(f_txt) <= 20:
            sents.append("이용요금은 무료로 안내돼 있어요.")
        elif "상이" in f_txt and len(f_txt) <= 20:
            sents.append("요금은 프로그램마다 달라서 보고 싶은 프로그램의 요금을 따로 확인해야 해요.")
    h_txt = hours.strip()
    if not _no_info(h_txt) and len(h_txt) <= 40 and "상이" not in h_txt:
        sents.append(f"운영시간 안내: {_esc(h_txt)}" + ("" if h_txt[-1] in ".!?" else "."))
    mprog = re.search(r'<div class="detail-card" id="pt-s\d+"><h2 class="pt-h2">\d+\.\s*프로그램</h2><div class="detail-overview">(.*?)</div></div>', page, re.S)
    heads = []
    if mprog:
        for line in _html.unescape(mprog.group(1)).splitlines():
            mm = re.match(r"^\s*\d+\.\s*(.{2,40}?)\s*$", line)
            if mm and mm.group(1) not in heads:
                heads.append(mm.group(1))
    if len(heads) >= 2:
        sents.append("소개된 프로그램은 " + ", ".join(_esc(x) for x in heads[:3]) + (" 등이에요." if len(heads) > 3 else josa(heads[:3][-1], "이에요.", "예요.")))
    sents.append("일정과 요금은 바뀔 수 있으니 출발 전에 공식 안내를 한 번 더 확인해 주세요.")
    prose = ('  <div class="fl-card"><h2 class="fl-h">🌤️ 이번 주말에 여기 어떠세요?</h2>\n'
             '    <p class="fl-p">' + " ".join(sents[:5]) + '</p>\n  </div>\n')

    # ---- 요약표(값이 있는 줄만) ----
    tr = [("📅 기간", _esc(mp.group(0).replace("📅", "").strip()))]
    if not _no_info(h_txt):
        short = h_txt if len(h_txt) <= 70 else h_txt[:70].rstrip() + "…"
        tr.append(("⏰ 운영", _esc(short)))
    if not _no_info(f_txt):
        short = f_txt if len(f_txt) <= 60 else f_txt[:60].rstrip() + "…"
        tr.append(("💰 요금", _esc(short)))
    if not _no_info(place):
        tr.append(("📍 장소", _esc(place if len(place) <= 80 else place[:80].rstrip() + "…")))
    if not _no_info(tel):
        tr.append(("📞 문의", '<a href="tel:%s">%s</a>' % (_esc(re.sub(r"[^0-9+\-]", "", tel)), _esc(tel))))
    table = ('  <div class="fl-card"><h2 class="fl-h">⚡ 핵심 정보 한눈에</h2>\n'
             + "".join('    <div class="fl-row"><div class="fl-k">%s</div><div class="fl-v">%s</div></div>\n' % (k, v) for k, v in tr)
             + '  </div>\n') if len(tr) >= 2 else ""

    # ---- 버튼 ----
    b = []
    if not _no_info(tel):
        b.append('<a class="fl-btn" href="tel:%s">📞 전화하기</a>' % _esc(re.sub(r"[^0-9+\-]", "", tel)))
    mm = MAP_HREF_RE.search(page)
    if mm:
        b.append('<a class="fl-btn" href="%s" target="_blank" rel="noopener">🗺️ 지도에서 보기</a>' % mm.group(1))
    btns = ('  <div class="fl-btns">' + "".join(b) + '</div>\n') if b else ""

    # 끝난 뒤에는 스크립트가 이 블록을 숨긴다(페이지를 다시 만들지 않아도 된다)
    js = ('<script>(function(){try{var e=document.getElementById("flLead");if(!e)return;var n=new Date(Date.now()+9*3600*1000);'
          'var t=n.getUTCFullYear()*10000+(n.getUTCMonth()+1)*100+n.getUTCDate();if(t>parseInt(e.getAttribute("data-end"),10))e.style.display="none";}catch(x){}})();</script>')
    return ('  <!--fl:v1-->' + FL_STYLE + '\n  <div class="fl" id="flLead" data-end="%s">\n' % end + btns + prose + table + '  </div>\n  ' + js + '<!--/fl:v1-->\n')


def apply_lead(page, today=None):
    """(새 HTML, 바뀌었는지). 진행 중·예정 행사에만 블록을 넣고(이미 있으면 새로 만든 것으로 교체), 끝난 행사는 걷어낸다."""
    today = today or _today_kst()
    m_title = H1_RE.search(page)
    title = _text(m_title.group(1)) if m_title else ""
    block = lead_html(page, title, today) if title else ""
    base = FL_RE.sub("", page, count=1)
    if block:
        mt = TOC_OPEN_RE.search(base)
        if not mt:
            return page, False
        base = base[:mt.start()] + block + base[mt.start():]
    return base, base != page


# ----------------------------------------------------------------------------- 한 페이지 처리
def is_target(page):
    return "🎪 축제·행사" in page and 'class="detail-card pt-toc"' in page


def apply(page):
    """(새 HTML, 바뀐 항목 목록). 대상이 아니면 그대로."""
    if not is_target(page):
        return page, []
    changed = []
    new = page

    # 1) 호호매거진 최신 글
    try:
        import magazine_latest as ml
        new2, ch = ml.apply(new)
        if ch:
            new, changed = new2, changed + ["magazine"]
    except Exception as e:                       # 못 읽어도 나머지는 계속
        print("  (매거진 건너뜀: %s)" % e)

    # 2) 이곳에서 둘러볼 곳
    if 'class="np-list"' not in new:
        m_title = H1_RE.search(new)
        title = _text(m_title.group(1)) if m_title else ""
        m_cid = re.search(r'<a href="/festival/\?id=([^&"]+)', new)
        mt = MOUNT_LAT_RE.search(new)
        cid = (m_cid.group(1) if m_cid else "") or ""
        g = _load_gen()
        if mt and title and g.NEARBY_BLOCK_RE.search(new):
            me = {"contentid": cid or title, "title": title, "lat": float(mt.group(1)), "lng": float(mt.group(2))}
            block = g.nearby_html(_load_places(), me, cid)
            if 'class="np-list"' in block:
                new, n = g.NEARBY_BLOCK_RE.subn(lambda _m: block, new, count=1)
                if n:
                    new = NEARBY_MOUNT_RE.sub("", new, count=1)     # 정적으로 채웠으니 열 때 다시 채우는 스크립트는 뺀다
                    changed.append("nearby")

    # 3) 자주 묻는 질문 (위치 칸 바로 앞)
    if 'id="pt-faq"' not in new:
        m_title = H1_RE.search(new)
        title = _text(m_title.group(1)) if m_title else ""
        block = faq_html(new, title) if title else ""
        mloc = LOCATION_CARD_RE.search(new)
        if block and mloc:
            new = new[:mloc.start()] + block + new[mloc.start():]
            changed.append("faq")

    # 4) 번호·목차 — 위에서 뭔가 바뀐 경우에만 다시 만든다(변경 없는 페이지는 그대로 둔다)
    if changed:
        new = finalize(new)

    # 5) 첫 화면 줄글 + 요약표 (진행 중·예정 행사만 — 끝난 행사는 걷어낸다)
    new, lead_changed = apply_lead(new)
    if lead_changed:
        changed.append("lead")
    return new, changed


def main():
    dry = "--dry-run" in sys.argv
    files = sorted(DETAIL_DIR.glob("[0-9]*.html"))
    stat = {"target": 0, "changed": 0, "magazine": 0, "nearby": 0, "faq": 0, "lead": 0}
    for f in files:
        page = f.read_text(encoding="utf-8")
        if not is_target(page):
            continue
        stat["target"] += 1
        new, ch = apply(page)
        if ch and new != page:
            stat["changed"] += 1
            for c in ch:
                stat[c] += 1
            if not dry:
                f.write_text(new, encoding="utf-8")
    print("축제 상세페이지 대상 %(target)d개 / 바뀐 페이지 %(changed)d개 (매거진 %(magazine)d · 둘러볼 곳 %(nearby)d · FAQ %(faq)d · 첫 화면 %(lead)d)" % stat
          + (" [dry-run]" if dry else ""))


if __name__ == "__main__":
    main()
