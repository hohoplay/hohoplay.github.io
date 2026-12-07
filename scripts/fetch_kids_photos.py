# -*- coding: utf-8 -*-
"""아이랑 나들이 장소의 "사진 여러 장"을 TourAPI(detailImage2)로 받아 kids_places.json 의 "images" 에 채운다. (2026-12-08)

하는 일
  1) 장소마다 TourAPI 장소 번호(tourId)를 정한다 — 이미 저장돼 있으면 그대로, 없으면 fetch_kids_images.py 와 같은 키워드 검색·매칭으로 찾는다.
     (사진 칸에 엉뚱한 장소 사진이 들어가지 않게, 이름이 같거나 포함될 때만 쓴다. 이름이 다르면 건너뛰고 images 를 [] 로 표시한다.)
  2) 프록시 api/kids-images(festival-api-proxy)에서 그 장소의 사진 목록을 받는다.
  3) 공공누리 유형이 Type1(출처표시)·Type3(출처표시+변경금지)인 사진만 남긴다 → "images": [사진 주소, ...] (대표 사진과 같은 것은 뺌, 최대 6장).
     상세페이지는 이 중 4장까지 "📷 사진" 칸(위치 칸 위)에 보여 준다.
  4) 대표 사진(image)이 없는 장소는 받은 첫 사진을 대표 사진으로 쓴다.

안전장치
  - imageBlocked 가 true 인 장소, hidden 인 장소는 건너뛴다(사진을 일부러 비워 둔 곳).
  - 이미 "images" 가 있는 장소는 다시 조회하지 않는다(여러 번 실행해도 안전). 다시 받고 싶으면 그 장소의 images 를 지우거나 FORCE=1 로 실행한다.
  - 조회가 실패(네트워크·프록시 오류)한 장소는 표시하지 않아 다음 실행 때 다시 시도한다.
  - 프록시에 api/kids-images 가 아직 배포되지 않았으면(404) 안내만 하고 아무것도 바꾸지 않은 채 정상 종료한다 → 기존 자동화를 깨지 않는다.

사용:  python3 scripts/fetch_kids_photos.py [kids_places.json 경로] [시작 contentid(예: kids-0603)]
환경변수: KIDS_IMAGE_PROXY_URL (기존과 같은 값 — 끝의 kids-image-search 를 kids-images 로 바꿔 호출한다)
          KIDS_IMAGES_PROXY_URL (선택: 사진 목록 프록시 주소를 직접 지정)  FORCE=1 (images 가 있어도 다시 조회)
"""
import json
import os
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_kids_images import pick_best_match, region_tokens, search_keyword  # noqa: E402

SEARCH_URL = os.environ.get("KIDS_IMAGE_PROXY_URL", "")
IMAGES_URL = os.environ.get("KIDS_IMAGES_PROXY_URL", "") or re.sub(r"kids-image-search/?$", "kids-images", SEARCH_URL)
ALLOWED_TYPES = ("Type1", "Type3")   # 공공누리 1유형(출처표시)·3유형(출처표시+변경금지) — 사진을 고치지 않고 출처와 함께 보여 주므로 쓸 수 있다
MAX_STORE = 6
FORCE = os.environ.get("FORCE", "") == "1"
RECHECK_DAYS = 60        # [ADD] 2026-12-08: TourAPI 에 없던 장소("tourChecked")는 이 기간 안에는 다시 검색하지 않는다(실행 시간·API 호출 절약)


def _recently_checked(p):
    """"tourChecked": "YYYY-MM-DD" — 검색이 정상으로 끝났는데 맞는 TourAPI 장소가 없던 날짜. 60일이 지나면 다시 찾아본다(새로 등록됐을 수 있어서)."""
    v = str(p.get("tourChecked") or "").strip()
    try:
        d = date.fromisoformat(v)
    except ValueError:
        return False
    return date.today() - d < timedelta(days=RECHECK_DAYS)


FAIL_STREAK_MAX = 8      # [ADD] 2026-12-08: 검색·사진 조회가 이만큼 연달아 실패하면(API 호출 한도 초과·프록시 장애 등) 남은 장소를 붙잡고 있지 않고 멈춘다
_fail_logged = [0]


def _log_fail(what, reason):
    """실패 이유를 처음 3번만 찍는다(원인 파악용 — 장소마다 찍으면 로그가 너무 길어진다)."""
    if _fail_logged[0] < 3:
        _fail_logged[0] += 1
        print(f"  [실패] {what}: {str(reason)[:300]}")


def search_strict(keyword):
    """키워드 검색. 성공하면 리스트(비어 있어도 성공), 실패(네트워크·프록시 오류)하면 None — "없음"과 "실패"를 구분하려고 따로 만들었다."""
    last = None
    for attempt in (1, 2):
        try:
            res = requests.get(SEARCH_URL, params={"keyword": keyword}, timeout=10)
            try:
                data = res.json()
            except ValueError:
                data = None
            if res.ok and isinstance(data, dict) and "error" not in data:
                return data.get("items", [])
            last = f"HTTP {res.status_code} {(data or {}).get('error') or res.text[:200]}"
        except requests.exceptions.RequestException as e:
            last = e
        time.sleep(2 * attempt)
    _log_fail(f"'{keyword}' 키워드 검색", last)
    return None


def _norm(u):
    u = (u or "").strip()
    return ("https://" + u[7:]) if u.startswith("http://") and "visitkorea.or.kr" in u else u


def _key(u):
    return re.sub(r"^https?:", "", (u or "").strip())


def _title_ok(our_title, it_title):
    clean = re.sub(r"\s*\([^)]*\)\s*$", "", our_title or "").strip() or (our_title or "")
    t = (it_title or "").strip()
    return bool(clean) and bool(t) and (clean == t or clean in t or t in clean)


class ProxyMissing(Exception):
    pass


def fetch_images(content_id):
    """프록시에서 사진 목록. 성공하면 리스트(비어 있을 수 있음), 실패하면 None, 엔드포인트가 없으면 ProxyMissing."""
    last = None
    for attempt in (1, 2):
        try:
            res = requests.get(IMAGES_URL, params={"contentId": content_id}, timeout=15)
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
    _log_fail(f"contentId={content_id} 사진 조회", last)
    return None


def save(path, places):
    tmp = path.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(places, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def main():
    if not SEARCH_URL:
        print("KIDS_IMAGE_PROXY_URL 환경변수가 없어 건너뜁니다.")
        return
    data_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "data" / "kids_places.json"
    from_id = sys.argv[2].strip() if len(sys.argv) > 2 else ""
    with open(data_path, "r", encoding="utf-8") as f:
        places = json.load(f)

    stat = {"done": 0, "photos": 0, "hero_filled": 0, "mismatch": 0, "no_match": 0, "no_photo": 0, "fail": 0, "skipped_type": 0}
    todo = [p for p in places
            if p.get("title") and not p.get("hidden") and not p.get("imageBlocked")
            and (FORCE or not isinstance(p.get("images"), list))
            and (FORCE or isinstance(p.get("images"), list) or not _recently_checked(p))
            and not (from_id and str(p.get("contentid", "")) < from_id)]
    print(f"사진 목록 조회 대상 {len(todo)}곳 (전체 {len(places)}곳)")

    streak = 0
    aborted = False
    try:
        for n, p in enumerate(todo, 1):
            if streak >= FAIL_STREAK_MAX:
                aborted = True
                break
            title, addr = p["title"], p.get("addr", "")
            tour_id = str(p.get("tourId") or "").strip()
            if not tour_id:
                clean = re.sub(r"\s*\([^)]*\)\s*$", "", title).strip() or title
                items = search_strict(clean)
                time.sleep(0.3)
                if items is None:
                    stat["fail"] += 1          # 검색 자체가 실패 → 표시하지 않고 다음 실행 때 다시 시도
                    streak += 1
                    continue
                streak = 0
                best = pick_best_match(items, addr, title) if items else None
                if not best:
                    p["tourChecked"] = date.today().isoformat()    # 검색은 정상인데 맞는 장소가 없음 → 표시해 두고 60일 동안 다시 찾지 않는다
                    stat["no_match"] += 1
                    continue
                ok_region = (not region_tokens(addr)) or bool(region_tokens(best.get("addr1", "")) & region_tokens(addr))
                if not (_title_ok(title, best.get("title")) and ok_region and best.get("contentid")):
                    print(f"[{n}/{len(todo)}] {title} — 이름·지역이 달라 건너뜀 (TourAPI: {best.get('title')} / {best.get('addr1')})")
                    p["images"] = []
                    stat["mismatch"] += 1
                    continue
                tour_id = str(best["contentid"])
                p["tourId"] = tour_id
                if best.get("contenttypeid"):
                    p["tourTypeId"] = str(best["contenttypeid"])

            items = fetch_images(tour_id)
            time.sleep(0.3)
            if items is None:
                stat["fail"] += 1
                streak += 1
                continue
            streak = 0

            urls = []
            for it in items:
                u = _norm(it.get("url"))
                if not u:
                    continue
                if (it.get("type") or "") not in ALLOWED_TYPES:
                    stat["skipped_type"] += 1
                    continue
                if _key(u) not in {_key(x) for x in urls}:
                    urls.append(u)

            hero = (p.get("image") or "").strip()
            if not hero and urls:
                p["image"] = urls.pop(0)       # 대표 사진이 없던 장소: 첫 사진을 대표로
                stat["hero_filled"] += 1
            urls = [u for u in urls if _key(u) != _key(p.get("image"))][:MAX_STORE]
            p["images"] = urls
            stat["done"] += 1
            stat["photos"] += len(urls)
            if urls:
                print(f"[{n}/{len(todo)}] {title} — 사진 {len(urls)}장")
            else:
                stat["no_photo"] += 1
            if n % 50 == 0:
                save(data_path, places)
    except ProxyMissing:
        print("프록시에 api/kids-images 가 아직 배포되지 않았습니다(404). 이번에는 아무것도 바꾸지 않고 끝냅니다.")
        return
    finally:
        pass

    save(data_path, places)
    if aborted:
        print(f"\n[중단] 검색·사진 조회가 {FAIL_STREAK_MAX}번 연달아 실패해서 남은 장소는 건너뛰고 끝냅니다(이미 받은 결과는 저장했어요).")
        print("       위의 [실패] 이유를 확인하세요. 'LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR' 이면 TourAPI 하루 호출 한도를 넘은 것이라 내일 다시 실행하면 됩니다.")
    print(f"\n완료: 처리 {stat['done']}곳 · 새로 담은 사진 {stat['photos']}장 · 사진 없음 {stat['no_photo']}곳 · 대표 사진 채움 {stat['hero_filled']}곳")
    print(f"      건너뜀: 이름·지역 불일치 {stat['mismatch']}곳, 검색 결과 없음 {stat['no_match']}곳(60일 동안 다시 찾지 않음), 조회 실패 {stat['fail']}곳, 이용조건(공공누리) 제외 사진 {stat['skipped_type']}장")


if __name__ == "__main__":
    main()
