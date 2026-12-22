#!/usr/bin/env python3
"""scripts/add_kids_course_og.py

blog/kids-course/*.html (아이랑 나들이 추천 코스 글)에 공유 미리보기 메타(og:*·twitter:*)를 넣는다.

왜 필요한가
  코스 글 틀에 og:image 등이 없어서 카카오톡·SNS에 링크를 공유하면 사진·제목이 뜨지 않았다.
  (build_kids_course_pages.py 의 og:description 치환도 틀에 태그가 없어 조용히 건너뛰고 있었다.)

동작
  - 글마다 canonical 링크 바로 아래에 <!--og:v1--> … <!--/og:v1--> 구간을 넣는다.
    제목은 <h1>, 설명은 <meta name="description">, 주소는 canonical, 이미지는 사이트 대표 이미지(/data/og-home.png).
  - 이미 구간이 있으면 그 구간만 새 값으로 다시 쓴다(멱등: 값이 같으면 파일이 바뀌지 않는다).
  - 구간 밖에 이미 og/twitter 메타가 있는 글, canonical·h1·description 이 없는 글은 건드리지 않고 경고만 남긴다.
  - 글 본문·nav·robots 메타 등 다른 부분은 바꾸지 않는다.

사용법(저장소 루트에서):  python3 scripts/add_kids_course_og.py [--dry-run] [--root 경로]
종료 코드: 0 = 정상, 1 = 건드리지 못한 글이 있음
"""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kids_course_text as kct  # noqa: E402

ROOT = os.path.dirname(HERE)
if '--root' in sys.argv:
    ROOT = os.path.abspath(sys.argv[sys.argv.index('--root') + 1])


def main():
    dry = '--dry-run' in sys.argv
    files = sorted(glob.glob(os.path.join(ROOT, 'blog', 'kids-course', '*.html')))
    changed = same = kept = 0
    bad = []
    for path in files:
        name = os.path.basename(path)
        with open(path, encoding='utf-8', newline='') as f:
            page = f.read()
        out, msg = kct.ensure_share_meta(page)
        if msg.startswith('skip:'):
            kept += 1
            print('[그대로 둠] %s: %s' % (name, msg[5:].strip()))
            continue
        if msg != 'ok':
            bad.append((name, msg))
            print('[건너뜀] %s: %s' % (name, msg))
            continue
        if out == page:
            same += 1
            continue
        changed += 1
        if not dry:
            with open(path, 'w', encoding='utf-8', newline='') as f:
                f.write(out)
    print('코스 글 %d개: 새로 쓴 글 %d개, 이미 같은 글 %d개, 직접 넣은 메타라 그대로 둔 글 %d개, 건너뛴 글 %d개%s'
          % (len(files), changed, same, kept, len(bad), ' (dry-run: 저장 안 함)' if dry else ''))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
