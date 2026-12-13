/* 호호플레이 벨(🔔) 최신 소식 — 모든 페이지 상단 메뉴에 같은 벨을 달아 준다.
 *  - 불러오는 곳: footer-nav.js 가 맨 앞에서 이 파일을 읽는다(푸터가 있는 모든 페이지). 페이지마다 따로 고칠 필요 없음.
 *  - 목록: /data/latest-news.json (scripts/update_home_latest.py 가 3시간마다 최신 글 5개로 다시 씀)
 *  - 메인(index.html)은 벨이 이미 있으면 새로 달지 않고, 목록만 최신으로 바꾼다.
 *  - 새 글이 있으면 빨간 점, 벨을 누르면 점이 사라진다(localStorage hp_noti_seen, 메인과 같은 키 · 글 번호가 커질 때만 새 글로 봄).
 *  - 상단 메뉴를 못 찾는 페이지(메뉴 없는 페이지)에는 아무것도 달지 않는다. */
(function () {
  'use strict';
  if (window.__hpbell) return;
  window.__hpbell = 1;
  var KEY = 'hp_noti_seen', URL_JSON = '/data/latest-news.json';

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function seen() { try { return localStorage.getItem(KEY) || ''; } catch (e) { return ''; } }
  /* 글 번호(…/81.html → 81)로 비교한다: 주소 모양이 달라도(절대/상대) 같은 글이면 "봤음", 더 큰 번호의 새 글이 올라올 때만 빨간 점.
   * 기록은 번호가 커질 때만 바꾼다(오래된 목록이 잠깐 보여도 되돌아가지 않음). */
  function nid(u) { var m = String(u || '').match(/(\d+)(?:\.html)?\/?(?:[?#].*)?$/); return m ? parseInt(m[1], 10) : 0; }
  function isNew(latest) { var a = nid(latest), b = nid(seen()); return a ? a > b : (!!latest && seen() !== latest); }
  function mark(v) { try { if (!v) return; var a = nid(v), b = nid(seen()); if (a && b && a < b) return; localStorage.setItem(KEY, String(v).replace(/^https?:\/\/[^\/]+/, '')); } catch (e) {} }
  function listHtml(items) {
    return items.map(function (p) {
      return '<li><a href="' + esc(p.url) + '"><span class="nt-badge">' + esc(p.badge) + '</span><span class="nt-title">' + esc(p.title) + '</span><span class="nt-date">' + esc(p.date) + '</span></a></li>';
    }).join('');
  }
  function load() {
    return fetch(URL_JSON + '?t=' + Math.floor(Date.now() / 600000), { cache: 'no-cache' })
      .then(function (r) { if (!r.ok) throw 0; return r.json(); })
      .then(function (j) { return (j && j.items && j.items.length) ? j.items : null; })
      .catch(function () { return null; });
  }

  var isHome = (location.pathname === '/' || location.pathname === '/index.html');

  /* ── 메인: 벨이 이미 있으면(자체 동작) 목록·빨간 점만 최신으로 ── */
  var oldBtn = document.getElementById('nt-btn'), oldPanel = document.getElementById('nt-panel');
  if (isHome && oldBtn && oldPanel) {
    load().then(function (items) {
      if (!items) return;
      var ul = oldPanel.querySelector('.nt-list'), dot = document.getElementById('nt-dot');
      if (!ul) return;
      ul.innerHTML = listHtml(items);
      ul.setAttribute('data-latest', items[0].url);
      if (dot) dot.hidden = !isNew(items[0].url) || !oldPanel.hidden;
      /* 메인 자체 코드는 처음 열려 있던 목록의 글을 "봤음"으로 적는다 → 목록이 더 새로우면 여기서 최신 글로 다시 적는다 */
      oldBtn.addEventListener('click', function () { mark(items[0].url); if (dot) dot.hidden = true; });
      if (!oldPanel.hidden) { mark(items[0].url); if (dot) dot.hidden = true; }
    });
    return;
  }

  /* ── 다른 페이지: 햄버거 버튼 앞에 벨을 단다 ──
   * 일부 페이지(festival 도구)에는 메인 메뉴에서 복사된 벨 모양만 있고 동작이 없다 → 그 자리에 이 벨을 대신 달고 옛 것은 치운다. */
  var anchor = oldBtn || document.getElementById('g-nav-hamburger') || document.getElementById('menu-btn') || document.getElementById('hn-burger');
  if (!anchor) {
    var navs = document.querySelectorAll('nav');
    for (var i = 0; i < navs.length && !anchor; i++) {
      var bs = navs[i].querySelectorAll('button');
      for (var k = 0; k < bs.length; k++) { var oc = (bs[k].getAttribute('onclick') || '') + ' ' + (bs[k].id || ''); if (/menu|hamburger|toggle/i.test(oc) && !/search/i.test(oc)) { anchor = bs[k]; break; } }
    }
  }
  if (!anchor || !anchor.parentNode) return;

  var css = document.createElement('style');
  css.textContent =
    '.hpb-btn{position:relative;display:flex;align-items:center;justify-content:center;width:40px;height:40px;border-radius:12px;background:none;border:none;cursor:pointer;color:#475569;padding:0;flex:none}' +
    '.hpb-btn:hover{background:#f1f5f9;color:#4f46e5}' +
    '.hpb-dot{position:absolute;top:7px;right:8px;width:9px;height:9px;border-radius:999px;background:#ef4444;border:2px solid #fff;box-sizing:content-box}' +
    '.hpb-dot[hidden]{display:none}' +
    '.hpb-panel{position:fixed;z-index:99999;width:min(380px,calc(100vw - 24px));max-height:calc(100vh - 110px);overflow-y:auto;background:#fff;border:1px solid #e2e8f0;border-radius:18px;box-shadow:0 18px 40px rgba(15,23,42,.18);font-family:inherit;text-align:left;scrollbar-width:none}' +
    '.hpb-panel::-webkit-scrollbar{display:none}.hpb-panel[hidden]{display:none}' +
    '.hpb-head{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:13px 18px;border-bottom:1px solid #f1f5f9}' +
    '.hpb-head b{font-size:14px;font-weight:900;color:#1e293b}.hpb-head a{font-size:12px;font-weight:800;color:#7c3aed;text-decoration:none;white-space:nowrap}' +
    '.hpb-list{list-style:none;margin:0;padding:0}.hpb-list li+li{border-top:1px solid #f1f5f9}' +
    '.hpb-list a{display:block;padding:12px 18px;text-decoration:none;color:inherit}.hpb-list a:hover{background:#fafaff}' +
    '.hpb-list .nt-badge{display:inline-block;font-size:11px;font-weight:800;color:#4f46e5;background:#eef2ff;border-radius:999px;padding:2px 9px;margin-bottom:5px}' +
    '.hpb-list .nt-title{display:block;font-size:14px;font-weight:800;color:#1e293b;line-height:1.45;word-break:keep-all}' +
    '.hpb-list .nt-date{display:block;font-size:12px;color:#94a3b8;margin-top:3px}' +
    '.hpb-empty{padding:22px 18px;font-size:13px;color:#94a3b8;text-align:center}';
  document.head.appendChild(css);

  var btn = document.createElement('button');
  btn.type = 'button'; btn.id = 'hpb-btn'; btn.className = 'hpb-btn';
  btn.setAttribute('aria-label', '최신 소식 알림'); btn.setAttribute('aria-expanded', 'false');
  btn.innerHTML = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/></svg><span class="hpb-dot" hidden></span>';
  var dot = btn.querySelector('.hpb-dot');
  anchor.parentNode.insertBefore(btn, anchor);
  if (anchor === oldBtn) { if (oldPanel && oldPanel.parentNode) oldPanel.parentNode.removeChild(oldPanel); anchor.parentNode.removeChild(anchor); }

  var panel = document.createElement('div');
  panel.className = 'hpb-panel'; panel.hidden = true;
  panel.innerHTML = '<div class="hpb-head"><b>🔔 최신 소식</b><a href="/blog/">전체 글 보기 →</a></div><div class="hpb-empty">불러오는 중...</div>';
  document.body.appendChild(panel);

  var latest = '';
  function render(items) {
    var box = panel.querySelector('.hpb-empty, .hpb-list');
    var html = items ? '<ul class="hpb-list">' + listHtml(items) + '</ul>' : '<div class="hpb-empty">최신 소식을 불러오지 못했어요. 잠시 후 다시 열어 주세요.</div>';
    var tmp = document.createElement('div'); tmp.innerHTML = html;
    box.parentNode.replaceChild(tmp.firstChild, box);
    if (items) { latest = items[0].url; dot.hidden = !isNew(latest); }
  }
  load().then(render);

  function place() {
    var r = btn.getBoundingClientRect(), vw = document.documentElement.clientWidth || window.innerWidth;
    var w = Math.min(380, vw - 24);
    var left = Math.min(Math.max(12, r.right - w + 4), vw - w - 12);
    panel.style.top = Math.max(8, r.bottom + 8) + 'px';
    panel.style.left = left + 'px';
  }
  function close() { panel.hidden = true; btn.setAttribute('aria-expanded', 'false'); }
  btn.addEventListener('click', function (e) {
    e.stopPropagation();
    if (panel.hidden) { place(); panel.hidden = false; btn.setAttribute('aria-expanded', 'true'); if (latest) { mark(latest); dot.hidden = true; } }
    else close();
  });
  document.addEventListener('click', function (e) { if (!panel.hidden && !panel.contains(e.target) && e.target !== btn) close(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !panel.hidden) close(); });
  window.addEventListener('resize', function () { if (!panel.hidden) place(); });
  window.addEventListener('scroll', function () { if (!panel.hidden) place(); }, { passive: true });
})();
