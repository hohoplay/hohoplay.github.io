/*
 * 지도 위 "🚑 응급실 · 🏥 달빛어린이병원 · 🎟️ 혜택(폰)" 링크 칩 (festival/emergency-links.js)
 *
 * [CHG] 2026-12-08: 🎟️ 혜택 칩을 지도(폰)에서 뺐다 — PC에는 없는 기능이라 폰 지도에서도 없애고, 🎟️ 카카오맵 혜택 링크는 일정표(festival/camp-plan.js)에만 남긴다.
 * [CHG] 2026-12-08: 폰에서도 🚑 응급실·🅿️ 주차장 칩이 카카오맵 앱으로 나가지 않고 이 지도 위에 바로 표시된다(PC와 같음 — "모바일도 지도에 나오면 좋겠다"는 의견 반영).
 *   지도 위 표시가 안 될 때(지도 미준비 등)만 예전처럼 카카오맵 앱으로 넘어간다. 🎟️ 혜택은 계속 카카오맵 앱으로 연다.
 *
 * [ADD] 2026-12-05: PC·넓은 창(폰이 아닌 기기)에서는 🚑 응급실·🅿️ 주차장 칩이 카카오맵 사이트로 나가지 않고, 이 지도 위에 바로 표시한다(festival/explore-map.js 의 KMAP.poi).
 *   다시 누르면 꺼지고, 켜져 있는 칩은 색이 바뀐다('hhpoi' 이벤트). 폰이거나 지도가 아직 준비되지 않았으면 예전 그대로 카카오맵(앱·새 탭)으로 연다. 🎟️ 혜택 칩은 변함없음.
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
 *   (festival/index.html 은 scripts/build_explore.py 가 만들며, 이 파일의 주소 버전은 거기서 파일 내용 해시로 자동으로 붙는다)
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
        /* [CHG 2026-12-08] 폰도 먼저 이 지도 위에 표시를 시도한다(PC와 같게). 켜기·끄기에 성공하면 true — 실패(지도 미준비·카카오 SDK 없음)면 아래 카카오맵(폰은 앱) 링크로 넘어간다 */
        if (kw !== '혜택 모아보기' && window.KMAP && typeof window.KMAP.poi === 'function') {
            var shown = false;
            try { shown = window.KMAP.poi(kw) === true; } catch (e0) { shown = false; }
            if (shown) return;
        }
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
                '#hhEm button:hover{background:#f1f5f9}' +
                '#hhEm button.on{background:#fee2e2;border-color:#dc2626;color:#b91c1c}' +
                '#hhEm button.on[data-k="주차장"]{background:#dbeafe;border-color:#2563eb;color:#1d4ed8}';
            document.head.appendChild(st);
        }
        var d = document.createElement('div'); d.id = 'hhEm';
        d.innerHTML = '<button type="button" data-k="응급실" aria-label="근처 응급실 보기">🚑 응급실</button>' +
            '<button type="button" data-k="주차장" aria-label="근처 주차장 보기">🅿️ 주차장</button>';   /* [CHG 2026-12-08] 🎟️ 혜택 칩은 지도에서 뺐다(일정표에만 있음) */
        d.addEventListener('click', function (e) {
            var b = e.target.closest ? e.target.closest('button[data-k]') : null;
            if (!b) return;
            e.preventDefault(); e.stopPropagation();
            open(b.getAttribute('data-k'));
        });
        top.appendChild(d);
        /* 지도 위 표시가 켜지거나 꺼지면 해당 칩 색을 바꾼다 */
        window.addEventListener('hhpoi', function (ev) {
            var k = ev && ev.detail ? ev.detail.kind : '';
            [].forEach.call(d.querySelectorAll('button[data-k]'), function (b) {
                var on = b.getAttribute('data-k') === k;
                b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false');
            });
        });
        return true;
    }
    function start() {
        if (make()) return;
        var n = 0, t = setInterval(function () { if (make() || ++n > 20) clearInterval(t); }, 500);   // 지도 막대가 늦게 그려져도 10초까지 기다린다
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
