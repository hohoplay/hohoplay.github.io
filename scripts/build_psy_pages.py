#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_psy_pages.py — 심리테스트 정적 페이지를 CSV에서 한 번에 만들어 줍니다.

  psy/psy-tests.csv         한 문제 테스트 (처음 20개, 이후 매주 1개씩 늘어남) → psy/q01/ ~
  psy/psy-multi.csv         여러 문항 테스트 (처음 20개, 이후 매주 1개씩 늘어남) → psy/m01/ ~
  psy/psy-multi-result.csv  여러 문항 결과 유형

하는 일
  1) 테스트마다 주소가 있는 개별 페이지(psy/qNN/index.html, psy/mNN/index.html)를 만듭니다.
     (제목·설명·canonical·질문/문항 목록·유형 이름·다음 테스트 링크가 정적 HTML로 들어가요)
  2) 목록 페이지(psy/index.html)의 카드와 "전체 테스트 목록"(정적 링크)을 다시 만듭니다.
  3) sitemap.xml 에 없는 테스트 주소를 추가합니다.

CSV에 줄을 추가·수정한 뒤 이 스크립트를 한 번 돌리면 됩니다. 여러 번 돌려도 결과는 같아요.
상단 메뉴는 psy/index.html 의 메뉴를 그대로 복사하므로, sync_*_nav.py 를 돌린 뒤에 실행해도 되고 먼저 실행해도 됩니다.
(테스트를 21개 이상으로 늘릴 때는 psy-engine.js 가 아니라 이 스크립트만 돌리면 되고, 개수는 자동으로 PSY_CFG 에 들어가요.)

사용법:  python scripts/build_psy_pages.py
"""
import csv
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PSY = os.path.join(ROOT, 'psy')
SITE = 'https://hohoplaylab.com'
VERSION = '1.1.0'
UPDATED = '2026-12-28'
ENGINE_V = '20261226e'

e = lambda s: html.escape(s, quote=True)
DOT = ['#6366f1', '#ec4899', '#f59e0b', '#10b981', '#0ea5e9', '#a855f7', '#f97316', '#14b8a6', '#ef4444', '#84cc16']

# ───────────────────────── 데이터 ─────────────────────────
def read_csv(name):
    with open(os.path.join(PSY, name), encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def load():
    singles = []
    for r in read_csv('psy-tests.csv'):
        if not r.get('title') or not r.get('question'):
            continue
        opts = [(r['o%d' % n].strip(), r['t%d' % n].strip()) for n in range(1, 5) if (r.get('o%d' % n) or '').strip()]
        descs = [(r.get('d%d' % n) or '').strip() for n in range(1, 5) if (r.get('o%d' % n) or '').strip()]
        singles.append({'title': r['title'].strip(), 'question': r['question'].strip(), 'opts': opts, 'descs': descs})
    order, M = [], {}
    for r in read_csv('psy-multi.csv'):
        tid = r['tid']
        if tid not in M:
            M[tid] = {'title': r['title'].strip(), 'intro': r['intro'].strip(), 'qs': [], 'types': {}, 'tdesc': {}}
            order.append(tid)
        M[tid]['qs'].append((int(r['no'] or 0), r['question'].strip()))
    for r in read_csv('psy-multi-result.csv'):
        if r['tid'] in M:
            M[r['tid']]['types'][r['type'].strip().upper()] = r['name'].strip()
            M[r['tid']]['tdesc'][r['type'].strip().upper()] = (r.get('desc') or '').strip()
    multis = []
    for tid in order:
        m = M[tid]
        m['qs'] = [q for _, q in sorted(m['qs'])]
        m['names'] = [m['types'][k] for k in ('A', 'B', 'C') if k in m['types']]
        m['descs'] = [m['tdesc'].get(k, '') for k in ('A', 'B', 'C') if k in m['types']]
        multis.append(m)
    return singles, multis

def pid(kind, i):  # kind 'q' | 'm', i 는 0부터
    return '%s%02d' % (kind, i + 1)

def url(p):
    return '/psy/%s/' % p

# ───────────────────────── CSS ─────────────────────────
CSS = r""".psy-hero{display:flex;gap:7px;justify-content:center;align-items:center;margin-bottom:14px}
.psy-hero i{display:block;width:14px;height:14px;border-radius:3px;transform:rotate(45deg)}
.psy-hero i:nth-child(2){width:20px;height:20px}
.psy-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;max-width:440px;margin:0 auto}
.psy-card{position:relative;display:flex;align-items:center;gap:10px;text-align:left;padding:14px 12px;border-radius:14px;background:#1e293b;border:1.5px solid #334155;color:#e2e8f0;cursor:pointer;transition:.15s;font-family:inherit;min-width:0}
.psy-card:hover,.psy-card:focus-visible{border-color:#818cf8;background:#273449;outline:none}
.psy-card.done{border-color:#475569;background:#172033}
.psy-dia{flex:0 0 auto;display:block;width:11px;height:11px;border-radius:2px;transform:rotate(45deg)}
.psy-no{flex:0 0 auto;font-size:11px;font-weight:900;color:#94a3b8;letter-spacing:.04em}
.psy-name{flex:1 1 auto;min-width:0;font-size:13.5px;font-weight:800;color:#fff;line-height:1.35;word-break:keep-all}
.psy-chk{flex:0 0 auto;font-size:10.5px;font-weight:800;color:#6ee7b7}
.psy-go-wrap{max-width:440px;margin:18px auto 0}
.psy-note{font-size:11px;color:#64748b;margin:16px 0 0;line-height:1.7}
.psy-reset{background:none;border:none;color:#94a3b8;font-size:11.5px;font-weight:700;text-decoration:underline;cursor:pointer;font-family:inherit;padding:0;margin-top:6px}
.hidden{display:none!important}
.psy-tag{display:inline-block;margin-left:6px;font-style:normal;font-size:10px;font-weight:900;color:#a5b4fc;background:#312e81;padding:1px 6px;border-radius:999px;vertical-align:middle}
.quiz-option.picked{background:#312e81;border-color:#818cf8;color:#fff}
.psy-bar{height:8px;background:#334155;border-radius:10px;overflow:hidden;margin:0 0 20px}
.psy-bar i{display:block;height:100%;width:0;background:#818cf8;border-radius:10px;transition:width .25s}
.psy-dist{margin-top:14px;padding:14px 14px 6px;background:#172033;border:1.5px solid #334155;border-radius:16px;text-align:left}
.psy-dist-row{display:grid;grid-template-columns:minmax(0,38%) 1fr auto;gap:10px;align-items:center;margin-bottom:10px}
.psy-dist-n{font-size:12px;font-weight:800;color:#cbd5e1;line-height:1.3;word-break:keep-all}
.psy-dist-bar{height:8px;background:#334155;border-radius:10px;overflow:hidden}
.psy-dist-bar i{display:block;height:100%;border-radius:10px}
.psy-dist-v{font-size:11.5px;font-weight:800;color:#94a3b8}
.psy-sub{max-width:440px;margin:18px auto 8px;text-align:left;font-size:12px;font-weight:800;color:#94a3b8;letter-spacing:.02em}
.psy-sub b{color:#fbbf24;font-weight:900}
#p-q{font-size:19px;font-weight:800;margin-bottom:22px;line-height:1.55}
#p-title{font-size:12.5px;font-weight:900;color:#a5b4fc;margin-bottom:8px;letter-spacing:.02em}
.psy-res{text-align:left;border-radius:16px;padding:16px 16px 14px;background:#172033;border:1.5px solid #334155;margin-top:10px}
.psy-res.mine{background:#312e81;border-color:#818cf8;margin-top:0}
.psy-res-h{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px}
.psy-res-h b{font-size:16px;font-weight:900;color:#fff}
.psy-res-badge{font-size:10.5px;font-weight:900;padding:3px 9px;border-radius:999px;background:#334155;color:#cbd5e1}
.psy-res.mine .psy-res-badge{background:#fbbf24;color:#1e1b4b}
.psy-res-o{font-size:12.5px;color:#94a3b8;font-weight:700;margin:0 0 8px;line-height:1.5}
.psy-res.mine .psy-res-o{color:#c7d2fe}
.psy-res-d{font-size:14px;line-height:1.75;color:#e2e8f0;margin:0}
.psy-more-h{font-size:12px;font-weight:900;color:#94a3b8;margin:20px 0 0;text-align:left;letter-spacing:.02em}
@media(max-width:380px){.psy-grid{grid-template-columns:1fr}}
a.psy-card{text-decoration:none}
.psy-back{font-size:12px;font-weight:700;color:#94a3b8;text-decoration:none}
.psy-back:hover{color:#c7d2fe}
.psy-h1{font-size:1.6rem;font-weight:900;color:#fff;margin:0 0 10px;line-height:1.35;letter-spacing:-.01em}
.psy-lead{font-size:13.5px;color:#94a3b8;line-height:1.75;margin:0 0 6px}
.psy-list{margin:0 0 6px;padding:0;list-style:none}
.psy-list li{padding:10px 0;border-bottom:1px solid #f1f5f9;font-size:14px;line-height:1.65;color:#475569}
.psy-list li:last-child{border-bottom:0}
.psy-list a{color:#4f46e5;font-weight:800;text-decoration:none}
.psy-list a:hover{text-decoration:underline}
.psy-list .sub{display:block;font-size:12.5px;color:#64748b;margin-top:1px}
.psy-ol{margin:8px 0 4px;padding-left:22px;font-size:14.5px;line-height:1.85;color:#475569}
.psy-shot{margin:12px 0 6px;max-width:440px;pointer-events:none;user-select:none}
.psy-shot-h{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:12px;font-size:12px;font-weight:700;color:#94a3b8}
.psy-shot-n{font-size:12px;color:#94a3b8;margin:12px 0 0;text-align:center;font-weight:700}
.psy-chips{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 4px}
.psy-chips span{display:inline-flex;align-items:center;gap:7px;padding:7px 13px;border-radius:999px;background:#eef2ff;border:1px solid #e0e7ff;font-size:13px;font-weight:800;color:#3730a3}
.psy-chips i{display:block;width:8px;height:8px;border-radius:2px;transform:rotate(45deg)}
.psy-rel{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:10px}
.psy-rel a{display:flex;flex-direction:column;gap:2px;padding:12px 14px;border:1.5px solid #e2e8f0;border-radius:14px;background:#fff;text-decoration:none}
.psy-rel a:hover{border-color:#818cf8;background:#eef2ff}
.psy-rel .n{font-size:14px;font-weight:900;color:#1e293b}
.psy-rel .d{font-size:11.5px;font-weight:600;color:#64748b}
@media(max-width:480px){.psy-rel{grid-template-columns:1fr}}
/* 목록: 탭 + 테두리 없는 카드, 폭에 따라 2·4·5열 */
.psy-tabs{display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin:22px auto 6px}
.psy-tab{border:0;cursor:pointer;font-family:inherit;padding:10px 18px;border-radius:999px;background:#1e293b;color:#94a3b8;font-size:13.5px;font-weight:800;transition:.15s}
.psy-tab:hover{background:#273449;color:#e2e8f0}
.psy-tab b{color:#fbbf24;font-weight:900;margin-left:4px}
.psy-tab.on{background:#4f46e5;color:#fff}
.psy-tab.on b{color:#fde68a}
.psy-tab:focus-visible{outline:2px solid #a5b4fc;outline-offset:2px}
.psy-tabdesc{font-size:12px;color:#94a3b8;margin:10px 0 14px;text-align:center}
.psy-grid{max-width:none;gap:10px}
.psy-card{flex-direction:column;align-items:flex-start;justify-content:flex-start;gap:7px;padding:13px 12px 12px;min-height:86px;border:0;background:#1e293b}
.psy-card:hover,.psy-card:focus-visible{border:0;background:#2b3a55}
.psy-card.done{border:0;background:#172033}
.psy-top{display:flex;align-items:center;gap:7px;width:100%;padding-right:30px;box-sizing:border-box}
.psy-card .psy-tag{margin-left:2px;padding:1px 6px}
.psy-card .psy-chk{position:absolute;top:12px;right:11px}
.psy-card .psy-name{flex:0 0 auto;width:100%;font-size:13.5px}
@media(min-width:560px){.psy-grid{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media(min-width:900px){
.psy-wide{width:min(900px,calc(100vw - 48px));position:relative;left:50%;transform:translateX(-50%)}
.psy-grid{grid-template-columns:repeat(5,minmax(0,1fr))}
}
/* 목록 화면: 어두운 큰 사각형 없이 페이지 배경 위에 바로 (다크 모드는 theme.js 가 자동으로 어둡게 바꿔요) */
.psy-hub{background:transparent;color:#1e293b;padding:8px 0;overflow:visible;border-radius:0}
.psy-hub .psy-card{background:#fff;box-shadow:0 1px 4px rgba(15,23,42,.12)}
.psy-hub .psy-card:hover,.psy-hub .psy-card:focus-visible{background:#eef2ff;box-shadow:0 2px 8px rgba(79,70,229,.18)}
.psy-hub .psy-card.done{background:#f1f5f9;box-shadow:none}
.psy-hub .psy-name{color:#1e293b}
.psy-hub .psy-card.done .psy-name{color:#64748b}
.psy-hub .psy-no{color:#94a3b8}
.psy-hub .psy-chk{color:#059669}
.psy-hub .psy-tag{color:#4338ca;background:#e0e7ff}
.psy-hub .psy-tab{background:#e2e8f0;color:#475569}
.psy-hub .psy-tab:hover{background:#cbd5e1;color:#1e293b}
.psy-hub .psy-tab b{color:#d97706}
.psy-hub .psy-tab.on{background:#4f46e5;color:#fff}
.psy-hub .psy-tab.on b{color:#fde68a}
.psy-hub .psy-tabdesc,.psy-hub .q-sum,.psy-hub .psy-note,.psy-hub .psy-reset{color:#64748b}
html.hp-dark body .psy-hub .psy-card:not([data-hp-stage]):not([data-hp-stage] *){background:#1e293b!important;box-shadow:none}
html.hp-dark body .psy-hub .psy-card:hover:not([data-hp-stage]):not([data-hp-stage] *),html.hp-dark body .psy-hub .psy-card:focus-visible:not([data-hp-stage]):not([data-hp-stage] *){background:#2b3a55!important}
html.hp-dark body .psy-hub .psy-card.done:not([data-hp-stage]):not([data-hp-stage] *){background:#172033!important}
html.hp-dark body .psy-hub .psy-card.done .psy-name:not([data-hp-stage]):not([data-hp-stage] *){color:#94a3b8!important}
html.hp-dark body .psy-hub .psy-name:not([data-hp-stage]):not([data-hp-stage] *){color:#f1f5f9!important}
html.hp-dark body .psy-hub .psy-tab:not([data-hp-stage]):not([data-hp-stage] *){background:#1e293b!important;color:#cbd5e1!important}
html.hp-dark body .psy-hub .psy-tab.on:not([data-hp-stage]):not([data-hp-stage] *){background:#4f46e5!important;color:#fff!important}
html.hp-dark body .psy-hub .psy-tag:not([data-hp-stage]):not([data-hp-stage] *){background:#312e81!important;color:#a5b4fc!important}
html.hp-dark body .psy-hub .psy-tabdesc:not([data-hp-stage]):not([data-hp-stage] *),html.hp-dark body .psy-hub .q-sum:not([data-hp-stage]):not([data-hp-stage] *),html.hp-dark body .psy-hub .psy-note:not([data-hp-stage]):not([data-hp-stage] *),html.hp-dark body .psy-hub .psy-reset:not([data-hp-stage]):not([data-hp-stage] *){color:#94a3b8!important}"""

# ───────────────────────── 공통 조각 ─────────────────────────
def split_hub(s):
    m = s.index('<main')
    en = s.index('</main>') + len('</main>')
    return s[:m], s[m:en], s[en:]

def breadcrumb_ld(items):
    return json.dumps({
        '@context': 'https://schema.org', '@type': 'BreadcrumbList',
        'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': SITE + u} for i, (n, u) in enumerate(items)]
    }, ensure_ascii=False)

def set_head(head, title, desc, canonical, ld):
    head = re.sub(r'<title>.*?</title>', lambda m: '<title>%s</title>' % e(title), head, count=1, flags=re.S)
    head = re.sub(r'<meta name="description" content="[^"]*">', lambda m: '<meta name="description" content="%s">' % e(desc), head, count=1)
    head = re.sub(r'<link rel="canonical" href="[^"]*">', lambda m: '<link rel="canonical" href="%s">' % canonical, head, count=1)
    head = re.sub(r'<style id="psy-css">.*?</style>\n?', '', head, flags=re.S)
    head = re.sub(r'<script type="application/ld\+json" id="psy-ld">.*?</script>\n?', '', head, flags=re.S)
    extra = '<style id="psy-css">\n%s\n</style>\n<script type="application/ld+json" id="psy-ld">%s</script>\n' % (CSS, ld)
    return head.replace('</head>', extra + '</head>', 1)

def set_cmt(tail, cid):
    return re.sub(r"const CMT_GAME_ID = '[^']*';", "const CMT_GAME_ID = '%s';" % cid, tail)

BTN_NEXT = 'background:#4f46e5;color:#fff;padding:14px 28px;border-radius:9999px;font-weight:800;font-size:15px;border:none;cursor:pointer;font-family:inherit'

# ───────────────────────── 테스트 페이지 ─────────────────────────
def stage_single(t, no, total):
    return '''<div class="quiz-stage">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:12px;font-size:12px;font-weight:700">
                <a href="/psy/" class="psy-back">← 전체 목록</a><span style="color:#94a3b8">한 문제 테스트 %(no)02d / %(total)d</span>
            </div>
            <h1 class="psy-h1">%(title)s</h1>
            <div id="p-load">
                <p class="psy-lead">%(q)s</p>
                <p class="psy-lead" style="color:#64748b">테스트를 불러오는 중...</p>
            </div>
            <div id="p-play" class="hidden">
                <div id="p-q" style="font-size:19px;font-weight:800;margin-bottom:22px;line-height:1.55"></div>
                <div id="p-options" style="display:flex;flex-direction:column;gap:10px"></div>
                <p style="font-size:11.5px;color:#64748b;margin:16px 0 0;text-align:center">정답은 없어요. 처음 마음이 간 보기를 골라 보세요.</p>
            </div>
            <div id="p-end" class="hidden py-2">
                <div style="display:flex;justify-content:flex-end;margin-bottom:10px;font-size:12px;font-weight:700"><span id="p-end-left" style="color:#94a3b8"></span></div>
                <div id="p-end-q" style="font-size:15px;font-weight:800;margin-bottom:16px;line-height:1.55;text-align:left"></div>
                <div id="p-result"></div>
                <div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin-top:24px">
                    <button type="button" onclick="psyNext()" style="%(btn)s">다음 테스트 →</button>
                    <button type="button" onclick="psyRestart()" class="q-link-btn">다시 하기</button>
                    <a href="/psy/" class="q-link-btn">전체 목록</a>
                </div>
            </div>
        </div>''' % {'no': no, 'total': total, 'title': e(t['title']), 'q': e(t['question']), 'btn': BTN_NEXT}

def stage_multi(t, no, total):
    return '''<div class="quiz-stage">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:12px;font-size:12px;font-weight:700">
                <a href="/psy/#multi" class="psy-back">← 전체 목록</a><span style="color:#94a3b8">여러 문항 테스트 %(no)02d / %(total)d</span>
            </div>
            <h1 class="psy-h1">%(title)s</h1>
            <div id="p-load">
                <p class="psy-lead">%(intro)s</p>
                <p class="psy-lead" style="color:#64748b">테스트를 불러오는 중...</p>
            </div>
            <div id="p-mplay" class="hidden">
                <div style="display:flex;justify-content:flex-end;margin-bottom:8px;font-size:12px;font-weight:700"><span id="p-mprog" style="color:#94a3b8"></span></div>
                <div class="psy-bar" aria-hidden="true"><i id="p-mbar"></i></div>
                <div id="p-mq" style="font-size:19px;font-weight:800;margin-bottom:22px;line-height:1.55"></div>
                <div id="p-moptions" style="display:flex;flex-direction:column;gap:10px"></div>
                <div style="display:flex;justify-content:space-between;align-items:center;margin-top:16px">
                    <button type="button" id="p-mprev" onclick="psyPrev()" style="background:none;border:none;color:#94a3b8;font-weight:700;font-size:12px;cursor:pointer;padding:0;font-family:inherit;visibility:hidden">← 이전 문항</button>
                    <span style="font-size:11.5px;color:#64748b">정답은 없어요. 마음 가는 대로 골라 보세요.</span>
                </div>
            </div>
            <div id="p-mend" class="hidden py-2">
                <div style="display:flex;justify-content:flex-end;margin-bottom:10px;font-size:12px;font-weight:700"><span id="p-mend-left" style="color:#94a3b8"></span></div>
                <div id="p-mresult"></div>
                <div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin-top:24px">
                    <button type="button" onclick="psyNext()" style="%(btn)s">다음 테스트 →</button>
                    <button type="button" onclick="psyRestart()" class="q-link-btn">다시 하기</button>
                    <a href="/psy/" class="q-link-btn">전체 목록</a>
                </div>
            </div>
        </div>''' % {'no': no, 'total': total, 'title': e(t['title']), 'intro': e(t['intro']), 'btn': BTN_NEXT}

def related(kind, i, singles, multis):
    own = singles if kind == 'q' else multis
    other_kind = 'm' if kind == 'q' else 'q'
    other = multis if kind == 'q' else singles
    n = len(own)
    out = [('이전 테스트', pid(kind, (i - 1) % n), own[(i - 1) % n]['title']),
           ('다음 테스트', pid(kind, (i + 1) % n), own[(i + 1) % n]['title'])]
    for j in range(2):
        k = (i * 2 + j) % len(other)
        out.append(('이런 테스트도 있어요', pid(other_kind, k), other[k]['title']))
    return out

def shot_html(kind, i, t, singles, multis):
    """실제 결과 화면(psy-res 카드)을 그대로 쓴 정적 HTML 미리보기 — 글자는 이미지가 아니라 HTML."""
    if kind == 'q':
        o, tp = t['opts'][0]
        d = (t.get('descs') or [''])[0]
        rest = len(t['opts']) - 1
        lead = '보기를 고르면 이런 화면이 나와요. 아래는 ①번 보기를 골랐을 때의 예시예요.'
        h = ('<div class="quiz-stage psy-shot" role="img" aria-label="결과 화면 예시">'
             '<div class="psy-shot-h"><span>한 문제 테스트</span><span>결과 예시</span></div>'
             '<div class="psy-res mine"><div class="psy-res-h"><span class="psy-res-badge">내가 고른 선택</span><b>① %s</b></div>'
             '<p class="psy-res-o">“%s”</p><p class="psy-res-d">%s</p></div>'
             '<p class="psy-shot-n">나머지 %d개 선택의 풀이도 이어서 볼 수 있어요</p></div>') % (e(tp), e(o), e(d), rest)
        return h, lead
    n = len(t['qs'])
    a = (n + 1) // 2; r = n - a; b = (r + 1) // 2; c = r - b
    cnts = [a, b, c][:len(t['names'])]
    rows = ''.join('<div class="psy-dist-row"><span class="psy-dist-n">%s</span><span class="psy-dist-bar"><i style="width:%d%%;background:%s"></i></span><span class="psy-dist-v">%d/%d</span></div>'
                   % (e(nm), round(cnts[k] / n * 100), DOT[k % len(DOT)], cnts[k], n) for k, nm in enumerate(t['names']))
    d = (t.get('descs') or [''])[0]
    lead = '마지막 문항까지 풀면 이런 화면이 나와요. 아래는 첫 번째 유형이 나온 경우의 예시예요.'
    h = ('<div class="quiz-stage psy-shot" role="img" aria-label="결과 화면 예시">'
         '<div class="psy-shot-h"><span>여러 문항 테스트</span><span>결과 예시</span></div>'
         '<div class="psy-res mine"><div class="psy-res-h"><span class="psy-res-badge">나의 결과</span><b>%s</b></div><p class="psy-res-d">%s</p></div>'
         '<div class="psy-dist" aria-label="내 선택 분포 예시">%s</div>'
         '<p class="psy-shot-n">유형별로 몇 번 골랐는지도 함께 볼 수 있어요</p></div>') % (e(t['names'][0]), e(d), rows)
    return h, lead

def page_text(kind, i, t, singles, multis):
    total = len(singles) + len(multis)
    title = t['title']
    if kind == 'q':
        names = [tp for _, tp in t['opts']]
        lead = '『%s』은(는) “%s”라는 한 가지 상황에서 어떤 보기를 고르는지로 내 성향을 가볍게 읽어 보는 테스트예요. 보기는 %d개이고, 하나를 고르면 내가 고른 선택의 풀이가 가장 먼저 나온 뒤 나머지 선택의 풀이가 이어져요. 약 30초면 끝나서 쉬는 시간에 부담 없이 해 볼 수 있어요.' % (title, t['question'], len(t['opts']))
        how = '질문을 읽고 마음 가는 보기를 하나 고르면 바로 풀이 화면으로 넘어가요. 정답이 없으니 처음 떠오른 보기를 고르는 게 가장 재미있어요. 풀이에서는 유형 이름과 함께 그 선택이 가진 장점, 그리고 작은 팁을 한 줄 보여 드려요.'
        listing = ('<h2 class="hp-sec font-black text-lg text-slate-800 mb-3" style="margin-top:22px">이 테스트의 질문과 보기</h2>'
                   '<p class="text-slate-600 text-base leading-relaxed font-medium">질문: %s</p><ol class="psy-ol">%s</ol>') % (e(t['question']), ''.join('<li>%s</li>' % e(o) for o, _ in t['opts']))
        kind_label = '한 문제 테스트'
        faq1 = ('Q. 결과는 어떻게 나오나요?', '보기를 하나 고르면 내가 고른 선택의 풀이가 가장 먼저 나오고, 나머지 %d개 보기의 풀이도 이어서 볼 수 있어요. 같은 상황에서 다른 선택을 한 사람은 어떻게 읽히는지 비교해 보세요.' % (len(t['opts']) - 1))
        desc = '『%s』 심리테스트 — %s 보기를 고르면 내 선택의 풀이가 먼저 나오고 나머지 선택의 풀이도 이어서 볼 수 있어요. 로그인 없이 약 30초.' % (title, t['question'])
    else:
        names = t['names']
        n = len(t['qs'])
        lead = '『%s』은(는) %d개 문항에 보기 3개씩 마음 가는 대로 고르고, 마지막 문항까지 풀면 내게 가장 가까운 유형이 나오는 테스트예요. %s 결과 유형은 %s 중 하나이고, 유형별로 몇 번씩 골랐는지도 함께 볼 수 있어요.' % (title, n, t['intro'], '·'.join(names))
        how = '문항마다 보기 3개 중 하나를 고르면 바로 다음 문항으로 넘어가요. 잘못 눌렀다면 “이전 문항”으로 돌아가 다시 고를 수 있어요. 마지막 문항까지 풀면 가장 많이 고른 유형이 내 결과로 나오고(같은 횟수라면 나중에 고른 쪽 유형), 다른 유형의 풀이도 이어서 볼 수 있어요.'
        listing = ('<h2 class="hp-sec font-black text-lg text-slate-800 mb-3" style="margin-top:22px">이 테스트의 문항 (%d개)</h2><ol class="psy-ol">%s</ol>') % (n, ''.join('<li>%s</li>' % e(q) for q in t['qs']))
        kind_label = '여러 문항 테스트'
        faq1 = ('Q. 결과는 어떻게 정해지나요?', '문항마다 보기 3개가 각각 A·B·C 유형에 연결되어 있고, 끝까지 풀었을 때 가장 많이 고른 유형이 내 결과예요. 두 유형이 같은 횟수라면 나중에 고른 쪽 유형을 보여 줘요.')
        desc = '『%s』 심리테스트 — %d개 문항을 끝까지 풀면 %s 중 내 유형이 나와요. %s 로그인 없이 바로 해 볼 수 있어요.' % (title, n, '·'.join(names), t['intro'])
    shot, shot_lead = shot_html(kind, i, t, singles, multis)
    chips = '<div class="psy-chips">%s</div>' % ''.join('<span><i style="background:%s"></i>%s</span>' % (DOT[k % len(DOT)], e(nm)) for k, nm in enumerate(names))
    rel = ''.join('<a href="%s"><span class="n">%s</span><span class="d">%s</span></a>' % (url(p), e(tt), e(lbl)) for lbl, p, tt in related(kind, i, singles, multis))
    faq_items = [faq1,
                 ('Q. 결과가 정확한가요?', '재미로 보는 가벼운 풀이예요. 의학적·심리학적 진단이나 검사가 아니라서 참고용으로만 즐겨 주세요.'),
                 ('Q. 내 선택이 저장되나요?', '고른 보기와 결과는 서버로 보내지 않아요. 어떤 테스트를 해 봤는지만 이 브라우저(localStorage)에 저장돼요.')]
    faq = ''.join('<div class="p-5 bg-slate-50 rounded-2xl border border-slate-100"><h3 class="font-black text-slate-800 mb-1" style="font-size:1rem">%s</h3><p class="text-slate-600">%s</p></div>' % (e(q), e(a)) for q, a in faq_items)
    P = 'class="text-slate-600 text-base md:text-lg leading-relaxed font-medium"'
    body = '''<div class="bg-white rounded-[2.5rem] shadow-sm border border-slate-100 mt-8" style="color:#1e293b">
<div id="p-desc" class="p-10" style="scroll-margin-top:70px;">
<h2 class="hp-sec font-black text-lg text-slate-800 mb-3" style="margin-top:0">테스트 소개</h2>
<p %(P)s>%(lead)s</p>
<h2 class="hp-sec font-black text-lg text-slate-800 mb-3" style="margin-top:22px">이렇게 진행돼요</h2>
<p %(P)s>%(how)s</p>
%(listing)s
<h2 class="hp-sec font-black text-lg text-slate-800 mb-3" style="margin-top:22px">이런 결과 화면이 나와요</h2>
<p %(P)s>%(shot_lead)s</p>
%(shot)s
<h2 class="hp-sec font-black text-lg text-slate-800 mb-3" style="margin-top:22px">결과 유형 미리보기</h2>
<p %(P)s>풀이에서 만나게 될 유형 이름이에요. 어떤 설명이 붙어 있는지는 직접 해 보고 확인해 보세요.</p>
%(chips)s
</div>
<div id="p-more" class="p-10" style="scroll-margin-top:70px;border-top:1px solid #f1f5f9;">
<h2 class="hp-sec font-black text-lg text-slate-800 mb-3" style="margin-top:0">다른 테스트도 해 보세요</h2>
<div class="psy-rel">%(rel)s</div>
<p style="margin-top:14px;font-size:13.5px"><a href="/psy/" style="color:#4f46e5;font-weight:800;text-decoration:underline">심리테스트 전체 %(total)d개 목록 보기 →</a></p>
</div>
<div id="p-tips" class="p-10" style="scroll-margin-top:70px;border-top:1px solid #f1f5f9;">
<h2 class="hp-sec font-black text-lg text-slate-800 mb-3" style="margin-top:0">자주 묻는 질문 (FAQ)</h2>
<div class="space-y-4">%(faq)s</div>
</div>
<div id="game-info" class="p-10" style="scroll-margin-top:70px;border-top:1px solid #f1f5f9;"><h3 class="font-black text-lg text-slate-800 mb-4">시스템 정보</h3><div class="grid grid-cols-2 md:grid-cols-4 gap-8"><div><span class="text-slate-400 font-bold text-xs block mb-2 uppercase tracking-widest">제작사</span><p class="text-xl font-black text-slate-800">HOHO PLAY</p></div><div><span class="text-slate-400 font-bold text-xs block mb-2 uppercase tracking-widest">엔진</span><p class="text-xl font-black text-slate-800">순수 자바스크립트</p></div><div><span class="text-slate-400 font-bold text-xs block mb-2 uppercase tracking-widest">버전</span><p class="text-xl font-black text-slate-800">%(ver)s</p></div><div><span class="text-slate-400 font-bold text-xs block mb-2 uppercase tracking-widest">이용 등급</span><p class="text-xl font-black text-indigo-500">전체 이용가</p></div></div><div id="game-updates" style="margin-top:20px;padding-top:18px;border-top:1px solid #f1f5f9"><h3 style="font-size:15px;font-weight:900;color:#1e293b;margin:0 0 8px">업데이트 내용</h3><p style="font-size:13px;font-weight:800;color:#4f46e5;margin:0 0 6px">v%(ver)s · %(upd)s</p><ul style="margin:0 0 14px;padding-left:20px;font-size:14px;line-height:1.7;color:#475569;list-style:disc"><li style="margin:0 0 4px">『%(title)s』 테스트 페이지를 새로 열었어요. %(kind)s이고, 로그인 없이 바로 해 볼 수 있어요.</li></ul></div></div>
</div>''' % {'P': P, 'lead': e(lead), 'how': e(how), 'listing': listing, 'chips': chips, 'shot': shot, 'shot_lead': e(shot_lead), 'rel': rel, 'total': total, 'faq': faq,
             'ver': VERSION, 'upd': UPDATED, 'title': e(title), 'kind': kind_label}
    return desc, body

def build_test_page(kind, i, t, singles, multis, head0, share, tail0):
    p = pid(kind, i)
    total_own = len(singles) if kind == 'q' else len(multis)
    desc, body = page_text(kind, i, t, singles, multis)
    stage = (stage_single if kind == 'q' else stage_multi)(t, i + 1, total_own)
    kind_name = '한 문제 테스트' if kind == 'q' else '여러 문항 테스트'
    head = set_head(head0, '%s - 심리테스트 | HOHO PLAY' % t['title'], desc, SITE + url(p),
                    breadcrumb_ld([('홈', '/'), ('심리테스트', '/psy/'), (t['title'], url(p))]))
    crumbs = ('<nav aria-label="현재 위치" style="font-size:12px;color:#94a3b8;margin:0 0 12px;font-weight:700">'
              '<a href="/" style="color:#64748b;text-decoration:none">홈</a> › <a href="/psy/" style="color:#64748b;text-decoration:none">심리테스트</a> › %s › %s</nav>') % (kind_name, e(t['title']))
    cfg = "<script>window.PSY_CFG = { mode: 'test', id: '%s', base: '/psy/', nq: %d, nm: %d };</script>" % (p, len(singles), len(multis))
    scr = '''<script>
            function gameNavScroll(key) {
                const el = document.getElementById(key);
                if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
                return false;
            }
        </script>'''
    main = '<main class="flex-grow max-w-2xl mx-auto w-full px-4 py-10">\n        %s\n        %s\n%s\n%s\n%s\n        %s\n        <script src="/psy/psy-engine.js?v=%s"></script>\n    </main>' % (crumbs, stage, share, body, scr, cfg, ENGINE_V)
    tail = set_cmt(tail0, 'psy-' + p)
    tail = tail.replace('const INQUIRY_GAME_NAME = "심리테스트";', 'const INQUIRY_GAME_NAME = "심리테스트 - %s";' % t['title'].replace('"', ''))
    tail = tail.replace('심리테스트에 대한 의견·제안·오류를 남겨주세요', '『%s』에 대한 의견·제안·오류를 남겨주세요' % t['title'])
    out = os.path.join(PSY, p)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(head + main + tail)

# ───────────────────────── 목록 페이지 ─────────────────────────
def hub_cards(singles, multis):
    def card(p, no, t, tag):
        return ('<a class="psy-card" data-id="%s" href="%s" aria-label="%s 심리테스트 하기">'
                '<span class="psy-top"><i class="psy-dia" style="background:%s"></i><span class="psy-no">%02d</span>%s</span>'
                '<span class="psy-name">%s</span><span class="psy-chk" aria-hidden="true"></span></a>') % (
                    p, url(p), e(t['title']), DOT[(no - 1) % len(DOT)], no,
                    ('<em class="psy-tag">%s</em>' % tag) if tag else '', e(t['title']))
    c1 = ''.join(card(pid('q', i), i + 1, t, '') for i, t in enumerate(singles))
    c2 = ''.join(card(pid('m', i), i + 1, t, '%d문항' % len(t['qs'])) for i, t in enumerate(multis))
    return c1, c2

def hub_stage(singles, multis):
    c1, c2 = hub_cards(singles, multis)
    return '''<div class="quiz-stage psy-wide psy-hub">
            <div id="p-start" class="text-center py-8">
                <div class="psy-hero" aria-hidden="true"><i style="background:#6366f1"></i><i style="background:#ec4899"></i><i style="background:#f59e0b"></i></div>
                <h1 style="font-size:1.8rem;font-weight:900;margin-bottom:10px">심리테스트</h1>
                <p style="color:#64748b;margin-bottom:6px;line-height:1.7">마음 가는 대로 골라 보세요. 정답은 없어요.<br>한 문제 테스트는 내가 고른 선택의 풀이가 먼저 나오고, 여러 문항 테스트는 끝까지 풀면 내 유형이 나와요.</p>
                <div class="psy-go-wrap"><button type="button" class="q-go" id="p-go" onclick="psyRandomStart()">아무 테스트나 시작하기</button></div>
                <div class="psy-tabs" role="tablist" aria-label="테스트 종류">
                    <button type="button" class="psy-tab on" id="p-tab1" role="tab" aria-selected="true" aria-controls="p-panel1" onclick="psyTab(1)">한 문제로 보는 테스트<b>%(n1)d</b></button>
                    <button type="button" class="psy-tab" id="p-tab2" role="tab" aria-selected="false" aria-controls="p-panel2" onclick="psyTab(2)">여러 문항 테스트<b>%(n2)d</b></button>
                </div>
                <div id="p-panel1" role="tabpanel" aria-labelledby="p-tab1">
                    <p class="psy-tabdesc">질문 하나에 보기를 고르면 바로 풀이가 나와요</p>
                    <div class="psy-grid" id="p-list">%(c1)s</div>
                </div>
                <div id="p-panel2" role="tabpanel" aria-labelledby="p-tab2" class="hidden">
                    <p class="psy-tabdesc">문항을 끝까지 풀면 내 유형이 나와요</p>
                    <div class="psy-grid" id="p-list2">%(c2)s</div>
                </div>
                <p class="q-sum" id="p-sum" style="margin-top:14px">전체 %(n)d개</p>
                <button type="button" class="psy-reset" onclick="psyResetDone()">해 본 표시 지우기</button>
                <p class="psy-note">재미로 가볍게 즐기는 테스트예요. 의학적·심리학적 진단이나 검사가 아니고, 정답도 없어요.<br>푼 기록은 이 브라우저에만 저장돼요.</p>
            </div>
        </div>
''' % {'n1': len(singles), 'n2': len(multis), 'n': len(singles) + len(multis), 'c1': c1, 'c2': c2}

def hub_all(singles, multis):
    li1 = ''.join('<li><a href="%s">%s</a><span class="sub">%s</span></li>' % (url(pid('q', i)), e(t['title']), e(t['question'])) for i, t in enumerate(singles))
    li2 = ''.join('<li><a href="%s">%s</a><span class="sub">%d문항 · 결과 유형: %s</span></li>' % (url(pid('m', i)), e(t['title']), len(t['qs']), e(' · '.join(t['names']))) for i, t in enumerate(multis))
    return '''<h2 class="hp-sec font-black text-lg text-slate-800 mb-3" id="hp-all" style="margin-top:0px">전체 테스트 %(n)d개 목록</h2>
<p class="text-slate-600 text-base md:text-lg leading-relaxed font-medium">테스트마다 따로 주소가 있어서 링크를 친구에게 바로 보낼 수 있어요. 한 문제로 보는 테스트 %(n1)d개와 여러 문항 테스트 %(n2)d개를 모두 모았어요.</p>
<h3 class="font-black text-slate-800" style="font-size:1rem;margin:18px 0 4px">한 문제로 보는 테스트 (%(n1)d개)</h3>
<ul class="psy-list">%(li1)s</ul>
<h3 class="font-black text-slate-800" style="font-size:1rem;margin:18px 0 4px">여러 문항 테스트 (%(n2)d개)</h3>
<ul class="psy-list">%(li2)s</ul>
''' % {'n': len(singles) + len(multis), 'n1': len(singles), 'n2': len(multis), 'li1': li1, 'li2': li2}

def region(s, name, new, anchor_start, anchor_end=None):
    """<!-- NAME_START --> … <!-- NAME_END --> 사이를 new 로 바꿉니다. 처음 한 번은 anchor 구간을 대체(또는 앞에 삽입)해요."""
    a, b = '<!-- %s_START -->' % name, '<!-- %s_END -->' % name
    block = a + '\n' + new + b
    if a in s:
        i = s.index(a)
        j = s.index(b) + len(b)
        return s[:i] + block + s[j:]
    i = s.index(anchor_start)
    j = s.index(anchor_end, i) if anchor_end else i
    return s[:i] + block + s[j:]

def build_hub(singles, multis, hub):
    head0, main, tail0 = split_hub(hub)
    total = len(singles) + len(multis)
    qmin = min(len(m['qs']) for m in multis)
    qmax = max(len(m['qs']) for m in multis)
    head = set_head(head0, '심리테스트 - HOHO PLAY | 질문 하나로 보는 가벼운 성향 테스트 %d종' % total,
                    '질문 하나에 보기를 고르면 풀이가 바로 나오는 테스트 %d개와, %d~%d문항을 끝까지 풀면 내 유형이 나오는 테스트 %d개. 로그인 없이 %d가지 심리테스트를 즐겨 보세요.' % (len(singles), qmin, qmax, len(multis), total),
                    SITE + '/psy/', breadcrumb_ld([('홈', '/'), ('심리테스트', '/psy/')]))
    main = region(main, 'PSY_STAGE', hub_stage(singles, multis), '<div class="quiz-stage">', '<section class="hp-sec" id="psy-sample"')
    main = region(main, 'PSY_ALL', hub_all(singles, multis), '<h2 class="hp-sec font-black text-lg text-slate-800 mb-3" id="hp-s5"')
    toc = '<div class="r"><span class="g">전체 목록</span><div class="c"><a href="#hp-all" onclick="return gameNavScroll(\'hp-all\')">전체 테스트 %d개 목록</a></div></div>' % total
    main = re.sub(r'<div class="r"><span class="g">전체 목록</span>.*?</div></div>', lambda m: toc, main, count=1, flags=re.S) if 'href="#hp-all"' in main else \
        main.replace('<div class="r"><span class="g">공략·FAQ</span>', toc + '<div class="r"><span class="g">공략·FAQ</span>', 1)
    main = main.replace('id="hp-s5" style="margin-top:0px"', 'id="hp-s5" style="margin-top:30px"')
    # 소개 문단의 개수는 테스트가 늘어도 맞도록 매번 다시 쓴다
    main = re.sub(r'테스트는 모두 \d+개예요\. 한 문제 테스트 \d+개는 질문 1개에 보기 4개, 여러 문항 테스트 \d+개는 (\d+)~(\d+)문항에',
                  lambda m: '테스트는 모두 %d개예요. 한 문제 테스트 %d개는 질문 1개에 보기 4개, 여러 문항 테스트 %d개는 %d~%d문항에' % (total, len(singles), len(multis), qmin, qmax), main, count=1)
    cfg = "window.PSY_CFG = { mode: 'hub', base: '/psy/', nq: %d, nm: %d };" % (len(singles), len(multis))
    main = re.sub(r"window\.PSY_CFG = \{[^}]*\};", lambda m: cfg, main)
    main = re.sub(r'/psy/psy-engine\.js\?v=\d+[a-z]?', '/psy/psy-engine.js?v=' + ENGINE_V, main)
    return head + main + tail0, main

def sitemap(singles, multis):
    p = os.path.join(ROOT, 'sitemap.xml')
    if not os.path.exists(p):
        return 0
    s = open(p, encoding='utf-8').read()
    ids = [pid('q', i) for i in range(len(singles))] + [pid('m', i) for i in range(len(multis))]
    add = ''
    for x in ids:
        loc = '%s/psy/%s/' % (SITE, x)
        if loc not in s:
            add += '  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>0.6</priority>\n  </url>\n' % (loc, UPDATED)
    if add:
        hub = '<loc>%s/psy/</loc>' % SITE
        i = s.index(hub)
        j = s.index('</url>\n', i) + len('</url>\n')
        s = s[:j] + add + s[j:]
        open(p, 'w', encoding='utf-8').write(s)
    return add.count('<url>')

def main():
    singles, multis = load()
    hub_path = os.path.join(PSY, 'index.html')
    hub = open(hub_path, encoding='utf-8').read()
    new_hub, hub_main = build_hub(singles, multis, hub)
    head0, _, tail0 = split_hub(new_hub)
    a = hub_main.index('<section style="max-width:56rem;margin:24px auto 0;padding:0 16px">')
    b = hub_main.index('</script>', a) + len('</script>')
    share = hub_main[a:b]
    for i, t in enumerate(singles):
        build_test_page('q', i, t, singles, multis, head0, share, tail0)
    for i, t in enumerate(multis):
        build_test_page('m', i, t, singles, multis, head0, share, tail0)
    with open(hub_path, 'w', encoding='utf-8') as f:
        f.write(new_hub)
    n = sitemap(singles, multis)
    print('목록 1페이지 + 테스트 %d페이지 생성 (한 문제 %d, 여러 문항 %d), sitemap 추가 %d건' % (len(singles) + len(multis), len(singles), len(multis), n))

if __name__ == '__main__':
    main()
