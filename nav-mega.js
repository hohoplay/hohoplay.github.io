/* 호호플레이 상단 메뉴 — "플레이하기" 큰 메뉴(메가메뉴) 표시 전용  [ADD] 2026-12-14
 *
 *  ● 하는 일: PC 폭(768px~)에서 상단 "🎮 플레이하기" 에 마우스를 올리면, 긴 세로 목록 대신
 *            왼쪽 분류 + 오른쪽 동그라미 아이콘 격자로 보여 준다.
 *  ● 메뉴 항목의 진짜 출처는 그대로 각 페이지 상단 메뉴(index.html 기준, sync_site_nav.py 가 맞춤)다.
 *    이 파일은 그 <a> 링크들을 읽어서 모양만 바꾼다. 그래서 메뉴를 추가·삭제·이름변경해도 이 파일은 안 고쳐도 되고,
 *    CATS 에 없는 새 항목은 "전체 게임" 맨 뒤에 자동으로 나온다. (이 파일이 안 불러와져도 예전 목록 메뉴가 그대로 동작)
 *  ● 불러오는 곳: footer.html (모든 페이지가 쓰는 하단 영역)의 숨은 이미지 onload.
 *  ● 모바일(햄버거 메뉴)은 건드리지 않는다.
 *  ● 아이콘: /data/nav/<주소 끝 이름>.webp (160×160). 없으면 이모지 동그라미로 대체. */
(function () {
  'use strict';
  if (window.__navMega) return;
  window.__navMega = 1;

  /* 분류 — 왼쪽 목록. h = 메뉴 링크 주소(앞쪽 / 와 쿼리 제외), 순서 = 오른쪽 격자 순서 */
  var MAIN = ['hoya-typing-rpg.html', 'hoya-proverb-typing.html', 'hoho-cherry-blossom-typing.html', 'hoho-typing-fps.html', 'hoho-racing.html', 'hoho-run.html', 'hoho-tile-match.html', 'jelly-pop-7.html', 'hoho-dash.html', 'word-puzzle-dungeon.html'];
  var MINI = ['mgame1.html', 'mgame2.html', 'mgame3.html', 'mgame4.html', 'mgame5.html', 'mgame6.html', 'mgame7.html', 'mgame8.html', 'mgame9.html', 'mgame10.html'];
  var PLAY = ['fortune/', 'vote/', 'quiz/'];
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
  var EMO = { 'fortune/': ['🔮', '#7c3aed'], 'vote/': ['🗳️', '#0ea5e9'], 'quiz/': ['🧠', '#f59e0b'] };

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

  function init() {
    /* 상단(PC) 메뉴의 "플레이하기" 버튼 — 버튼 바로 다음 요소가 드롭다운 */
    var btns = [].slice.call(document.querySelectorAll('nav button, header button')).filter(function (b) {
      return /플레이하기/.test(b.textContent || '') && b.nextElementSibling && b.nextElementSibling.querySelector('a[href]');
    });
    btns.forEach(function (b) {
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
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
