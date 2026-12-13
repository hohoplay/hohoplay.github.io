#!/usr/bin/env python3
"""scripts/update_home_latest.py

홈(index.html) 헤더의 벨(🔔) 알림 패널 "최신 소식" 목록을 정적 HTML로 채워 넣는다. (2026-12-12: 본문 카드 → 헤더 벨 패널로 이동)

왜 필요한가
  호호픽(hoho-pick.html)은 자바스크립트가 Worker API에서 글을 받아 그려서, 스크립트를 실행하지
  않는 봇에게는 "불러오는 중..."만 보인다. 이 블록은 HTML에 글 제목·요약이 직접 들어 있게 한다.

[2026-11-30] 호호 매거진 글은 본문 맨 위 "📌 한줄요약" 박스의 문장을 "📌 요약문장"으로 보여 준다(매거진 목록 페이지와 같은 규칙,
  generate_community_posts.one_line_summary 를 그대로 가져다 씀). 한줄요약이 없는 글은 예전처럼 본문 앞부분.
  호호플레이 소식(blog/posts, 업데이트·공지)은 예전 방식 그대로다.

[2026-12-13] 모든 페이지의 벨(🔔)이 같은 목록을 쓰도록 data/latest-news.json 도 함께 쓴다(bell.js 가 읽음).
  index.html 에 표식이 없거나 index.html 이 없어도 JSON 은 쓴다(그 경우 index.html 은 건드리지 않음).

동작
  1. blog/magazine/*.html 과 blog/posts/*.html (generate_community_posts.py 가 만든 정적 글)에서
     제목·날짜·요약(meta description)을 읽는다. index.html 같은 목록 페이지는 제외한다.
  2. 날짜(같으면 글 번호) 내림차순으로 5개를 고른다.
  3. index.html 의 <!-- HOME_LATEST_START --> ~ <!-- HOME_LATEST_END --> 사이만 다시 쓴다.
     그 밖의 부분은 한 글자도 바꾸지 않는다. 내용이 같으면 파일을 쓰지 않는다(멱등).

실행 위치
  .github/workflows/sync_community_posts.yml 에서 generate_community_posts.py 바로 다음 단계로 실행한다.
  (같은 커밋으로 올라가므로 index.html 이 사람 손과 따로 커밋될 일이 없다.)

사용법(저장소 루트에서):  python3 scripts/update_home_latest.py [--dry-run] [--root 경로]
종료 코드: 0 = 정상(변경 없음 포함), 1 = 오류(표식 없음 등)
"""
import argparse
import glob
import html
import json
import os
import re
import sys

LATEST_COUNT = 5
EXCERPT_MAX = 240  # 홈 카드에서 3~4줄로 보이는 길이(호호 매거진 카드와 비슷하게)
START = '<!-- HOME_LATEST_START -->'
END = '<!-- HOME_LATEST_END -->'
SOURCES = [
    ('blog/magazine', '호호 매거진', '/blog/magazine/'),
    ('blog/posts', '호호플레이 소식', '/blog/posts/'),
]
TITLE_SUFFIX_RE = re.compile(r'\s*-\s*HOHO PLAY 커뮤니티\s*$')
DATE_RE = re.compile(r'HOHO PLAY\s*·\s*(\d{4})\.(\d{2})\.(\d{2})')
TITLE_RE = re.compile(r'<title>(.*?)</title>', re.S)
DESC_RE = re.compile(r'<meta\s+name="description"\s+content="(.*?)"\s*/?>', re.S)


def clean(text):
    text = text or ''
    for _ in range(3):  # 생성기가 이미 이스케이프된 글자를 한 번 더 이스케이프한 경우(&amp;amp;)까지 풀기
        new = html.unescape(text)
        if new == text:
            break
        text = new
    return re.sub(r'\s+', ' ', text).strip()


CONTENT_RE = re.compile(r'<div class="magazine-content[^>]*>(.*?)</div>', re.S)
FIRST_P_RE = re.compile(r'<p[^>]*>(.*?)</p>', re.S)
TAG_RE = re.compile(r'<[^>]+>')
GREETING_RE = re.compile(r'^안녕하세요[^.!。]*[.!]\s*')

# [ADD] 2026-11-30: 매거진 목록과 같은 "한줄요약" 뽑기. 저장소 맨 위(또는 scripts/)의 generate_community_posts.py 에서 가져오며,
# 못 가져오면(파일 없음 등) 한줄요약 없이 예전처럼 본문 앞부분을 쓴다(홈이 깨지지 않게 함).
try:
    # generate_community_posts.py 는 저장소 맨 위(워크플로가 `python generate_community_posts.py` 로 실행)에 있다. scripts/ 에 있어도 찾는다.
    _here = os.path.dirname(os.path.abspath(__file__))
    for _d in (os.path.dirname(_here), _here):
        if _d not in sys.path:
            sys.path.insert(0, _d)
    from generate_community_posts import one_line_summary as _one_line_summary
except Exception:
    _one_line_summary = None

MAGAZINE_BADGE = '호호 매거진'
# 글 본문 바로 뒤에 템플릿이 붙이는 박스(관련 링크·운세 안내) — 본문 범위를 여기서 끊는다.
CONTENT_END_MARKERS = ('<aside aria-label="함께 보면 좋은 페이지"', '<aside id="fortune-notice"')
CONTENT_START_RE = re.compile(r'<div class="magazine-content[^>]*>')
# 날짜만 있는 문단("🗓 최종 수정: 2026년 11월 26일")은 요약이 아니라서 건너뛴다(매거진 목록과 같은 규칙).
DATE_ONLY_PARA_RE = re.compile(
    r'^\W*(?:최종\s*)?(?:수정일?|업데이트)\s*[:：]?\s*\d{4}\s*[.\-년]\s*\d{1,2}\s*[.\-월]\s*\d{1,2}\s*일?\W*$')


def magazine_content_region(src):
    """매거진 글 html 에서 본문 구간(여는 태그 뒤 ~ 관련 링크 박스 앞)만 돌려준다. 못 찾으면 빈 문자열."""
    m = CONTENT_START_RE.search(src)
    if not m:
        return ''
    end = len(src)
    for mk in CONTENT_END_MARKERS:
        i = src.find(mk, m.end())
        if i != -1:
            end = min(end, i)
    return src[m.end():end]


def body_excerpt(src, skip_date_only=False):
    """본문(.magazine-content)에서 인사말을 뺀 첫 번째 '내용 있는' 문단. 없으면 빈 문자열."""
    m = CONTENT_RE.search(src)
    if not m:
        return ''
    for p in FIRST_P_RE.finditer(m.group(1)):
        text = GREETING_RE.sub('', clean(TAG_RE.sub(' ', p.group(1)))).strip()
        if skip_date_only and DATE_ONLY_PARA_RE.match(text):
            continue
        # 이모지·기호만 남은 줄은 건너뛴다(글자가 10자 이상인 문단만 사용).
        if len(re.findall(r'[0-9A-Za-z가-힣]', text)) >= 10:
            return text
    return ''


def parse_post(path, badge, url_dir):
    with open(path, 'r', encoding='utf-8') as fp:
        src = fp.read()
    m = TITLE_RE.search(src)
    d = DATE_RE.search(src)
    if not m or not d:
        return None
    title = TITLE_SUFFIX_RE.sub('', clean(m.group(1)))
    if not title:
        return None
    desc = ''
    if badge == MAGAZINE_BADGE and _one_line_summary is not None:
        # [ADD] 2026-11-30: 매거진은 "📌 한줄요약" 박스의 문장을 보여 준다(없으면 아래 본문 앞부분).
        try:
            one = _one_line_summary(magazine_content_region(src))
        except Exception:
            one = ''
        if one:
            desc = '📌 ' + clean(one)
    if not desc:
        desc = body_excerpt(src, skip_date_only=(badge == MAGAZINE_BADGE))
    if not desc:
        dm = DESC_RE.search(src)
        if dm:
            desc = clean(dm.group(1))
            # 설명이 제목으로 시작하면 제목 부분을 걷어낸다.
            if desc.startswith(title):
                desc = desc[len(title):].strip()
            desc = re.sub(r'^[\s:：\-–—]+', '', desc)
    if len(desc) > EXCERPT_MAX:
        cut = desc[:EXCERPT_MAX]
        sp = cut.rfind(' ')
        if sp >= EXCERPT_MAX - 25:  # 단어 중간에서 끊기지 않게 마지막 공백에서 자른다
            cut = cut[:sp]
        desc = cut.rstrip(' ,.·') + '…'
    stem = os.path.splitext(os.path.basename(path))[0]
    sort_id = int(stem) if stem.isdigit() else 0
    return {
        'title': title,
        'desc': desc,
        'date': '%s.%s.%s' % d.groups(),
        'sort': (d.group(1) + d.group(2) + d.group(3), sort_id),
        'badge': badge,
        'url': '%s%s.html' % (url_dir, stem),
    }


def collect(root):
    posts = []
    for folder, badge, url_dir in SOURCES:
        for path in sorted(glob.glob(os.path.join(root, folder, '*.html'))):
            if os.path.basename(path) == 'index.html':
                continue
            p = parse_post(path, badge, url_dir)
            if p:
                posts.append(p)
    posts.sort(key=lambda p: p['sort'], reverse=True)
    return posts[:LATEST_COUNT]


def render(posts):
    """헤더 벨 알림 패널 안의 목록. data-latest 는 '새 글 빨간 점' 판단용(가장 최신 글 주소)."""
    e = html.escape
    pad = ' ' * 24
    lines = [START,
             pad + '<ul class="nt-list" data-latest="%s">' % e(posts[0]['url'], quote=True)]
    for p in posts:
        lines.append(
            pad + '    <li><a href="%s"><span class="nt-badge">%s</span>'
            '<span class="nt-title">%s</span><span class="nt-date">%s</span></a></li>'
            % (e(p['url'], quote=True), e(p['badge']), e(p['title']), e(p['date'])))
    lines += [pad + '</ul>', pad + END]
    return '\n'.join(lines)


def write_json(root, posts, dry):
    """data/latest-news.json — 모든 페이지의 벨(bell.js)이 읽는 목록. 내용이 같으면 쓰지 않는다(멱등)."""
    path = os.path.join(root, 'data', 'latest-news.json')
    items = [{'url': p['url'], 'badge': p['badge'], 'title': p['title'], 'date': p['date']} for p in posts]
    old = None
    try:
        with open(path, 'r', encoding='utf-8') as fp:
            old = json.load(fp).get('items')
    except Exception:
        old = None
    if old == items:
        return False
    if dry:
        return True
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fp:
        fp.write(json.dumps({'updated': posts[0]['date'].replace('.', '-'), 'items': items}, ensure_ascii=False, indent=1) + '\n')
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    posts = collect(args.root)
    if not posts:
        print('정적 글을 하나도 읽지 못해 최신 소식을 그대로 둡니다.', file=sys.stderr)
        return 0

    if write_json(args.root, posts, args.dry_run):
        print('data/latest-news.json 갱신%s (최신 %d개)' % (' [dry-run]' if args.dry_run else '', len(posts)))

    index_path = os.path.join(args.root, 'index.html')
    try:
        with open(index_path, 'r', encoding='utf-8') as fp:
            page = fp.read()
    except OSError:
        print('index.html 을 읽지 못해 목록 JSON 만 갱신했습니다.')
        return 0
    if page.count(START) != 1 or page.count(END) != 1 or page.index(START) > page.index(END):
        print('index.html 에 HOME_LATEST 표식(START/END)이 없어 JSON 만 갱신했습니다.')
        return 0

    # START~END 사이만 교체한다(START 앞의 들여쓰기는 그대로 유지).
    i = page.index(START)
    j = page.index(END) + len(END)
    new_page = page[:i] + render(posts) + page[j:]
    if new_page == page:
        print('변경 없음 (최신 %d개 동일)' % len(posts))
        return 0
    for p in posts:
        print('  - [%s] %s  %s' % (p['date'], p['title'], p['url']))
    if args.dry_run:
        print('[dry-run] 저장하지 않았습니다.')
        return 0
    with open(index_path, 'w', encoding='utf-8') as fp:
        fp.write(new_page)
    print('index.html 최신 소식 %d개로 갱신 완료' % len(posts))
    return 0


if __name__ == '__main__':
    sys.exit(main())
