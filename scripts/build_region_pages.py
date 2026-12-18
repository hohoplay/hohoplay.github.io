#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_region_pages.py — 지역별 "축제 상시 페이지"(festival/seoul.html 등) 생성

[ADD] 2026-12-18  (시범: 서울)
data/festivals.json 에서 그 지역의 진행 중·곧 열리는 축제를 읽어, JS 없이도 글로 읽히는 정적 HTML 한 장으로 만든다.
  · 주소는 고정(/festival/seoul.html)하고 내용만 매일 바뀐다 → 월·시즌별 새 주소를 쌓지 않는다.
  · 구간 나누기·상설/장기 기준(120일)·이번 주말 계산은 festival/poster.html 의 규칙과 똑같이 맞췄다.
  · 메뉴·플로팅 버튼·탭·푸터는 festival/poster.html 에서 표시(마커) 사이 블록을 그대로 읽어 온다
    → 그쪽 메뉴가 동기화(sync_*_nav)될 때 이 페이지도 다음 빌드에 같이 따라간다. 손으로 복사하지 않는다.
  · 다른 자동화(fetch_data.py, build_explore.py 등)가 쓰는 파일은 건드리지 않는다.
    쓰는 파일: festival/<slug>.html, sitemap.xml(해당 주소의 <url> 한 칸만 추가·갱신)

  사용법:   python3 scripts/build_region_pages.py                 (저장소 루트에서)
            python3 scripts/build_region_pages.py --root /path/to/repo --today 20261218
  실패해도(chrome 블록을 못 찾는 등) 기존 페이지를 그대로 두고 종료 코드 1로 끝난다(워크플로에서는 continue-on-error).
"""
import argparse, datetime, html, json, os, re, sys

DOMAIN = 'https://hohoplaylab.com'
DATA_REL = 'data/festivals.json'
CHROME_REL = 'festival/poster.html'      # 메뉴·푸터 블록을 읽어 오는 기준 페이지
SITEMAP_REL = 'sitemap.xml'

LONG_DAYS = 120       # poster.html 과 같은 값: 이보다 길게 이어지는 행사는 '상설·장기'
SOON_DAYS = 45        # 시작까지 이 일수 이내면 '곧 시작'
DEADLINE_DAYS = 3     # 마감까지 이 일수 이내면 '마감 임박'
MAX_LD = 30           # 구조화 데이터(JSON-LD)에 넣는 최대 행사 수

WEEK = ['일', '월', '화', '수', '목', '금', '토']
FEE_LABEL = {'free': '무료', 'mixed': '무료(일부 유료)', 'paid': '유료'}

# 지역 페이지 목록. 시범은 서울 하나. 늘릴 때는 여기에 한 줄을 더하면 된다(주소 접두 prefixes 로 지역을 가른다).
REGIONS = [
    {'slug': 'seoul', 'name': '서울', 'emoji': '🗼', 'prefixes': ('서울',), 'places': '서울'},
]


# ───────────────────────── 날짜 ─────────────────────────
def to_date(ymd):
    s = str(ymd or '')
    if not re.fullmatch(r'\d{8}', s):
        return None
    try:
        return datetime.date(int(s[:4]), int(s[4:6]), int(s[6:]))
    except ValueError:
        return None


def wd(d):            # 일요일=0 … 토요일=6 (poster.html 의 getUTCDay 와 같은 기준)
    return (d.weekday() + 1) % 7


def fmt(d, today):
    y = (str(d.year)[2:] + '.') if d.year != today.year else ''
    return '%s%d.%d(%s)' % (y, d.month, d.day, WEEK[wd(d)])


def fmt_range(a, b, today):
    return fmt(a, today) if a == b else fmt(a, today) + ' ~ ' + fmt(b, today)


def esc(s):
    return html.escape(str(s if s is not None else ''), quote=True)


def https_url(u):
    u = str(u or '').strip()
    if u.startswith('http://'):
        u = 'https://' + u[7:]
    return u if u.startswith('https://') else ''


def clean_hours(raw, limit=60):
    t = re.sub(r'<[^>]*>', ' ', str(raw or ''))
    t = html.unescape(t)
    t = re.sub(r'\s+', ' ', t).strip(' -')
    if not t or t in ('-', '없음'):
        return ''
    return t if len(t) <= limit else t[:limit].rstrip() + '…'


# ───────────────────────── 데이터 ─────────────────────────
def load_items(root, region, today):
    with open(os.path.join(root, DATA_REL), encoding='utf-8') as fp:
        raw = json.load(fp)
    out = []
    for x in raw:
        if not isinstance(x, dict) or x.get('type') != 'festival' or not x.get('title') or not x.get('contentid'):
            continue
        addr = str(x.get('addr') or '').strip()
        if not addr.startswith(region['prefixes']):
            continue
        s, e = to_date(x.get('startDate')), to_date(x.get('endDate'))
        if not s or not e:
            continue
        if e < s:
            s, e = e, s
        if e < today:
            continue                      # 이미 끝난 행사는 상시 페이지에서 뺀다(지난 행사 목록은 두지 않는다)
        parts = addr.split()
        out.append({
            'id': str(x['contentid']), 'title': str(x['title']).strip(), 's': s, 'e': e,
            'long': ((e - s).days + 1) > LONG_DAYS, 'img': https_url(x.get('image')),
            'fee': x.get('feeType') if x.get('feeType') in FEE_LABEL else '',
            'addr': addr, 'gu': parts[1] if len(parts) > 1 else '', 'hours': clean_hours(x.get('playTime')),
        })
    return out


def status(it, today):
    return 'ended' if it['e'] < today else ('upcoming' if it['s'] > today else 'ongoing')


def weekend_range(today):
    w = wd(today)
    if w == 0:
        return today, today
    if w == 6:
        return today, today + datetime.timedelta(days=1)
    st = today + datetime.timedelta(days=6 - w)
    return st, st + datetime.timedelta(days=1)


def make_sections(items, today):
    wk_s, wk_e = weekend_range(today)
    key_end = lambda a: (a['e'], a['s'], a['title'])
    key_start = lambda a: (a['s'], a['e'], a['title'])
    defs = [
        ('deadline', '⏰ 오늘부터 %d일 안에 끝나요' % DEADLINE_DAYS, '곧 끝나서 서두르면 좋은 행사예요.',
         lambda it: not it['long'] and status(it, today) == 'ongoing' and (it['e'] - today).days <= DEADLINE_DAYS, key_end),
        ('weekend', '🎈 이번 주말 %s에 만나요' % fmt_range(wk_s, wk_e, today), '이번 주 토·일에 갈 수 있는 행사예요.',
         lambda it: not it['long'] and it['s'] <= wk_e and it['e'] >= wk_s and it['e'] >= today, key_end),
        ('ongoing', '🟢 지금 열리고 있어요', '이미 시작해서 진행 중인 행사예요.',
         lambda it: not it['long'] and status(it, today) == 'ongoing', key_end),
        ('soon', '🔜 곧 시작해요', '%d일 안에 시작하는 행사예요.' % SOON_DAYS,
         lambda it: not it['long'] and status(it, today) == 'upcoming' and (it['s'] - today).days <= SOON_DAYS, key_start),
        ('later', '📅 이후 예정', '시작까지 조금 더 남은 행사예요.',
         lambda it: not it['long'] and status(it, today) == 'upcoming', key_start),
        ('long', '🏷 상설·장기 운영', '일정이 길게 이어지는 상설 행사나 시즌 행사예요.',
         lambda it: it['long'] and status(it, today) != 'ended', lambda a: (a['e'], a['title'])),
    ]
    used, out = set(), []
    for sid, title, desc, test, key in defs:       # 위에서부터 처음 맞는 한 곳에만 넣는다(같은 행사가 두 번 나오지 않게)
        rows = sorted([it for it in items if it['id'] not in used and test(it)], key=key)
        for it in rows:
            used.add(it['id'])
        out.append({'id': sid, 'title': title, 'desc': desc, 'items': rows})
    return out


# ───────────────────────── 틀(메뉴·푸터) ─────────────────────────
def between(s, a, b):
    i = s.find(a)
    if i < 0:
        raise SystemExit('기준 페이지에서 표시를 찾지 못했어요: ' + a)
    j = s.find(b, i)
    if j < 0:
        raise SystemExit('기준 페이지에서 표시를 찾지 못했어요: ' + b)
    return s[i:j + len(b)]


def read_chrome(root):
    with open(os.path.join(root, CHROME_REL), encoding='utf-8') as fp:
        p = fp.read()
    c = {
        'theme': between(p, '<!-- HP_THEME_HEAD v1 -->', '<!-- /HP_THEME_HEAD -->'),
        'about_css': between(p, '<!-- ABOUT_CSS_START -->', '<!-- ABOUT_CSS_END -->'),
        'hn_css': between(p, '<!-- HN_CSS_START -->', '<!-- HN_CSS_END -->'),
        'fz_css': between(p, '<!-- FZ_CSS_START -->', '<!-- FZ_CSS_END -->'),
        'hn': between(p, '<!-- HN_START -->', '<!-- HN_END -->'),
        'remote': between(p, '<!-- FZ_REMOTE_START -->', '<!-- FZ_REMOTE_END -->'),
        'fznav': between(p, '<!-- FZ_NAV_START -->', '<!-- FZ_NAV_END -->'),
    }
    m = re.search(r'<div id="site-footer">.*?</div>(?=\s*<script>)', p, re.S)
    f = re.search(r"<script>\s*fetch\('/footer\.html'\).*?</script>", p, re.S)
    if not m or not f:
        raise SystemExit('기준 페이지에서 푸터 블록을 찾지 못했어요')
    c['footer'] = m.group(0)
    c['footer_js'] = f.group(0)
    c['fznav'] = c['fznav'].replace(' aria-current="page"', '')     # 이 페이지는 포스터 탭이 아니다
    return c


# ───────────────────────── 화면 ─────────────────────────
CSS = '''
  * { box-sizing: border-box; }
  html body { margin: 0; background: #f8fafc; color: #1e293b; font-family: -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Malgun Gothic", "Noto Sans KR", sans-serif; line-height: 1.6; }
  .rgp-wrap { max-width: 1040px; margin: 0 auto; padding: 0 16px 40px; }
  .rgp-crumb { display: flex; flex-wrap: wrap; gap: 6px 14px; padding: 14px 0 4px; font-size: 13px; }
  .rgp-crumb a { color: #4f46e5; font-weight: 700; text-decoration: none; }
  .rgp-h1 { font-size: 24px; font-weight: 900; margin: 6px 0 2px; letter-spacing: -0.02em; line-height: 1.35; word-break: keep-all; }
  .rgp-sub { margin: 0 0 14px; font-size: 13px; color: #64748b; }
  .rgp-sum { background: #fff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 16px 16px 12px; margin: 0 0 14px; }
  .rgp-sum p { margin: 0 0 10px; font-size: 14.5px; color: #334155; line-height: 1.75; word-break: keep-all; }
  .rgp-stats { display: flex; flex-wrap: wrap; gap: 8px; margin: 4px 0 2px; }
  .rgp-stat { background: #eef2ff; color: #3730a3; border-radius: 999px; padding: 5px 12px; font-size: 13px; font-weight: 800; text-decoration: none; }
  .rgp-stat b { font-weight: 900; }
  .rgp-sec { margin: 22px 0 0; scroll-margin-top: 90px; }
  .rgp-sec h2 { font-size: 18px; font-weight: 900; margin: 0 0 2px; letter-spacing: -0.01em; word-break: keep-all; }
  .rgp-sec h2 small { font-size: 13px; font-weight: 800; color: #64748b; margin-left: 6px; }
  .rgp-desc { margin: 0 0 10px; font-size: 13px; color: #64748b; }
  .rgp-ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: 1fr; gap: 10px; }
  .rgp-li { display: flex; gap: 12px; background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 10px; }
  .rgp-th { flex: 0 0 88px; width: 88px; height: 88px; border-radius: 10px; overflow: hidden; background: #e2e8f0; }
  .rgp-th img { display: block; width: 100%; height: 100%; object-fit: cover; }
  .rgp-th.none { display: flex; align-items: center; justify-content: center; font-size: 30px; background: #eef2ff; }
  .rgp-tx { flex: 1 1 auto; min-width: 0; }
  .rgp-tt { margin: 0 0 4px; font-size: 15.5px; font-weight: 900; line-height: 1.4; letter-spacing: -0.01em; word-break: keep-all; }
  .rgp-tt a { color: #0f172a; text-decoration: none; }
  .rgp-tt a:hover { color: #4f46e5; }
  .rgp-mt { margin: 0 0 3px; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; font-size: 13px; color: #475569; }
  .rgp-dt { font-weight: 700; color: #334155; }
  .rgp-tag { display: inline-block; padding: 1px 8px; border-radius: 999px; font-size: 11.5px; font-weight: 800; background: #f1f5f9; color: #475569; }
  .rgp-tag.free { background: #dcfce7; color: #166534; }
  .rgp-tag.mixed { background: #fef9c3; color: #854d0e; }
  .rgp-tag.paid { background: #e0e7ff; color: #3730a3; }
  .rgp-tag.hot { background: #ffedd5; color: #9a3412; }
  .rgp-tag.soon { background: #dcfce7; color: #166534; }
  .rgp-tag.now { background: #eef2ff; color: #3730a3; }
  .rgp-sb { margin: 0; font-size: 12.5px; color: #64748b; line-height: 1.55; word-break: keep-all; }
  .rgp-empty { background: #fff; border: 1px dashed #cbd5e1; border-radius: 14px; padding: 22px 16px; text-align: center; color: #64748b; font-size: 14px; }
  .rgp-links { display: flex; flex-wrap: wrap; gap: 8px; margin: 22px 0 0; }
  .rgp-links a { display: inline-block; padding: 9px 16px; border-radius: 999px; background: #4f46e5; color: #fff; font-size: 13.5px; font-weight: 800; text-decoration: none; }
  .rgp-links a.alt { background: #fff; color: #4f46e5; border: 1px solid #c7d2fe; }
  .rgp-note { margin: 22px 0 0; font-size: 12.5px; color: #94a3b8; line-height: 1.7; word-break: keep-all; }
  @media (min-width: 760px) { .rgp-ul { grid-template-columns: 1fr 1fr; } .rgp-h1 { font-size: 28px; } }
  @media (max-width: 400px) { .rgp-th { flex-basis: 72px; width: 72px; height: 72px; } .rgp-tt { font-size: 15px; } }
'''


def tag_for(it, today, sec_id):
    st = status(it, today)
    left = (it['e'] - today).days
    if st == 'upcoming':
        d = (it['s'] - today).days
        return ('내일 오픈' if d == 1 else '%d일 뒤 오픈' % d), 'soon'
    if it['long'] and (it['e'] - it['s']).days > 330:
        return '', ''
    if left == 0:
        return '오늘까지', 'hot'
    return '%d일 남음' % left, ('hot' if left <= DEADLINE_DAYS else 'now')


def li_html(it, today, sec_id):
    th = ('<div class="rgp-th"><img src="%s" alt="%s 사진" width="88" height="88" loading="lazy" decoding="async" referrerpolicy="no-referrer" '
          'onerror="this.parentNode.className=\'rgp-th none\';this.parentNode.textContent=\'🎪\'"></div>' % (esc(it['img']), esc(it['title']))
          if it['img'] else '<div class="rgp-th none" aria-hidden="true">🎪</div>')
    period = '연중 운영' if it['long'] and (it['e'] - it['s']).days > 330 else fmt_range(it['s'], it['e'], today)
    t_txt, t_cls = tag_for(it, today, sec_id)
    tags = ('<span class="rgp-tag %s">%s</span>' % (it['fee'], esc(FEE_LABEL[it['fee']])) if it['fee'] else '')
    tags += ('<span class="rgp-tag %s">%s</span>' % (t_cls, esc(t_txt)) if t_txt else '')
    sub = '📍 ' + esc(it['addr'])
    if it['hours']:
        sub += ' · ⏰ ' + esc(it['hours'])
    return ('<li class="rgp-li">%s<div class="rgp-tx"><h3 class="rgp-tt"><a href="/festival/detail/%s.html">%s</a></h3>'
            '<p class="rgp-mt"><span class="rgp-dt">%s</span>%s</p><p class="rgp-sb">%s</p></div></li>'
            % (th, esc(it['id']), esc(it['title']), esc(period), tags, sub))


def summary_html(rg, items, secs, today):
    live = [it for it in items if not it['long']]
    long_n = len(items) - len(live)
    by = {s['id']: s['items'] for s in secs}
    wk_s, wk_e = weekend_range(today)
    wk = [it for it in live if it['s'] <= wk_e and it['e'] >= wk_s]
    dl = [it for it in live if status(it, today) == 'ongoing' and (it['e'] - today).days <= DEADLINE_DAYS]
    free = [it for it in live if it['fee'] in ('free', 'mixed')]
    soon = sorted([it for it in live if status(it, today) == 'upcoming' and (it['s'] - today).days <= SOON_DAYS], key=lambda a: (a['s'], a['title']))
    ending = sorted([it for it in live if status(it, today) == 'ongoing'], key=lambda a: (a['e'], a['title']))
    head = '%d년 %d월 %d일(%s) 기준, %s에서 열리고 있거나 곧 열리는 축제는 모두 %d곳이에요' % (
        today.year, today.month, today.day, WEEK[wd(today)], rg['places'], len(live))
    if long_n:
        head += '(%d일 넘게 이어지는 상설·장기 행사 %d곳은 아래에 따로 모았어요)' % (LONG_DAYS, long_n)
    head += '.'
    parts = []
    if live:
        s2 = '이 중 이번 주말 %s에 갈 수 있는 곳은 %d곳' % (fmt_range(wk_s, wk_e, today), len(wk))
        if dl:
            s2 += ', %d일 안에 끝나는 곳은 %d곳' % (DEADLINE_DAYS, len(dl))
        s2 += ', 무료로 즐길 수 있는 곳(일부 유료 포함)은 %d곳이에요.' % len(free)
        parts.append(s2)
        s3 = []
        if ending:
            s3.append('가장 먼저 끝나는 행사는 「%s」(%s까지)' % (ending[0]['title'], fmt(ending[0]['e'], today)))
        if soon:
            s3.append('가장 먼저 새로 시작하는 행사는 「%s」(%s부터)' % (soon[0]['title'], fmt(soon[0]['s'], today)))
        if s3:
            parts.append(', '.join(s3) + '예요.')
    else:
        parts.append('지금은 등록된 행사가 없어요. 데이터는 매일 새로 불러오니 며칠 뒤 다시 확인해 보세요.')
    stats = [('weekend', '이번 주말', len(by['weekend'])), ('deadline', '곧 끝나요', len(by['deadline'])),
             ('ongoing', '진행 중', len(by['ongoing'])), ('soon', '곧 시작', len(by['soon'])), ('long', '상설·장기', len(by['long']))]
    chips = ''.join('<a class="rgp-stat" href="#sec-%s">%s <b>%d</b></a>' % (i, esc(n), c) for i, n, c in stats if c)
    return ('<section class="rgp-sum" aria-label="요약"><p>%s %s</p>%s</section>'
            % (esc(head), esc(' '.join(parts)), ('<div class="rgp-stats">%s</div>' % chips) if chips else ''))


def jsonld(rg, items, today, url):
    live = sorted([it for it in items if not it['long']], key=lambda a: (a['s'], a['e'], a['title']))[:MAX_LD]
    els = []
    for i, it in enumerate(live, 1):
        ev = {'@type': 'Event', 'name': it['title'], 'startDate': it['s'].isoformat(), 'endDate': it['e'].isoformat(),
              'eventStatus': 'https://schema.org/EventScheduled', 'eventAttendanceMode': 'https://schema.org/OfflineEventAttendanceMode',
              'location': {'@type': 'Place', 'name': it['addr'], 'address': {'@type': 'PostalAddress', 'streetAddress': it['addr'],
                                                                              'addressLocality': rg['name'], 'addressCountry': 'KR'}}}
        if it['img']:
            ev['image'] = [it['img']]
        if it['fee'] == 'free':
            ev['isAccessibleForFree'] = True
        els.append({'@type': 'ListItem', 'position': i, 'item': ev})
    data = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': '%s 축제 (%d년 %d월 %d일 기준)' % (rg['name'], today.year, today.month, today.day),
            'url': url, 'numberOfItems': len(els), 'itemListElement': els}
    return json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')


def build_page(rg, items, today, chrome):
    secs = make_sections(items, today)
    live_n = len([it for it in items if not it['long']])
    url = '%s/festival/%s.html' % (DOMAIN, rg['slug'])
    title = '%s 축제 %d월 기준 — 지금 열리는 %s 축제 %d곳 | HOHO PLAY' % (rg['name'], today.month, rg['places'], live_n)
    desc = ('%d월 %d일 기준 %s에서 열리고 있거나 곧 열리는 축제 %d곳. 오늘 마감, 이번 주말, 곧 시작하는 축제를 기간·요금·운영시간과 함께 매일 새로 정리해요.'
            % (today.month, today.day, rg['places'], live_n))
    og_title = '%s 축제 — 지금 열리는 %s 축제 %d곳' % (rg['name'], rg['places'], live_n)

    body = []
    for s in secs:
        if not s['items']:
            continue
        lis = ''.join(li_html(it, today, s['id']) for it in s['items'])
        body.append('<section class="rgp-sec" id="sec-%s" aria-labelledby="h-%s"><h2 id="h-%s">%s<small>%d곳</small></h2><p class="rgp-desc">%s</p><ul class="rgp-ul">%s</ul></section>'
                    % (s['id'], s['id'], s['id'], esc(s['title']), len(s['items']), esc(s['desc']), lis))
    if not body:
        body.append('<div class="rgp-empty">지금은 %s에 등록된 축제가 없어요. 데이터는 매일 새로 불러와요.</div>' % esc(rg['places']))

    head = ('<!DOCTYPE html>\n<html lang="ko">\n<head>\n<meta charset="UTF-8">\n'
            + chrome['theme'] + '\n\n<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
            '<title>%s</title>\n<meta name="description" content="%s">\n<link rel="canonical" href="%s">\n'
            '<meta property="og:type" content="website">\n<meta property="og:title" content="%s">\n<meta property="og:description" content="%s">\n'
            '<meta property="og:url" content="%s">\n<meta property="og:image" content="%s/data/festival-og-banner.png">\n<meta name="twitter:card" content="summary_large_image">\n'
            '<link rel="icon" href="/favicon.svg">\n<style>%s</style>\n%s\n%s\n%s\n<script type="application/ld+json">%s</script>\n</head>\n'
            % (esc(title), esc(desc), url, esc(og_title), esc(desc), url, DOMAIN, CSS,
               chrome['about_css'], chrome['hn_css'], chrome['fz_css'], jsonld(rg, items, today, url)))

    main = ('<div class="rgp-wrap">\n  %s\n'
            '  <div class="rgp-crumb"><a href="/festival/poster.html">🎪 전국 축제 포스터</a><a href="/festival/">🗺️ 아이랑 나들이 지도</a><a href="/blog/magazine/">📖 호호 매거진</a></div>\n'
            '  <h1 class="rgp-h1">%s %s 축제 — 지금 열리는 곳과 곧 열리는 곳</h1>\n'
            '  <p class="rgp-sub">%d년 %d월 %d일(%s) 기준 · 한국관광공사 TourAPI 자료를 매일 자동으로 갱신해요</p>\n'
            '  %s\n  %s\n'
            '  <div class="rgp-links"><a href="/festival/poster.html">🎪 전국 축제를 사진 포스터로 보기</a><a class="alt" href="/festival/">🗺️ 지도에서 보기</a><a class="alt" href="/festival/plan-guide.html">🗓️ 하루 일정표 만들기</a></div>\n'
            '  <p class="rgp-note">축제 정보는 한국관광공사 TourAPI에 등록된 자료이고, 사진 출처도 한국관광공사예요. 일정·운영시간·요금은 바뀔 수 있으니 가기 전에 공식 안내를 꼭 확인하세요. '
            '이 페이지는 하루 여러 번 자동으로 새로 만들어져서 끝난 행사는 빠지고 새로 열리는 행사가 들어와요.</p>\n</div>\n'
            % (chrome['fznav'], esc(rg['emoji']), esc(rg['name']), today.year, today.month, today.day, WEEK[wd(today)],
               summary_html(rg, items, secs, today), '\n  '.join(body)))

    return (head + '<body>\n' + chrome['hn'] + '\n' + chrome['remote'] + '\n' + main + '\n' + chrome['footer'] + '\n\n' + chrome['footer_js'] + '\n</body>\n</html>\n')


# ───────────────────────── sitemap ─────────────────────────
def update_sitemap(root, slug, today):
    path = os.path.join(root, SITEMAP_REL)
    if not os.path.exists(path):
        print('sitemap.xml 이 없어 등록을 건너뜁니다.')
        return
    with open(path, encoding='utf-8') as fp:
        sm = fp.read()
    loc = '%s/festival/%s.html' % (DOMAIN, slug)
    block = ('  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n    <changefreq>daily</changefreq>\n    <priority>0.8</priority>\n  </url>\n'
             % (loc, today.isoformat()))
    pat = re.compile(r'[ \t]*<url>\s*<loc>' + re.escape(loc) + r'</loc>.*?</url>\n?', re.S)
    if pat.search(sm):
        new = pat.sub(lambda m: block, sm, count=1)
    elif '</urlset>' in sm:
        new = sm.replace('</urlset>', block + '</urlset>', 1)
    else:
        print('sitemap.xml 에 </urlset> 이 없어 등록을 건너뜁니다.')
        return
    if new != sm:
        with open(path, 'w', encoding='utf-8', newline='') as fp:
            fp.write(new)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--today', default='')
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    if a.today:
        today = to_date(a.today)
        if not today:
            raise SystemExit('--today 는 YYYYMMDD 형식이어야 해요')
    else:
        today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date()
    chrome = read_chrome(root)
    for rg in REGIONS:
        items = load_items(root, rg, today)
        if not [it for it in items if not it['long']] and not items:
            print('[%s] 행사가 하나도 없어 페이지를 새로 만들지 않아요(데이터 문제일 수 있어 기존 페이지 유지).' % rg['slug'])
            continue
        page = build_page(rg, items, today, chrome)
        out = os.path.join(root, 'festival', rg['slug'] + '.html')
        old = None
        if os.path.exists(out):
            with open(out, encoding='utf-8') as fp:
                old = fp.read()
        if old != page:
            with open(out, 'w', encoding='utf-8', newline='') as fp:
                fp.write(page)
        update_sitemap(root, rg['slug'], today)
        print('[%s] 진행·예정 %d곳(상설·장기 %d곳 포함 %d곳) → festival/%s.html (%s)'
              % (rg['slug'], len([i for i in items if not i['long']]), len([i for i in items if i['long']]), len(items), rg['slug'],
                 '갱신' if old != page else '변경 없음'))


if __name__ == '__main__':
    main()
