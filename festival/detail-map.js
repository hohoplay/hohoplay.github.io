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
