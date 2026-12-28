#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
심리테스트 주간 자동 생성 (한 문제 테스트 1개 + 여러 문항 테스트 1개)

흐름
  1) generate : Gemini로 새 테스트를 만들고 검사한 뒤 후보 목록(data/psy-candidates.json)에 쌓는다.
                PSY_AUTO_PUBLISH=1 이면 검사를 통과한 후보를 바로 발행한다.
  2) publish  : 후보 중 승인한 것(ids) 또는 대기 중인 전부(all)를 CSV 맨 뒤에 붙인다.
                기존 테스트 주소(q01~, m01~)는 그대로 유지되고 새 테스트는 q21, m21 … 로 늘어난다.
  이 스크립트는 CSV까지만 고친다. 페이지 생성(scripts/build_psy_pages.py)은 워크플로가 이어서 실행한다.

환경변수
  GEMINI_API_KEY    필수(generate 때)
  PSY_AUTO_PUBLISH  1/true 이면 생성 즉시 발행 (기본: 후보로만 쌓음)
  PSY_MAX_PENDING   종류별 대기 후보 상한 (기본 4) — 넘으면 그 종류는 새로 만들지 않음
"""
import argparse
import csv
import datetime
import json
import os
import random
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PSY = os.path.join(ROOT, 'psy')
CAND = os.path.join(ROOT, 'data', 'psy-candidates.json')
TESTS = 'psy-tests.csv'
MULTI = 'psy-multi.csv'
RESULT = 'psy-multi-result.csv'

MODELS = ['gemini-3.1-flash-lite', 'gemini-3-flash', 'gemini-flash-latest']
MAX_OUT = 4096
TRIES = 3

# 진단·치료처럼 들리거나 민감한 표현은 쓰지 않는다 (재미로 보는 가벼운 풀이)
BANNED = ['진단', '치료', '우울', '불안장애', '장애', '질환', '환자', '정신과', '정신병', '상담 받', '약물', '자살', '자해',
          '성격 검사', '과학적', '의학', '임상', '심리학적으로 증명', '100%', '정확히 맞']
THEMES = ['아침 루틴', '점심 메뉴', '주말 계획', '비 오는 날', '여행 짐 싸기', '새 학기', '월요일 출근', '친구 약속', '선물 고르기',
          '카페', '편의점', '집 꾸미기', '반려동물', '운동', '쇼핑', '휴대폰', '계절 바뀔 때', '밤늦은 시간', '퇴근길', '영화 보기',
          '책 고르기', '게임', '요리', '청소', '메신저', '사진 찍기', '버스·지하철', '공원 산책', '캠핑', '축제', '생일', '새해 다짐',
          '이사', '혼자 있는 날', '모임', '길 찾기', '용돈·저축', '취미 시작', '놀이공원', '바닷가']


def log(*a):
    print(*a, flush=True)


# ───────────────────────── CSV 입출력 ─────────────────────────
def read_csv(name):
    with open(os.path.join(PSY, name), encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def append_rows(name, rows):
    """기존 파일 맨 뒤에 행(딕셔너리)을 붙인다. 열 순서는 기존 파일의 머리글을 따르고,
    줄바꿈 방식(CRLF/LF)도 기존 파일을 따른다."""
    path = os.path.join(PSY, name)
    with open(path, 'rb') as f:
        raw = f.read()
    nl = '\r\n' if b'\r\n' in raw else '\n'
    prefix = '' if raw.endswith(b'\n') else nl
    with open(path, encoding='utf-8-sig', newline='') as f:
        head = next(csv.reader(f))
    for r in rows:
        miss = [h for h in head if h not in r]
        if miss or set(r) - set(head):
            raise RuntimeError('%s 열이 맞지 않습니다: 없음 %s / 남음 %s' % (name, miss, sorted(set(r) - set(head))))
    with open(path, 'a', encoding='utf-8', newline='') as f:
        if prefix:
            f.write(prefix)
        w = csv.writer(f, lineterminator=nl)
        for r in rows:
            w.writerow([r[h] for h in head])


def norm(t):
    return re.sub(r'[\s·・\-_?!.,~“”"\']', '', t or '').lower()


def existing_titles():
    ts = [r['title'] for r in read_csv(TESTS) if r.get('title')]
    seen, ms = set(), []
    for r in read_csv(MULTI):
        if r['tid'] not in seen:
            seen.add(r['tid'])
            ms.append(r['title'])
    return ts, ms


def next_multi_id():
    mx = 0
    for r in read_csv(MULTI):
        m = re.match(r'm(\d+)$', r['tid'] or '')
        if m:
            mx = max(mx, int(m.group(1)))
    return 'm%d' % (mx + 1)


# ───────────────────────── 후보 목록 ─────────────────────────
def load_cand():
    if not os.path.exists(CAND):
        return {'version': 1, 'items': []}
    with open(CAND, encoding='utf-8') as f:
        try:
            d = json.load(f)
        except ValueError:
            d = {'version': 1, 'items': []}
    d.setdefault('items', [])
    return d


def save_cand(d):
    os.makedirs(os.path.dirname(CAND), exist_ok=True)
    with open(CAND, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
        f.write('\n')


# ───────────────────────── Gemini ─────────────────────────
def call_gemini(prompt):
    from google import genai
    from google.genai import types
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key:
        raise RuntimeError('GEMINI_API_KEY 가 없습니다')
    try:
        client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=120_000))
    except Exception:
        client = genai.Client(api_key=key)
    try:
        cfg = types.GenerateContentConfig(max_output_tokens=MAX_OUT, temperature=0.9, response_mime_type='application/json')
    except Exception:
        cfg = types.GenerateContentConfig(max_output_tokens=MAX_OUT, temperature=0.9)
    last = None
    for m in MODELS:
        for n in range(1, 3):
            try:
                resp = client.models.generate_content(model=m, contents=prompt, config=cfg)
                text = (resp.text or '').replace('```json', '').replace('```', '').strip()
                if not text:
                    raise ValueError('빈 응답')
                return text
            except Exception as e:  # 과부하·한도는 잠시 뒤 재시도, 그 밖은 다음 모델로
                last = e
                msg = str(e).lower()
                if n == 1 and any(k in msg for k in ('503', '429', 'unavailable', 'overloaded', 'resource_exhausted', 'timeout', 'timed out')):
                    log('  ⏳ %s 일시 오류, 20초 뒤 재시도: %s' % (m, str(e)[:100]))
                    time.sleep(20)
                    continue
                log('  ⚠️ 모델 %s 실패: %s' % (m, str(e)[:150]))
                break
    raise RuntimeError('모든 Gemini 모델이 실패했습니다: %s' % last)


def pick_theme(titles):
    joined = ' '.join(titles)
    pool = [t for t in THEMES if t.split()[0][:2] not in joined] or THEMES
    return random.choice(pool)


def sample_single():
    rows = [r for r in read_csv(TESTS) if r.get('title')]
    r = random.choice(rows)
    return {'title': r['title'], 'question': r['question'],
            'options': [{'text': r['o%d' % i], 'type': r['t%d' % i], 'desc': r['d%d' % i]} for i in range(1, 5)]}


def sample_multi():
    ms = read_csv(MULTI)
    tid = random.choice(sorted({r['tid'] for r in ms}))
    qs = sorted([r for r in ms if r['tid'] == tid], key=lambda r: int(r['no'] or 0))
    ty = [r for r in read_csv(RESULT) if r['tid'] == tid]
    return {'title': qs[0]['title'], 'intro': qs[0]['intro'],
            'questions': [{'q': r['question'], 'a': r['a'], 'b': r['b'], 'c': r['c']} for r in qs],
            'types': [{'type': r['type'], 'name': r['name'], 'desc': r['desc']} for r in ty]}


RULES = """공통 규칙
- 한국어 존댓말(~예요, ~해요)로 쓴다. 이모지·특수기호·영어 약어(MBTI 등)는 쓰지 않는다.
- 재미로 보는 가벼운 성향 풀이다. 진단·치료·검사·병명·정확도·과학적 근거를 암시하는 표현은 쓰지 않는다.
- 풀이는 누구나 기분 좋게 읽을 수 있게, 장점을 먼저 말하고 부드러운 조언을 한 줄 덧붙인다. 특정 유형을 비하하지 않는다.
- 정치·종교·성별·외모·질병·돈 자랑 같은 민감한 소재는 피한다.
- 이미 있는 테스트와 제목·상황이 겹치지 않는 새로운 상황을 고른다.
- JSON 하나만 출력한다(설명·코드블록 없음)."""


def prompt_single(theme, titles):
    ex = json.dumps(sample_single(), ensure_ascii=False)
    return """호호플레이 사이트의 '한 문제로 보는 심리테스트'를 새로 1개 만들어 주세요.
질문 1개에 보기 4개이고, 보기마다 풀이가 있습니다. 이번 소재 힌트: "%s" (어울리지 않으면 비슷한 일상 상황으로 바꿔도 됩니다)

%s

분량
- title: 4~14자, 상황을 담은 짧은 제목
- question: 15~60자, 한 문장의 상황 질문
- options: 정확히 4개. text 4~30자(서로 뚜렷하게 다른 행동), type 4~12자(성향 이름, 4개 모두 달라야 함), desc 60~110자(2~3문장)

이미 있는 한 문제 테스트 제목(겹치지 말 것): %s

출력 형식 예시(이 모양 그대로, 내용은 완전히 새로):
%s""" % (theme, RULES, ', '.join(titles), ex)


def prompt_multi(theme, titles):
    ex = json.dumps(sample_multi(), ensure_ascii=False)
    return """호호플레이 사이트의 '여러 문항 심리테스트'를 새로 1개 만들어 주세요.
문항 6개, 문항마다 보기 3개(a·b·c)이고, a는 A유형, b는 B유형, c는 C유형 성향의 선택이어야 합니다. 마지막에 A·B·C 세 유형의 결과 풀이가 나옵니다. 이번 소재 힌트: "%s"

%s

분량
- title: 4~14자 (예: "나는 어떤 여행 스타일?" 처럼 결과가 궁금해지는 제목)
- intro: 15~60자, 테스트를 한 줄로 소개
- questions: 정확히 6개. q 8~40자, a·b·c 각 4~30자(세 보기는 비슷한 길이, 서로 뚜렷하게 다른 선택)
- types: A·B·C 3개. name 5~14자(유형 이름 3개는 서로 달라야 함), desc 60~110자(2~3문장)

이미 있는 여러 문항 테스트 제목(겹치지 말 것): %s

출력 형식 예시(이 모양 그대로, 내용은 완전히 새로):
%s""" % (theme, RULES, ', '.join(titles), ex)


# ───────────────────────── 검사 ─────────────────────────
class Bad(Exception):
    pass


def S(v):
    return re.sub(r'\s+', ' ', str(v if v is not None else '')).strip()


def need(cond, msg):
    if not cond:
        raise Bad(msg)


def rng(text, lo, hi, label):
    need(lo <= len(text) <= hi, '%s 길이 %d자 (허용 %d~%d)' % (label, len(text), lo, hi))


def clean_text(*texts):
    for t in texts:
        need(not re.search(r'[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]', t), '이모지 포함: %s' % t[:20])
        need(not re.search(r'[<>{}]|https?:', t), '기호·링크 포함: %s' % t[:20])
        for w in BANNED:
            need(w not in t, '금지 표현 "%s": %s' % (w, t[:24]))


def check_single(d, titles):
    title = S(d.get('title')); q = S(d.get('question'))
    rng(title, 4, 16, '제목'); rng(q, 12, 70, '질문')
    opts = d.get('options')
    need(isinstance(opts, list) and len(opts) == 4, '보기는 정확히 4개여야 함')
    out, types, texts = [], set(), set()
    for o in opts:
        tx, ty, ds = S(o.get('text')), S(o.get('type')), S(o.get('desc'))
        rng(tx, 3, 34, '보기'); rng(ty, 3, 14, '유형 이름'); rng(ds, 45, 130, '풀이')
        need(ty not in types and tx not in texts, '보기·유형이 겹침')
        types.add(ty); texts.add(tx); out.append([tx, ty, ds])
    clean_text(title, q, *[x for o in out for x in o])
    need(norm(title) not in {norm(t) for t in titles}, '이미 있는 제목: %s' % title)
    return {'title': title, 'question': q, 'opts': out}


def check_multi(d, titles):
    title = S(d.get('title')); intro = S(d.get('intro'))
    rng(title, 4, 16, '제목'); rng(intro, 12, 70, '소개')
    qs = d.get('questions')
    need(isinstance(qs, list) and 5 <= len(qs) <= 7, '문항은 5~7개여야 함')
    out = []
    for x in qs:
        q, a, b, c = S(x.get('q')), S(x.get('a')), S(x.get('b')), S(x.get('c'))
        rng(q, 6, 46, '문항')
        for lab, v in (('a', a), ('b', b), ('c', c)):
            rng(v, 3, 36, '보기 ' + lab)
        need(len({a, b, c}) == 3, '보기가 겹침')
        out.append([q, a, b, c])
    need(len({r[0] for r in out}) == len(out), '문항이 겹침')
    ty = d.get('types')
    need(isinstance(ty, list) and len(ty) == 3, '유형은 A·B·C 3개여야 함')
    by = {S(t.get('type')).upper(): t for t in ty}
    need(set(by) == {'A', 'B', 'C'}, '유형 코드는 A·B·C')
    types, names = [], set()
    for k in 'ABC':
        nm, ds = S(by[k].get('name')), S(by[k].get('desc'))
        rng(nm, 4, 18, '유형 이름'); rng(ds, 45, 130, '유형 풀이')
        need(nm not in names, '유형 이름이 겹침'); names.add(nm)
        types.append([k, nm, ds])
    clean_text(title, intro, *[x for r in out for x in r], *[x for t in types for x in t[1:]])
    need(norm(title) not in {norm(t) for t in titles}, '이미 있는 제목: %s' % title)
    return {'title': title, 'intro': intro, 'qs': out, 'types': types}


# ───────────────────────── 생성 ─────────────────────────
def generate(kind, titles):
    for n in range(1, TRIES + 1):
        theme = pick_theme(titles)
        log('  [%s] 시도 %d/%d (소재 힌트: %s)' % (kind, n, TRIES, theme))
        try:
            raw = call_gemini((prompt_single if kind == 'q' else prompt_multi)(theme, titles))
            d = json.loads(raw)
            if isinstance(d, list) and d:
                d = d[0]
            return (check_single if kind == 'q' else check_multi)(d, titles)
        except Bad as e:
            log('  ✋ 검사 탈락: %s' % e)
        except Exception as e:
            log('  ⚠️ 생성 실패: %s' % str(e)[:200])
    return None


def next_single_id():
    mx = 0
    for r in read_csv(TESTS):
        if (r.get('id') or '').strip().isdigit():
            mx = max(mx, int(r['id']))
    return mx + 1


def publish_item(it):
    d = it['data']
    if it['kind'] == 'q':
        ts, _ = existing_titles()
        need(norm(d['title']) not in {norm(t) for t in ts}, '이미 발행된 제목')
        row = {'id': str(next_single_id()), 'title': d['title'], 'question': d['question']}
        for n, o in enumerate(d['opts'], 1):
            row['o%d' % n], row['t%d' % n], row['d%d' % n] = o
        append_rows(TESTS, [row])
        it['page'] = 'q%02d' % (len(ts) + 1)
    else:
        _, ms = existing_titles()
        need(norm(d['title']) not in {norm(t) for t in ms}, '이미 발행된 제목')
        tid = next_multi_id()
        append_rows(MULTI, [{'tid': tid, 'title': d['title'], 'intro': d['intro'], 'no': str(i + 1),
                             'question': q[0], 'a': q[1], 'b': q[2], 'c': q[3]} for i, q in enumerate(d['qs'])])
        append_rows(RESULT, [{'tid': tid, 'type': t[0], 'name': t[1], 'desc': t[2]} for t in d['types']])
        it['page'] = 'm%02d' % (len(ms) + 1)
    it['status'] = 'published'
    it['published'] = datetime.date.today().isoformat()
    log('  ✅ 발행: %s → /psy/%s/  %s' % (it['kind'], it['page'], d['title']))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', choices=['generate', 'publish'], default='generate')
    ap.add_argument('--ids', default='', help='publish 모드: 쉼표로 구분한 후보 id, 또는 all')
    ap.add_argument('--kinds', default='q,m')
    a = ap.parse_args()
    auto = os.environ.get('PSY_AUTO_PUBLISH', '').strip().lower() in ('1', 'true', 'yes', 'y')
    max_pending = int(os.environ.get('PSY_MAX_PENDING', '4') or 4)
    cand = load_cand()
    items = cand['items']
    changed = 0

    if a.mode == 'generate':
        ts, ms = existing_titles()
        made = failed = 0
        for kind in [k for k in a.kinds.split(',') if k in ('q', 'm')]:
            pend = [i for i in items if i['kind'] == kind and i['status'] == 'pending']
            if len(pend) >= max_pending:
                log('[%s] 대기 후보가 %d개 쌓여 있어 이번엔 새로 만들지 않습니다.' % (kind, len(pend)))
                continue
            known = (ts if kind == 'q' else ms) + [i['data']['title'] for i in items if i['kind'] == kind]
            d = generate(kind, known)
            if not d:
                log('[%s] 이번 주 생성 실패 — 다음 실행 때 다시 시도합니다.' % kind)
                failed += 1
                continue
            it = {'id': 'c%s-%s' % (datetime.date.today().strftime('%Y%m%d'), kind), 'kind': kind,
                  'created': datetime.date.today().isoformat(), 'status': 'pending', 'data': d}
            if any(i['id'] == it['id'] for i in items):
                it['id'] += '-%d' % (len(items) + 1)
            items.append(it)
            made += 1
            changed += 1
            log('📝 후보 추가: %s  [%s] %s' % (it['id'], kind, d['title']))
        if failed and made == 0:
            save_cand(cand)
            return 1
        if auto:
            for it in [i for i in items if i['status'] == 'pending']:
                try:
                    publish_item(it)
                    changed += 1
                except Bad as e:
                    log('  ✋ 발행 건너뜀(%s): %s' % (it['id'], e))
    else:
        want = [x.strip() for x in a.ids.split(',') if x.strip()]
        pend = [i for i in items if i['status'] == 'pending']
        sel = pend if 'all' in want else [i for i in pend if i['id'] in want]
        if not sel:
            log('발행할 후보가 없습니다. (대기 중: %s)' % (', '.join(i['id'] for i in pend) or '없음'))
        for it in sel:
            try:
                publish_item(it)
                changed += 1
            except Bad as e:
                log('  ✋ 건너뜀(%s): %s' % (it['id'], e))

    save_cand(cand)
    pend = [i for i in items if i['status'] == 'pending']
    log('대기 중인 후보 %d개: %s' % (len(pend), ', '.join('%s(%s)' % (i['id'], i['data']['title']) for i in pend) or '없음'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
