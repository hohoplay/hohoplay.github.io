/* 호호플레이 — 상세정보 바텀시트 (festival/detail-sheet.js)
 *
 * [ADD] 2026-11-11
 * 지도·나들이 월드컵·캠핑장 월드컵·룰렛·축제 포스터·오늘 어디 갈까? 에서 "상세보기" 류의 링크
 * (/festival/detail/○○.html)를 누르면, 전체 화면으로 페이지를 넘기지 않고 아래에서 위로 올라오는
 * 팝업(바텀시트)으로 상세 내용을 보여 준다. 팝업 오른쪽 하단에 ✕ 닫기 버튼이 있다.
 *
 * 동작 방식
 *  - 페이지 전체에서 클릭을 가로채는 위임(delegation) 방식이라 각 페이지의 기존 코드를 고치지 않는다.
 *    링크는 그대로 <a href="/festival/detail/…"> 이므로 JS가 안 돌거나 새 탭으로 열면 예전처럼 동작한다.
 *  - 상세 페이지 HTML을 받아 iframe(srcdoc) 안에 그대로 보여 준다(스타일 충돌 없음, 댓글·나들이픽 등도 동작).
 *    iframe 안에서는 맨 위 "← 지도로 돌아가기/홈" 줄과 푸터만 숨긴다.
 *  - 닫기: 오른쪽 하단 ✕ / 바깥(어두운 영역) 터치 / ESC / 손잡이를 아래로 끌기 / 브라우저 뒤로가기.
 *  - 불러오기에 실패하면 예전처럼 상세 페이지로 그냥 이동한다.
 *  - 직접 열려면 window.HohoDetailSheet.open('/festival/detail/kids-0001.html').
 *  - 가로채지 않을 링크에는 data-nosheet 속성을 붙인다.
 */
(function () {
  'use strict';
  if (window.HohoDetailSheet) return;

  var DETAIL_RE = /^\/festival\/detail\/[^\/?#]+\.html$/;
  var cache = {};
  var seq = 0;
  var opened = false;
  var pushed = false;
  var lastFocus = null;
  var prevOverflow = '';
  var closeTimer = null;
  var curPath = '';
  var root, panel, body, frame, loading, closeBtn, grab, backdrop, planBtn, fullLink;
  var KIDS_RE = /^\/festival\/detail\/(kids-\d+)\.html$/;

  var CSS = '' +
    '#hpSheetRoot{position:fixed;left:0;top:0;right:0;bottom:0;z-index:2147483000;display:none;}' +
    '#hpSheetRoot.hp-on{display:block;}' +
    '#hpSheetRoot .hp-bd{position:absolute;left:0;top:0;right:0;bottom:0;background:rgba(15,23,42,.55);opacity:0;transition:opacity .28s ease;}' +
    '#hpSheetRoot.hp-open .hp-bd{opacity:1;}' +
    '#hpSheetRoot .hp-panel{position:absolute;left:0;right:0;bottom:0;margin:0 auto;width:100%;max-width:680px;height:88vh;height:88dvh;' +
      'background:#f8fafc;border-radius:20px 20px 0 0;box-shadow:0 -10px 40px rgba(15,23,42,.35);display:flex;flex-direction:column;overflow:hidden;' +
      'transform:translateY(105%);transition:transform .32s cubic-bezier(.22,.8,.3,1);will-change:transform;}' +
    '#hpSheetRoot.hp-open .hp-panel{transform:translateY(0);}' +
    '#hpSheetRoot .hp-panel.hp-drag{transition:none;}' +
    '#hpSheetRoot .hp-grab{flex:0 0 auto;position:relative;height:30px;background:#fff;border-bottom:1px solid #e2e8f0;cursor:grab;touch-action:none;}' +
    '#hpSheetRoot .hp-grab:before{content:"";position:absolute;left:50%;top:10px;width:44px;height:5px;margin-left:-22px;border-radius:99px;background:#cbd5e1;}' +
    '#hpSheetRoot .hp-body{position:relative;flex:1 1 auto;min-height:0;background:#f8fafc;}' +
    '#hpSheetRoot .hp-frame{display:block;width:100%;height:100%;border:0;background:#f8fafc;}' +
    '#hpSheetRoot .hp-loading{position:absolute;left:0;right:0;top:40%;text-align:center;font-size:14px;font-weight:700;color:#64748b;pointer-events:none;}' +
    '#hpSheetRoot .hp-close{position:absolute;right:16px;bottom:16px;z-index:5;width:52px;height:52px;border-radius:50%;' +
      'border:0;background:#111827;color:#fff;font-size:24px;font-weight:700;line-height:52px;text-align:center;padding:0;cursor:pointer;' +
      'box-shadow:0 6px 18px rgba(15,23,42,.45);-webkit-tap-highlight-color:transparent;}' +
    '#hpSheetRoot .hp-close:hover{background:#1f2937;}' +
    '#hpSheetRoot .hp-close:focus-visible{outline:3px solid #93c5fd;outline-offset:2px;}' +
    '#hpSheetRoot .hp-plan{position:absolute;left:16px;bottom:16px;z-index:5;height:52px;padding:0 18px;border-radius:99px;display:none;align-items:center;' +
      'border:0;background:#4f46e5;color:#fff;font-size:14px;font-weight:800;cursor:pointer;box-shadow:0 6px 18px rgba(15,23,42,.45);-webkit-tap-highlight-color:transparent;}' +
    '#hpSheetRoot .hp-plan.hp-show{display:inline-flex;}' +
    '#hpSheetRoot .hp-plan:hover{background:#4338ca;}' +
    '#hpSheetRoot .hp-plan:focus-visible{outline:3px solid #93c5fd;outline-offset:2px;}' +
    // [ADD] 2026-12-01: 팝업 맨 아래 고정 줄 — "상세 페이지로 크게 보기"(일반 <a href> 링크라 새 탭·우클릭도 된다).
    '#hpSheetRoot .hp-foot{flex:0 0 auto;background:#fff;border-top:1px solid #e2e8f0;padding:8px 12px;padding-bottom:calc(8px + env(safe-area-inset-bottom,0px));}' +
    '#hpSheetRoot .hp-full{display:block;box-sizing:border-box;width:100%;text-align:center;padding:12px 10px;border-radius:12px;background:#eef2ff;color:#1a73e8;font-size:14px;font-weight:800;line-height:1.3;text-decoration:none;-webkit-tap-highlight-color:transparent;}' +
    '#hpSheetRoot .hp-full:hover{background:#e0e7ff;}' +
    '#hpSheetRoot .hp-full:focus-visible{outline:3px solid #93c5fd;outline-offset:2px;}' +
    '@media (prefers-reduced-motion:reduce){#hpSheetRoot .hp-panel,#hpSheetRoot .hp-bd{transition:none;}}';

  // iframe 안에 넣는 보정: 맨 위 줄(← 지도로 돌아가기 / 홈)과 푸터를 숨기고, 아래쪽에 ✕ 버튼이 안 가리도록 여백을 둔다.
  var FRAME_CSS = '<style id="hp-sheet-fix">' +
    '.detail-wrap>div:first-child{display:none!important;}' +
    '#site-footer{display:none!important;}' +
    '.detail-wrap{padding-top:16px!important;padding-bottom:110px!important;}' +
    '.detail-wrap>p[style*="font-size:11px"]{margin-top:12px!important;}' +
    'div:has(>#latest-magazine:empty){display:none!important;}' +
    'html{-webkit-text-size-adjust:100%;}' +
    'html,body{-webkit-user-select:none;user-select:none;}input,textarea,select,[contenteditable="true"],.allow-copy{-webkit-user-select:text;user-select:text;}img{-webkit-user-drag:none;user-drag:none;}' +
    '</style>';

  // iframe 안에서 누른 링크 처리: 다른 상세 페이지는 이 팝업 안에서 교체, 그 밖의 사이트 내부 링크는 전체 창으로 이동.
  var FRAME_JS = '<script>(function(){document.addEventListener("click",function(e){' +
    'try{if(e.defaultPrevented||e.button!==0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;' +
    'var a=e.target.closest&&e.target.closest("a[href]");if(!a)return;' +
    'var t=a.getAttribute("target");if(t&&t!=="_self"&&t!=="_top")return;' +
    'var h=a.getAttribute("href");' +
    // [ADD] 2026-11-30: 팝업 안 목차(#소제목) 링크는 같은 팝업 안에서 그 칸으로 부드럽게 이동한다. (<base> 때문에 그대로 두면 팝업이 원본 상세페이지로 바뀌어 위 줄·푸터가 다시 보였다)
    'if(h&&h.charAt(0)==="#"){var hid=h.slice(1);try{hid=decodeURIComponent(hid);}catch(_){}var hel=hid?document.getElementById(hid):null;if(hel){e.preventDefault();hel.scrollIntoView({behavior:"smooth",block:"start"});}return;}' +
    'if(!h||/^(tel|mailto|sms|javascript):/i.test(h))return;' +
    'var u=new URL(h,"__BASE__");' +
    'if(u.origin!==window.top.location.origin){return;}' +
    'e.preventDefault();' +
    'if(/^\\/festival\\/detail\\/[^\\/?#]+\\.html$/.test(u.pathname)&&window.parent&&window.parent.HohoDetailSheet){window.parent.HohoDetailSheet.open(u.pathname);}' +
    'else{window.top.location.href=u.href;}' +
    '}catch(_){}},true);})();<\/script>';

  function build() {
    if (root) return;
    var st = document.createElement('style');
    st.id = 'hpSheetStyle';
    st.textContent = CSS;
    document.head.appendChild(st);

    root = document.createElement('div');
    root.id = 'hpSheetRoot';
    root.setAttribute('role', 'dialog');
    root.setAttribute('aria-modal', 'true');
    root.setAttribute('aria-label', '상세 정보');
    root.innerHTML =
      '<div class="hp-bd"></div>' +
      '<div class="hp-panel">' +
        '<div class="hp-grab"></div>' +
        '<div class="hp-body">' +
          '<div class="hp-loading">불러오는 중…</div>' +
          '<button type="button" class="hp-plan" aria-label="이 장소로 일정표 만들기">🗓️ 이 장소로 일정표</button>' +
          '<button type="button" class="hp-close" aria-label="닫기">✕</button>' +
        '</div>' +
        '<div class="hp-foot"><a class="hp-full" data-nosheet href="#">📄 상세 페이지로 크게 보기</a></div>' +
      '</div>';
    document.body.appendChild(root);

    backdrop = root.querySelector('.hp-bd');
    panel = root.querySelector('.hp-panel');
    grab = root.querySelector('.hp-grab');
    body = root.querySelector('.hp-body');
    loading = root.querySelector('.hp-loading');
    closeBtn = root.querySelector('.hp-close');
    planBtn = root.querySelector('.hp-plan');
    fullLink = root.querySelector('.hp-full');

    closeBtn.addEventListener('click', function () { close(); });
    // [ADD] 2026-11-22: 아이랑 장소 상세 팝업에서 바로 일정표 열기(festival/plan-modal.js 를 처음 누를 때만 불러온다).
    planBtn.addEventListener('click', function () {
      var m = KIDS_RE.exec(curPath || '');
      if (!m) return;
      var id = m[1];
      if (window.HohoPlanModal) { window.HohoPlanModal.openPlace(id); return; }
      var s = document.createElement('script');
      s.src = '/festival/plan-modal.js?v=20261123a';
      s.onload = function () { if (window.HohoPlanModal) window.HohoPlanModal.openPlace(id); };
      s.onerror = function () { try { alert('일정표를 불러오지 못했어요. 잠시 후 다시 시도해 주세요.'); } catch (_) {} };
      document.head.appendChild(s);
    });
    backdrop.addEventListener('click', function () { close(); });
    document.addEventListener('keydown', function (e) {
      if (opened && (e.key === 'Escape' || e.key === 'Esc')) { e.preventDefault(); close(); }
    });
    bindDrag();
  }

  // 손잡이를 아래로 끌어서 닫기(터치·마우스)
  function bindDrag() {
    var startY = null, dy = 0;
    function down(e) {
      if (e.target && e.target.closest && e.target.closest('a')) return;
      startY = e.clientY; dy = 0;
      panel.classList.add('hp-drag');
      try { grab.setPointerCapture(e.pointerId); } catch (_) {}
    }
    function move(e) {
      if (startY === null) return;
      dy = Math.max(0, e.clientY - startY);
      panel.style.transform = 'translateY(' + dy + 'px)';
    }
    function up() {
      if (startY === null) return;
      panel.classList.remove('hp-drag');
      var shouldClose = dy > 110;
      startY = null;
      panel.style.transform = '';
      if (shouldClose) close();
    }
    grab.addEventListener('pointerdown', down);
    grab.addEventListener('pointermove', move);
    grab.addEventListener('pointerup', up);
    grab.addEventListener('pointercancel', up);
  }

  // iframe 주소를 바꾸면 브라우저 "뒤로가기" 기록이 쌓여 팝업이 안 닫히는 문제가 생긴다.
  // 그래서 매번 새 iframe을 만들어 srcdoc를 넣은 뒤 끼워 넣는다(최초 로드는 기록을 남기지 않는다).
  function setFrame(doc) {
    if (frame && frame.parentNode) frame.parentNode.removeChild(frame);
    frame = null;
    if (doc === null) return;
    var f = document.createElement('iframe');
    f.className = 'hp-frame';
    f.title = '상세 정보';
    f.addEventListener('load', function () { if (loading) loading.style.display = 'none'; });
    f.srcdoc = doc;
    body.appendChild(f);
    frame = f;
  }

  function prepareHtml(html, path) {
    var origin = location.origin;
    // 푸터를 불러오는 스크립트는 팝업에서 필요 없다.
    html = html.replace(/<script(?![^>]*\bsrc=)[^>]*>[\s\S]*?<\/script>/gi, function (m) {
      return m.indexOf('/footer.html') > -1 ? '' : m;
    });
    // 혹시 광고 코드가 들어 있어도 팝업(iframe) 안에서는 실행하지 않는다.
    html = html.replace(/<script[^>]*adsbygoogle[^>]*>[\s\S]*?<\/script>/gi, '');
    html = html.replace(/<ins[^>]*adsbygoogle[^>]*>[\s\S]*?<\/ins>/gi, '');
    // [ADD] 2026-11-18: 나들이픽 스크립트가 브라우저에 옛 버전으로 남아 있으면 팝업에서 블록이 비어 보이므로, 팝업 안에서는 항상 새 주소(?v=)로 불러온다.
    html = html.replace(/\/festival\/nearby-pick\.js(\?[^"'\s>]*)?/g, '/festival/nearby-pick.js?v=20261118');
    var head = '<base href="' + origin + path + '">' + FRAME_CSS + FRAME_JS.replace('__BASE__', origin + path);
    // [ADD] 2026-12-13: 푸터 스크립트를 위에서 지우므로(= footer-nav.js 가 안 열림) "이 장소, 어땠나요?" 투표 카드는 팝업 안에서 직접 불러온다.
    //   아이랑 나들이 장소(kids-0000) 상세페이지에만 붙는다. 되돌리려면 아래 3줄만 지우면 된다.
    if (/id="nearby-pick"[^>]*data-id="kids-\d{4}"/.test(html)) {
      head += '<script src="' + origin + '/festival/place-vote.js?v=20261217a" async><\/script>';
    }
    if (/<head[^>]*>/i.test(html)) return html.replace(/<head[^>]*>/i, function (m) { return m + head; });
    return '<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">' + head + '</head><body>' + html + '</body></html>';
  }

  function load(path) {
    var token = ++seq;
    loading.style.display = 'block';
    var p = cache[path]
      ? Promise.resolve(cache[path])
      : fetch(path, { credentials: 'same-origin' }).then(function (r) {
          if (!r.ok) throw new Error('HTTP ' + r.status);
          return r.text();
        }).then(function (t) { cache[path] = t; return t; });
    p.then(function (html) {
      if (token !== seq || !opened) return;
      setFrame(prepareHtml(html, path));
    }).catch(function () {
      if (token !== seq) return;
      // 불러오기에 실패하면 예전처럼 상세 페이지로 이동한다.
      hardClose();
      location.href = path;
    });
  }

  function open(path) {
    if (!path || !DETAIL_RE.test(path)) return;
    build();
    clearTimeout(closeTimer);
    if (!opened) {
      opened = true;
      lastFocus = document.activeElement;
      prevOverflow = document.documentElement.style.overflow;
      document.documentElement.style.overflow = 'hidden';
      root.classList.add('hp-on');
      panel.style.transform = '';
      // 레이아웃을 한 번 확정한 뒤 클래스를 붙여야 올라오는 애니메이션이 보인다.
      void root.offsetHeight;
      root.classList.add('hp-open');
      try { history.pushState({ hpSheet: 1 }, '', location.href); pushed = true; } catch (_) { pushed = false; }
      closeBtn.focus({ preventScroll: true });
    }
    curPath = path;
    if (fullLink) fullLink.setAttribute('href', path);
    if (planBtn) planBtn.classList.toggle('hp-show', KIDS_RE.test(path));
    setFrame(null);
    load(path);
  }

  function hardClose() {
    clearTimeout(closeTimer);
    seq++;
    opened = false;
    pushed = false;
    if (root) {
      root.classList.remove('hp-open');
      root.classList.remove('hp-on');
      setFrame(null);
    }
    document.documentElement.style.overflow = prevOverflow;
  }

  function finish() {
    if (!opened) return;
    opened = false;
    seq++;
    root.classList.remove('hp-open');
    document.documentElement.style.overflow = prevOverflow;
    closeTimer = setTimeout(function () {
      root.classList.remove('hp-on');
      setFrame(null);
    }, 340);
    try { if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true }); } catch (_) {}
  }

  function close() {
    if (!opened) return;
    if (pushed) {
      pushed = false;
      try {
        history.back();
        // 만약 popstate 가 오지 않으면(기록이 꼬인 경우) 직접 닫는다.
        setTimeout(function () { if (opened) finish(); }, 500);
        return;
      } catch (_) {}
    }
    finish();
  }

  // 브라우저(휴대폰) 뒤로가기 → 팝업만 닫는다.
  window.addEventListener('popstate', function () {
    if (opened) { pushed = false; finish(); }
  });

  // 상세 링크 클릭 가로채기
  document.addEventListener('click', function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
    if (!a || a.hasAttribute('data-nosheet') || a.hasAttribute('download')) return;
    var t = a.getAttribute('target');
    if (t && t !== '_self') return;
    var u;
    try { u = new URL(a.getAttribute('href'), location.href); } catch (_) { return; }
    if (u.origin !== location.origin || !DETAIL_RE.test(u.pathname)) return;
    e.preventDefault();
    open(u.pathname);
  }, true);

  window.HohoDetailSheet = { open: open, close: close };

  // [ADD] 2026-11-28: 검색(구글 등)에서 들어온 방문자는 상세 페이지 대신 "지도 페이지 + 상세 바텀시트"로 보여 준다.
  //   상세 페이지(toc-remote.js)가 /festival/?hpsheet=/festival/detail/○○.html 로 보내면, 이 페이지가 열린 뒤 시트를 올린다.
  //   시트를 닫으면 그 자리가 지도·코스 목록이고, 뒤로 가기는 검색결과로 돌아간다.
  try {
    var hm = /[?&]hpsheet=([^&#]+)/.exec(location.search);
    if (hm) {
      var hp = decodeURIComponent(hm[1]);
      if (DETAIL_RE.test(hp)) {
        try {
          var rest = location.search.replace(/([?&])hpsheet=[^&#]*&?/, '$1').replace(/[?&]$/, '');
          history.replaceState(history.state, '', location.pathname + rest + location.hash);
        } catch (_) {}
        var fire = function () { setTimeout(function () { open(hp); }, 350); };
        if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fire);
        else fire();
      }
    }
  } catch (_) {}
})();
