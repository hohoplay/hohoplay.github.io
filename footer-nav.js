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
