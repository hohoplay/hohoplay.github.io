# -*- coding: utf-8 -*-
"""TourAPI 사진이 부족한 장소를 한국관광콘텐츠랩 "관광사진 갤러리"(PhotoGalleryService1)로 보충한다. (2026-12-08)

순서: scripts/fetch_kids_photos.py(TourAPI 장소별 사진) 다음에 돌린다. 이 스크립트는
  1) "images" 가 3장 미만인 장소만 대상으로 한다(이미 충분한 곳은 호출하지 않는다).
  2) 장소 이름으로 갤러리 키워드검색(gallerySearchList1) → 제목이 같거나 포함되고 촬영 장소가 우리 주소와 맞는 갤러리만 고른다.
     (같은 제목이 여러 지역 사진을 한데 묶을 수 있어, 사진마다 촬영 장소도 다시 확인한다.)
  3) 그 갤러리의 사진 목록(galleryDetailList1)을 받아 "images" 에 {"url", "by"(촬영자), "src":"gallery"} 로 덧붙인다(전체 최대 6장).
  4) 대표 사진(image)이 없던 장소는 첫 사진을 대표 사진으로 쓰고 imageBy·imageSrc 를 함께 적는다(상세페이지 하단 출처에 촬영자가 표시된다).
  - 사진 주소는 http → https 로 바꿔 저장한다. 이미 있는 사진(대표·images)과 같은 것은 넣지 않는다.

안전장치
  - hidden·imageBlocked 장소는 건너뛴다. 한 번 확인한 장소는 "galleryChecked": true 로 표시해 다시 호출하지 않는다(FORCE=1 이면 다시).
  - 호출이 실패(네트워크·프록시 오류)한 장소는 표시하지 않아 다음 실행 때 다시 시도한다.
  - 프록시에 api/kids-photo-gallery 가 없으면(404) 안내만 하고 아무것도 바꾸지 않은 채 정상 종료한다.
  - 한국관광콘텐츠랩 이용 조건은 사진마다 항목이 없어 따로 확인해야 한다 → 워크플로에서는 "use_gallery" 를 직접 켰을 때만 돌린다.

사용:  python3 scripts/fetch_kids_gallery.py [kids_places.json 경로]
환경변수: KIDS_IMAGE_PROXY_URL (기존과 같은 값 — 끝의 kids-image-search 를 kids-photo-gallery 로 바꿔 호출)
          KIDS_GALLERY_PROXY_URL (선택: 직접 지정)  FORCE=1
"""
import json
import os
import re
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_kids_images import region_tokens  # noqa: E402

SEARCH_URL = os.environ.get("KIDS_IMAGE_PROXY_URL", "")
GALLERY_URL = os.environ.get("KIDS_GALLERY_PROXY_URL", "") or re.sub(r"kids-image-search/?$", "kids-photo-gallery", SEARCH_URL)
MAX_STORE = 6
NEED_BELOW = 3          # images 가 이만큼 미만인 장소만 보충
FORCE = os.environ.get("FORCE", "") == "1"
FAIL_STREAK_MAX = 8     # 연달아 이만큼 실패하면 API 쪽 문제(일일 제한·활용신청 미승인 등)로 보고 중단한다
SIDO_SUFFIX = ("특별시", "광역시", "특별자치시", "특별자치도", "도")


class ProxyMissing(Exception):
    pass


class ApiDown(Exception):
    pass


def call(params):
    """성공하면 items 리스트, 실패하면 None, 엔드포인트가 없으면 ProxyMissing."""
    last = None
    for attempt in (1, 2):
        try:
            res = requests.get(GALLERY_URL, params=params, timeout=15)
            if res.status_code == 404:
                raise ProxyMissing()
            try:
                data = res.json()
            except ValueError:
                data = None
            if res.ok and isinstance(data, dict) and "error" not in data:
                return data.get("items", [])
            last = (data or {}).get("error") or res.text[:150]
        except ProxyMissing:
            raise
        except requests.exceptions.RequestException as e:
            last = e
        time.sleep(2 * attempt)
    _log_fail(params, last)
    return None


_FAILS = []


def _log_fail(params, why):
    _FAILS.append(str(why))
    if len(_FAILS) <= 3:                      # 같은 오류가 수백 줄 나오지 않게 처음 3건만 보여 준다
        print(f"  [실패] {params} 조회 오류: {why}")


def _clean(title):
    return re.sub(r"\s*\([^)]*\)\s*$", "", title or "").strip() or (title or "")


def _squash(s):
    return re.sub(r"\s+", "", s or "")


def title_match(our_title, gal_title):
    """'exact' | 'part' | ''. 공백 차이는 무시한다(예: '곡교천 은행나무길' = '곡교천은행나무길')."""
    a, b = _squash(_clean(our_title)), _squash(gal_title)
    if not a or not b:
        return ""
    if a == b:
        return "exact"
    if len(a) >= 3 and len(b) >= 3 and (a in b or b in a):
        return "part"
    return ""


def loc_ok(loc, addr, strong):
    """촬영 장소가 우리 주소와 맞는지. 장소가 비어 있으면 제목이 완전히 같을 때(strong)만 인정한다."""
    loc = (loc or "").strip()
    if not loc:
        return strong
    ltoks, atoks = region_tokens(loc), region_tokens(addr)
    if not ltoks:
        return False
    finer = {t for t in ltoks if not t.endswith(SIDO_SUFFIX)}      # 시·군·구 단위 표기가 있으면 그것이 겹쳐야 한다
    if finer:
        return bool(finer & atoks)
    first_a = (addr or "").split(" ")[0][:2]
    return any(t[:2] == first_a for t in ltoks)                   # 시·도만 적힌 경우 시·도 앞 두 글자 비교


def _https(u):
    u = (u or "").strip()
    return ("https://" + u[7:]) if u.startswith("http://") and "visitkorea.or.kr" in u else u


def _key(u):
    return re.sub(r"^https?:", "", (u.get("url") if isinstance(u, dict) else u) or "").strip()


def save(path, places):
    tmp = path.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(places, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def main():
    if not SEARCH_URL and not os.environ.get("KIDS_GALLERY_PROXY_URL"):
        print("KIDS_IMAGE_PROXY_URL 환경변수가 없어 건너뜁니다.")
        return
    data_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "data" / "kids_places.json"
    with open(data_path, "r", encoding="utf-8") as f:
        places = json.load(f)

    stat = {"checked": 0, "added_places": 0, "photos": 0, "hero": 0, "no_gallery": 0, "fail": 0}
    todo = [p for p in places
            if p.get("title") and not p.get("hidden") and not p.get("imageBlocked")
            and (FORCE or not p.get("galleryChecked"))
            and len(p.get("images") or []) < NEED_BELOW]
    print(f"갤러리 보충 대상 {len(todo)}곳 (전체 {len(places)}곳)")

    streak = 0
    try:
        for n, p in enumerate(todo, 1):
            title, addr = p["title"], p.get("addr", "")
            found = call({"keyword": _clean(title), "numOfRows": 10})
            time.sleep(0.3)
            if found is None:
                stat["fail"] += 1
                streak += 1
                if streak >= FAIL_STREAK_MAX:
                    raise ApiDown()
                continue
            streak = 0
            stat["checked"] += 1

            cands = []
            for it in found:
                m = title_match(title, it.get("title"))
                if m and loc_ok(it.get("location"), addr, m == "exact"):
                    cands.append((0 if m == "exact" else 1, it))
            if not cands:
                p["galleryChecked"] = True
                stat["no_gallery"] += 1
                continue
            cands.sort(key=lambda x: x[0])
            gal_title = cands[0][1]["title"]
            strong = title_match(title, gal_title) == "exact"

            photos = call({"title": gal_title, "numOfRows": 10})
            time.sleep(0.3)
            if photos is None:
                stat["fail"] += 1
                streak += 1
                if streak >= FAIL_STREAK_MAX:
                    raise ApiDown()
                continue
            streak = 0

            have = {_key(x) for x in (p.get("images") or [])} | {_key(p.get("image") or "")}
            new = []
            for it in photos:
                u = _https(it.get("url"))
                if not u or _key(u) in have or not loc_ok(it.get("location"), addr, strong):
                    continue
                have.add(_key(u))
                new.append({"url": u, "by": (it.get("by") or "").strip(), "src": "gallery"})

            p["galleryChecked"] = True
            if not new:
                stat["no_gallery"] += 1
                continue
            if not (p.get("image") or "").strip():
                h = new.pop(0)
                p["image"], p["imageBy"], p["imageSrc"] = h["url"], h["by"], "gallery"
                stat["hero"] += 1
            imgs = list(p.get("images") or []) + new
            p["images"] = imgs[:MAX_STORE]
            stat["added_places"] += 1
            stat["photos"] += len(new)
            print(f"[{n}/{len(todo)}] {title} ← 갤러리 '{gal_title}' 사진 {len(new)}장 추가")
            if n % 50 == 0:
                save(data_path, places)
    except ApiDown:
        print(f"\n연달아 {FAIL_STREAK_MAX}번 실패해서 중단합니다. 마지막 오류: {_FAILS[-1] if _FAILS else '알 수 없음'}")
        print("  → '(22)'·'LIMITED NUMBER' 면 일일 요청 제한(내일 0시 이후 재시도), '등록되지 않은'·'SERVICE KEY' 계열이면 관광사진정보 활용신청 확인이 필요합니다.")
    except ProxyMissing:
        print("프록시에 api/kids-photo-gallery 가 아직 배포되지 않았습니다(404). 이번에는 아무것도 바꾸지 않고 끝냅니다.")
        return

    save(data_path, places)
    print(f"\n완료: 확인 {stat['checked']}곳 · 사진을 덧붙인 장소 {stat['added_places']}곳(사진 {stat['photos']}장) · 대표 사진 채움 {stat['hero']}곳")
    print(f"      맞는 갤러리 없음 {stat['no_gallery']}곳, 조회 실패 {stat['fail']}곳(다음 실행 때 다시 시도)")


if __name__ == "__main__":
    main()
