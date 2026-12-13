/* 호호플레이 하단 메뉴 제어 (footer.html 의 #hpbn)
 *  - 하단 메뉴는 footer.html 에 진짜 링크로 들어 있다(검색 로봇이 읽는다). 이 파일은 켜고 끄기와 "지금 보는 곳" 표시만 한다.
 *  - 자동으로 숨는 곳: 게임 화면, 전체화면 지도(festival/map.html · 목록 페이지의 지도 모드는 CSS 로 숨김), 글 입력 중(키보드가 올라올 때)
 *  - 다른 페이지에서 끄고 싶으면 <head> 에 <meta name="hpbn" content="off"> 를 넣는다.
 *  - 1024px 이상(PC)에서는 CSS 가 하단 메뉴를 보여 주지 않는다. */
// [ADD] 2026-12-13: 모든 페이지 상단에 벨(🔔 최신 소식)을 달기 위해 bell.js 를 읽는다. (하단 메뉴가 꺼진 페이지에서도 읽어야 해서 맨 앞에 둠)
(function () {
  try {
    if (!window.__hpbell && !document.getElementById('hpbell-js')) {
      var b = document.createElement('script');
      b.id = 'hpbell-js'; b.src = '/bell.js?v=20261213a'; b.async = true;
      document.body.appendChild(b);
    }
  } catch (e) {}
})();
// [ADD] 2026-12-13: 아이랑 나들이 장소 상세페이지(와 지도의 상세 팝업)에서만 "이 장소, 어땠나요?" 키워드 투표 카드를 읽는다.
(function () {
  try {
    var np = document.getElementById('nearby-pick');
    if (np && /^kids-\d{4}$/.test(np.getAttribute('data-id') || '') && !window.__hppv && !document.getElementById('hppv-js')) {
      var pv = document.createElement('script');
      pv.id = 'hppv-js'; pv.src = '/festival/place-vote.js?v=20261213a'; pv.async = true;
      document.body.appendChild(pv);
    }
  } catch (e) {}
})();
// [ADD] 2026-12-13: 푸터의 메일 주소·"문의" 링크를 누르면 작은 창으로 "메일 앱으로 열기 / Gmail로 쓰기 / 주소 복사" 를 고르게 한다.
//   (메일 앱이 설정되지 않은 PC·폰에서 아무 반응이 없던 문제 해결.) 이 함수가 없으면 링크는 예전처럼 mailto: 로 동작한다.
//   되돌리려면 이 블록과 footer.html 링크의 onclick(hpMail) 만 지우면 된다.
(function () {
  if (window.hpMail) return;
  window.hpMail = function (a, ev) {
    try {
      var m = /^mailto:([^?#]+)/i.exec((a && a.getAttribute('href')) || '');
      if (!m) return true;
      var to = decodeURIComponent(m[1]);
      if (ev && ev.preventDefault) ev.preventDefault();
      var old = document.getElementById('hp-mail-ov');
      if (old && old.parentNode) old.parentNode.removeChild(old);
      var ov = document.createElement('div');
      ov.id = 'hp-mail-ov';
      ov.setAttribute('role', 'dialog'); ov.setAttribute('aria-modal', 'true'); ov.setAttribute('aria-label', '문의 메일 보내기');
      ov.style.cssText = 'position:fixed;left:0;top:0;right:0;bottom:0;z-index:2147483000;background:rgba(15,23,42,.55);display:flex;align-items:center;justify-content:center;padding:16px;font-family:inherit';
      var box = document.createElement('div');
      box.style.cssText = 'width:100%;max-width:340px;background:#fff;color:#1e293b;border-radius:16px;padding:20px 18px 16px;box-shadow:0 20px 50px rgba(15,23,42,.35);text-align:center;box-sizing:border-box';
      var BTN = 'display:block;width:100%;box-sizing:border-box;margin:8px 0 0;padding:12px 10px;border-radius:12px;font-size:14px;font-weight:800;text-decoration:none;cursor:pointer;border:1px solid #c7d2fe;background:#eef2ff;color:#4338ca;font-family:inherit;line-height:1.3';
      box.innerHTML =
        '<div style="font-size:16px;font-weight:900">문의 메일 보내기</div>' +
        '<div style="font-size:13px;color:#64748b;margin:6px 0 10px;word-break:break-all"></div>' +
        '<a data-k="app" style="' + BTN + '">📧 기본 메일 앱으로 열기</a>' +
        '<a data-k="gmail" target="_blank" rel="noopener noreferrer" style="' + BTN + '">✉️ Gmail로 쓰기</a>' +
        '<button type="button" data-k="copy" style="' + BTN + ';background:#f8fafc;border-color:#e2e8f0;color:#334155">📋 주소 복사</button>' +
        '<button type="button" data-k="close" style="margin:10px 0 0;padding:6px 10px;border:0;background:none;color:#94a3b8;font-size:13px;font-weight:700;cursor:pointer;font-family:inherit">닫기</button>';
      box.children[1].textContent = to;
      box.querySelector('[data-k=app]').href = 'mailto:' + to;
      box.querySelector('[data-k=gmail]').href = 'https://mail.google.com/mail/?view=cm&fs=1&to=' + encodeURIComponent(to);
      ov.appendChild(box);
      document.body.appendChild(ov);
      function close() {
        document.removeEventListener('keydown', onKey, true);
        if (ov.parentNode) ov.parentNode.removeChild(ov);
      }
      function onKey(e) { if (e.key === 'Escape') close(); }
      document.addEventListener('keydown', onKey, true);
      ov.addEventListener('click', function (e) {
        var k = e.target && e.target.closest ? e.target.closest('[data-k]') : null;
        if (e.target === ov) { close(); return; }
        if (!k) return;
        var kind = k.getAttribute('data-k');
        if (kind === 'close') { close(); return; }
        if (kind === 'copy') {
          var done = function (ok) { k.textContent = ok ? '✅ 복사했어요' : '주소: ' + to; };
          try {
            if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(to).then(function () { done(true); }, function () { done(false); });
            else { var ta = document.createElement('textarea'); ta.value = to; ta.style.cssText = 'position:fixed;opacity:0'; document.body.appendChild(ta); ta.select(); var ok = document.execCommand('copy'); document.body.removeChild(ta); done(ok); }
          } catch (x) { done(false); }
          return;
        }
        setTimeout(close, 300);   // 메일 앱·Gmail 링크는 그대로 열리고, 창만 닫는다
      });
      var first = box.querySelector('[data-k=app]'); if (first && first.focus) first.focus();
      return false;
    } catch (err) { return true; }
  };
})();
(function () {
  'use strict';
  if (window.__hpbn) return;
  window.__hpbn = 1;
  var nav = document.getElementById('hpbn');
  if (!nav) return;
  var de = document.documentElement, p = location.pathname;
  var meta = document.querySelector('meta[name="hpbn"]');
  var HIDE = [
    /^\/(hoho-(?!pick)[^\/]*|mgame\d+|game\d+|jelly-pop-\d+|word-puzzle-dungeon|hoya-typing-rpg|hoya-proverb-typing|fortune-adventure)(\.html)?\/?$/,
    /^\/festival\/map\.html$/
  ];
  var off = (meta && meta.getAttribute('content') === 'off') || HIDE.some(function (r) { return r.test(p); });
  if (off) return;

  var key = '';
  if (p === '/' || p === '/index.html') key = 'home';
  else if (/^\/festival\/poster\.html/.test(p)) key = 'poster';
  else if (/^\/festival\/(tools|worldcup|camping-worldcup|roulette|pick|today-outing|plan-guide)\.html/.test(p)) key = 'tools';
  else if (/^\/festival\//.test(p) || /^\/blog\/(kids-course|indoor-kids)\//.test(p)) key = 'kids';
  else if (/^\/blog\/magazine\//.test(p)) key = 'mag';
  if (key) {
    var a = nav.querySelector('a[data-k="' + key + '"]');
    if (a) a.setAttribute('aria-current', 'page');
  }

  de.classList.add('hpbn-on');

  // 글자를 입력할 때는 키보드가 화면을 가리니 하단 메뉴를 잠시 숨긴다
  function kb(e) {
    var t = e.target;
    if (!t || !t.tagName) return;
    var typing = t.tagName === 'TEXTAREA' || (t.tagName === 'INPUT' && /^(text|search|email|tel|url|number|password)?$/i.test(t.getAttribute('type') || ''));
    if (typing) de.classList.toggle('hpbn-kb', e.type === 'focusin');
  }
  document.addEventListener('focusin', kb);
  document.addEventListener('focusout', kb);
})();
