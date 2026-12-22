# -*- coding: utf-8 -*-
"""
아이랑 나들이 장소별 "가까운 버스 정류장·경유 노선" 수집 스크립트 (국토교통부 TAGO 버스정류소정보 API)

만드는 파일
  data/bus/<contentid>.json   장소 하나당 한 파일(상세페이지가 그 장소 것만 가져가 읽는다 — 작고 빠름)
  data/bus_routes_cache.json  정류소ID → 경유 노선 목록(같은 정류장을 여러 장소가 쓰므로 호출을 아낀다)

동작
  1) data/kids_places.json 에서 좌표(lat/lng)가 있는 장소를 읽는다("hidden": true 는 건너뜀).
  2) 장소마다 "좌표기반근접정류소 목록조회"로 가까운 정류장을 받아, 직선거리 MAX_DIST_M 안의 가까운 순 MAX_STOPS 곳만 남긴다.
  3) 남긴 정류장마다 "정류소별경유노선 목록조회"로 경유 노선 번호를 받는다(정류소ID 캐시가 있으면 호출 안 함).
  4) 결과를 장소별 파일로 저장한다. 정류장이 없는 곳도 "확인했는데 없음"으로 저장해 두어 다시 묻지 않는다(REFRESH_DAYS 지나면 다시 확인).
  - 하루 호출 한도(개발계정 서비스당 1,000회)를 넘지 않게 DAILY_BUDGET(기본 850)회까지만 쓰고 멈춘다. 다음 실행이 이어서 한다.
    → 전체(약 700곳)는 며칠에 걸쳐 채워지고, 다 채워진 뒤에는 호출이 거의 없다.
  - 한도 초과(resultCode 22)·키 문제(30/31/32)가 나오면 그 자리에서 멈추고, 그때까지 한 것은 저장한다.
  - 저장 파일은 값이 바뀔 때만 다시 쓴다(날짜만 바뀐 것은 REFRESH 때만 갱신) → 불필요한 커밋을 줄인다.
  - 기존 자동화·다른 데이터 파일은 건드리지 않는다.

필요한 환경변수
  TAGO_API_KEY  공공데이터포털 "국토교통부_(TAGO)_버스정류소정보" 활용신청 후 받은 일반 인증키(Decoding). 없으면 TOUR_API_KEY 를 대신 쓴다(같은 포털 계정이면 같은 키).
선택
  BUS_DAILY_BUDGET(기본 850), BUS_MAX_DIST_M(기본 700), BUS_MAX_STOPS(기본 3), BUS_REFRESH_DAYS(기본 90), BUS_API_BASE(시험용 주소)
실행: python scripts/fetch_bus_stops.py
"""
import datetime
import http.client
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

PLACES_PATH = os.path.join('data', 'kids_places.json')
OUT_DIR = os.path.join('data', 'bus')
ROUTES_CACHE_PATH = os.path.join('data', 'bus_routes_cache.json')
BASE = os.environ.get('BUS_API_BASE', 'https://apis.data.go.kr/1613000/BusSttnInfoInqireService').rstrip('/')
DAILY_BUDGET = int(os.environ.get('BUS_DAILY_BUDGET', '850'))
MAX_DIST_M = float(os.environ.get('BUS_MAX_DIST_M', '700'))
MAX_STOPS = int(os.environ.get('BUS_MAX_STOPS', '3'))
REFRESH_DAYS = int(os.environ.get('BUS_REFRESH_DAYS', '90'))
GAP_SEC = 0.3        # 호출 사이 간격(너무 빠르면 서버가 연결을 끊는 경우가 있어 여유를 둔다)
MAX_ROUTES_PER_STOP = 8
SRC = '국토교통부 국가대중교통정보센터(TAGO)'


class Stop(Exception):
    """더 호출하면 안 되는 상황(한도 초과·키 문제). 지금까지 한 것은 저장하고 끝낸다."""


def today():
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date()


def haversine_m(lat1, lng1, lat2, lng2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


class Api:
    def __init__(self, key):
        self.key = key
        self.calls = 0

    def get(self, op, params):
        if self.calls >= DAILY_BUDGET:
            raise Stop('오늘 호출 예산(%d회)을 다 썼어요' % DAILY_BUDGET)
        q = {'serviceKey': self.key, '_type': 'json'}
        q.update(params)
        url = '%s/%s?%s' % (BASE, op, urllib.parse.urlencode(q))
        last = None
        for attempt in range(3):
            self.calls += 1
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'hohoplaylab-bus/1.0'})
                with urllib.request.urlopen(req, timeout=25) as r:
                    text = r.read().decode('utf-8', 'replace')
                time.sleep(GAP_SEC)
                return self.parse(text)
            except Stop:
                raise
            except urllib.error.HTTPError as e:     # 4xx·5xx 응답: 내용 앞부분을 로그에 남긴다
                body = ''
                try:
                    body = e.read().decode('utf-8', 'replace')[:200]
                except Exception:
                    pass
                if e.code in (401, 403):
                    raise Stop('접근이 거부됐어요(HTTP %s) — 인증키·활용신청 승인 여부를 확인하세요. %s' % (e.code, body))
                last = 'HTTP %s %s' % (e.code, body)
                time.sleep(3.0 * (attempt + 1))
            except (OSError, http.client.HTTPException, ValueError) as e:
                # 연결이 중간에 끊기는 경우(RemoteDisconnected 등)와 시간 초과, 이상한 응답을 모두 여기서 다시 시도한다
                last = '%s: %s' % (type(e).__name__, e)
                time.sleep(3.0 * (attempt + 1))
            if self.calls >= DAILY_BUDGET:
                break
        raise ValueError('호출 실패(%s) %s' % (op, last))

    @staticmethod
    def parse(text):
        t = text.strip()
        if t.startswith('{'):
            d = json.loads(t)
            resp = d.get('response') or d
            head = resp.get('header') or {}
            code = str(head.get('resultCode', ''))
            msg = str(head.get('resultMsg', ''))
            if code and code not in ('00', '0'):
                Api.check_code(code, msg)
                raise ValueError('resultCode %s %s' % (code, msg))
            body = resp.get('body') or {}
            items = body.get('items')
            if not items:
                return []
            it = items.get('item') if isinstance(items, dict) else items
            if it is None:
                return []
            return it if isinstance(it, list) else [it]
        # 오류는 JSON이 아니라 XML로 오는 경우가 있다
        m = re.search(r'<returnReasonCode>(\d+)</returnReasonCode>', t) or re.search(r'<resultCode>(\d+)</resultCode>', t)
        msg = re.search(r'<returnAuthMsg>([^<]*)</returnAuthMsg>', t) or re.search(r'<resultMsg>([^<]*)</resultMsg>', t)
        code = m.group(1) if m else ''
        if code:
            Api.check_code(code, msg.group(1) if msg else '')
        raise ValueError('JSON이 아닌 응답: %s' % t[:120])

    @staticmethod
    def check_code(code, msg):
        if code in ('22',):
            raise Stop('하루 호출 한도를 넘었어요 (%s)' % msg)
        if code in ('30', '31', '32', '33'):
            raise Stop('인증키 문제예요: 코드 %s %s — 포털에서 "버스정류소정보" 활용신청·키(Decoding)·승인 여부를 확인하세요' % (code, msg))
        if code in ('20',):
            raise Stop('서비스 접근 거부예요 (%s)' % msg)


def load_json(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_if_changed(path, obj):
    new = json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + '\n'
    try:
        with open(path, encoding='utf-8') as f:
            if f.read() == new:
                return False
    except OSError:
        pass
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(new)
    return True


def route_sort_key(r):
    m = re.match(r'(\d+)', r['no'])
    return (0 if m else 1, int(m.group(1)) if m else 0, r['no'])


def fetch_routes(api, cache, city, nodeid):
    if nodeid in cache:
        return cache[nodeid]
    items = api.get('getSttnThrghRouteList', {'cityCode': city, 'nodeid': nodeid, 'numOfRows': 100, 'pageNo': 1})
    seen, routes = set(), []
    for it in items:
        no = str(it.get('routeno', '')).strip()
        if not no or no in seen:
            continue
        seen.add(no)
        routes.append({'no': no, 'tp': str(it.get('routetp', '')).strip()})
    routes.sort(key=route_sort_key)
    cache[nodeid] = routes
    return routes


def process_place(api, cache, p):
    lat, lng = float(p['lat']), float(p['lng'])
    items = api.get('getCrdntPrxmtSttnList', {'gpsLati': '%.6f' % lat, 'gpsLong': '%.6f' % lng, 'numOfRows': 15, 'pageNo': 1})
    cands = []
    for it in items:
        try:
            d = haversine_m(lat, lng, float(it['gpslati']), float(it['gpslong']))
        except (KeyError, TypeError, ValueError):
            continue
        if d <= MAX_DIST_M and it.get('nodeid'):
            cands.append((d, it))
    cands.sort(key=lambda x: x[0])
    stops, names = [], set()
    for d, it in cands:
        nm = str(it.get('nodenm', '')).strip()
        if not nm:
            continue
        key = (nm, str(it.get('citycode', '')))
        if key in names:        # 길 건너편 같은 이름 정류장은 한 번만
            continue
        names.add(key)
        routes = fetch_routes(api, cache, it.get('citycode', ''), str(it['nodeid']))
        stops.append({
            'nm': nm,
            'no': str(it.get('nodeno', '')).strip(),
            'm': int(round(d / 10.0) * 10) or 10,
            'routes': routes[:MAX_ROUTES_PER_STOP],
            'more': max(0, len(routes) - MAX_ROUTES_PER_STOP),
        })
        if len(stops) >= MAX_STOPS:
            break
    return stops


def main():
    key = os.environ.get('TAGO_API_KEY') or os.environ.get('TOUR_API_KEY') or ''
    if not key:
        print('TAGO_API_KEY(또는 TOUR_API_KEY)가 없어요. GitHub Secrets에 등록해 주세요.')
        return 1
    if '%' in key:      # 포털의 Encoding 키(%2B 같은 글자가 든 것)를 넣은 경우: 아래에서 다시 인코딩하므로 원래 글자로 되돌린다
        key = urllib.parse.unquote(key)
    places = load_json(PLACES_PATH, [])
    if not places:
        print('kids_places.json 을 못 읽었어요.')
        return 1
    cache = load_json(ROUTES_CACHE_PATH, {})
    now = today()
    todo = []
    for p in places:
        cid = p.get('contentid')
        if not cid or p.get('hidden'):
            continue
        try:
            float(p['lat']); float(p['lng'])
        except (KeyError, TypeError, ValueError):
            continue
        path = os.path.join(OUT_DIR, cid + '.json')
        old = load_json(path, None)
        age = None
        if old and old.get('checked'):
            try:
                age = (now - datetime.date.fromisoformat(old['checked'])).days
            except ValueError:
                age = None
        if old is not None and age is not None and age < REFRESH_DAYS:
            continue
        todo.append((0 if old is None else 1, -(age or 0), cid, p))
    todo.sort(key=lambda x: (x[0], x[1], x[2]))
    print('대상 %d곳 (전체 %d곳)' % (len(todo), len(places)))

    api = Api(key)
    done = changed = empty = 0
    notice = ''
    fail_streak = 0
    for _, _, cid, p in todo:
        try:
            stops = process_place(api, cache, p)
        except Stop as e:
            notice = str(e)
            break
        except ValueError as e:
            print('건너뜀 %s: %s' % (cid, e))
            fail_streak += 1
            if fail_streak >= 5:        # 계속 실패하면 호출만 낭비하므로 멈추고 이유를 남긴다
                notice = '연속 %d번 실패해서 멈춰요. 마지막 오류: %s' % (fail_streak, e)
                break
            continue
        fail_streak = 0
        out = {'id': cid, 'checked': now.isoformat(), 'src': SRC, 'stops': stops}
        if write_if_changed(os.path.join(OUT_DIR, cid + '.json'), out):
            changed += 1
        done += 1
        if not stops:
            empty += 1
    # 정류소 캐시는 호출한 만큼 늘어난 경우에만 저장
    write_if_changed(ROUTES_CACHE_PATH, cache)
    print('완료 %d곳(정류장 없음 %d곳), 파일 변경 %d개, API 호출 %d회' % (done, empty, changed, api.calls))
    if notice:
        print('멈춤: ' + notice)
        if done == 0 and ('인증키' in notice or '접근' in notice or '연속' in notice):
            return 2      # 한 곳도 못 했으면 워크플로를 빨갛게 만들어 눈에 띄게 한다
    return 0


if __name__ == '__main__':
    sys.exit(main())
