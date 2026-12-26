/* 호호플레이 상단 메뉴 — "플레이하기" 큰 메뉴(메가메뉴) 표시 전용  [ADD] 2026-12-14
 *
 *  ● 하는 일: PC 폭(768px~)에서 상단 "🎮 플레이하기" 에 마우스를 올리면, 긴 세로 목록 대신
 *            왼쪽 분류 + 오른쪽 동그라미 아이콘 격자로 보여 준다.
 *  ● 메뉴 항목의 진짜 출처는 그대로 각 페이지 상단 메뉴(index.html 기준, sync_site_nav.py 가 맞춤)다.
 *    이 파일은 그 <a> 링크들을 읽어서 모양만 바꾼다. 그래서 메뉴를 추가·삭제·이름변경해도 이 파일은 안 고쳐도 되고,
 *    CATS 에 없는 새 항목은 "전체 게임" 맨 뒤에 자동으로 나온다. (이 파일이 안 불러와져도 예전 목록 메뉴가 그대로 동작)
 *  ● 불러오는 곳: ① [ADD] 2026-12-24 상단 메뉴가 바뀌는 페이지(Tailwind 메뉴)는 <head> 의 NAV_BOOT 블록에서 바로 불러온다(sync_site_nav.py 가 넣고 맞춤) ② footer.html (모든 페이지가 쓰는 하단 영역)의 숨은 이미지 onload — ①이 먼저 실행되면 이쪽은 아래 window.__navMega 검사로 아무 일도 안 한다.
 *  ● [ADD] 2026-12-20 메인 index.html 은 큰 메뉴를 페이지 안(HM_MEGA 블록)에 직접 갖고 있어서(내 컴퓨터에 받아 열어도 보임), 그 페이지에서는 PC 큰 메뉴를 만들지 않는다(html.hm-on). 모바일 햄버거는 그대로 이 파일이 맡는다.
 *  ● 모바일(햄버거 메뉴) 모양은 그대로 두고, [ADD] 2026-12-14 아래 두 가지만 더한다.
 *      ① 햄버거 메뉴가 열려 있는 동안 뒤쪽 페이지는 스크롤(마우스 휠·터치)이 안 되고, X(닫기)를 눌러야 다시 움직인다.
 *      ② 메뉴 안쪽·페이지의 스크롤바는 보이지 않게 한다(메뉴 안 목록 스크롤은 휠·터치로 그대로 가능).
 *      ③ 햄버거 메뉴를 "레고식 드릴다운"으로 보여 준다: 1단계(아이랑 / 플레이하기 + [2026-12-25] 바로 가는 링크 호호매거진·고객센터) → 누르면 2단계(플레이하기는 분류 칩 + 동그라미 아이콘, 나머지는 작은 글씨 목록), ‹ 로 되돌아감, X 로 닫으면 1단계로 초기화.
 *         각 페이지에 들어 있는 원래 메뉴(링크·버튼)는 숨겨 둔 채 그대로 읽어 쓰므로, 메뉴 항목을 고쳐도 이 파일은 안 고쳐도 된다.
 *      ④ [ADD] 2026-12-24 1단계 줄의 글씨와 화살표를 따로: 글씨(아이랑→/festival/, 플레이하기→/game/)를 누르면 그 페이지로 이동, 오른쪽 화살표를 누르면 아래 목록이 열린다. 약관·정책은 줄 전체가 목록 열기.
 *         PC 상단 메뉴도 같은 방식(글씨=이동, 둥근 화살표 버튼=목록 열기, 마우스를 올려도 열림). 화살표는 보라색 원형 버튼으로 눌러야 하는 곳임이 보이게 했다.
 *      대상: id 가 mobile-menu 로 끝나는 메뉴(mobile-menu · game-mobile-menu · fa-mobile-menu) — 메뉴 열림은 보이는지로 판단하므로 각 페이지의 열기/닫기 코드는 안 고쳐도 된다.
 *  ● 아이콘: /data/nav/<주소 끝 이름>.webp (160×160). 없으면 이모지 동그라미로 대체. */
(function () {
  'use strict';
  if (window.__navMega) return;
  window.__navMega = 1;

  /* 분류 — 왼쪽 목록. h = 메뉴 링크 주소(앞쪽 / 와 쿼리 제외), 순서 = 오른쪽 격자 순서 */
  var MAIN = ['hoya-typing-rpg.html', 'hoya-proverb-typing.html', 'hoho-cherry-blossom-typing.html', 'hoho-typing-fps.html', 'hoho-racing.html', 'hoho-run.html', 'hoho-tile-match.html', 'jelly-pop-7.html', 'hoho-dash.html', 'word-puzzle-dungeon.html'];
  var MINI = ['mgame1.html', 'mgame2.html', 'mgame3.html', 'mgame4.html', 'mgame5.html', 'mgame6.html', 'mgame7.html', 'mgame8.html', 'mgame9.html', 'mgame10.html'];
  var PLAY = ['fortune/', 'vote/', 'quiz/', 'psy/'];
  var CATS = [
    { n: '전체 게임', all: true },
    { n: '⌨️ 타자 게임', h: ['hoya-typing-rpg.html', 'hoya-proverb-typing.html', 'hoho-cherry-blossom-typing.html', 'hoho-typing-fps.html'] },
    { n: '🏃 액션·레이싱', h: ['hoho-racing.html', 'hoho-run.html', 'hoho-dash.html'] },
    { n: '🧩 퍼즐', h: ['hoho-tile-match.html', 'jelly-pop-7.html', 'word-puzzle-dungeon.html'] },
    { n: '🎲 미니게임', h: MINI },
    { n: '🔮 운세·참여', h: PLAY }
  ];
  var ORDER = MAIN.concat(MINI, PLAY);
  /* 사진이 없는 항목의 대체 이모지 + 색 */
  var EMO = { 'fortune/': ['🔮', '#7c3aed'], 'vote/': ['🗳️', '#0ea5e9'], 'quiz/': ['🧠', '#f59e0b'], 'psy/': ['💭', '#ec4899'] };

  var CSS = '' +
    '.nm-panel{width:min(880px,calc(100vw - 32px))!important;padding:0!important;max-height:calc(100vh - 100px)!important;overflow:hidden!important;border-radius:20px!important;box-shadow:0 24px 48px -12px rgba(15,23,42,.28)!important;z-index:60!important}' +
    '.nm-panel::before{content:"";position:absolute;left:0;right:0;top:-14px;height:14px}' +
    '.nm-panel .nm-wrap{display:flex;min-height:min(530px,calc(100vh - 100px));max-height:calc(100vh - 100px);text-align:left}' +
    '.nm-panel .nm-cats{flex:0 0 200px;margin:0;padding:18px 8px 18px 20px;list-style:none;display:flex;flex-direction:column;gap:2px;overflow-y:auto;box-sizing:border-box}' +
    '.nm-panel .nm-cats button{all:unset;box-sizing:border-box;display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;padding:11px 10px;border-radius:12px;font-size:15px;font-weight:800;color:#1e293b;cursor:pointer;line-height:1.3}' +
    '.nm-panel .nm-cats button:hover,.nm-panel .nm-cats button.on{color:#4f46e5;background:#eef2ff}' +
    '.nm-panel .nm-cats button:focus-visible{outline:2px solid #6366f1;outline-offset:1px}' +
    '.nm-panel .nm-cats svg{flex:0 0 auto;opacity:.7}' +
    '.nm-panel .nm-cats .nm-all{margin-top:auto;display:block;padding:11px 10px;font-size:13px;font-weight:800;color:#7c3aed;text-decoration:none;border-radius:12px}' +
    '.nm-panel .nm-cats .nm-all:hover{background:#f5f3ff}' +
    '.nm-panel .nm-pane{flex:1 1 auto;min-width:0;margin:14px 14px 14px 4px;padding:18px 18px 12px;background:#f1f5f9;border-radius:16px;overflow-y:auto;box-sizing:border-box}' +
    '.nm-panel .nm-pane h4{margin:0 0 12px;font-size:15px;font-weight:900;color:#1e293b}' +
    '.nm-panel .nm-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(96px,1fr));gap:14px 8px}' +
    '.nm-panel .nm-it{display:flex;flex-direction:column;align-items:center;gap:7px;padding:6px 2px;border-radius:14px;text-decoration:none!important;color:#1e293b!important;text-align:center;box-sizing:border-box}' +
    '.nm-panel .nm-it:hover{background:#fff}' +
    '.nm-panel .nm-ic{display:block;width:72px;height:72px;border-radius:50%;overflow:hidden;background:#cbd5e1;box-shadow:0 0 0 3px #fff;transition:transform .15s}' +
    '.nm-panel .nm-it:hover .nm-ic{transform:scale(1.06)}' +
    '.nm-panel .nm-ic img{display:block;width:100%;height:100%;object-fit:cover}' +
    '.nm-panel .nm-ic.nm-emo{display:flex;align-items:center;justify-content:center;font-size:32px;color:#fff}' +
    '.nm-panel .nm-nm{font-size:12.5px;font-weight:800;line-height:1.35;word-break:keep-all;max-width:100%}' +
    '.nm-panel .nm-it:hover .nm-nm{color:#4f46e5}' +
    '.nm-panel .nm-pane[hidden]{display:none}';

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function keyOf(href) {
    try { var u = new URL(href, location.origin); return u.pathname.replace(/^\//, '').replace(/\/index\.html$/, '/'); } catch (e) { return ''; }
  }
  function slugOf(k) { return k.replace(/\.html$/, '').replace(/\/$/, ''); }

  var styled = false;
  function addCss() {
    if (styled) return; styled = true;
    var st = document.createElement('style');
    st.id = 'nm-css'; st.textContent = CSS; document.head.appendChild(st);
  }

  /* 한 개의 "플레이하기" 드롭다운을 큰 메뉴로 바꾼다 */
  function build(panel) {
    if (panel.getAttribute('data-nm')) return true;
    var links = [].slice.call(panel.querySelectorAll('a[href]'));
    if (links.length < 4) return false;          // 예상과 다른 모양이면 건드리지 않는다
    var byKey = {}, extra = [];
    links.forEach(function (a) {
      var k = keyOf(a.getAttribute('href'));
      var it = { k: k, href: a.getAttribute('href'), label: (a.textContent || '').trim() };
      byKey[k] = it;
      if (ORDER.indexOf(k) < 0) extra.push(it);
    });
    function pick(keys) { return keys.map(function (k) { return byKey[k]; }).filter(Boolean); }
    var cats = CATS.map(function (c) {
      var items = c.all ? pick(ORDER).concat(extra) : pick(c.h);
      return { n: c.n, items: items };
    }).filter(function (c) { return c.items.length; });
    if (!cats.length) return false;

    function icon(it) {
      var emo = EMO[it.k];
      if (emo) return '<span class="nm-ic nm-emo" style="background:' + emo[1] + '" aria-hidden="true">' + emo[0] + '</span>';
      var s = slugOf(it.k);
      return '<span class="nm-ic" aria-hidden="true"><img src="/data/nav/' + esc(s) + '.webp" alt="" width="72" height="72" loading="lazy" decoding="async" onerror="this.parentNode.classList.add(\'nm-emo\');this.parentNode.style.background=\'#6366f1\';this.parentNode.textContent=\'🎮\'"></span>';
    }
    var chev = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg>';
    var h = '<div class="nm-wrap"><div class="nm-cats" role="tablist" aria-label="게임 분류">';
    cats.forEach(function (c, i) {
      h += '<button type="button" role="tab" data-i="' + i + '"' + (i ? '' : ' class="on" aria-selected="true"') + '>' + esc(c.n) + chev + '</button>';
    });
    h += '<a class="nm-all" href="/game/">게임 전체 보기 →</a></div>';
    cats.forEach(function (c, i) {
      h += '<div class="nm-pane" data-i="' + i + '"' + (i ? ' hidden' : '') + '><h4>' + esc(c.n) + '</h4><div class="nm-grid">';
      c.items.forEach(function (it) {
        h += '<a class="nm-it" href="' + esc(it.href) + '">' + icon(it) + '<span class="nm-nm">' + esc(it.label) + '</span></a>';
      });
      h += '</div></div>';
    });
    h += '</div>';

    addCss();
    panel.innerHTML = h;
    panel.classList.add('nm-panel');
    panel.setAttribute('data-nm', '1');

    var btns = [].slice.call(panel.querySelectorAll('.nm-cats button'));
    var panes = [].slice.call(panel.querySelectorAll('.nm-pane'));
    function show(i) {
      btns.forEach(function (b, j) { b.classList.toggle('on', i === j); b.setAttribute('aria-selected', i === j ? 'true' : 'false'); });
      panes.forEach(function (p, j) { p.hidden = i !== j; });
    }
    btns.forEach(function (b) {
      var i = +b.getAttribute('data-i');
      b.addEventListener('mouseenter', function () { show(i); });
      b.addEventListener('focus', function () { show(i); });
      b.addEventListener('click', function () { show(i); });
    });
    return true;
  }

  /* 화면 밖으로 삐져나가지 않게 가로 위치를 맞춘다 */
  function place(wrapper, panel) {
    var vw = document.documentElement.clientWidth;
    var w = Math.min(880, vw - 32);
    var r = wrapper.getBoundingClientRect();
    var left = Math.max(16, Math.min(r.left, vw - w - 16));
    panel.style.setProperty('left', (left - r.left) + 'px');
    panel.style.setProperty('right', 'auto');
  }


  /* ── 모바일 햄버거 메뉴 → 레고식 드릴다운 ── */
  /* 페이지마다 들어 있는 기존 모바일 메뉴 CSS(#mobile-menu > div {display:grid!important …})가 ID 선택자라, 이쪽도 ID + !important 로 써야 이긴다 */
  var MIDS = ['mobile-menu', 'game-mobile-menu', 'fa-mobile-menu'];
  var MRULES = [
    /* [FIX] 2026-12-20 아이폰: 100vh 는 주소창·하단 툴바까지 포함한 '가장 큰 화면' 높이라 메뉴 아랫부분(전체 게임 맨 끝 상식테스트 등)이 가려져 끝까지 스크롤이 안 됨.
     → 보이는 화면 기준 dvh 로 바꾸고, JS 가 잰 실제 남는 높이(--nm-avail)가 있으면 그것을 우선. 아래 여백도 홈 인디케이터만큼 더 줌. 앞의 줄은 옛 브라우저용 대체값. */
    ['', 'display:block;box-sizing:border-box;max-height:calc(100vh - 90px);max-height:calc(100dvh - 90px);max-height:var(--nm-avail,calc(100vh - 90px));overflow-y:auto;-webkit-overflow-scrolling:touch;background:#fff;text-align:left;font-family:inherit;padding:2px 0 24px;padding:2px 0 calc(24px + env(safe-area-inset-bottom,0px));gap:0'],
    ['.nmm-row', 'display:flex;align-items:center;justify-content:space-between;width:100%;margin:0;padding:14px 20px;font-family:inherit;font-size:15px;font-weight:800;line-height:1.4;color:#1e293b;background:#fff;border:0;border-bottom:1px solid #f1f5f9;border-radius:0;cursor:pointer;box-sizing:border-box;text-decoration:none'],
    ['.nmm-row.sub', 'color:#64748b'],
    /* [ADD] 2026-12-24 1단계 줄에서 글씨와 화살표를 따로: 글씨 = 그 코너 첫 화면으로 이동, 화살표 = 아래 목록 열기 */
    ['.nmm-rowx', 'display:flex;align-items:stretch;width:100%;margin:0;padding:0;background:#fff;border:0;border-bottom:1px solid #f1f5f9;border-radius:0;box-sizing:border-box'],
    ['.nmm-rowl', 'flex:1 1 auto;display:flex;align-items:center;min-width:0;margin:0;padding:14px 20px;font-family:inherit;font-size:15px;font-weight:800;line-height:1.4;color:#1e293b;background:transparent;border:0;border-radius:0;text-decoration:none;box-sizing:border-box'],
    ['.nmm-rowa', 'flex:0 0 auto;display:flex;align-items:center;justify-content:center;width:72px;margin:0;padding:0;font-family:inherit;color:#64748b;background:transparent;border:0;border-left:1px solid #f1f5f9;border-radius:0;cursor:pointer;box-sizing:border-box'],
    ['.nmm-rowl:active,.nmm .nmm-rowa:active', 'background:#f1f5f9'],
    ['.nmm-rowc', 'display:flex;align-items:center;justify-content:center;width:36px;height:36px;border-radius:50%;color:#4f46e5;background:#eef2ff;border:1px solid #c7d2fe;box-shadow:0 1px 2px rgba(79,70,229,.15)'],
    ['.nmm-rowa:active .nmm-rowc', 'background:#c7d2fe'],
    ['.nmm-rowa svg', 'opacity:1;flex:0 0 auto;stroke-width:3'],
    ['.nmm-row:active,.nmm .nmm-li:active', 'background:#f1f5f9'],
    ['.nmm-row svg', 'opacity:.55;flex:0 0 auto'],
    ['.nmm-back', 'display:flex;align-items:center;gap:6px;width:100%;margin:0;padding:13px 16px;font-family:inherit;font-size:14px;font-weight:900;line-height:1.4;color:#4f46e5;background:#fff;border:0;border-bottom:1px solid #f1f5f9;border-radius:0;position:sticky;top:0;z-index:2;cursor:pointer;box-sizing:border-box'],
    ['.nmm-chips', 'display:flex;gap:6px;overflow-x:auto;margin:0;padding:12px 16px 2px'],
    ['.nmm-chip', 'flex:0 0 auto;margin:0;padding:6px 12px;font-family:inherit;font-size:12.5px;font-weight:800;line-height:1.4;border-radius:999px;color:#475569;background:#f1f5f9;border:0;cursor:pointer'],
    ['.nmm-chip.on', 'color:#fff;background:#4f46e5'],
    ['.nmm-grid', 'display:grid;grid-template-columns:repeat(3,1fr);gap:12px 4px;margin:0;padding:14px 14px 6px'],
    ['.nmm-it', 'display:flex;flex-direction:column;align-items:center;gap:6px;margin:0;padding:4px 0;font-size:12px;font-weight:800;line-height:1.3;color:#1e293b;text-align:center;text-decoration:none;word-break:keep-all;background:transparent;border-radius:0'],
    ['.nm-ic', 'display:block;width:60px;height:60px;border-radius:50%;overflow:hidden;background:#cbd5e1;box-shadow:0 0 0 2px #e2e8f0'],
    ['.nm-ic img', 'display:block;width:100%;height:100%;object-fit:cover'],
    ['.nm-ic.nm-emo', 'display:flex;align-items:center;justify-content:center;font-size:27px;color:#fff'],
    ['.nmm-li', 'display:block;width:100%;margin:0;padding:11px 20px;font-family:inherit;font-size:14px;font-weight:700;line-height:1.4;color:#334155;background:#fff;border:0;border-bottom:1px solid #f8fafc;border-radius:0;text-align:left;cursor:pointer;box-sizing:border-box;text-decoration:none'],
    ['.nmm-li.on', 'color:#4f46e5;background:#eef2ff'],
    ['.nmm-li.dim', 'color:#64748b;font-size:13.5px']
  ];
  var MCSS = MIDS.map(function (id) { return '#' + id + '>[data-nm-orig]{display:none!important}'; }).join('') +
    MIDS.map(function (id) {
      return MRULES.map(function (r) {
        var decl = r[1].split(';').filter(Boolean).map(function (d) { return d + '!important'; }).join(';');
        var sel = r[0] === '' ? '#' + id + ' .nmm' : '#' + id + ' .nmm ' + r[0].replace(/,\.nmm /g, ',#' + id + ' .nmm ');
        return sel + '{' + decl + '}';
      }).join('');
    }).join('');
  /* 1단계 줄의 글씨를 누르면 가는 곳 (대표 페이지가 없는 묶음은 줄 전체가 목록 열기) */
  var GROUP_LINK = [[/아이랑/, '/festival/'], [/플레이/, '/game/']];
  function groupHref(title) {
    for (var i = 0; i < GROUP_LINK.length; i++) if (GROUP_LINK[i][0].test(title)) return GROUP_LINK[i][1];
    return '';
  }
  var CHEV_R = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg>';
  var CHEV_L = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="m15 6-6 6 6 6"/></svg>';

  /* 원래 메뉴(라벨 → 링크/버튼 묶음)를 읽어 그룹 목록으로 만든다. 모양이 예상과 다르면 null → 원래 메뉴 그대로 둔다 */
  function parseMobile(menu) {
    var root = null, kids = [].slice.call(menu.children);
    for (var i = 0; i < kids.length; i++) {
      if (kids[i].querySelector && kids[i].querySelector(':scope > a[href], :scope > button')) { root = kids[i]; break; }
    }
    if (!root) return null;
    var groups = [], cur = null;
    [].slice.call(root.children).forEach(function (el) {
      var tag = el.tagName;
      if (tag === 'A' || tag === 'BUTTON') {
        if (!cur) { cur = { title: '', items: [] }; groups.push(cur); }
        var on = (' ' + (el.className || '') + ' ').indexOf(' bg-indigo-50 ') >= 0;
        cur.items.push({ el: el, tag: tag, href: tag === 'A' ? el.getAttribute('href') : '', label: (el.textContent || '').trim(), k: tag === 'A' ? keyOf(el.getAttribute('href')) : '', on: on });
      } else {
        var tx = (el.textContent || '').trim();
        if (tx && !el.querySelector('a[href],button')) { cur = { title: tx, items: [] }; groups.push(cur); }   // 라벨
        else { if (cur && cur.items.length) cur = null; }                                                    // 구분선
      }
    });
    groups = groups.filter(function (g) { return g.items.length; });
    if (groups.length < 2) return null;
    /* [2026-12-25] 라벨 없는 묶음 = 드롭다운 없이 바로 가는 링크(호호매거진·고객센터). 목록을 여는 줄이 아니라 링크 줄로 그대로 보여 준다 */
    groups.forEach(function (g) { g.direct = !g.title; g.sub = !g.direct && !/아이랑|플레이/.test(g.title); });
    return groups;
  }

  function buildMobile(menu) {
    var groups = parseMobile(menu);
    if (!groups) return false;
    var st = document.getElementById('nm-css-mm');
    if (!st) { st = document.createElement('style'); st.id = 'nm-css-mm'; st.textContent = MCSS; document.head.appendChild(st); }
    [].slice.call(menu.children).forEach(function (c) { c.setAttribute('data-nm-orig', '1'); });
    var box = document.createElement('div');
    box.className = 'nmm';
    menu.appendChild(box);
    var view = -1, chip = 0;

    function gameCats(g) {
      var by = {}, extra = [];
      g.items.forEach(function (it) { by[it.k] = it; if (ORDER.indexOf(it.k) < 0) extra.push(it); });
      var pick = function (ks) { return ks.map(function (k) { return by[k]; }).filter(Boolean); };
      return CATS.map(function (c) { return { n: c.n.replace(/^[^0-9A-Za-z\uAC00-\uD7A3]+/, ''), items: c.all ? pick(ORDER).concat(extra) : pick(c.h) }; }).filter(function (c) { return c.items.length; });
    }
    function isGame(g) { return g.items.filter(function (it) { return ORDER.indexOf(it.k) >= 0; }).length >= 4; }
    function icon(it) {
      var emo = EMO[it.k];
      if (emo) return '<span class="nm-ic nm-emo" style="background:' + emo[1] + '" aria-hidden="true">' + emo[0] + '</span>';
      return '<span class="nm-ic" aria-hidden="true"><img src="/data/nav/' + esc(slugOf(it.k)) + '.webp" alt="" width="60" height="60" loading="lazy" decoding="async" onerror="this.parentNode.classList.add(\'nm-emo\');this.parentNode.style.background=\'#6366f1\';this.parentNode.textContent=\'🎮\'"></span>';
    }
    function render() {
      var h = '';
      if (view < 0) {
        groups.forEach(function (g, i) {
          if (g.direct) {
            g.items.forEach(function (it, j) {
              if (it.tag === 'A') h += '<a class="nmm-row" href="' + esc(it.href) + '">' + esc(it.label) + '</a>';
              else h += '<button type="button" class="nmm-row" data-d="' + i + '-' + j + '">' + esc(it.label) + '</button>';
            });
            return;
          }
          var href = g.sub ? '' : groupHref(g.title);
          if (href) h += '<div class="nmm-rowx"><a class="nmm-rowl" href="' + href + '">' + esc(g.title) + '</a><button type="button" class="nmm-rowa" data-g="' + i + '" aria-label="' + esc(g.title) + ' 목록 열기"><span class="nmm-rowc">' + CHEV_R + '</span></button></div>';
          else h += '<button type="button" class="nmm-row' + (g.sub ? ' sub' : '') + '" data-g="' + i + '">' + esc(g.title) + CHEV_R + '</button>';
        });
      } else {
        var g = groups[view];
        h += '<button type="button" class="nmm-back" data-back="1">' + CHEV_L + esc(g.title) + '</button>';
        if (isGame(g)) {
          var cats = gameCats(g); if (chip >= cats.length) chip = 0;
          h += '<div class="nmm-chips">' + cats.map(function (c, i) { return '<button type="button" class="nmm-chip' + (i === chip ? ' on' : '') + '" data-c="' + i + '">' + esc(c.n) + '</button>'; }).join('') + '</div><div class="nmm-grid">';
          cats[chip].items.forEach(function (it) { h += '<a class="nmm-it" href="' + esc(it.href) + '">' + icon(it) + '<span>' + esc(it.label) + '</span></a>'; });
          h += '</div>';
        } else {
          g.items.forEach(function (it, j) {
            if (it.tag === 'A') h += '<a class="nmm-li' + (it.on ? ' on' : '') + (g.sub ? ' dim' : '') + '" href="' + esc(it.href) + '">' + esc(it.label) + '</a>';
            else h += '<button type="button" class="nmm-li' + (g.sub ? ' dim' : '') + '" data-b="' + j + '">' + esc(it.label) + '</button>';
          });
        }
      }
      box.innerHTML = h;
      box.scrollTop = 0;
    }
    box.addEventListener('click', function (e) {
      var t = e.target.closest ? e.target.closest('[data-g],[data-back],[data-c],[data-b],[data-d]') : null;
      if (!t) return;
      if (t.hasAttribute('data-g')) { view = +t.getAttribute('data-g'); chip = 0; render(); }
      else if (t.hasAttribute('data-back')) { view = -1; render(); }
      else if (t.hasAttribute('data-c')) { chip = +t.getAttribute('data-c'); render(); box.scrollTop = 0; }
      else if (t.hasAttribute('data-d')) { var dd = t.getAttribute('data-d').split('-'), di = groups[+dd[0]] && groups[+dd[0]].items[+dd[1]]; if (di && di.el) di.el.click(); }
      else if (t.hasAttribute('data-b')) { var it = groups[view].items[+t.getAttribute('data-b')]; if (it && it.el) it.el.click(); }
    });
    menu.__nmmReset = function () { if (view !== -1 || chip) { view = -1; chip = 0; render(); } };
    render();
    return true;
  }

  /* ── 모바일 햄버거 메뉴가 열려 있는 동안 뒤쪽 페이지 잠금 + 스크롤바 숨김 ── */
  function mobileLock() {
    var SEL = '[id$="mobile-menu"]';
    var menus = [].slice.call(document.querySelectorAll(SEL));
    if (!menus.length || window.__nmLock) return;
    window.__nmLock = 1;
    var st = document.createElement('style');
    st.id = 'nm-css-m';
    st.textContent = SEL + ',' + SEL + ' *{scrollbar-width:none!important;-ms-overflow-style:none!important;overscroll-behavior:contain}' +
      SEL + '::-webkit-scrollbar,' + SEL + ' *::-webkit-scrollbar{display:none!important;width:0!important;height:0!important}' +
      /* 열린 메뉴는 상단바 아래에 '얹는' 모양으로(페이지 높이를 늘리지 않음) — 안 그러면 메뉴가 열릴 때 뒤쪽 페이지가 아래로 밀려 스크롤 위치가 튄다 */
      SEL + '{position:absolute!important;top:100%;left:0;right:0;z-index:60}' +
      /* 잠금은 html 에만 건다(body 에도 걸면 position:sticky 상단바가 같이 밀려 올라간다) */
      'html.nm-lock{overflow:hidden!important;overscroll-behavior:none}';
    document.head.appendChild(st);
    menus.forEach(function (m) {                               // 상단바가 위치 기준이 되도록(보통 sticky 라 이미 기준임)
      var nv = m.closest('nav,header');
      if (nv && getComputedStyle(nv).position === 'static') nv.style.position = 'relative';
    });
    var de = document.documentElement, locked = false, oldPad = '';
    function isOpen() {
      if (window.innerWidth >= 768) return false;
      return menus.some(function (m) {
        var cs = getComputedStyle(m);
        return cs.display !== 'none' && cs.visibility !== 'hidden' && m.offsetHeight > 0;
      });
    }
    /* [FIX] 2026-12-20 열린 메뉴가 쓸 수 있는 높이 = 보이는 화면 높이(window.innerHeight, 아이폰은 툴바 제외) − 메뉴가 시작되는 위치 − 여백 */
    function setAvail() {
      menus.forEach(function (m) {
        if (!m.offsetHeight) return;
        var top = Math.max(0, m.getBoundingClientRect().top);
        var h = Math.max(240, Math.floor(window.innerHeight - top - 8));
        if (m.style.getPropertyValue('--nm-avail') !== h + 'px') m.style.setProperty('--nm-avail', h + 'px');   // 같은 값이면 건드리지 않음(style 변경 감시가 다시 돌지 않게)
      });
    }
    function update() {
      var open = isOpen();
      if (open) {
        menus.forEach(function (m) { if (m.__nmm === undefined && m.offsetHeight > 0) m.__nmm = buildMobile(m) || false; });
      } else {
        menus.forEach(function (m) { if (m.__nmmReset) m.__nmmReset(); });
      }
      if (open) setAvail();
      if (open === locked) return;
      locked = open;
      if (open) {
        var sw = window.innerWidth - de.clientWidth;      // 스크롤바가 사라져도 화면 폭이 들썩이지 않게 같은 만큼 비워 둔다
        oldPad = de.style.paddingRight;
        if (sw > 0) de.style.paddingRight = sw + 'px';
        de.classList.add('nm-lock');
      } else {
        de.classList.remove('nm-lock');
        de.style.paddingRight = oldPad;
      }
    }
    menus.forEach(function (m) { new MutationObserver(update).observe(m, { attributes: true, attributeFilter: ['class', 'style', 'hidden'] }); });
    window.addEventListener('resize', update);
    window.addEventListener('orientationchange', function () { setTimeout(update, 200); });
    if (window.visualViewport) window.visualViewport.addEventListener('resize', function () { if (locked) setAvail(); });   // 아이폰 주소창·툴바가 나타나고 사라질 때
    window.addEventListener('pageshow', update);
    /* 메뉴 밖에서의 휠·터치 이동은 막는다(iOS 등 overflow:hidden 을 무시하는 브라우저 대비). 메뉴 안은 그대로 스크롤된다. */
    function guard(e) {
      if (!locked) return;
      var t = e.target;
      if (t && t.closest && t.closest(SEL)) return;
      e.preventDefault();
    }
    document.addEventListener('wheel', guard, { passive: false });
    document.addEventListener('touchmove', guard, { passive: false });
    update();
  }

  /* ── [ADD] 2026-12-17 햄버거 아이콘(X) 맞추기 ──
   *  메뉴를 연 채로 창 폭이 768px 을 넘나들면(PC 창 크기 조절·폰 가로/세로 전환) 각 페이지의 resize 코드가 메뉴만 닫고
   *  햄버거 막대(X 모양)는 그대로 둔다. 그 상태에서 X 를 누르면 닫힌 메뉴가 다시 열려 "X 를 눌러도 햄버거가 안 나온다".
   *  → 메뉴가 닫혀 있으면(인라인 display 가 block 이 아니면) 막대를 항상 햄버거(≡) 모양으로 되돌린다.
   *  대상은 인라인 display 로 여닫는 상단 메뉴(게임·운세모험·소개/문의 페이지). 메인처럼 hidden 클래스로 여닫는 메뉴는 열림/닫힘과 막대가 늘 함께 움직여 건드리지 않는다. */
  function burgerSync() {
    var PAIRS = [['game-mobile-menu', 'gbar'], ['fa-mobile-menu', 'fabar'], ['hn-mobile', 'hnbar']];
    PAIRS.forEach(function (pr) {
      var m = document.getElementById(pr[0]);
      var b1 = document.getElementById(pr[1] + '1'), b2 = document.getElementById(pr[1] + '2'), b3 = document.getElementById(pr[1] + '3');
      if (!m || !b1 || !b2 || !b3 || m.__bsync) return;
      m.__bsync = 1;
      function fix() {
        if (m.style.display === 'block') return;
        if (b1.style.transform) b1.style.transform = '';
        if (b3.style.transform) b3.style.transform = '';
        if (b2.style.opacity && b2.style.opacity !== '1') b2.style.opacity = '1';
      }
      new MutationObserver(fix).observe(m, { attributes: true, attributeFilter: ['style'] });
      window.addEventListener('resize', function () { setTimeout(fix, 0); });   // 페이지 자체 resize 코드가 먼저 돈 뒤에 맞춘다
      window.addEventListener('pageshow', fix);
      fix();
    });
  }

  /* [ADD] 2026-12-24 PC 상단 메뉴의 글씨와 화살표를 따로 — 글씨는 그 코너 첫 화면으로 이동, 둥근 화살표 버튼은 목록 열기(마우스를 올려도 열림).
   *  각 페이지의 메뉴 HTML 은 그대로 두고 여기서 모양만 바꾼다. 버튼 요소·다음 요소(목록)는 그대로라서 기존 큰 메뉴 코드와 안 부딪힌다. */
  var TOP_LINK = [[/아이랑/, '/festival/'], [/플레이하기/, '/game/']];
  var TOP_CSS = '' +
    '.nm-top{display:flex;align-items:center}' +
    '.nm-tl{display:flex;align-items:center;gap:4px;white-space:nowrap;padding:4px 2px 4px 8px;color:inherit;text-decoration:none;font:inherit;transition:color .15s}' +
    '.nm-tl:hover{color:#4f46e5}' +
    '.nm-ta{display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto;width:24px;height:24px;margin:0 4px 0 2px;padding:0;border-radius:50%;border:1px solid #c7d2fe;background:#eef2ff;color:#4f46e5;cursor:pointer;box-shadow:0 1px 2px rgba(79,70,229,.15);transition:background .15s}' +
    '.nm-ta:hover{background:#c7d2fe}' +
    '.nm-ta:focus-visible,.nm-tl:focus-visible{outline:2px solid #6366f1;outline-offset:2px}' +
    '.nm-ta svg{width:12px;height:12px;stroke-width:3;transition:transform .18s}' +
    '.nm-top:hover .nm-ta svg,.nm-top.nm-open .nm-ta svg,.nm-top:focus-within .nm-ta svg{transform:rotate(180deg)}';
  function splitTop(list) {
    if (!list.length) return;
    if (!document.getElementById('nm-css-top')) { var st = document.createElement('style'); st.id = 'nm-css-top'; st.textContent = TOP_CSS; document.head.appendChild(st); }
    list.forEach(function (b) {
      try {
        if (b.getAttribute('data-nm-split')) return;
        var href = '';
        for (var i = 0; i < TOP_LINK.length; i++) if (TOP_LINK[i][0].test(b.textContent || '')) { href = TOP_LINK[i][1]; break; }
        var wrap = b.parentElement, panel = b.nextElementSibling;
        if (!href || !wrap || !panel) return;
        var label = (b.textContent || '').trim();
        var svg = b.querySelector('svg');
        var a = document.createElement('a');
        a.className = b.className.replace(/\bgap-1\b|\bpx-2\b/g, '') + ' nm-tl';
        a.href = href;
        a.textContent = label;
        b.setAttribute('data-nm-split', '1');
        b.setAttribute('aria-label', label.replace(/^[^0-9A-Za-z\uAC00-\uD7A3]+/, '') + ' 목록 열기');
        b.className = 'nm-ta';
        b.innerHTML = '';
        if (svg) b.appendChild(svg);
        wrap.insertBefore(a, b);
        wrap.classList.add('nm-top');
        /* 마우스를 못 올리는 화면(터치 노트북 등)에서도 화살표를 누르면 열리고, 바깥을 누르면 닫힌다 */
        function setOpen(v) {
          wrap.classList.toggle('nm-open', v);
          panel.style.setProperty('opacity', v ? '1' : '', v ? 'important' : '');
          panel.style.setProperty('visibility', v ? 'visible' : '', v ? 'important' : '');
          b.setAttribute('aria-expanded', v ? 'true' : 'false');
        }
        b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); setOpen(!wrap.classList.contains('nm-open')); if (wrap.classList.contains('nm-open')) { try { wrap.dispatchEvent(new Event('mouseenter')); } catch (x) {} } });
        document.addEventListener('click', function (e) { if (wrap.classList.contains('nm-open') && !wrap.contains(e.target)) setOpen(false); });
        document.addEventListener('keydown', function (e) { if (e.key === 'Escape') setOpen(false); });
      } catch (err) { /* 실패하면 원래 버튼 그대로 */ }
    });
  }

  function init() {
    mobileLock();
    burgerSync();
    var topBtns = [].slice.call(document.querySelectorAll('nav button')).filter(function (b) {
      return /아이랑|플레이하기/.test(b.textContent || '') && b.nextElementSibling && b.nextElementSibling.querySelector && b.nextElementSibling.querySelector('a[href]') && b.parentElement && /\bgroup\b/.test(b.parentElement.className || '');
    });
    /* 상단(PC) 메뉴의 "플레이하기" 버튼 — 버튼 바로 다음 요소가 드롭다운 */
    var btns = [].slice.call(document.querySelectorAll('nav button, header button')).filter(function (b) {
      return /플레이하기/.test(b.textContent || '') && b.nextElementSibling && b.nextElementSibling.querySelector('a[href]');
    });
    btns.forEach(function (b) {
      /* [ADD] 2026-12-20 index.html 은 큰 메뉴를 페이지 안에 직접 갖고 있다(html.hm-on). 그때는 이쪽에서 또 만들지 않는다 */
      if (document.documentElement.classList.contains('hm-on')) return;
      var wrapper = b.parentElement, panel = b.nextElementSibling;
      if (!wrapper || !panel) return;
      var ready = false;
      function on() {
        if (window.innerWidth < 768) return;
        if (!ready) ready = build(panel) || 'no';
        if (ready === true) place(wrapper, panel);
      }
      wrapper.addEventListener('mouseenter', on);
      wrapper.addEventListener('focusin', on);
      /* [ADD] 2026-12-17 첫 접속 때 이 파일은 페이지가 다 뜬 뒤(footer.html → 숨은 이미지 onload)에야 도착한다.
       *  그 전에 마우스를 이미 "플레이하기" 위에 올려 두었다면 mouseenter 를 놓쳐 옛 목록 메뉴가 그대로 떠 있었다
       *  (마우스를 뺐다 다시 올리면 큰 메뉴로 바뀜). → 도착한 순간 이미 올라가 있으면 바로 큰 메뉴로 바꾼다.
       *  브라우저가 hover 상태를 갱신하는 데 걸리는 시간을 감안해 몇 번 더 확인한다. 큰 메뉴가 이미 만들어졌으면 아무 일도 안 한다. */
      function catchUp() {
        try {
          if (ready === true) return;
          if (wrapper.matches(':hover') || wrapper.contains(document.activeElement)) on();
        } catch (e) {}
      }
      catchUp();
      setTimeout(catchUp, 250);
      setTimeout(catchUp, 800);
      setTimeout(catchUp, 2000);
    });
    splitTop(topBtns);
  }
  /* [ADD] 2026-12-24 상단 메뉴가 "옛 모양 → 새 모양"으로 바뀌는 깜빡임 방지 — 각 페이지 <head> 의 NAV_BOOT 블록이 html 에 nm-wait 를 달아 두면(그동안 상단 메뉴 칸만 안 보임),
   *  여기서 모양을 다 바꾼 뒤(성공하든 실패하든) 떼어 준다. NAV_BOOT 블록이 없는 페이지에서는 아무 일도 안 한다. */
  function release() { try { document.documentElement.classList.remove('nm-wait'); } catch (e) {} }
  function boot() { try { init(); } finally { release(); } }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
