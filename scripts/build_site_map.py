#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
사이트 지도 자동 생성 — 저장소를 훑어서 data/site_map.json 을 만듭니다. (읽기만 하고, 다른 파일은 건드리지 않습니다)
 - 페이지 목록(주소·제목·검색 제외 여부·사이트맵 포함 여부·들어오는 링크 수·마지막 수정일)
 - 그룹별 요약, 이상한 점(사이트맵 누락·고아 페이지 등), 자동화(워크플로) 목록
 - 사람이 적은 설명은 data/site_notes.json 에 따로 두고, 화면(admin/admin.html)에서 합쳐 보여줍니다.
사용:  python scripts/build_site_map.py [저장소_경로] [--out data/site_map.json]
내용이 그대로면 파일을 다시 쓰지 않아서, 불필요한 커밋이 생기지 않습니다.
"""
import json, os, re, subprocess, sys, datetime, html as htmllib, statistics

ROOT = '.'
OUT = 'data/site_map.json'
args = [a for a in sys.argv[1:]]
if '--out' in args:
    i = args.index('--out'); OUT = args[i + 1]; del args[i:i + 2]
if args:
    ROOT = args[0]

SKIP_DIRS = {'.git', '.github', 'node_modules', 'scripts', 'templates', 'data', '__pycache__'}
SKIP_FILES_RE = re.compile(r'^(google[0-9a-f]+|naver[0-9a-f]+)\.html$')
SITE = 'https://hohoplaylab.com'
BULK = 100  # 이 개수보다 많은 그룹은 페이지를 일일이 싣지 않고 요약+표본만


def read(p):
    try:
        with open(os.path.join(ROOT, p), encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return ''


def file_url(rel):
    if rel == 'index.html':
        return '/'
    if rel.endswith('/index.html'):
        return '/' + rel[:-len('index.html')]
    return '/' + rel


# ---------------------------------------------------------------- 1) HTML 페이지 수집
pages = {}
for dp, dns, fns in os.walk(ROOT):
    rel_dir = os.path.relpath(dp, ROOT)
    top = '' if rel_dir == '.' else rel_dir.split(os.sep)[0]
    if top in SKIP_DIRS:
        dns[:] = []
        continue
    dns[:] = [d for d in dns if d not in SKIP_DIRS or rel_dir != '.']
    dns[:] = [d for d in dns if d != '.git']
    for fn in fns:
        if not fn.endswith('.html') or SKIP_FILES_RE.match(fn):
            continue
        rel = fn if rel_dir == '.' else (rel_dir.replace(os.sep, '/') + '/' + fn)
        pages[rel] = None

# footer.html / partner.html 처럼 다른 페이지에 끼워 넣는 조각은 지도에서 별도 표시
FRAGMENTS = {'footer.html', 'partner.html', '404.html', 'fortune.html'}  # 다른 페이지가 불러다 쓰는 조각

TITLE_RE = re.compile(r'<title[^>]*>(.*?)</title>', re.I | re.S)
CANON_RE = re.compile(r'<link[^>]+rel=["\']canonical["\'][^>]*>', re.I)
HREF_RE = re.compile(r'href=["\']([^"\'#?\s]+)', re.I)
NOINDEX_RE = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]*noindex', re.I)

info = {}
inlinks = {}
page_sents = {}     # rel -> 정규화된 문장 목록 (반복 검사용)
page_text_len = {}  # rel -> 본문 글자 수

DROP_RE = re.compile(r'<(script|style|noscript|svg|nav|header|footer|aside|template)\b.*?</\1>', re.I | re.S)
COMMENT_RE = re.compile(r'<!--.*?-->', re.S)
MAIN_RE = re.compile(r'<main\b[^>]*>(.*?)</main>', re.I | re.S)
BODY_RE = re.compile(r'<body\b[^>]*>(.*)</body>', re.I | re.S)
BLOCK_RE = re.compile(r'</?(p|div|li|ul|ol|br|h[1-6]|tr|td|th|section|article|details|summary|table|dt|dd|blockquote)\b[^>]*>', re.I)
SENT_SPLIT_RE = re.compile(r'(?<=[.!?。…])\s+|\n+')
MIN_SENT = 15  # 이보다 짧은 문장(버튼·라벨)은 반복 검사에서 뺀다


def body_sentences(h):
    h = COMMENT_RE.sub('', h)
    m = MAIN_RE.search(h) or BODY_RE.search(h)
    h = m.group(1) if m else h
    h = DROP_RE.sub(' ', h)
    h = BLOCK_RE.sub('\n', h)
    h = re.sub(r'<[^>]+>', ' ', h)
    h = htmllib.unescape(h)
    out = []
    total = 0
    for part in SENT_SPLIT_RE.split(h):
        t = re.sub(r'\s+', ' ', part).strip()
        total += len(t)
        if len(t) >= MIN_SENT:
            out.append(re.sub(r'\d+', '0', t))
    return out, total
url_of = {rel: file_url(rel) for rel in pages}
known_urls = set(url_of.values())


def norm_link(h, base_rel):
    if h.startswith(('http://', 'https://')):
        if h.startswith(SITE):
            h = h[len(SITE):] or '/'
        else:
            return None
    if h.startswith(('mailto:', 'tel:', 'javascript:', 'data:')):
        return None
    if not h.startswith('/'):
        base = os.path.dirname(base_rel)
        h = os.path.normpath(os.path.join('/' + base, h)).replace(os.sep, '/')
        if not h.startswith('/'):
            h = '/' + h
    if h.endswith('/index.html'):
        h = h[:-len('index.html')]
    if not h.endswith('/') and '.' not in h.rsplit('/', 1)[-1]:
        h += '/'
    return h


for rel in sorted(pages):
    h = read(rel)
    m = TITLE_RE.search(h)
    title = re.sub(r'\s+', ' ', m.group(1)).strip() if m else ''
    canon = ''
    cm = CANON_RE.search(h)
    if cm:
        hm = re.search(r'href=["\']([^"\']+)', cm.group(0))
        canon = hm.group(1) if hm else ''
    info[rel] = {
        'title': title,
        'canonical': canon,
        'noindex': bool(NOINDEX_RE.search(h)),
        'size': len(h.encode('utf-8')),
    }
    sents, tl = body_sentences(h)
    page_sents[rel] = sents
    page_text_len[rel] = tl
    seen = set()
    for hr in HREF_RE.findall(h):
        t = norm_link(hr, rel)
        if t and t != url_of[rel] and t not in seen:
            seen.add(t)
            inlinks.setdefault(t, set()).add(rel)

# ---------------------------------------------------------------- 2) 사이트맵
sitemap_urls = set()
sm = read('sitemap.xml')
for loc in re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', sm):
    p = loc[len(SITE):] if loc.startswith(SITE) else loc
    p = p or '/'
    if p.endswith('/index.html'):
        p = p[:-len('index.html')]
    sitemap_urls.add(p)

# ---------------------------------------------------------------- 3) 마지막 수정일 (git)
mod = {}
try:
    out = subprocess.run(['git', '-C', ROOT, 'log', '-n', '4000', '--no-renames', '--format=@@%cs', '--name-only'],
                         capture_output=True, text=True, timeout=240).stdout
    cur = ''
    for line in out.split('\n'):
        if line.startswith('@@'):
            cur = line[2:].strip()
        elif line.strip() and line.strip() not in mod:
            mod[line.strip()] = cur
except Exception:
    pass

# ---------------------------------------------------------------- 4) 그룹 정의 (위에서부터 먼저 맞는 그룹)
GROUPS = [
    ('home', '메인(홈)', lambda r: r == 'index.html', []),
    ('fragments', '조각·시스템 파일', lambda r: r in FRAGMENTS or r.startswith('partner/'), []),
    ('fortune', '운세·타로·꿈해몽', lambda r: r.startswith(('fortune/', 'dream/')) or r in ('fortune.html', 'fortune-adventure.html'),
     ['fortune.html', 'fortune/index', 'fortune/tarot', 'fortune/basics', 'dream/index']),
    ('festival-tools', '나들이 도구·지도', lambda r: r.startswith('festival/') and not r.startswith('festival/detail/'),
     ['festival/index.html', 'festival/tools', 'festival/worldcup', 'festival/roulette', 'festival/poster', 'festival/pick', 'festival/map', 'festival/camping-worldcup']),
    ('festival-detail', '나들이 장소 상세 페이지', lambda r: r.startswith('festival/detail/'),
     ['festival/detail']),
    ('blog-index', '블로그 목록', lambda r: r == 'blog/index.html', []),
    ('blog-posts', '블로그 글(운세·상식)', lambda r: r.startswith('blog/posts/'), ['blog/posts']),
    ('blog-magazine', '호호 매거진', lambda r: r.startswith('blog/magazine/'), ['blog/magazine']),
    ('blog-indoor', '실내 나들이 지역 페이지', lambda r: r.startswith('blog/indoor-kids/'), ['blog/indoor-kids']),
    ('blog-course', '아이랑 코스 글', lambda r: r.startswith('blog/kids-course/'), ['blog/kids-course']),
    ('blog-other', '블로그 기타', lambda r: r.startswith('blog/'), []),
    ('game-quiz-vote', '게임·퀴즈·투표', lambda r: r.startswith(('game/', 'quiz/', 'vote/')) or re.match(r'^(mgame\d+|hoho-[\w-]+|hoya-[\w-]+|jelly-[\w-]+|word-[\w-]+)\.html$', r),
     []),
    ('guides', '게임 공략·이용 가이드', lambda r: r.startswith(('guides/', 'guide/')), []),
    ('info', '사이트 안내·정책', lambda r: r.split('/')[0] in ('about', 'contact', 'privacy', 'terms', 'copyright', 'about.html', 'privacy.html', 'terms.html', 'copyright.html'),
     []),
    ('admin', '관리자(검색 제외)', lambda r: r.startswith('admin/'), []),
]


def group_of(rel):
    for gid, label, test, _ in GROUPS:
        if test(rel):
            return gid
    return 'other'


# ---------------------------------------------------------------- 5) 스크립트·워크플로 훑기
def list_files(d, exts):
    res = []
    base = os.path.join(ROOT, d)
    for dp, dns, fns in os.walk(base):
        dns[:] = [x for x in dns if x != '__pycache__']
        for fn in fns:
            if fn.endswith(exts):
                res.append(os.path.relpath(os.path.join(dp, fn), ROOT).replace(os.sep, '/'))
    return sorted(res)


script_files = list_files('scripts', ('.py',)) + sorted(f for f in os.listdir(ROOT) if f.endswith('.py'))
script_text = {s: read(s) for s in script_files}

wf_files = list_files('.github/workflows', ('.yml', '.yaml'))
workflows = []
for wf in wf_files:
    t = read(wf)
    name = re.search(r'^name:\s*(.+)$', t, re.M)
    head = t.split('\njobs:')[0]
    trig = []
    if re.search(r'^\s*workflow_dispatch', head, re.M): trig.append('수동')
    cr = re.findall(r'cron:\s*[\'"]([^\'"]+)', head)
    if cr: trig.append('예약 ' + ', '.join(cr))
    if re.search(r'^\s*push:', head, re.M): trig.append('올릴 때')
    if re.search(r'^\s*workflow_run:', head, re.M): trig.append('다른 작업 후')
    if re.search(r'^\s*(pull_request|issues|issue_comment):', head, re.M): trig.append('이슈·PR')
    scripts = sorted(set(re.findall(r'scripts/[\w./-]+\.py', t)))
    writes = bool(re.search(r'contents:\s*write', t))
    # 첫 줄 주석(설명)
    desc = ''
    for ln in t.split('\n')[1:12]:
        s = ln.strip()
        if s.startswith('#'):
            desc = s.lstrip('# ').strip()
            if desc:
                break
    workflows.append({'file': wf.split('/')[-1], 'name': (name.group(1).strip().strip('"\'') if name else wf),
                      'triggers': trig, 'scripts': scripts, 'writes': writes, 'note': desc})

# ---------------------------------------------------------------- 5.5) 반복 콘텐츠 계산
# 문장이 다른 페이지에도 똑같이 나오면 '반복'으로 본다 (같은 틀의 문장이 여러 페이지에 복사된 정도)
sent_pages = {}
for rel, sl in page_sents.items():
    for t in set(sl):
        sent_pages.setdefault(t, []).append(rel)
rep_pct = {}
for rel, sl in page_sents.items():
    uniq = set(sl)
    tot = sum(len(t) for t in uniq)
    dup = sum(len(t) for t in uniq if len(sent_pages[t]) >= 2)
    rep_pct[rel] = int(round(dup * 100.0 / tot)) if tot else 0

top_repeat = []
for t, pl in sent_pages.items():
    if len(pl) >= 5:
        top_repeat.append((len(pl), len(t), t, pl))
top_repeat.sort(key=lambda x: (-x[0], -x[1]))
top_repeat = [{'s': t[:110], 'n': n, 'ex': [url_of[r] for r in pl[:2]]} for n, _, t, pl in top_repeat[:25]]


def shingles(rel):
    t = re.sub(r'\s+', '', ''.join(page_sents.get(rel, [])))[:6000]
    return {hash(t[i:i + 5]) for i in range(max(0, len(t) - 4))}


def thin_len(rel):
    return page_text_len.get(rel, 0)


# ---------------------------------------------------------------- 6) 그룹 집계
groups = []
issues = []
bulk_hi = {}
bulk_thin = {}
all_by_group = {}
for rel in sorted(pages):
    all_by_group.setdefault(group_of(rel), []).append(rel)

label_of = {g[0]: g[1] for g in GROUPS}
marker_of = {g[0]: g[3] for g in GROUPS}
order = [g[0] for g in GROUPS] + ['other']
label_of['other'] = '기타'

for gid in order:
    rels = all_by_group.get(gid, [])
    if not rels:
        continue
    n_sm = n_noidx = n_orphan = 0
    plist = []
    for rel in rels:
        u = url_of[rel]
        i = info[rel]
        in_sm = u in sitemap_urls or (u.endswith('/') and u[:-1] in sitemap_urls)
        n_in = len(inlinks.get(u, ()))
        n_sm += in_sm
        n_noidx += i['noindex']
        bulkgrp = len(rels) > BULK
        if not i['noindex'] and not in_sm and gid not in ('fragments',):
            issues.append({'kind': '사이트맵에 없음', 'url': u, 'group': gid})
        # 대량 그룹(나들이 상세 등)은 화면 안에서 자바스크립트로 여는 경우가 많아 '링크 없음'을 따지지 않는다
        orphan = (n_in == 0 and not i['noindex'] and gid not in ('home', 'fragments') and not bulkgrp)
        n_orphan += orphan
        if orphan:
            issues.append({'kind': '다른 페이지에서 링크 없음', 'url': u, 'group': gid})
        if i['canonical']:
            c = i['canonical']
            c = c[len(SITE):] if c.startswith(SITE) else c
            cc = c[:-len('index.html')] if c.endswith('/index.html') else c
            if cc != u and not i['noindex']:
                issues.append({'kind': '대표 주소(canonical)가 다름', 'url': u, 'group': gid, 'detail': i['canonical']})
        elif not i['noindex'] and gid not in ('fragments', 'admin'):
            issues.append({'kind': '대표 주소(canonical) 없음', 'url': u, 'group': gid})
        if not i['title'] and gid not in ('fragments',):
            issues.append({'kind': '제목 없음', 'url': u, 'group': gid})
        plist.append({'url': u, 'path': rel, 'title': i['title'][:90], 'size': i['size'], 'mod': mod.get(rel, ''),
                      'sm': bool(in_sm), 'noindex': i['noindex'], 'in': n_in,
                      'ch': thin_len(rel), 'rp': rep_pct.get(rel, 0)})
        if not i['noindex'] and gid not in ('fragments', 'admin', 'home') and not bulkgrp:
            if rep_pct.get(rel, 0) >= 70 and thin_len(rel) >= 300:
                issues.append({'kind': '다른 페이지와 같은 문장이 많음(70% 이상)', 'url': u, 'group': gid, 'detail': '반복 %d%%' % rep_pct[rel]})
            if thin_len(rel) < 300:
                issues.append({'kind': '본문이 짧음(300자 미만)', 'url': u, 'group': gid, 'detail': '본문 %d자' % thin_len(rel)})
        if bulkgrp and not i['noindex']:
            if rep_pct.get(rel, 0) >= 70: bulk_hi[gid] = bulk_hi.get(gid, 0) + 1
            if thin_len(rel) < 300: bulk_thin[gid] = bulk_thin.get(gid, 0) + 1
    bulk = len(rels) > BULK
    # 반복 통계 (검색 허용 페이지 기준 / 없으면 전체)
    pool = [r for r in rels if not info[r]['noindex']] or rels
    rps = [rep_pct.get(r, 0) for r in pool]
    chs = [page_text_len.get(r, 0) for r in pool]
    gstats = {'n': len(pool), 'rp_med': int(statistics.median(rps)) if rps else 0,
              'rp_hi': sum(1 for x in rps if x >= 70), 'ch_med': int(statistics.median(chs)) if chs else 0,
              'thin': sum(1 for x in chs if x < 300)}
    if not bulk:
        sh = {r: shingles(r) for r in pool}
        best = {}
        keys = list(sh)
        for ai in range(len(keys)):
            for bi in range(ai + 1, len(keys)):
                a, b = keys[ai], keys[bi]
                if not sh[a] or not sh[b]:
                    continue
                j = len(sh[a] & sh[b]) / float(len(sh[a] | sh[b]))
                if j > best.get(a, (0, ''))[0]: best[a] = (j, b)
                if j > best.get(b, (0, ''))[0]: best[b] = (j, a)
        for pg in plist:
            if pg['path'] in best:
                j, o = best[pg['path']]
                pg['sim'] = int(round(j * 100)); pg['simto'] = url_of[o]
    markers = marker_of.get(gid, [])
    related = sorted(s for s, t in script_text.items() if any(m in t for m in markers)) if markers else []
    g = {'id': gid, 'label': label_of[gid], 'count': len(rels), 'in_sitemap': n_sm, 'noindex': n_noidx,
         'orphans': n_orphan, 'bulk': bulk, 'scripts': related[:12], 'rep': gstats,
         'pages': (plist[:5] if bulk else plist)}
    if bulk:
        g['issues_note'] = '페이지가 많아 요약만 표시합니다'
    groups.append(g)

# 사이트맵에는 있는데 파일이 없는 주소
page_urls = set(url_of.values())
page_urls_alt = page_urls | {u[:-1] for u in page_urls if u.endswith('/') and u != '/'}
for su in sorted(sitemap_urls):
    if su not in page_urls_alt and not su.endswith(('.xml', '.txt')):
        issues.append({'kind': '사이트맵에 있지만 파일 없음', 'url': su, 'group': ''})

# 이상한 점은 종류별 최대 40건
bulk_groups = {g['id'] for g in groups if g['bulk']}
by_kind = {}
for it in issues:
    key = it['kind'] if it['group'] not in bulk_groups else it['kind'] + ' · ' + label_of[it['group']] + '(요약)'
    by_kind.setdefault(key, []).append(it)
kinds = []
for k, lst in by_kind.items():
    summ = k.endswith('(요약)')
    kinds.append({'kind': k, 'count': len(lst), 'items': [] if summ else lst[:40], 'summary': summ})

payload = {
    'totals': {'pages': len(pages), 'sitemap_urls': len(sitemap_urls),
               'noindex': sum(1 for r in pages if info[r]['noindex']),
               'workflows': len(workflows), 'scripts': len(script_files)},
    'groups': groups,
    'issues': kinds,
    'workflows': workflows,
    'top_repeat': top_repeat,
}

# 내용이 그대로면 다시 쓰지 않는다 (generated 날짜 제외하고 비교)
out_path = os.path.join(ROOT, OUT)
old = None
try:
    with open(out_path, encoding='utf-8') as f:
        old = json.load(f)
except Exception:
    pass
if old and {k: v for k, v in old.items() if k != 'generated'} == payload:
    print('변경 없음 — 파일을 다시 쓰지 않았습니다.')
else:
    payload['generated'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
    print('저장:', OUT, os.path.getsize(out_path), 'bytes')
print('페이지', payload['totals']['pages'], '/ 사이트맵', payload['totals']['sitemap_urls'], '/ 점검 항목', sum(k['count'] for k in kinds))
