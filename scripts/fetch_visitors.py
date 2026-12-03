#!/usr/bin/env python3
"""구글 애널리틱스(GA4)에서 방문 수를 읽어 visitors.json 으로 저장합니다.

사용:  python3 scripts/fetch_visitors.py <저장할 json 경로> [이전 json 경로]
필요한 환경변수(GitHub Secrets):
  GA_PROPERTY_ID           GA4 속성 ID (숫자, 예: 123456789) — G-로 시작하는 측정 ID가 아님
  GA_SERVICE_ACCOUNT_JSON  서비스 계정 키(JSON 전체 내용)

저장 내용:  {"total": 누적 방문(세션) 수, "today": 오늘 방문자 수, "since": 집계 시작일, "updated": 갱신 시각(KST)}
 - total  : GA4 세션 합계(PICNICI 같은 "누적 방문 N회")
 - today  : 오늘 활성 사용자 수(명) — 지금은 푸터에 표시하지 않고 값만 저장
이전 json 이 있으면 누적 값이 줄어들지 않게(GA 재집계 대비) 이전 값 이상으로 유지합니다.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def summarize(rows, today_kst):
    """GA runReport 의 rows → (total, today, since). rows: [{'dimensionValues':[{'value':'YYYYMMDD'}],'metricValues':[{'value':sessions},{'value':activeUsers}]}]"""
    total = 0
    today = 0
    since = None
    today_key = today_kst.strftime("%Y%m%d")
    for r in rows or []:
        d = r["dimensionValues"][0]["value"]
        sessions = int(r["metricValues"][0]["value"])
        users = int(r["metricValues"][1]["value"])
        total += sessions
        if sessions > 0 and (since is None or d < since):
            since = d
        if d == today_key:
            today = users
    since_fmt = "%s-%s-%s" % (since[:4], since[4:6], since[6:8]) if since else ""
    return total, today, since_fmt


def fetch_rows(property_id, sa_info):
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession

    creds = service_account.Credentials.from_service_account_info(
        sa_info, scopes=["https://www.googleapis.com/auth/analytics.readonly"]
    )
    sess = AuthorizedSession(creds)
    url = "https://analyticsdata.googleapis.com/v1beta/properties/%s:runReport" % property_id
    body = {
        "dateRanges": [{"startDate": "2020-01-01", "endDate": "today"}],
        "dimensions": [{"name": "date"}],
        "metrics": [{"name": "sessions"}, {"name": "activeUsers"}],
        "orderBys": [{"dimension": {"dimensionName": "date"}}],
        "limit": 10000,
    }
    resp = sess.post(url, json=body, timeout=60)
    if resp.status_code != 200:
        raise SystemExit("GA 조회 실패 (%s): %s" % (resp.status_code, resp.text[:500]))
    return resp.json().get("rows", [])


def main():
    if len(sys.argv) < 2:
        raise SystemExit("사용법: fetch_visitors.py <out.json> [prev.json]")
    out_path = sys.argv[1]
    prev_path = sys.argv[2] if len(sys.argv) > 2 else None

    prop = os.environ.get("GA_PROPERTY_ID", "").strip()
    sa_raw = os.environ.get("GA_SERVICE_ACCOUNT_JSON", "").strip()
    if not prop or not sa_raw:
        raise SystemExit("GA_PROPERTY_ID / GA_SERVICE_ACCOUNT_JSON 시크릿이 비어 있습니다. 저장소 Settings → Secrets 에 넣어 주세요.")
    if not prop.isdigit():
        raise SystemExit("GA_PROPERTY_ID 는 숫자만 넣어야 합니다 (G-로 시작하는 측정 ID가 아니라 '속성 ID').")
    try:
        sa_info = json.loads(sa_raw)
    except ValueError:
        raise SystemExit("GA_SERVICE_ACCOUNT_JSON 이 올바른 JSON 이 아닙니다. 키 파일 내용 전체를 그대로 넣어 주세요.")

    now = datetime.now(KST)
    total, today, since = summarize(fetch_rows(prop, sa_info), now)

    prev_total = 0
    prev_since = ""
    if prev_path and os.path.exists(prev_path):
        try:
            prev = json.load(open(prev_path, encoding="utf-8"))
            prev_total = int(prev.get("total", 0))
            prev_since = prev.get("since", "") or ""
        except Exception:
            pass
    if total < prev_total:
        total = prev_total
    if prev_since and (not since or prev_since < since):
        since = prev_since

    data = {"total": total, "today": today, "since": since, "updated": now.strftime("%Y-%m-%dT%H:%M:%S+09:00")}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
        f.write("\n")
    print("저장:", data)


if __name__ == "__main__":
    main()
