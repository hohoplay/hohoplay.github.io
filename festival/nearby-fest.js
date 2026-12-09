/*
 * 이 근처 축제 — 아이랑 장소 상세페이지(/festival/detail/kids-*.html)의 "이곳에서 둘러볼 곳" 아래, 댓글 위에
 * "🎪 이 근처 진행·예정 축제"를 그린다.
 *
 * [ADD] 2026-12-08
 *  - 상세페이지에는 <div id="nearby-fest" data-lat data-lng data-sido data-title data-n></div> 와 이 파일을 불러오는 <script> 한 줄만 있다.
 *    축제는 날짜가 지나면 의미가 없어서, 페이지를 만들어 두지 않고 페이지를 열 때 /data/festivals.json(매일 Update Festival Data 가 갱신)으로 계산한다.
 *    → 상세페이지를 다시 만들 필요가 없고, 끝난 축제는 저절로 빠진다. 서버는 필요 없다(정적 파일만 읽는다).
 *  - 블록이 화면 근처에 왔을 때만 festivals.json 을 불러온다(IntersectionObserver). 보여 줄 축제가 없으면 블록을 만들지 않는다.
 *
 * 고르는 규칙
 *  1) type 이 "festival" 인 것만. 운영 기간이 120일을 넘는 상설·연중 행사(수문장 교대식 등)는 뺀다.
 *  2) 오늘(한국 시간) 진행 중이거나 14일 안에 시작하는 것만. 끝난 축제는 뺀다.
 *  3) 이 장소에서 반경 30km 안. 3곳이 안 되면 50km까지 넓힌다(넓혔다고 글로 알려 준다).
 *  4) 진행 중인 것을 먼저(가까운 순), 그다음 곧 시작하는 것(시작일 빠른 순, 같으면 가까운 순).
 *  5) 서울·광역시에 있는 장소는 3곳, 그 밖의 지역은 5곳까지.
 *  6) 축제가 다른 시·도에 있으면 이름 옆에 시·도(예: 경기)를 작게 붙인다.
 *  규칙을 바꿀 땐 이 파일만 고친다(상세페이지를 다시 만들 필요 없음).
 *  detail-sheet.js 의 팝업(iframe srcdoc) 안에서도 동작하도록 데이터 주소는 document.baseURI 기준으로 만든다.
 */
(function () {
    'use strict';

    // [ADD] 2026-12-09: 댓글 목록을 입력란 "위"로 옮긴다(대표님 요청: 쓴 댓글이 입력란 아래로 밀려 보이는 게 불편).
    //  이미 만들어진 상세페이지 약 680곳은 입력란이 먼저 나오게 되어 있어서, 페이지를 열 때 순서만 바꾼다(다시 만들 필요 없음).
    //  새로 만드는 페이지는 템플릿이 처음부터 목록이 위라서 아무 일도 하지 않는다. 실패해도 댓글은 그대로 동작한다.
    try {
        var cl = document.getElementById('cmt-list');
        var cn = document.getElementById('cmt-nickname');
        var cf = cn && cn.parentNode;
        if (cl && cf && cl.parentNode === cf.parentNode && (cl.compareDocumentPosition(cf) & 4) === 0) {
            cl.parentNode.insertBefore(cl, cf);
            cl.style.marginBottom = '16px';
            cl.style.maxHeight = '460px';
            cl.style.overflowY = 'auto';
            cf.style.marginBottom = '0';
        }
    } catch (e) { /* 순서 변경에 실패해도 댓글은 그대로 동작 */ }

    var root = document.getElementById('nearby-fest');
    if (!root) return;

    var NEAR_KM = 30;
    var FAR_KM = 50;
    var MIN_BEFORE_WIDEN = 3;
    var SOON_DAYS = 14;
    var MAX_DURATION_DAYS = 120;
    var METRO = { '서울': 1, '부산': 1, '대구': 1, '인천': 1, '광주': 1, '대전': 1, '울산': 1 };

    var lat = parseFloat(root.getAttribute('data-lat'));
    var lng = parseFloat(root.getAttribute('data-lng'));
    if (!isFinite(lat) || !isFinite(lng)) return;
    var mySido = sidoOf(root.getAttribute('data-sido') || '');
    var myTitle = root.getAttribute('data-title') || '이 장소';
    var secNo = root.getAttribute('data-n') || '';

    // 시·도 표기 통일: 서울특별시·서울시·서울 → 서울, 경기도·경기 → 경기, 전남광주통합특별시 → 전남광주 …
    function sidoOf(addr) {
        var t = String(addr || '').trim().split(/\s+/)[0] || '';
        var map = [
            ['서울', '서울'], ['부산', '부산'], ['대구', '대구'], ['인천', '인천'], ['광주', '광주'], ['대전', '대전'], ['울산', '울산'], ['세종', '세종'],
            ['경기', '경기'], ['강원', '강원'], ['충청북', '충북'], ['충북', '충북'], ['충청남', '충남'], ['충남', '충남'],
            ['전북', '전북'], ['전라북', '전북'], ['전남광주', '전남광주'], ['전라남', '전남'], ['전남', '전남'],
            ['경상북', '경북'], ['경북', '경북'], ['경상남', '경남'], ['경남', '경남'], ['제주', '제주']
        ];
        for (var i = 0; i < map.length; i++) { if (t.indexOf(map[i][0]) === 0) return map[i][1]; }
        return '';
    }

    function esc(s) {
        return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
            return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
        });
    }

    function km(a1, o1, a2, o2) {
        var R = 6371, r = Math.PI / 180;
        var dLa = (a2 - a1) * r, dLo = (o2 - o1) * r;
        var x = Math.sin(dLa / 2) * Math.sin(dLa / 2) + Math.cos(a1 * r) * Math.cos(a2 * r) * Math.sin(dLo / 2) * Math.sin(dLo / 2);
        return 2 * R * Math.asin(Math.sqrt(x));
    }

    // 'YYYYMMDD' → 한국 날짜 기준 일수(정수). 시간대 영향이 없게 UTC 로 계산한다.
    function dayNum(s) {
        s = String(s || '');
        if (!/^\d{8}$/.test(s)) return NaN;
        return Date.UTC(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6, 8)) / 86400000;
    }

    function todayKst() {
        var d = new Date(Date.now() + 9 * 3600 * 1000);
        return Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()) / 86400000;
    }

    function md(s) { return (+String(s).slice(4, 6)) + '.' + (+String(s).slice(6, 8)); }

    function fmtKm(v) { return v < 10 ? v.toFixed(1) + 'km' : Math.round(v) + 'km'; }

    function pick(list, today) {
        var cands = [];
        list.forEach(function (f) {
            if (!f || f.type !== 'festival') return;
            var s = dayNum(f.startDate), e = dayNum(f.endDate);
            var la = parseFloat(f.lat), lo = parseFloat(f.lng);
            if (!isFinite(s) || !isFinite(e) || !isFinite(la) || !isFinite(lo) || !f.title || !f.contentid) return;
            if (e - s > MAX_DURATION_DAYS) return;
            if (e < today) return;
            if (s > today + SOON_DAYS) return;
            cands.push({ f: f, s: s, e: e, d: km(lat, lng, la, lo), active: s <= today });
        });
        var radius = NEAR_KM;
        var near = cands.filter(function (c) { return c.d <= NEAR_KM; });
        if (near.length < MIN_BEFORE_WIDEN) {
            near = cands.filter(function (c) { return c.d <= FAR_KM; });
            radius = FAR_KM;
        }
        near.sort(function (a, b) {
            if (a.active !== b.active) return a.active ? -1 : 1;
            if (a.active) return a.d - b.d;
            return (a.s - b.s) || (a.d - b.d);
        });
        var max = METRO[mySido] ? 3 : 5;
        return { items: near.slice(0, max), radius: radius };
    }

    function render(res, today) {
        if (!res.items.length) return;
        var li = res.items.map(function (c) {
            var f = c.f;
            var st;
            if (c.active) st = '<span class="nf-tag on">진행 중</span>';
            else {
                var n = c.s - today;
                st = '<span class="nf-tag soon">' + (n === 1 ? '내일 시작' : 'D-' + n + ' 시작') + '</span>';
            }
            var fee = f.feeType === 'free' ? '<span class="nf-tag free">무료</span>'
                : f.feeType === 'paid' ? '<span class="nf-tag">유료</span>'
                : f.feeType === 'mixed' ? '<span class="nf-tag">일부 무료</span>' : '';
            var sd = sidoOf(f.addr);
            var sdTag = (sd && mySido && sd !== mySido) ? ' <span class="nf-sido">' + esc(sd) + '</span>' : '';
            var when = (c.s === c.e) ? md(f.startDate) : md(f.startDate) + ' ~ ' + md(f.endDate);
            return '<li><a class="nf-item" href="/festival/detail/' + encodeURIComponent(f.contentid) + '.html">' +
                '<div class="nf-top"><div class="nf-name">' + esc(f.title) + sdTag + '</div><div class="nf-dist">' + fmtKm(c.d) + '</div></div>' +
                '<div class="nf-when">' + when + '</div>' +
                '<div class="nf-tags">' + st + fee + '</div></a></li>';
        }).join('');
        var sub = esc(myTitle) + ' 반경 ' + res.radius + 'km 안에서 지금 열리고 있거나 2주 안에 시작하는 축제예요.' +
            (res.radius > NEAR_KM ? ' 가까운 곳이 적어서 ' + res.radius + 'km까지 넓혀 찾았어요.' : '') +
            ' 일정·장소는 바뀔 수 있어 가기 전에 확인해 주세요.';
        var css = '#nearby-fest .nf-wrap{max-width:640px;margin:0 auto 16px;padding:0 20px;box-sizing:border-box}' +
            '#nearby-fest .nf-card{background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:20px}' +
            '#nearby-fest .nf-title{font-size:15px;font-weight:900;color:#1e293b;margin:0 0 6px}' +
            '#nearby-fest .nf-sub{font-size:12.5px;color:#64748b;line-height:1.6;margin:0 0 10px;word-break:keep-all}' +
            '#nearby-fest .nf-list{list-style:none;margin:0;padding:0}' +
            '#nearby-fest .nf-list li{border-top:1px solid #f1f5f9}#nearby-fest .nf-list li:first-child{border-top:none}' +
            '#nearby-fest .nf-item{display:block;padding:11px 0;text-decoration:none;color:inherit}' +
            '#nearby-fest .nf-top{display:flex;justify-content:space-between;gap:10px;align-items:baseline}' +
            '#nearby-fest .nf-name{font-size:14.5px;font-weight:800;color:#111;line-height:1.45;word-break:keep-all}' +
            '#nearby-fest .nf-sido{font-size:11px;font-weight:700;color:#94a3b8;margin-left:4px}' +
            '#nearby-fest .nf-dist{flex:0 0 auto;font-size:12.5px;font-weight:800;color:#4f46e5}' +
            '#nearby-fest .nf-when{font-size:13px;color:#475569;margin-top:3px}' +
            '#nearby-fest .nf-tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}' +
            '#nearby-fest .nf-tag{font-size:11.5px;font-weight:700;color:#475569;background:#f1f5f9;border-radius:999px;padding:2px 9px}' +
            '#nearby-fest .nf-tag.on{color:#b91c1c;background:#fee2e2}#nearby-fest .nf-tag.soon{color:#92400e;background:#fef3c7}#nearby-fest .nf-tag.free{color:#166534;background:#dcfce7}';
        root.innerHTML = '<style>' + css + '</style><div class="nf-wrap"><div class="nf-card"><h2 class="nf-title">' +
            (secNo ? esc(secNo) + '. ' : '') + '🎪 이 근처 진행·예정 축제</h2><p class="nf-sub">' + sub + '</p><ul class="nf-list">' + li + '</ul></div></div>';
    }

    function load() {
        var url;
        try { url = new URL('/data/festivals.json', document.baseURI).href; } catch (e) { url = '/data/festivals.json'; }
        fetch(url).then(function (r) { return r.ok ? r.json() : []; }).then(function (data) {
            var list = Array.isArray(data) ? data : (data && (data.items || data.festivals)) || [];
            var today = todayKst();
            render(pick(list, today), today);
        }).catch(function () { /* 실패하면 칸을 만들지 않는다 */ });
    }

    if ('IntersectionObserver' in window) {
        var io = new IntersectionObserver(function (en) {
            if (en.some(function (x) { return x.isIntersecting; })) { io.disconnect(); load(); }
        }, { rootMargin: '600px 0px' });
        io.observe(root);
    } else {
        load();
    }
})();
