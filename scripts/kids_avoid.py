# -*- coding: utf-8 -*-
"""'안 해도 되는 것 · 이런 날은 패스' 문장을 장소 데이터에서 만든다. (2026-12-01)

원칙
  - 문장은 장소 JSON(placeType·costTag·fee·hours·ageWarning·parking/parkingNote·desc)에 적힌 사실에서만 만든다.
  - 데이터가 없으면 그 문장은 만들지 않는다(예약 불필요·주차 무료 같은 말을 일괄로 쓰지 않는다).
  - 같은 뜻의 문장을 3가지로 두고 contentid 로 돌려 쓴다(수백 곳에 똑같은 문장이 반복되지 않게).
  - 직접 가 본 평가("가 보니 별로였어요")는 쓰지 않는다.

쓰는 곳: generate_indoor_region_pages.py(지역 페이지 카드·꿀팁) · kids_course_sections.py(코스 글)
         · generate_kids_detail_pages.py(상세페이지)
"""
import re
import zlib

_DAYS = "월화수목금토일"
_D1 = "[" + _DAYS + "]요일|[" + _DAYS + "]"
_CLOSED_RE = re.compile(
    r"(?:매주\s*|(?<![가-힣0-9]))((?:" + _D1 + r")(?:\s*[·,/]\s*(?:" + _D1 + r"))*)\s*(?:정기\s*)?(?:휴관|휴무)")
_CLOSED2_RE = re.compile(  # "매주 월요일, 1월 1일, 설·추석 연휴 휴관"처럼 다른 휴관일이 뒤에 이어지는 안내
    r"매주\s*((?:" + _D1 + r")(?:\s*[·,/]\s*(?:" + _D1 + r"))*)(?:\s*[,·]\s*[^,.;/()]{1,12}){1,3}\s*(?:정기\s*)?(?:휴관|휴무)")
_MON_OPEN_RE = re.compile(r"월요일(에도|도)\s*(운영|개관)|월요일\s*정상\s*운영")
_LAST_RE = re.compile(r"(?:입장\s*마감|마지막\s*입장)\s*[:~]?\s*(\d{1,2}:\d{2}|\d{1,2}시(?:\s*\d{1,2}분)?)")
_LAST_ANY = re.compile(r"입장\s*마감|마지막\s*입장")
_TRIVIAL_PK = re.compile(r"^(?:주차\s*)?(?:무료|유료)(?:\s*주차)?$|^주차\s*(?:무료|유료)$|^무료\s*주차$|^주차요금\s*무료$")

PASS_KINDS = ("closed", "booking", "last", "rain")  # '이런 날은 패스' 라벨 쪽


def _pick(variants, cid, salt):
    return variants[zlib.crc32((str(cid) + salt).encode("utf-8")) % len(variants)]


def _cut(text, limit):
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(t) <= limit:
        return t
    for sep in (". ", " · ", ", ", "; ", " (", " / "):
        i = t.rfind(sep, 0, limit)
        if i >= limit // 2:
            return t[:i].rstrip(" ,;·/(")
    return t[:limit].rstrip(" ,;·/(") + "…"


def _sentence(t):
    t = t.strip()
    return t if re.search(r"[.!?요다]$", t) else t + "."


def _route_closed_days(hours):
    """add_kids_course_route.py 의 휴관 요일 판독(코스 글 '쉬는 요일' 표가 쓰는 것). 못 읽으면 빈 목록."""
    try:
        import add_kids_course_route as _ar  # noqa: PLC0415 — 같은 scripts 폴더. 없거나 실패하면 아래 정규식 결과만 쓴다.
        days, _ok = _ar.closed_days(hours)
        return [d for d in _DAYS if d in days]
    except Exception:  # noqa: BLE001
        return []


def closed_days(hours):
    """운영시간 글에서 '○요일 휴관/휴무'로 안내된 요일 글자 목록(예: ['월'])."""
    # [FIX] 2026-12-25: 코스 글 도입부("월요일에 쉬는 곳이 N곳")와 '쉬는 요일' 표가 서로 다른 판독기를 써서
    # 개수가 달랐다(부산 부산진구: 도입부 1곳, 표 2곳). "매주 월요일(…), 1월 1일, 설·추석 연휴(…), 선거일 … 휴관"처럼
    # 휴관일이 길게 이어지는 안내는 아래 정규식이 못 읽는 경우가 있어, 표와 같은 판독기가 읽은 요일을 우선 쓴다.
    r = _route_closed_days(hours)
    if r:
        return r
    h = _MON_OPEN_RE.sub("", hours or "")
    out = []
    for rx in (_CLOSED_RE, _CLOSED2_RE):
        for m in rx.finditer(h):
            before = h[max(0, m.start() - 14):m.start()]
            if re.search(r"[~\-–]\s*$", before) or re.search(r"째|격주|매월|월\s*\d\s*회", before):
                continue            # "월~목 휴무"(범위)·"매월 셋째 주 월요일"(매주가 아님)은 요일을 단정하지 않는다
            for d in re.findall("[" + _DAYS + "]", m.group(1).replace("요일", "")):
                if d not in out:
                    out.append(d)
    return out


def day_label(days):
    return "·".join(days) + "요일" if days else ""


def needs_booking(p):
    txt = " ".join(str(p.get(k) or "") for k in ("hours", "fee", "desc"))
    pos = len(re.findall("예약", txt))
    neg = len(re.findall(r"예약\s*(불필요|없이)", txt))
    return pos > neg


def avoid_items(p):
    """[(kind, 문장)] — 우선순위 순. kind: age·closed·booking·last·parking·rain·fee"""
    cid = p.get("contentid", "")
    out = []

    aw = str(p.get("ageWarning") or "").strip()
    if aw:
        out.append(("age", _sentence(_cut(aw, 110))))

    days = closed_days(p.get("hours"))
    if days:
        d = day_label(days)
        out.append(("closed", _pick((
            f"{d} 휴관이에요. 그날 가면 헛걸음이니 다른 요일로 잡으세요.",
            f"{d}에는 문을 닫아요. 그날 나들이라면 다른 곳을 고르세요.",
            f"{d}은 쉬는 날이에요. 이날만은 패스하세요.",
        ), cid, "c")))

    _txt = " ".join(str(p.get(k) or "") for k in ("hours", "fee", "desc"))
    if needs_booking(p) and (re.search(r"예약\s*(?:필수|제(?![가-힣])|필요(?!\s*(?:없|여부|할 수)))|사전\s*예약", _txt)
                                  and not re.search(r"예약\s*(?:필요\s*없|불필요|없이|필수\s*아님|필수는\s*아님)", _txt)):
        out.append(("booking", _pick((
            "예약이 필요해요. 예약 없이 가면 못 들어갈 수 있으니 미리 예약하세요.",
            "예약 필수로 안내돼요. 당일 즉흥 방문은 패스하세요.",
        ), cid, "b")))
    elif needs_booking(p):
        # 예약 안내가 있지만 '필수'라고 단정할 수 없는 경우(일부 프로그램만 예약·예약 가능 표시·숙박 예약 등)는 확인을 권하는 말만 쓴다.
        if re.search(r"예약\s*(?:필요\s*없|불필요|없이)", _txt):
            out.append(("booking", "일부 프로그램은 예약이 필요할 수 있어요. 가려는 프로그램의 예약 여부를 먼저 확인하세요."))
        else:
            out.append(("booking", _pick((
                "예약 안내가 있어요. 가기 전에 예약이 필요한지 확인하세요.",
                "예약 관련 안내가 있어요. 현장 방문만 믿지 말고 미리 확인하세요.",
            ), cid, "b")))

    hours = str(p.get("hours") or "")
    m = _LAST_RE.search(hours)
    if m:
        t = re.sub(r"\s+", "", m.group(1))
        out.append(("last", f"입장은 {t}에 마감돼요. 문 닫는 시간만 믿고 늦게 가면 못 들어갈 수 있어요."))
    elif _LAST_ANY.search(hours):
        out.append(("last", "입장 마감이 문 닫는 시간보다 일러요. 늦은 오후에는 패스하세요."))

    pk = str(p.get("parking") or "").strip()
    pkn = str(p.get("parkingNote") or "").strip()
    if pk in ("free", "paid"):
        note = "" if (not pkn or _TRIVIAL_PK.match(pkn)) else " " + _sentence(_cut(pkn, 70))
        if pk == "free":
            out.append(("parking", _pick(("주차비는 걱정 안 해도 돼요.", "주차는 무료예요."), cid, "p") + note))
        else:
            out.append(("parking", _pick(("주차는 유료예요.", "주차비가 들어요."), cid, "p") + note))

    pt = str(p.get("placeType") or "").strip()
    if pt == "실내외":
        out.append(("rain", _pick((
            "비 오는 날엔 야외 구간은 접어 두세요. 건물 안 위주로만 보면 돼요.",
            "비가 오면 야외까지 다 보겠다는 욕심은 내려놓으세요. 실내 위주로 보세요.",
            "비 오는 날 야외 구간은 닫히거나 미끄러울 수 있어요. 그날은 건물 안만 보세요.",
        ), cid, "r")))
    elif pt == "실외":
        out.append(("rain", _pick((
            "비 오는 날엔 맞지 않아요. 야외 장소라 우천 시엔 다른 곳으로 바꾸세요.",
            "비·미세먼지 심한 날엔 패스하세요. 야외에서 보내는 곳이에요.",
            "우산 쓰고 갈 곳은 아니에요. 비 오는 날엔 실내 장소로 바꾸세요.",
        ), cid, "r")))

    cost = str(p.get("costTag") or "").strip()
    fee = re.sub(r"\s+", " ", re.sub(r"\s*[（(][^)）]*(?:기준|확인)[^)）]*[)）]\s*$", "", str(p.get("fee") or ""))).strip()
    fee = fee if 0 < len(fee) <= 60 and "확인" not in fee else ""   # 길어서 잘라야 하면 일부만 보이는 오해가 생기므로 쓰지 않는다
    if cost == "완전무료":
        out.append(("fee", _pick(("입장료 걱정은 안 해도 돼요.", "입장료 때문에 망설이지 않아도 돼요."), cid, "f")))
    elif cost == "유료":
        out.append(("fee", "무료 입장이 아니에요. " + (_sentence(fee) if fee else "요금은 방문 전에 한 번 더 확인하세요.")))
    elif cost.startswith("유료(일부"):
        out.append(("fee", "일부 무료 조건이 있어요. 해당되는지 먼저 확인하세요." + (" " + _sentence(fee) if fee else "")))
    order = {k: i for i, k in enumerate(("closed", "booking", "last", "rain", "age", "parking", "fee"))}
    return sorted(out, key=lambda kv: order[kv[0]])


def card_note(p, limit=2):
    """지역 페이지 카드용: (라벨, 문장들). 쓸 말이 없으면 None."""
    items = avoid_items(p)[:limit]
    if not items:
        return None
    label = "이런 날은 패스" if items[0][0] in PASS_KINDS else "미리 알아두세요"
    return label, [t for _k, t in items]
