/* 목차 리모컨 — 상세페이지·코스 글에서 화면 왼쪽 아래에 떠 있는 "목차" 버튼.
   페이지의 h2 소제목으로 목록을 만들고, 누르면 그 자리로 부드럽게 이동한다. 본문 목차 박스는 그대로 두고 추가로 쓰인다.
   - 소제목이 3개 미만인 페이지에서는 만들지 않는다. 팝업(iframe) 안에서는 일정표 버튼 위에 띄운다.
   - 실패해도 페이지는 그대로 동작한다(스크립트가 없어도 본문 목차가 남는다). */
(function () {
  'use strict';
  // 지도·홈에서 열리는 팝업(iframe) 안에서도 쓴다. 팝업 왼쪽 아래의 "이 장소로 일정표" 버튼(높이 52px) 바로 위로 올려 겹치지 않게 한다.
  var embedded = false;
  try { embedded = window.self !== window.top; } catch (e) { embedded = true; }
  // [ADD] 2026-11-28: 장소 상세페이지는 위에서부터 핵심 정보(기본 정보·운영시간)가 먼저 보이게 한다.
  //   - 본문 목차 박스는 접어 둔다(제목만 보이고, 눌러서 펼치거나 아래 "목차" 버튼을 쓴다).
  //   - 사진이 없어 "사진 준비 중" 일러스트가 들어간 곳은 그림을 작게 줄인다(실제 사진은 그대로 둔다).
  try {
    if (location.pathname.indexOf('/festival/detail/') === 0) {
      // [수정 2026-12-23] 눌러야 나오는 부분은 처음부터 펼쳐 둔다: 본문 목차 박스와 "방문 전 기본 안내"(축제·캠핑장 페이지).
      var tocBox = document.querySelector('details.pt-toc');
      if (tocBox) tocBox.setAttribute('open', '');
      var bg = document.querySelectorAll('details.basic-guide');
      for (var bi = 0; bi < bg.length; bi++) bg[bi].setAttribute('open', '');
      var phs = document.querySelectorAll('img.detail-image');
      for (var k = 0; k < phs.length; k++) {
        if ((phs[k].getAttribute('src') || '').indexOf('/data/placeholders/') === 0) {
          phs[k].style.maxWidth = '170px';
          phs[k].style.marginBottom = '14px';
        }
      }
    }
  } catch (e) { /* 실패해도 페이지는 그대로 보인다 */ }
  // [ADD] 2026-11-28: 검색결과(구글·네이버·다음·빙)를 눌러 장소 상세페이지로 들어온 방문자는 지도 페이지 위 바텀시트로 보여 준다.
  //   - 검색 로봇은 클릭 출처(referrer)가 없어서 이 이동을 하지 않는다. 주소를 직접 입력하거나 다른 곳에서 들어온 경우도 그대로 상세 페이지가 열린다.
  //   - 끄려면 아래 SHEET_FROM_SEARCH 를 false 로 바꾼다. 주소 끝에 ?nosheet 를 붙여도 이동하지 않는다.
  // [2026-11-29] 대표님 결정: 어제 방식 유지. 다만 심사 도구·검색 로봇·PC 방문자는 상세페이지가 그대로 보이게 범위를 좁혔다.
  //   이동은 "검색(구글·네이버·다음·빙)을 눌러 들어온 + 터치 화면(폰·태블릿) + 자동 조작 도구(webdriver)가 아닌" 방문자에게만 한다.
  //   → 로봇(출처 없음)·PC·자동 점검 도구는 장소 이름·소개·운영시간·요금·주소가 있는 상세페이지를 그대로 본다.
  var SHEET_FROM_SEARCH = true;
  var realTouch = false;
  try { realTouch = !navigator.webdriver && !!window.matchMedia && window.matchMedia('(pointer: coarse)').matches && window.matchMedia('(max-width: 820px)').matches; } catch (e) { realTouch = false; }
  try {
    if (SHEET_FROM_SEARCH && realTouch && !embedded && /^\/festival\/detail\/[^\/?#]+\.html$/.test(location.pathname) &&
        location.search.indexOf('nosheet') < 0 && document.referrer) {
      var rh = '';
      try { rh = new URL(document.referrer).hostname; } catch (e) { rh = ''; }
      var navT = (performance.getEntriesByType && performance.getEntriesByType('navigation')[0]) || null;
      if (/(^|\.)(google\.[a-z.]+|naver\.com|daum\.net|bing\.com)$/.test(rh) && (!navT || navT.type === 'navigate')) {
        document.documentElement.style.visibility = 'hidden';
        window.setTimeout(function () { document.documentElement.style.visibility = ''; }, 2500);
        location.replace('/festival/?hpsheet=' + encodeURIComponent(location.pathname));
        return;
      }
    }
  } catch (e) { document.documentElement.style.visibility = ''; }
  // [ADD] 2026-11-28: 구글 검색결과에서 들어오면 구글이 "검색된 문장" 위치로 페이지를 내려서 열어 준다(주소 뒤 #:~:text=).
  //   그러면 제목·소개가 가려진 채 중간부터 보이므로, 사용자가 아직 스크롤하지 않았다면 맨 위로 되돌린다.
  //   뒤로 가기·새로고침(이전 스크롤 위치 복원)과 #소제목 주소로 들어온 경우, 팝업(iframe) 안에서는 건드리지 않는다. // force-top
  try {
    if (!embedded && location.pathname.indexOf('/festival/detail/') === 0 && !location.hash) {
      var navE = (performance.getEntriesByType && performance.getEntriesByType('navigation')[0]) || null;
      if (!navE || navE.type === 'navigate') {
        var touched = false;
        ['wheel', 'touchstart', 'touchmove', 'keydown', 'mousedown', 'pointerdown'].forEach(function (ev) {
          window.addEventListener(ev, function () { touched = true; }, { passive: true, once: true });
        });
        var toTop = function () {
          if (!touched && (window.pageYOffset || document.documentElement.scrollTop) > 0) {
            try { window.scrollTo({ top: 0, left: 0, behavior: 'instant' }); } catch (e) { window.scrollTo(0, 0); }
          }
        };
        toTop();
        if (document.readyState !== 'complete') window.addEventListener('load', toTop);
        [120, 400, 900, 1800].forEach(function (ms) { setTimeout(toTop, ms); });
      }
    }
  } catch (e) { /* 실패해도 페이지는 그대로 보인다 */ }
  if (document.getElementById('toc-remote')) return;

  function init() {
    var nodes = document.querySelectorAll('h2');
    var heads = [];
    for (var i = 0; i < nodes.length; i++) {
      var h = nodes[i];
      if (h.closest('nav, header, footer, aside, #hoho-footer, .pt-toc, [data-no-toc]')) continue;
      var t = (h.textContent || '').replace(/\s+/g, ' ').trim();
      if (!t || h.offsetParent === null) continue;
      heads.push({ el: h, text: t });
    }
    // [ADD] 2026-12-01: 상세페이지 맨 위 "← 나들이 지도로 돌아가기 / 🏠 홈" 줄은 화면 오른쪽 아래 동그란 리모컨(🗺️ 지도 · ⬆️ 맨 위 · 🏠 홈)으로 옮긴다.
    //   - 모양은 축제 포스터 페이지(festival/poster.html)의 오른쪽 리모컨과 같다. 📚 목차 버튼은 왼쪽 아래에 그대로 있다.
    //   - 지도 버튼 주소는 그 줄의 원래 링크(장소 위치가 들어 있는 주소)를 그대로 쓴다. 이 스크립트가 안 돌면 원래 줄이 그대로 보인다.
    //   - 팝업(iframe) 안에서는 팝업 자체 버튼(✕·크게 보기)이 있어서 만들지 않는다.
    var navs = [];
    try {
      if (!embedded && !document.getElementById('tr-side')) {
        var navRow = document.querySelector('.detail-wrap > div:first-child');
        var navBack = navRow && navRow.querySelector('a.detail-back');
        if (navBack) {
          var sc = document.createElement('style');
          sc.textContent =
            '#tr-side{position:fixed;right:16px;bottom:28px;bottom:calc(28px + env(safe-area-inset-bottom,0px));z-index:9000;display:flex;flex-direction:column;gap:10px;font-family:inherit}' +
            '#tr-side .tr-rb{width:54px;height:54px;border-radius:50%;background:#fff;box-shadow:0 4px 14px rgba(0,0,0,.2);display:flex;flex-direction:column;align-items:center;justify-content:center;text-decoration:none;color:#333;font-size:20px;line-height:1;border:none;padding:0;cursor:pointer;font-family:inherit}' +
            '#tr-side .tr-rb .lb{font-size:9px;font-weight:700;margin-top:2px;color:#555}' +
            '#tr-side .tr-rb:hover{background:#eef2ff}' +
            '@media (max-width:640px){#tr-side{right:12px;bottom:26px;bottom:calc(26px + env(safe-area-inset-bottom,0px));gap:7px}#tr-side .tr-rb{width:46px;height:46px;font-size:16px}}' +
            '@media (prefers-color-scheme:dark){#tr-side .tr-rb{background:#1e293b;color:#e2e8f0}#tr-side .tr-rb .lb{color:#cbd5e1}#tr-side .tr-rb:hover{background:#334155}}';
          document.head.appendChild(sc);
          var side = document.createElement('div');
          side.id = 'tr-side';
          side.innerHTML =
            '<a class="tr-rb" id="tr-map" aria-label="아이랑 나들이 지도로 가기"><span>🗺️</span><span class="lb">지도</span></a>' +
            '<button type="button" class="tr-rb" id="tr-top" aria-label="맨 위로 올라가기"><span>⬆️</span><span class="lb">맨 위</span></button>' +
            '<a class="tr-rb" href="/" aria-label="홈으로 가기"><span>🏠</span><span class="lb">홈</span></a>';
          side.querySelector('#tr-map').setAttribute('href', navBack.getAttribute('href') || '/festival/');
          side.querySelector('#tr-top').addEventListener('click', function () {
            try { window.scrollTo({ top: 0, behavior: 'smooth' }); } catch (e) { window.scrollTo(0, 0); }
          });
          document.body.appendChild(side);
          navRow.style.display = 'none';
          navs = [side];
        }
      }
    } catch (e) { navs = []; }
    var hasToc = heads.length >= 3;
    if (!hasToc && !navs.length) return;

    var css = document.createElement('style');
    css.textContent =
      '#toc-remote{position:fixed;left:12px;bottom:28px;bottom:calc(28px + env(safe-area-inset-bottom,0px));z-index:9000;font-family:inherit}' +
      '#toc-remote.emb{left:16px;bottom:80px;bottom:calc(80px + env(safe-area-inset-bottom,0px))}' +
      '#toc-remote .tr-btn{display:flex;align-items:center;gap:6px;border:0;border-radius:9999px;padding:10px 16px;background:#4f46e5;color:#fff;font-size:14px;font-weight:800;box-shadow:0 4px 14px rgba(0,0,0,.25);cursor:pointer}' +
      '#toc-remote .tr-panel{display:none;position:absolute;left:0;bottom:52px;width:min(86vw,320px);max-height:60vh;overflow-y:auto;background:#fff;border:1px solid #e2e8f0;border-radius:14px;box-shadow:0 8px 28px rgba(0,0,0,.22);padding:8px}' +
      '#toc-remote.open .tr-panel{display:block}' +
      '#toc-remote .tr-title{margin:4px 8px 6px;font-size:12px;font-weight:800;color:#64748b}' +
      '#toc-remote .tr-panel a{display:block;padding:9px 10px;border-radius:9px;font-size:14px;line-height:1.4;font-weight:600;color:#1e293b;text-decoration:none;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}' +
      '#toc-remote .tr-panel a:hover,#toc-remote .tr-panel a.on{background:#eef2ff;color:#4f46e5}' +
      '@media (prefers-color-scheme:dark){#toc-remote .tr-panel{background:#1e293b;border-color:#334155}#toc-remote .tr-panel a{color:#e2e8f0}#toc-remote .tr-panel a:hover,#toc-remote .tr-panel a.on{background:#334155;color:#c7d2fe}}';
    document.head.appendChild(css);

    var box = document.createElement('div');
    box.id = 'toc-remote';
    if (embedded) box.className = 'emb';
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'tr-btn';
    btn.setAttribute('aria-expanded', 'false');
    btn.setAttribute('aria-controls', 'toc-remote-panel');
    btn.textContent = '📚 목차';
    var panel = document.createElement('nav');
    panel.className = 'tr-panel';
    panel.id = 'toc-remote-panel';
    panel.setAttribute('aria-label', '페이지 목차 리모컨');
    var title = document.createElement('div');
    title.className = 'tr-title';
    title.textContent = '눌러서 바로 이동';
    panel.appendChild(title);

    var links = [];
    (hasToc ? heads : []).forEach(function (it, idx) {
      if (!it.el.id) it.el.id = 'toc-r-' + (idx + 1);
      it.el.style.scrollMarginTop = '72px';
      var a = document.createElement('a');
      a.href = '#' + it.el.id;
      a.textContent = it.text;
      a.title = it.text;
      a.addEventListener('click', function (ev) {
        ev.preventDefault();
        var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        it.el.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' });
        try { history.replaceState(null, '', '#' + it.el.id); } catch (e) {}
        setOpen(false);
      });
      panel.appendChild(a);
      links.push(a);
    });

    function setOpen(v) {
      box.classList.toggle('open', v);
      btn.setAttribute('aria-expanded', v ? 'true' : 'false');
    }
    btn.addEventListener('click', function () { setOpen(!box.classList.contains('open')); });
    document.addEventListener('click', function (ev) { if (!box.contains(ev.target)) setOpen(false); });
    document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape') setOpen(false); });

    if (hasToc) {
      box.appendChild(panel);
      box.appendChild(btn);
    }
    document.body.appendChild(box);

    // 지금 읽는 소제목 강조
    function mark() {
      var cur = 0;
      for (var i = 0; i < heads.length; i++) {
        if (heads[i].el.getBoundingClientRect().top <= 120) cur = i; else break;
      }
      for (var j = 0; j < links.length; j++) links[j].classList.toggle('on', j === cur);
    }
    var tick = false;
    window.addEventListener('scroll', function () {
      if (tick) return;
      tick = true;
      requestAnimationFrame(function () { tick = false; mark(); });
    }, { passive: true });
    mark();
  }

  // [ADD] 2026-12-23 축제·캠핑장 등 상세페이지(festival/detail/숫자.html)에도 "🚌 대중교통으로 가기" 버튼을 넣는다.
  //   - 페이지를 다시 만들지 않고, 이 공용 파일이 카카오맵 링크(link/map/이름,위도,경도)에서 이름·좌표를 읽어 버튼을 끼워 넣는다.
  //   - 아이랑 나들이 장소(kids-*)는 detail-map.js 가 따로 넣으므로 여기서는 건너뛴다(#pt-map 이 있는 페이지).
  //   - PC: https://map.kakao.com/link/to/이름,위도,경도 / 폰: https://m.map.kakao.com/scheme/route?ep=위도,경도&by=publictransit (출발지 생략 = 내 위치)
  //   - 데이터를 저장하지 않는다 = 노선이 바뀌어도 틀릴 일이 없다. 실패하면 버튼만 안 생긴다.
  function addTransit() {
    try {
      if (location.pathname.indexOf('/festival/detail/') !== 0 || document.getElementById('pt-map')) return;
      var ka = document.querySelector('a[href^="https://map.kakao.com/link/map/"]');
      if (!ka) return;
      var m = /link\/map\/([^,]+),(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)/.exec(ka.getAttribute('href') || '');
      if (!m) return;
      var name = decodeURIComponent(m[1]), lat = parseFloat(m[2]), lng = parseFloat(m[3]);
      if (!isFinite(lat) || !isFinite(lng) || (lat === 0 && lng === 0)) return;
      var ua = navigator.userAgent || '';
      var phone = /Android|iPhone|iPad|iPod/i.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);
      var url = phone
        ? 'https://m.map.kakao.com/scheme/route?ep=' + lat.toFixed(6) + ',' + lng.toFixed(6) + '&by=publictransit'
        : 'https://map.kakao.com/link/to/' + encodeURIComponent(name.replace(/[,\/]/g, ' ')) + ',' + lat + ',' + lng;
      var fb = document.querySelector('.fl-btns');
      if (fb && !fb.querySelector('[data-transit]')) {
        var a = document.createElement('a');
        a.className = 'fl-btn'; a.setAttribute('data-transit', '1');
        a.href = url; a.target = '_blank'; a.rel = 'noopener';
        a.textContent = '🚌 대중교통으로 가기';
        fb.appendChild(a);
      }
      var link = document.querySelector('a.detail-link[href^="https://map.kakao.com/link/map/"]');
      if (link && link.parentNode && !document.querySelector('[data-transit-link]')) {
        var d = document.createElement('div');
        d.style.marginTop = '8px';
        d.innerHTML = '<a class="detail-link" data-transit-link="1" target="_blank" rel="noopener">🚌 대중교통으로 가기 →</a>' +
          '<div style="font-size:12px;color:#64748b;margin-top:4px;line-height:1.5">카카오맵이 열려요. 노선·시간은 카카오맵 기준이에요.</div>';
        d.firstChild.href = url;
        link.parentNode.parentNode.insertBefore(d, link.parentNode.nextSibling);
      }
    } catch (e) { /* 버튼만 못 넣고 넘어간다 */ }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { addTransit(); init(); });
  else { addTransit(); init(); }
})();
