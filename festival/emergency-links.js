/*
 * 지도 위 "🚑 응급실 · 🏥 달빛어린이병원 · 🎟️ 혜택(폰)" 링크 칩 (festival/emergency-links.js)
 *
 * [ADD] 2026-12-04: "🅿️ 주차장" 칩 추가 — 고른 시/도(없으면 내 주변)로 카카오맵 "○○ 주차장" 검색을 연다(응급실 칩과 같은 방식).
 *
 * [ADD] 2026-11-30
 *  - /festival/ 지도(#pcmap)의 맨 위 막대(.mtop) 안, 지역 선택 칸 아래에 작은 칩(응급실, 폰에서는 혜택도)을 붙인다. 달빛어린이병원 칩은 뺐다(2026-11-30). 병원 데이터는 저장하지 않고 카카오맵 검색 링크만 연다.
 *  - 지역: 지도 위 지역 선택(#pcsel)에서 고른 시/도("서울")를 키워드 앞에 붙인다 → "서울 응급실". "전국 전체보기"면 지역 없이 검색.
 *    구 단위 선택 칸이 없는 화면이라 구는 붙이지 않는다(일정표 쪽은 일정 주소에서 구까지 뽑는다).
 *  - 폰(Android·iPhone·iPad)에서만 "🎟️ 혜택" 칩을 보인다 — 카카오맵 앱의 "혜택 모아보기"(앱 5.20 이상) 검색을 연다("혜택 모아보기 서울"처럼 고른 시/도를 붙임). 앱이 없으면 설치·웹으로 간다.
 *  - 폰: https://m.map.kakao.com/scheme/search?q=…[&p=위도,경도] (카카오 URL 스킴 search)   PC: https://map.kakao.com/?q=…
 *  - "📍 내 주변"을 켜 둔 상태(window.__npos)면 폰에서는 그 좌표를 p 로 같이 넘긴다.
 *  - 붙일 자리(#pcmap .mtop)가 없으면 아무것도 하지 않는다(화면을 망가뜨리지 않음).
 * 붙이는 법: festival/index.html 맨 아래(explore-map.js 줄 옆)에
 *   <script src="/festival/emergency-links.js?v=20261130a" defer></script>
 */
(function () {
    'use strict';
    if (window.__hhEm) return;
    window.__hhEm = true;

    function isPhone() {
        var u = navigator.userAgent || '';
        return /Android|iPhone|iPad|iPod/i.test(u) || (/Macintosh/.test(u) && navigator.maxTouchPoints > 1);
    }
    function region() {
        var s = document.getElementById('pcsel');
        if (!s || !s.value) return '';
        var o = s.options[s.selectedIndex];
        return o ? String(o.textContent || '').trim() : '';
    }
    function nearPos() {
        var p = window.__npos; if (!p) return null;
        var la = p.lat != null ? p.lat : (p.la != null ? p.la : (p.latitude != null ? p.latitude : (p.coords ? p.coords.latitude : null)));
        var lo = p.lng != null ? p.lng : (p.ln != null ? p.ln : (p.longitude != null ? p.longitude : (p.coords ? p.coords.longitude : null)));
        return (la != null && lo != null && isFinite(+la) && isFinite(+lo)) ? { la: +la, lo: +lo } : null;
    }
    function open(kw) {
        var rg = region(), benefit = kw === '혜택 모아보기';
        var q = benefit ? kw + (rg ? ' ' + rg : '') : (rg ? rg + ' ' : '') + kw, url;
        if (isPhone()) {
            url = 'https://m.map.kakao.com/scheme/search?q=' + encodeURIComponent(q);
            var np = nearPos();
            if (!rg && np) url += '&p=' + np.la.toFixed(6) + ',' + np.lo.toFixed(6);
        } else {
            url = 'https://map.kakao.com/?q=' + encodeURIComponent(q);
        }
        var w = null;
        try { w = window.open(url, '_blank', 'noopener'); } catch (e) { w = null; }
        if (!w) { try { location.href = url; } catch (e2) { /* 무시 */ } }
    }
    function make() {
        if (document.getElementById('hhEm')) return true;
        var top = document.querySelector('#pcmap .mtop');
        if (!top) return false;
        if (!document.getElementById('hhEmCss')) {
            var st = document.createElement('style'); st.id = 'hhEmCss';
            st.textContent = '#hhEm{display:flex;gap:6px;margin-top:6px;flex-wrap:wrap}' +
                '#hhEm button{flex:0 0 auto;border:1px solid #cbd5e1;background:rgba(255,255,255,.95);color:#334155;border-radius:999px;padding:6px 11px;font-size:12px;font-weight:800;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.12);font-family:inherit}' +
                '#hhEm button:hover{background:#f1f5f9}';
            document.head.appendChild(st);
        }
        var d = document.createElement('div'); d.id = 'hhEm';
        d.innerHTML = '<button type="button" data-k="응급실" aria-label="근처 응급실 카카오맵 검색">🚑 응급실</button>' +
            '<button type="button" data-k="주차장" aria-label="근처 주차장 카카오맵 검색">🅿️ 주차장</button>' +
            (isPhone() ? '<button type="button" data-k="혜택 모아보기" aria-label="카카오맵 혜택(앱)">🎟️ 혜택</button>' : '');
        d.addEventListener('click', function (e) {
            var b = e.target.closest ? e.target.closest('button[data-k]') : null;
            if (!b) return;
            e.preventDefault(); e.stopPropagation();
            open(b.getAttribute('data-k'));
        });
        top.appendChild(d);
        return true;
    }
    function start() {
        if (make()) return;
        var n = 0, t = setInterval(function () { if (make() || ++n > 20) clearInterval(t); }, 500);   // 지도 막대가 늦게 그려져도 10초까지 기다린다
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
