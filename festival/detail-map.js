/*
 * 상세페이지 "위치" 칸의 카카오 지도 — 장소 좌표에 핀을 꽂은 작은 지도(이미지 지도)를 보여 준다.
 *
 * [ADD] 2026-12-08
 *  - 상세페이지에는 <div id="pt-map" data-lat data-lng data-title data-href></div> 와 이 파일을 불러오는 <script> 한 줄만 있다.
 *  - 화면 근처에 왔을 때만 카카오 지도 SDK 를 불러온다(IntersectionObserver) → 첫 화면 속도·광고·핵심 지표에 영향이 없다.
 *  - 이미지 지도(StaticMap)라서 손으로 끌어 움직이지 않는다 → 팝업(detail-sheet.js 의 iframe) 안에서 스크롤이 지도에 걸리지 않는다.
 *    지도를 누르면 카카오맵(길찾기 가능)이 새 창으로 열린다(아래 "지도에서 보기" 버튼과 같은 주소).
 *  - SDK 를 못 불러오거나 7초 안에 안 그려지면 지도 칸만 숨긴다(버튼은 그대로 남는다).
 *  - 카카오 JS 키는 festival/explore-map.js 와 같은 것(등록된 도메인에서만 동작).
 *
 * [ADD] 2026-12-23 "🚌 대중교통으로 가기" 버튼 — 상세페이지(654곳)를 다시 만들지 않으려고 이 공용 파일이 버튼을 직접 끼워 넣는다.
 *  - 위쪽 빠른 버튼 줄(.pq-btns)과 "위치" 칸의 "지도에서 보기 →" 옆에 넣는다(이미 있으면 다시 넣지 않는다).
 *  - 데이터를 저장하지 않는다 = 노선·시간표가 바뀌어도 틀릴 일이 없다. 카카오맵이 실시간으로 계산해 보여 준다.
 *  - PC: https://map.kakao.com/link/to/이름,위도,경도  (공식 길찾기 URL — 도착지만 채워 열림, 출발지는 카카오맵에서 입력)
 *  - 폰: https://m.map.kakao.com/scheme/route?ep=위도,경도&by=publictransit  (카카오 공식 URL 스킴, 출발지 생략 = 내 위치.
 *        카카오맵 앱이 없어서 웹이 열리면 이동수단을 "대중교통"으로 바꿔야 할 수 있다)
 *
 * [ADD] 2026-12-23 "🚏 가까운 버스 정류장" 칸 — data/bus/<contentid>.json (scripts/fetch_bus_stops.py 가 국토교통부 TAGO 정보로 만든다)을 읽어
 *    "위치" 칸의 대중교통 링크 아래에 정류장 이름·직선거리·걸어서 시간·경유 버스 번호를 보여 준다.
 *  - 파일이 없거나(아직 수집 전) 정류장이 없으면 아무것도 보여 주지 않는다(없는 정보를 지어내지 않는다).
 *  - 직선거리 기준이라는 것, 출처(TAGO)·확인일, "운행 여부·시간은 카카오맵에서 확인"을 칸 안에 같이 적는다.
 */
(function () {
    'use strict';

    var box = document.getElementById('pt-map');
    if (!box) return;

    var KEY = '9e0536bde5120d8fcdd09c780e431ea3';
    var lat = parseFloat(box.getAttribute('data-lat'));
    var lng = parseFloat(box.getAttribute('data-lng'));
    var title = box.getAttribute('data-title') || '';
    var href = box.getAttribute('data-href') || '';
    if (!isFinite(lat) || !isFinite(lng)) { box.style.display = 'none'; return; }

    function fail() { box.style.display = 'none'; }

    // ── [ADD] 2026-12-23 대중교통 버튼 ──
    function isPhone() { var u = navigator.userAgent || ''; return /Android|iPhone|iPad|iPod/i.test(u) || (/Macintosh/.test(u) && navigator.maxTouchPoints > 1); }
    function transitUrl() {
        if (isPhone()) return 'https://m.map.kakao.com/scheme/route?ep=' + lat.toFixed(6) + ',' + lng.toFixed(6) + '&by=publictransit';
        return 'https://map.kakao.com/link/to/' + encodeURIComponent(String(title || '장소').replace(/[,\/]/g, ' ')) + ',' + lat + ',' + lng;
    }
    function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
    function placeId() {
        var n = document.getElementById('nearby-pick');
        var id = n && n.getAttribute('data-id');
        if (id && /^kids-\d+$/.test(id)) return id;
        var m = /kids-\d+/.exec(location.pathname || '');
        return m ? m[0] : '';
    }
    function showBus() {
        try {
            var id = placeId();
            if (!id || !window.fetch) return;
            fetch('/data/bus/' + id + '.json').then(function (r) { return r.ok ? r.json() : null; }).then(function (d) {
                if (!d || !d.stops || !d.stops.length || document.getElementById('pt-bus')) return;
                // 경유 노선 정보가 비어 있는 정류장은 버스 번호를 알 수 없어 도움이 안 되므로 뺀다(전부 비어 있으면 카드를 만들지 않는다).
                d = { stops: d.stops.filter(function (s) { return s.routes && s.routes.length; }), src: d.src, checked: d.checked };
                if (!d.stops.length) return;
                var h = '<div style="font-weight:800;font-size:14px;color:#111;margin-bottom:4px">🚏 가까운 버스 정류장</div>';
                d.stops.forEach(function (s, i) {
                    var min = Math.max(1, Math.round((+s.m || 0) / 65));
                    h += '<div style="padding:8px 0;' + (i ? 'border-top:1px solid #e2e8f0;' : '') + 'font-size:14px;line-height:1.55;color:#334155">' +
                        '<b style="color:#111">' + esc(s.nm) + '</b>' + (s.no ? ' <span style="color:#94a3b8">(' + esc(s.no) + ')</span>' : '') +
                        '<div style="font-size:13px;color:#64748b">직선 약 ' + esc(s.m) + 'm · 걸어서 약 ' + min + '분</div>';
                    if (s.routes && s.routes.length) {
                        h += '<div style="margin-top:2px">🚌 ' + s.routes.map(function (r) { return '<span style="display:inline-block;margin:2px 4px 0 0;padding:1px 8px;border-radius:999px;background:#eef2ff;color:#1a56c4;font-weight:700;font-size:13px">' + esc(r.no) + '</span>'; }).join('') +
                            (s.more ? '<span style="font-size:12px;color:#94a3b8">외 ' + esc(s.more) + '개</span>' : '') + '</div>';
                    }
                    h += '</div>';
                });
                h += '<div style="font-size:12px;color:#64748b;line-height:1.6;margin-top:6px">직선거리 기준이라 실제로 걷는 거리는 더 길 수 있어요. 운행 여부·시간표·막차는 카카오맵에서 확인하세요.<br>' +
                    '정류장·노선 정보: ' + esc(d.src || '국토교통부 국가대중교통정보센터(TAGO)') + (d.checked ? ' · 확인 ' + esc(d.checked) : '') + '</div>';
                var wrap = document.createElement('div');
                wrap.id = 'pt-bus';
                wrap.style.cssText = 'margin-top:12px;padding:12px 14px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px';
                wrap.innerHTML = h;
                var tb = box.parentNode.querySelector('[data-transit-link]');
                var anchor = tb && tb.parentNode ? tb.parentNode : box;
                anchor.parentNode.insertBefore(wrap, anchor.nextSibling);
            }).catch(function () { /* 없으면 조용히 넘어간다 */ });
        } catch (e) { /* 무시 */ }
    }
    function addTransitButtons() {
        try {
            var url = transitUrl();
            var q = document.querySelector('.pq-btns');
            if (q && !q.querySelector('[data-transit]')) {
                var a = document.createElement('a');
                a.className = 'pq-btn'; a.setAttribute('data-transit', '1');
                a.href = url; a.target = '_blank'; a.rel = 'noopener';
                a.textContent = '🚌 대중교통으로 가기';
                q.appendChild(a);
            }
            var link = box.parentNode && box.parentNode.querySelector('a.detail-link');
            if (link && link.parentNode && !box.parentNode.querySelector('[data-transit-link]')) {
                var d = document.createElement('div');
                d.style.marginTop = '8px';
                d.innerHTML = '<a class="detail-link" data-transit-link="1" target="_blank" rel="noopener">🚌 대중교통으로 가기 →</a>' +
                    '<div style="font-size:12px;color:#64748b;margin-top:4px;line-height:1.5">카카오맵이 열려요. 노선·시간은 카카오맵 기준이에요.</div>';
                d.firstChild.href = url;
                link.parentNode.parentNode.insertBefore(d, link.parentNode.nextSibling);
            }
        } catch (e) { /* 버튼만 못 넣고 넘어간다 */ }
    }

    function draw() {
        try {
            var host = box.querySelector('.pm-host');
            host.innerHTML = '';
            var pos = new kakao.maps.LatLng(lat, lng);
            new kakao.maps.StaticMap(host, { center: pos, level: 4, marker: { position: pos, text: title } });
            box.setAttribute('data-ok', '1');
            var ph = box.querySelector('.pm-ph');
            if (ph) ph.remove();
        } catch (e) { fail(); }
    }

    function withKakao(cb) {
        if (window.kakao && kakao.maps && kakao.maps.StaticMap) { cb(); return; }
        function go() { try { kakao.maps.load(cb); } catch (e) { fail(); } }
        if (window.kakao && kakao.maps && kakao.maps.load) { go(); return; }
        var ex = document.getElementById('pt-kakao-sdk');
        if (ex) { ex.addEventListener('load', go); ex.addEventListener('error', fail); return; }
        var s = document.createElement('script');
        s.id = 'pt-kakao-sdk';
        s.src = 'https://dapi.kakao.com/v2/maps/sdk.js?appkey=' + KEY + '&autoload=false';
        s.onload = go;
        s.onerror = fail;
        document.head.appendChild(s);
    }

    function load() {
        var timer = setTimeout(function () { if (!box.getAttribute('data-ok')) fail(); }, 7000);
        withKakao(function () { clearTimeout(timer); draw(); });
    }

    addTransitButtons();
    showBus();

    // 모양: 높이를 미리 잡아 두어(레이아웃이 밀리지 않게) 지도가 그려지면 그 자리에 들어간다.
    var wrapStart = href ? '<a class="pm-a" href="' + href.replace(/"/g, '&quot;') + '" target="_blank" rel="noopener" aria-label="' + title.replace(/"/g, '&quot;') + ' 카카오맵에서 크게 보기">' : '<div class="pm-a">';
    var wrapEnd = href ? '</a>' : '</div>';
    box.innerHTML = '<style>#pt-map{margin:0 0 10px}#pt-map .pm-a{display:block;position:relative;height:220px;border-radius:12px;overflow:hidden;border:1px solid #e2e8f0;background:#f1f5f9}' +
        '#pt-map .pm-host{position:absolute;inset:0}#pt-map .pm-host>div{width:100%!important;height:100%!important}' +
        '#pt-map .pm-ph{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;color:#94a3b8}</style>' +
        wrapStart + '<div class="pm-host"></div><div class="pm-ph">지도 불러오는 중…</div>' + wrapEnd;

    if ('IntersectionObserver' in window) {
        var io = new IntersectionObserver(function (en) {
            if (en.some(function (x) { return x.isIntersecting; })) { io.disconnect(); load(); }
        }, { rootMargin: '400px 0px' });
        io.observe(box);
    } else {
        load();
    }
})();
