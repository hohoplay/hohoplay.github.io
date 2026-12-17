/* 목차 탭 — 아이랑 나들이 장소 상세페이지(festival/detail/kids-*.html, 지도 팝업 포함) 맨 위 "이 페이지 목차"를
   가로 탭(칩)으로 보여 주고, 스크롤해도 화면 위에 붙어 있게 한다. (2026-12-17)
   - 본문의 <details class="pt-toc"> 목차 링크(#pt-s1 …)를 그대로 읽어 만든다. 링크 클릭은 페이지가 원래 하던 이동(팝업은 detail-sheet.js)을 그대로 쓴다.
   - 탭이 화면보다 길면 좌우 ‹ › 버튼이 나온다(끝에 닿으면 그쪽은 사라짐). 마우스 휠(세로)로 탭 줄을 옆으로 밀 수도 있다.
   - 지금 보고 있는 칸의 탭이 강조되고, 탭 줄이 그 탭으로 따라간다.
   - 실패하면 아무것도 바꾸지 않는다(원래 목차 박스가 그대로 남는다). 끄려면 festival 상세 템플릿에서 이 스크립트 줄을 지우면 된다. */
(function () {
  'use strict';
  if (window.__hpTocTabs) return;
  window.__hpTocTabs = 1;

  function init() {
    try {
      var box = document.querySelector('details.pt-toc');
      if (!box || document.getElementById('toc-tabs')) return;
      var links = box.querySelectorAll('ol a[href^="#"]');
      var items = [];
      for (var i = 0; i < links.length; i++) {
        var id = (links[i].getAttribute('href') || '').slice(1);
        var target = id ? document.getElementById(id) : null;
        if (!target) continue;
        items.push({ id: id, text: (links[i].textContent || '').replace(/\s+/g, ' ').trim(), el: target });
      }
      if (items.length < 2) return;

      var st = document.createElement('style');
      st.id = 'toc-tabs-style';
      st.textContent =
        '#toc-tabs{position:-webkit-sticky;position:sticky;top:0;z-index:50;margin:0 0 16px;background:rgba(255,255,255,.97);border:1px solid #e2e8f0;border-radius:14px;box-shadow:0 2px 10px rgba(15,23,42,.06);overflow:hidden}' +
        '#toc-tabs .tt-row{display:flex;flex-wrap:nowrap;gap:8px;overflow-x:auto;padding:8px 12px;scrollbar-width:none;-webkit-overflow-scrolling:touch;scroll-behavior:smooth}' +
        '#toc-tabs .tt-row::-webkit-scrollbar{display:none}' +
        '#toc-tabs a.tt-a{flex:0 0 auto;display:block;white-space:nowrap;color:#3730a3;background:#eef2ff;border:1.5px solid #c7d2fe;border-radius:999px;padding:7px 13px;font-size:13px;font-weight:700;line-height:1.2;text-decoration:none}' +
        '#toc-tabs a.tt-a:hover{background:#e0e7ff;border-color:#818cf8}' +
        '#toc-tabs a.tt-a.on{background:#4f46e5;border-color:#4f46e5;color:#fff}' +
        '#toc-tabs .tt-btn{position:absolute;top:0;bottom:0;width:34px;border:0;margin:0;padding:0;cursor:pointer;font:inherit;font-size:20px;font-weight:900;color:#4338ca;display:none;align-items:center;justify-content:center}' +
        '#toc-tabs .tt-l{left:0;background:linear-gradient(90deg,#fff 55%,rgba(255,255,255,0))}' +
        '#toc-tabs .tt-r{right:0;background:linear-gradient(270deg,#fff 55%,rgba(255,255,255,0))}' +
        '#toc-tabs .tt-btn.show{display:flex}' +
        /* 탭을 눌러 이동할 때 고정된 탭 줄에 제목이 가려지지 않게 한다 */
        '.detail-wrap [id^="pt-"],#nearby-pick{scroll-margin-top:62px}';
      document.head.appendChild(st);

      var nav = document.createElement('nav');
      nav.id = 'toc-tabs';
      nav.setAttribute('data-no-toc', '');
      nav.setAttribute('aria-label', '이 페이지 목차');
      var row = document.createElement('div');
      row.className = 'tt-row';
      var tabs = [];
      items.forEach(function (it) {
        var a = document.createElement('a');
        a.className = 'tt-a';
        a.href = '#' + it.id;
        a.textContent = it.text;
        row.appendChild(a);
        tabs.push(a);
      });
      var bl = document.createElement('button');
      bl.type = 'button'; bl.className = 'tt-btn tt-l'; bl.setAttribute('aria-label', '목차 왼쪽으로'); bl.textContent = '‹';
      var br = document.createElement('button');
      br.type = 'button'; br.className = 'tt-btn tt-r'; br.setAttribute('aria-label', '목차 오른쪽으로'); br.textContent = '›';
      nav.appendChild(row); nav.appendChild(bl); nav.appendChild(br);

      // 본문 목차 박스 자리에 탭 줄을 넣고, 같은 내용인 본문 박스는 감춘다(스크립트가 안 돌면 그대로 보인다).
      box.parentNode.insertBefore(nav, box);
      box.style.display = 'none';

      function arrows() {
        var max = row.scrollWidth - row.clientWidth;
        bl.classList.toggle('show', row.scrollLeft > 2);
        br.classList.toggle('show', max > 2 && row.scrollLeft < max - 2);
      }
      function step(dir) { row.scrollBy({ left: dir * Math.max(120, row.clientWidth * 0.6), behavior: 'smooth' }); }
      bl.addEventListener('click', function () { step(-1); });
      br.addEventListener('click', function () { step(1); });
      row.addEventListener('scroll', arrows, { passive: true });
      window.addEventListener('resize', arrows);
      // 마우스 휠(세로)로 탭 줄 위에서 옆으로 밀기 — 탭 줄이 넘칠 때만 가로로 가져간다
      row.addEventListener('wheel', function (e) {
        if (row.scrollWidth <= row.clientWidth + 2) return;
        if (Math.abs(e.deltaX) >= Math.abs(e.deltaY)) return;
        e.preventDefault();
        row.scrollLeft += e.deltaY;
      }, { passive: false });

      // 지금 보고 있는 칸 강조 + 탭 줄이 그 탭을 따라가게 한다(가로 이동만, 페이지 스크롤은 건드리지 않음)
      var cur = -1, ticking = false;
      function setActive(n, follow) {
        if (n === cur) return;
        cur = n;
        for (var k = 0; k < tabs.length; k++) tabs[k].classList.toggle('on', k === n);
        if (n >= 0 && follow) {
          var t = tabs[n];
          var want = t.offsetLeft - (row.clientWidth - t.offsetWidth) / 2;
          row.scrollTo({ left: Math.max(0, want), behavior: 'smooth' });
        }
      }
      function spy() {
        ticking = false;
        var line = nav.getBoundingClientRect().bottom + 24;
        var n = -1;
        for (var k = 0; k < items.length; k++) {
          if (items[k].el.getBoundingClientRect().top <= line) n = k; else break;
        }
        // 맨 아래까지 내려왔으면 마지막 칸을 강조한다(짧은 마지막 칸이 줄 위로 못 올라오는 경우)
        var de = document.documentElement;
        if (window.innerHeight + (window.pageYOffset || de.scrollTop) >= de.scrollHeight - 4) n = items.length - 1;
        setActive(n, true);
      }
      function onScroll() { if (!ticking) { ticking = true; requestAnimationFrame(spy); } }
      window.addEventListener('scroll', onScroll, { passive: true });
      window.addEventListener('resize', onScroll);
      // 탭을 누른 즉시 그 탭을 강조(이동 중 깜빡임 방지)
      row.addEventListener('click', function (e) {
        var a = e.target.closest && e.target.closest('a.tt-a');
        if (!a) return;
        var n = tabs.indexOf(a);
        if (n >= 0) setActive(n, false);
      });
      arrows(); spy();
      window.addEventListener('load', function () { arrows(); spy(); });
    } catch (e) { /* 실패해도 본문 목차가 그대로 남는다 */ }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
