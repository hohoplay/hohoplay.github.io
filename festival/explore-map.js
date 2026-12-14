/* 호호플레이 — 아이랑 나들이(코스·전체목록) 페이지 지도 (festival/explore-map.js)
 *
 * [ADD] 2026-11-27
 * festival/index.html 의 카카오맵. 예전 시안용 SVG 간이 지도는 화면에 보이지 않게 숨겼다.
 *  - PC(가로 1024px 이상): 오른쪽 지도(#pcmap)를 페이지를 열 때 바로 불러온다.
 *  - 모바일: "지도" 탭을 누를 때 처음 불러오고, 화면 전체를 덮는 지도(body.mapmode)로 보여 준다.
 *    같은 주소(/festival/)에서 열리고, 뒤로가기(또는 ← 목록)로 목록으로 돌아온다.
 *  - 카카오 SDK가 안 뜨면(도메인 미등록·네트워크 오류) 안내 문구만 보여 준다.
 *  - 옛 지도 링크(/festival/?id=…&lat=…&lng=… / ?region=…)도 이 지도로 열어 준다(openAt).
 *
 * 페이지(index.html) 코드가 부르는 API: window.KMAP
 *   set(points) · focus(id, stops, la, ln, el) · hover(id) · region(key) · open() · close() · openAt(id, la, ln)
 *   poi('응급실' | '주차장')  [ADD 2026-12-05] 지도 위에 응급실·주차장 표시(켜져 있으면 끔). 못 쓰는 상황이면 false(→ 카카오맵 새 탭으로 대신)
 * 카카오 앱키는 festival/map.html 과 같은 값(도메인 등록형 키)이다.
 */
(function () {
  'use strict';
  if (window.KMAP) return;
  var host = document.getElementById('pcmap');
  if (!host) return;
  function isPC() { return !!window.matchMedia && matchMedia('(min-width:1024px)').matches; }

  var KEY = '9e0536bde5120d8fcdd09c780e431ea3';
  var BOX = { seoul: [37.7, 37.4, 126.8, 127.2], busan: [35.3, 35.0, 128.9, 129.3], daegu: [35.95, 35.75, 128.45, 128.75], incheon: [37.6, 37.3, 126.4, 126.8], daejeon: [36.5, 36.2, 127.2, 127.55], sejong: [36.7, 36.4, 127.1, 127.4], gyeonggi: [38.0, 36.9, 126.4, 127.7], gangwon: [38.4, 37.0, 127.5, 129.3], chungbuk: [37.2, 36.0, 127.3, 128.5], gyeongbuk: [37.0, 35.7, 128.1, 129.5], gyeongnam: [35.7, 34.7, 127.7, 129.2], chungnam: [37.0, 36.0, 125.9, 127.4], jeonbuk: [36.2, 35.3, 126.4, 127.7], jeonnam: [35.4, 34.3, 126.1, 127.5], gwangju: [35.3, 35.0, 126.7, 127.0], ulsan: [35.7, 35.4, 129.0, 129.45], jeju: [33.6, 33.15, 126.1, 126.95] };

  var K = { ready: false };
  var map, clusterer = null, pts = [], markers = [], labelOv = [], routeOv = [], line = null, lineHalo = null, dotOv = [], lineSeq = 0, routeTok = 0, selId = null, courseMode = false;
  var loading = false, waiters = [], mobOpen = false;

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function ll(la, ln) { return new kakao.maps.LatLng(la, ln); }

  /* ───────── 핀·경로 (예전 지도 화면 festival/map.html 과 같은 방식) ─────────
     기본 카카오 마커 + 클러스터(minLevel 6, 숫자 원) + 확대하면 장소 이름 라벨, 코스는 번호 원(.cpin)+점선 */
  function nameOf(id) {
    var t = (window.ITEMS || []).filter(function (x) { return x.id === id; })[0];
    if (t) return t.n;
    var c = document.querySelector('[data-id="' + id + '"].card h3');
    return c ? c.textContent : '';
  }
  function clearLabels() { labelOv.forEach(function (o) { o.setMap(null); }); labelOv = []; }
  function clearPins() {
    clearLabels();
    if (clusterer) { try { clusterer.clear(); } catch (e) { } }
    markers.forEach(function (m) { m.setMap(null); }); markers = [];
  }
  function drawPins() {
    clearPins();
    markers = pts.map(function (p) {
      var m = new kakao.maps.Marker({ position: ll(p.la, p.ln) });
      kakao.maps.event.addListener(m, 'click', function () { K.pinClick(p.id, p); });
      m._p = p;
      return m;
    });
    if (clusterer) clusterer.addMarkers(markers); else markers.forEach(function (m) { m.setMap(map); });
    updateLabels();
  }
  /* 확대했을 때(레벨 5 이하)만 화면 안 장소 이름을 보여 준다. 겹치지 않게 최대 40개 */
  function updateLabels() {
    clearLabels();
    if (!map || courseMode || map.getLevel() > 5) return;
    var bd = map.getBounds(), n = 0, used = [];
    markers.forEach(function (m) {
      if (n >= 40) return;
      var pos = m.getPosition(); if (!bd.contain(pos)) return;
      var nm = nameOf(m._p.id); if (!nm) return;
      var pr = map.getProjection ? null : null;
      var key = Math.round(pos.getLat() * 2000) + ',' + Math.round(pos.getLng() * 2000);
      if (used.indexOf(key) > -1) return; used.push(key);
      var el = document.createElement('button'); el.type = 'button'; el.className = 'place-label'; el.textContent = nm;
      el.addEventListener('click', function (e) { e.stopPropagation(); K.pinClick(m._p.id, m._p); });
      var o = new kakao.maps.CustomOverlay({ position: pos, content: el, xAnchor: 0.5, yAnchor: 0, zIndex: 1, clickable: true });
      o.setMap(map); labelOv.push(o); n++;
    });
  }
  function setCluster(on) { if (clusterer) { try { clusterer.setMinLevel(on ? 6 : 99); } catch (e) { } } }
  function clearRoute() {
    hidePop();
    routeOv.forEach(function (o) { o.setMap(null); }); routeOv = [];
    lineSeq++; routeTok++;
    if (line) { line.setMap(null); line = null; }
    if (lineHalo) { lineHalo.setMap(null); lineHalo = null; }
    dotOv.forEach(function (o) { o.setMap(null); }); dotOv = [];
    [].forEach.call(document.querySelectorAll('.msel'), function (e) { e.classList.remove('msel'); });
    if (courseMode) { courseMode = false; setCluster(true); }
  }
  function fitBox(la0, la1, ln0, ln1) {
    map.setBounds(new kakao.maps.LatLngBounds(ll(la0, ln0), ll(la1, ln1)), 60, 60, 60, 60);
  }

  K.set = function (a) { pts = a || []; if (K.ready) drawPins(); };
  /* 내 주변: 내 위치 표시 + 지도 이동(지도가 아직 안 열렸으면 열릴 때 적용) */
  var meOv = null, mePos = null;
  function applyMe(center) {
    if (!K.ready || !map) return;
    if (meOv) { meOv.setMap(null); meOv = null; }
    if (!mePos) return;
    var el = document.createElement('div'); el.className = 'mepin'; el.innerHTML = '<i></i><b>내 위치</b>';
    meOv = new kakao.maps.CustomOverlay({ position: ll(mePos[0], mePos[1]), content: el, xAnchor: 0.5, yAnchor: 0.5, zIndex: 20 });
    meOv.setMap(map);
    if (center) { map.setLevel(6); map.setCenter(ll(mePos[0], mePos[1])); }
  }
  K.me = function (p) { mePos = p && p.length ? p : null; applyMe(true); };
  K.hover = function () { /* 기본 마커는 강조 표시를 바꾸지 않는다(예전 지도와 동일) */ };
  /* [FIX 2026-11-29] 주변 코스·코스 경로 선이 폰에서 안 보이는 문제: ①지도를 맞춘 뒤에 선을 그리고 ②잠시 뒤 한 번 더 그려 주고
     ③흰 테두리로 더 굵게 보이게 하고 ④그래도 선(SVG)이 화면에 없으면 번호 핀을 잇는 점(DOM 점)으로 경로를 대신 보여 준다 */
  function lineVisible() {
    var ps = document.querySelectorAll('#kmap svg path');
    for (var i = 0; i < ps.length; i++) {
      var st = String(ps[i].getAttribute('stroke') || '').toLowerCase();
      try { if (st.indexOf('4338ca') < 0) st += ' ' + String(getComputedStyle(ps[i]).stroke || '').toLowerCase().replace(/\s/g, ''); } catch (e) { }   /* [FIX 2026-12-14] 색이 rgb(67,56,202) 로 적혀 있어도 같은 선으로 본다 */
      if (st.indexOf('4338ca') > -1 || st.indexOf('rgb(67,56,202)') > -1) { var r = ps[i].getBoundingClientRect(); if (r.width + r.height > 8) return true; }
    }
    return false;
  }
  function drawDots(path, seq) {   /* path: 정류장 좌표(도로 선 말고 정류장끼리 이은 직선) */
    if (seq !== lineSeq || !map) return;
    for (var i = 1; i < path.length; i++) {
      var a = path[i - 1], b = path[i], km = hav(a.getLat(), a.getLng(), b.getLat(), b.getLng());
      var n = Math.max(6, Math.min(28, Math.round(km * 1.5)));
      for (var k = 1; k < n; k++) {
        var t = k / n, d = document.createElement('i'); d.className = 'cdot';
        var o = new kakao.maps.CustomOverlay({ position: ll(a.getLat() + (b.getLat() - a.getLat()) * t, a.getLng() + (b.getLng() - a.getLng()) * t), content: d, xAnchor: 0.5, yAnchor: 0.5, zIndex: 5 });
        o.setMap(map); dotOv.push(o);
      }
    }
  }
  /* [ADD 2026-12-14] 코스 선을 도로를 따라 그린다. 장소끼리 직선으로 이으면 강·산을 가로질러(예: 임진강 건너 구간) 실제로 갈 수 없는 선이 되기 때문.
     OSRM 공개 길찾기(router.project-osrm.org, 브라우저에서 바로 호출)로 정류장을 순서대로 지나는 도로 경로를 받아 선으로 쓴다.
     한 코스에 요청 1번이고 결과는 이 화면에서 기억해 두며, 응답이 늦거나 실패하면 예전처럼 직선으로 그린다(선이 안 보이는 일이 없게). */
  var roadCache = {};
  function roadPath(st, cb) {
    var key = st.map(function (x) { return (+x[0]).toFixed(5) + ',' + (+x[1]).toFixed(5); }).join(';');
    if (roadCache[key]) { cb(roadCache[key]); return; }
    if (!window.fetch) { cb(null); return; }
    var ctl = window.AbortController ? new AbortController() : null, tm = setTimeout(function () { if (ctl) ctl.abort(); }, 7000);
    var url = 'https://router.project-osrm.org/route/v1/driving/' + st.map(function (x) { return (+x[1]) + ',' + (+x[0]); }).join(';') + '?overview=full&geometries=geojson';
    fetch(url, ctl ? { signal: ctl.signal } : {}).then(function (r) { return r.json(); }).then(function (j) {
      clearTimeout(tm);
      var c = j && j.code === 'Ok' && j.routes && j.routes[0] && j.routes[0].geometry && j.routes[0].geometry.coordinates;
      if (!c || c.length < 2) { cb(null); return; }
      var out = c.map(function (q) { return ll(q[1], q[0]); });
      roadCache[key] = out; cb(out);
    }).catch(function () { clearTimeout(tm); cb(null); });
  }
  function clearLineOnly() {
    if (line) { line.setMap(null); line = null; }
    if (lineHalo) { lineHalo.setMap(null); lineHalo = null; }
    dotOv.forEach(function (o) { o.setMap(null); }); dotOv = [];
  }
  function showCourseLine(st, path) {
    var tok = routeTok, drawn = false;
    function draw(p) { if (tok !== routeTok || !map) return; clearLineOnly(); showLine(p, p === path ? path : sampleLine(p)); drawn = true; }
    var t = setTimeout(function () { if (!drawn) draw(path); }, 900);   /* 0.9초 안에 도로 경로가 안 오면 우선 직선, 늦게 오면 도로로 바꾼다 */
    roadPath(st, function (rp) { clearTimeout(t); if (rp) draw(rp); else if (!drawn) draw(path); });
  }
  function showLine(path, dotPath) {
    var seq = ++lineSeq;
    lineHalo = new kakao.maps.Polyline({ path: path, strokeWeight: 8, strokeColor: '#ffffff', strokeOpacity: 0.85, strokeStyle: 'solid' });
    line = new kakao.maps.Polyline({ path: path, strokeWeight: 4, strokeColor: '#4338ca', strokeOpacity: 0.95, strokeStyle: 'dash' });
    lineHalo.setMap(map); line.setMap(map);
    setTimeout(function () {
      if (seq !== lineSeq || !line) return;
      try { lineHalo.setMap(null); line.setMap(null); lineHalo.setMap(map); line.setMap(map); } catch (e) { }
    }, 350);
    setTimeout(function () {
      if (seq === lineSeq && !lineVisible()) {
        drawDots(dotPath || path, seq);
        /* [FIX 2026-12-14] 선이 늦게 그려져 잠깐 안 보인 것뿐이면 점이 선 옆에 남지 않게, 1.5초 뒤 선이 보이면 점을 걷는다 */
        setTimeout(function () { if (seq === lineSeq && lineVisible()) { dotOv.forEach(function (o) { o.setMap(null); }); dotOv = []; } }, 1500);
      }
    }, 1000);
  }
  /* 도로 경로는 점이 수백 개라, 점 대체 표시용으로는 40곳쯤만 골라 쓴다 */
  function sampleLine(p) {
    if (p.length <= 40) return p;
    var out = [], step = (p.length - 1) / 39;
    for (var i = 0; i < 40; i++) out.push(p[Math.round(i * step)]);
    return out;
  }
  K.focus = function (id, st, la, ln, el) {
    if (!K.ready) return;
    clearRoute(); selId = id;
    if (el) el.classList.add('msel');
    if (st && st.length) {
      /* 예전 지도(map.html showCourseOnMap)와 같은 순서·설정: 번호 핀 → 점선 → 화면 맞춤. 코스 화면에서는 클러스터를 끈다 */
      courseMode = true; clearLabels();
      var path = st.map(function (x) { return ll(x[0], x[1]); });
      st.forEach(function (x, i) {
        var wrap = document.createElement('div'); wrap.className = 'cpin';
        wrap.innerHTML = '<div class="cpin-no">' + (i + 1) + '</div><div class="cpin-name"></div>';
        wrap.lastChild.textContent = x[2] || '';
        var o = new kakao.maps.CustomOverlay({ position: path[i], content: wrap, xAnchor: 0.5, yAnchor: 0.5, zIndex: 10 + i, clickable: true });
        o.setMap(map); routeOv.push(o);
      });
      var b = new kakao.maps.LatLngBounds(); path.forEach(function (p) { b.extend(p); });
      map.setBounds(b, 80, 80, 80, 80);
      if (path.length >= 2) showCourseLine(st, path);
    } else {
      var t = (window.ITEMS || []).filter(function (x) { return x.id === id; })[0];
      map.setLevel(4); map.setCenter(ll(la, ln));
      var d2 = document.createElement('div'); d2.className = 'place-label'; d2.textContent = t ? t.n : '';
      var o2 = new kakao.maps.CustomOverlay({ position: ll(la, ln), content: d2, xAnchor: 0.5, yAnchor: 0, zIndex: 9 });
      o2.setMap(map); routeOv.push(o2);
    }
    if (!courseMode) drawPins();
  };
  K.region = function (k) {
    if (!K.ready) return;
    poiClear();   /* [ADD 2026-12-05] 지역을 바꾸면 응급실·주차장 표시는 끈다 */
    clearRoute(); selId = null; hideCard();
    var b = BOX[k];
    if (!k || !b) { map.setLevel(13); map.setCenter(ll(36.2, 127.8)); } else { fitBox(b[1], b[0], b[2], b[3]); }
    drawPins();
  };

  /* ───────── 모바일 아래 카드 ───────── */
  var popOv = null;
  function hidePop() { if (popOv) { popOv.setMap(null); popOv = null; } }
  function hideCard() { var c = host.querySelector('#mcard'); if (c) c.style.display = 'none'; hidePop(); host.classList.remove('hascard'); var rm0 = host.querySelector('#mrm'); if (rm0) rm0.style.bottom = ''; }
  function showCard(id, p, custom) {
    var pc = !document.body.classList.contains('mapmode') && p;   /* PC: 누른 핀 바로 아래에 띄운다 */
    var c = pc ? null : host.querySelector('#mcard'); if (!pc && !c) return;
    var el = document.querySelector('[data-id="' + id + '"].card');
    var t = (window.ITEMS || []).filter(function (x) { return x.id === id; })[0];
    var title = '', sub = '', btns = '', extra = '', im = '';
    if (custom) {
      title = custom.title; sub = custom.sub; extra = custom.extra || ''; btns = custom.btns;
    } else if (el) {
      title = (el.querySelector('h3') || {}).textContent || '';
      sub = (el.querySelector('.reg') || {}).textContent || '';
      btns = '<button type="button" data-a="course">코스 자세히 보기</button><button type="button" data-a="plan" class="p">📅 일정표 만들기</button>';
    } else if (t) {
      var fee = { free: '무료', paid: '유료' }[t.c] || '';
      function fd(v) { v = String(v || ''); return v.length === 8 ? v.slice(0, 4) + '.' + v.slice(4, 6) + '.' + v.slice(6) : v; }
      title = t.n; sub = (t.t === 'f' ? '🎪 축제' : '📍 아이랑 장소') + (t.s ? ' · ' + t.s : '') + (t.pt ? ' · ' + t.pt : '') + (fee ? ' · ' + fee : '');
      if (t.t === 'f' && t.sd) extra = '<p class="mp">📅 ' + fd(t.sd) + ' ~ ' + fd(t.ed) + '</p>';
      if (t.d) extra += '<p class="md">' + esc(String(t.d).slice(0, 70)) + (String(t.d).length > 70 ? '…' : '') + '</p>';
      if (t.im) im = '<img class="mim" src="' + esc(t.im.replace(/^http:/, 'https:')) + '" alt="" loading="lazy" onerror="this.remove()">';
      btns = '<a href="/festival/detail/' + esc(id) + '.html">상세 보기</a>' +
        '<button type="button" data-a="near">📍 주변 코스</button>' +
        (t.t === 'p' ? '<button type="button" data-a="place" class="p">📅 일정표</button>' : '');
    } else { return; }
    var inner = '<button type="button" class="x" data-a="x" aria-label="닫기">✕</button><div class="mrow">' + im + '<div class="mtx"><b>' + esc(title) + '</b><span>' + esc(sub) + '</span>' + extra + '</div></div><div class="bt">' + btns + '</div>';
    if (pc) {
      hidePop();
      var w = document.createElement('div'); w.className = 'mpop'; w.setAttribute('data-id', id); w.innerHTML = inner;
      popOv = new kakao.maps.CustomOverlay({ position: ll(p.la, p.ln), content: w, xAnchor: 0.5, yAnchor: 0, zIndex: 30, clickable: true });
      popOv.setMap(map);
      return;
    }
    c.innerHTML = inner; c.setAttribute('data-id', id); c.style.display = 'block'; host.classList.add('hascard');
    var rm = host.querySelector('#mrm'); if (rm) rm.style.bottom = (c.offsetHeight + 24) + 'px';   /* 카드 높이만큼 리모콘을 올린다 */
  }
  host.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('#mcard [data-a], .mpop [data-a]'); if (!b) return;
    var a = b.getAttribute('data-a'), id = b.closest('[data-id]').getAttribute('data-id');
    if (a === 'x') { hideCard(); return; }
    if (a === 'course') { var el = document.querySelector('[data-id="' + id + '"].card'); K.close(); if (el) setTimeout(function () { el.scrollIntoView({ block: 'center' }); }, 120); return; }
    if (a === 'plan') { var el2 = document.querySelector('[data-id="' + id + '"].card .plan'); if (el2) el2.click(); return; }
    if (a === 'place' && window.__plan) window.__plan.place(id);
    if (a === 'near') { K.near(id); return; }
    if (a === 'nplan' && nearSpec && window.__plan && window.__plan.spec) { window.__plan.spec(nearSpec); return; }
    if (a === 'nback') { var q = nearSeed; hideCard(); clearRoute(); if (q) K.pinClick(q.id, { id: q.id, la: q.la, ln: q.ln }); return; }
  });

  /* 📍 주변 코스: 고른 장소를 시작점으로 가까운 장소 최대 3곳을 묶어 번호 핀·점선으로 보여 준다
     (예전 지도 map.html 의 "이 장소 주변 코스"와 같은 방식: 반경 10km → 20km → 30km 로 넓혀 찾는다) */
  var nearSpec = null, nearSeed = null;
  function hav(a, b, c, d) {
    var R = 6371, r = Math.PI / 180, dl = (c - a) * r, dn = (d - b) * r;
    var x = Math.sin(dl / 2) * Math.sin(dl / 2) + Math.cos(a * r) * Math.cos(c * r) * Math.sin(dn / 2) * Math.sin(dn / 2);
    return 2 * R * Math.asin(Math.sqrt(x));
  }
  K.near = function (id) {
    if (!K.ready) return;
    var all = window.ITEMS || [], sd = all.filter(function (x) { return x.id === id; })[0]; if (!sd) return;
    nearSeed = sd;
    var cand = all.filter(function (x) { return x.t === 'p' && x.id !== id && x.la && x.ln; })
      .map(function (x) { return { it: x, km: hav(sd.la, sd.ln, x.la, x.ln) }; })
      .sort(function (a, b) { return a.km - b.km; });
    var radius = 10, pick = [];
    [10, 20, 30].some(function (rr) { radius = rr; pick = cand.filter(function (c) { return c.km <= rr; }).slice(0, 3); return pick.length >= 2; });
    /* 가까운 순으로 고른 뒤, 시작 장소에서 가까운 곳부터 이어지게 순서를 잡는다 */
    var order = [sd], left = pick.map(function (c) { return c.it; });
    while (left.length) {
      var cur = order[order.length - 1], bi = 0, bd = 1e9;
      left.forEach(function (x, i) { var d = hav(cur.la, cur.ln, x.la, x.ln); if (d < bd) { bd = d; bi = i; } });
      order.push(left.splice(bi, 1)[0]);
    }
    var st = order.map(function (x) { return [x.la, x.ln, x.n]; });
    var total = 0, legs = [];
    for (var i = 1; i < order.length; i++) { var dd = hav(order[i - 1].la, order[i - 1].ln, order[i].la, order[i].ln); legs.push(dd); total += dd; }
    function f1(n) { return (Math.round(n * 10) / 10).toFixed(1); }
    /* 일정표 모달에 넘길 코스 */
    var t = 600, rows = [{ time: '09:30', title: '집 출발', memo: '', k: 'x' }];
    function pad(n) { return ('0' + n).slice(-2); } function fmt(m) { return pad(Math.floor(m / 60) % 24) + ':' + pad(m % 60); }
    order.forEach(function (x, i) {
      var memo = [];
      if (i > 0) { memo.push('앞 장소에서 약 ' + f1(legs[i - 1]) + 'km'); t += Math.max(15, Math.round(legs[i - 1] * 4)); }
      memo.push('머무는 시간 약 80분(예상)');
      rows.push({ time: fmt(t), title: '📍 ' + x.n, memo: memo.join(' · '), k: 'n', pid: x.t === 'p' ? x.id : '', lat: x.la, lng: x.ln }); t += 80;
    });
    rows.push({ time: fmt(t + 20), title: '귀가', memo: '', k: 'out' });
    nearSpec = { title: sd.n + ' 주변 코스', dateStr: window.__dsel || '', rows: rows };
    var many = order.length >= 2;
    var list = order.map(function (x, i) { return (i + 1) + '. ' + esc(x.n) + (i ? ' <em style="font-style:normal;color:var(--sub,#64748b)">(' + f1(legs[i - 1]) + 'km)</em>' : ''); }).join('<br>');
    var custom = {
      title: '📍 ' + sd.n + ' 주변 코스',
      sub: many ? order.length + '곳 · 이동 약 ' + f1(total) + 'km' + (radius > 10 ? ' · 가까운 곳이 적어 ' + radius + 'km까지 찾았어요' : '') : '주변 ' + radius + 'km 안에 다른 아이랑 장소가 없어요',
      extra: '<p class="md" style="line-height:1.6">' + list + '</p>',
      btns: '<button type="button" data-a="nback">← 이 장소</button>' + (many ? '<button type="button" data-a="nplan" class="p">📅 일정표 만들기</button>' : '')
    };
    K.focus(id, many ? st : null, sd.la, sd.ln, null);
    showCard(id, isPC() ? { la: sd.la, ln: sd.ln } : null, custom);
  };

  /* 점을 눌렀을 때: PC는 목록의 그 카드로 스크롤+선택, 모바일 지도는 아래 카드 */
  K.pinClick = function (id, p) {
    if (document.body.classList.contains('mapmode')) {
      var el0 = document.querySelector('[data-id="' + id + '"].card'), st = null;
      if (el0) { try { st = JSON.parse(el0.getAttribute('data-stops') || '[]'); } catch (e) { st = null; } }
      K.focus(id, st, p ? p.la : 0, p ? p.ln : 0, null); showCard(id); return;
    }
    /* PC: 예전 지도처럼 핀을 누르면 그 핀(이름 라벨) 바로 아래에 작은 안내 팝업을 띄운다 */
    showCard(id, p);
  };

  /* ───────── 스타일 ───────── */
  function css() {
    if (document.getElementById('kmcss')) return;
    var s = document.createElement('style'); s.id = 'kmcss';
    s.textContent = '' +
      '#pcmap #kmap{position:absolute;left:0;top:0;right:0;bottom:0;z-index:0}' +
      '#pcmap.km #pcsvg,#pcmap.km .zb{display:none}' +
      '.mtop{z-index:5}' +
      /* 아래는 festival/map.html 의 같은 이름 스타일을 그대로 옮긴 것 */
      '.cdot{display:block;width:7px;height:7px;border-radius:50%;background:#4338ca;border:1.5px solid #fff;box-shadow:0 0 0 1px rgba(67,56,202,.35);pointer-events:none}' +
      '.cpin{position:relative;width:28px;height:28px}' +
      '.cpin-no{display:flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:50%;background:#334155;color:#fff;border:2px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,.35);font-size:14px;font-weight:800;line-height:1;cursor:pointer;box-sizing:border-box}' +
      '.cpin-name{position:absolute;left:32px;top:50%;transform:translateY(-50%);max-width:130px;padding:2px 7px;border-radius:6px;background:rgba(255,255,255,.95);border:1px solid #cbd5e1;color:#1e293b;font-size:11px;font-weight:700;line-height:1.4;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;box-shadow:0 1px 3px rgba(0,0,0,.15);cursor:pointer}' +
      '#pcmap #mcard{display:none}' +
      '#mrm{display:none;position:absolute;right:12px;bottom:18px;z-index:8;flex-direction:column;gap:10px}body.mapmode #mrm{display:flex}#mrm button,#mrm a{width:52px;height:52px;border-radius:50%;border:1px solid var(--line,#e2e8f0);background:var(--card,#fff);color:var(--ink,#0f172a);box-shadow:0 4px 14px rgba(0,0,0,.25);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;font-size:20px;line-height:1;font-family:inherit;cursor:pointer;text-decoration:none;padding:0}#mrm small{font-size:10px;font-weight:800}#pcmap.hascard #mrm{bottom:176px}' +
      '.mpop{position:relative;width:300px;margin-top:34px;background:var(--card,#fff);color:var(--ink,#0f172a);border:1px solid var(--line,#e2e8f0);border-radius:14px;padding:12px 12px 10px;box-shadow:0 6px 24px rgba(0,0,0,.28);cursor:default}.mpop:before{content:"";position:absolute;left:50%;top:-7px;width:12px;height:12px;margin-left:-6px;background:var(--card,#fff);border-left:1px solid var(--line,#e2e8f0);border-top:1px solid var(--line,#e2e8f0);transform:rotate(45deg)}.mpop b{display:block;font-size:14px;padding-right:22px}.mpop span{display:block;margin:2px 0 6px;font-size:12px;color:var(--sub,#64748b)}.mpop .x{position:absolute;right:6px;top:4px;border:0;background:none;color:var(--sub,#64748b);font-size:16px;padding:6px;cursor:pointer}.mpop .bt{display:flex;gap:6px}.mpop .bt a,.mpop .bt button{flex:1;text-align:center;border:1px solid var(--pri,#4f46e5);color:var(--pri,#4f46e5);background:var(--card,#fff);border-radius:10px;padding:9px 4px;font:800 12px/1.2 inherit;font-family:inherit;text-decoration:none;cursor:pointer}.mpop .bt .p{background:var(--pri,#4f46e5);color:#fff}.mpop .mrow{display:flex;gap:10px;margin-bottom:8px}.mpop .mim{flex:none;width:56px;height:56px;border-radius:10px;object-fit:cover;background:#e2e8f0}.mpop .mtx{min-width:0;flex:1}.mpop .mp{margin:0 0 2px;font-size:12px;font-weight:700}.mpop .md{margin:0;font-size:11px;color:var(--sub,#64748b);line-height:1.45}' +
      '@media(min-width:1024px){#pcmap #mcard{position:absolute;left:12px;bottom:22px;width:370px;max-width:calc(100% - 24px);z-index:7;background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:16px;padding:14px 14px 12px;box-shadow:0 6px 24px rgba(0,0,0,.25)}#mcard b{display:block;font-size:15px;padding-right:24px}#mcard span{display:block;margin:2px 0 6px;font-size:12px;color:var(--sub)}#mcard .x{position:absolute;right:8px;top:6px;border:0;background:none;color:var(--sub);font-size:16px;padding:6px;cursor:pointer}#mcard .bt{display:flex;gap:8px}#mcard .bt a,#mcard .bt button{flex:1;text-align:center;border:1px solid var(--pri);color:var(--pri);background:var(--card);border-radius:10px;padding:10px 6px;font:800 13px/1.2 inherit;font-family:inherit;text-decoration:none;cursor:pointer}#mcard .bt .p{background:var(--pri);color:#fff}}' +
      '#mcard .mrow{display:flex;gap:10px;margin-bottom:10px}#mcard .mim{flex:none;width:64px;height:64px;border-radius:10px;object-fit:cover;background:#e2e8f0}#mcard .mtx{min-width:0;flex:1}#mcard .mp{margin:0 0 2px;font-size:12px;font-weight:700;color:var(--ink)}#mcard .md{margin:0;font-size:12px;color:var(--sub);line-height:1.45}' +
      '.mepin{position:relative;width:18px;height:18px}.mepin i{display:block;width:18px;height:18px;border-radius:50%;background:#2563eb;border:3px solid #fff;box-shadow:0 0 0 6px rgba(37,99,235,.25),0 2px 6px rgba(0,0,0,.35);box-sizing:border-box}.mepin b{position:absolute;left:50%;top:22px;transform:translateX(-50%);padding:1px 6px;border-radius:6px;background:#2563eb;color:#fff;font-size:11px;font-weight:800;white-space:nowrap}' +
      '.place-label{display:block;max-width:140px;padding:2px 7px;margin-top:2px;background:rgba(255,255,255,.95);border:1px solid #c7d2fe;border-radius:6px;color:#1e293b;font-size:11px;font-weight:700;line-height:1.4;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;box-shadow:0 1px 3px rgba(0,0,0,.15);cursor:pointer;font-family:inherit}';
    document.head.appendChild(s);
  }

  function failMsg() {
    if (host.querySelector('.kfail')) return;
    var d = document.createElement('div'); d.className = 'kfail';
    d.style.cssText = 'position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);text-align:center;font-size:14px;font-weight:700;color:#475569;line-height:1.8;z-index:2;padding:0 16px';
    d.innerHTML = '지도를 불러오지 못했어요.<br>잠시 후 다시 시도해 주세요.';
    host.appendChild(d);
  }

  function init() {
    try {
      css();
      var box = document.createElement('div'); box.id = 'kmap';
      host.insertBefore(box, host.firstChild);
      map = new kakao.maps.Map(box, { center: ll(36.2, 127.8), level: 13 });
      map.addControl(new kakao.maps.ZoomControl(), kakao.maps.ControlPosition.RIGHT);
      kakao.maps.event.addListener(map, 'click', hideCard);
      try { clusterer = new kakao.maps.MarkerClusterer({ map: map, averageCenter: true, minLevel: 6 }); } catch (e) { clusterer = null; }
      kakao.maps.event.addListener(map, 'idle', updateLabels);
      host.classList.add('km');
      K.ready = true;
      applyMe(true);
      var f = host.querySelector('.kload'); if (f) f.remove();
      drawPins();
      setTimeout(function () { map.relayout(); if (window.__kready) window.__kready(); }, 100);
      waiters.splice(0).forEach(function (cb) { try { cb(); } catch (e) { } });
    } catch (e) { K.ready = false; host.classList.remove('km'); failMsg(); }
  }

  function ensure(cb) {
    if (K.ready) { if (cb) cb(); return; }
    if (cb) waiters.push(cb);
    if (loading) return;
    loading = true;
    var d = document.createElement('div'); d.className = 'kload';
    d.style.cssText = 'position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);font-size:13px;font-weight:700;color:#64748b;z-index:1';
    d.textContent = '지도 불러오는 중…'; host.appendChild(d);
    var timer = setTimeout(function () { if (!K.ready) { var l = host.querySelector('.kload'); if (l) l.remove(); failMsg(); } }, 7000);
    var s = document.createElement('script');
    s.src = '//dapi.kakao.com/v2/maps/sdk.js?appkey=' + KEY + '&autoload=false&libraries=services,clusterer';
    s.onload = function () { try { kakao.maps.load(function () { clearTimeout(timer); init(); }); } catch (e) { clearTimeout(timer); failMsg(); } };
    s.onerror = function () { clearTimeout(timer); var l = host.querySelector('.kload'); if (l) l.remove(); failMsg(); };
    document.head.appendChild(s);
  }

  /* ───────── 열기/닫기 (모바일 전체화면) ───────── */
  K.open = function (cb) {
    if (isPC()) { ensure(cb); return; }
    if (!mobOpen) {
      mobOpen = true;
      document.body.classList.add('mapmode');
      try { if (!(history.state && history.state.kmap)) history.pushState({ kmap: 1 }, '', location.href); } catch (e) { }
    }
    ensure(function () {
      if (map) map.relayout();
      if (window.__kready) window.__kready();
      if (cb) cb();
    });
  };
  /* 보고 있던 코스(주변 코스·코스 경로·선택 핀)와 응급실/주차장 표시를 모두 지운다. 지도·장소 핀은 그대로 둔다 */
  function leaveReset() {
    if (!K.ready || !map) return;
    try { poiClear(); } catch (e) { }
    clearRoute();                 /* 번호 핀·점선·팝업·선택 표시를 지우고, 코스 화면이었으면 클러스터도 다시 켠다 */
    selId = null; nearSeed = null; nearSpec = null;
    updateLabels();               /* 코스 화면에서 숨겼던 장소 이름 라벨을 다시 */
  }
  K.close = function (fromPop) {
    if (!mobOpen) return;
    mobOpen = false;
    document.body.classList.remove('mapmode'); hideCard();
    leaveReset();   /* [ADD 2026-12-05] 지도를 떠나면(☰ 목록·뒤로가기) 보던 코스 경로·선택·응급실/주차장 표시를 해제 — 다시 지도로 오면 깨끗한 지도 */
    if (!fromPop) { try { if (history.state && history.state.kmap) history.back(); } catch (e) { } }
  };
  /* 지도 위에서 일정표·상세 팝업을 닫을 때도 뒤로가기(popstate)가 오는데, 그때는 지도 기록(kmap)이 남아 있으니 지도를 닫지 않는다 */
  /* 다른 페이지(상세 보기 등)로 나갔다가 뒤로 돌아와도(되돌아가기 캐시) 이전 코스가 남지 않게, 나갈 때 해제한다 */
  window.addEventListener('pagehide', function () { try { leaveReset(); } catch (e) { } });
  window.addEventListener('popstate', function () { if (mobOpen && !(history.state && history.state.kmap)) K.close(true); });

  /* 옛 지도 링크(?id=…&lat=…&lng=… / ?region=…): 전체목록으로 바꾸고 그 자리를 지도에 보여 준다 */
  K.openAt = function (id, la, ln) {
    var t = (window.ITEMS || []).filter(function (x) { return x.id === id; })[0];
    if (t) { la = t.la; ln = t.ln; }
    var tab = document.querySelector('#vc .seg a:nth-child(2)'); if (tab && window.__view === 'c') tab.click();
    K.open(function () {
      if (la && ln) { K.focus(id || '', null, la, ln, null); if (id && !isPC()) showCard(id); }
    });
  };

  /* 코스 카드의 "지도로 보기": 지도를 열고 그 코스의 번호 경로(점선)를 보여 준다 */
  K.openCourse = function (id) {
    var el = document.querySelector('[data-id="' + id + '"].card'), st = [], la = 0, ln = 0;
    if (el) { try { st = JSON.parse(el.getAttribute('data-stops') || '[]'); } catch (e) { st = []; } la = +el.getAttribute('data-lat'); ln = +el.getAttribute('data-lng'); }
    K.open(function () {
      K.focus(id, st, la, ln, null);
      if (!isPC()) showCard(id);
      else if (el) { el.classList.add('msel'); }
    });
  };

  /* 모바일 지도 전체 화면의 리모콘(목록·홈): 지도가 사이트 리모콘(위로·홈)을 덮기 때문에 지도 안에 따로 둔다 */
  (function () {
    if (!host || host.querySelector('#mrm')) return;
    css();
    var r = document.createElement('div'); r.id = 'mrm';
    r.innerHTML = '<button type="button" id="mlist" aria-label="목록으로">☰<small>목록</small></button><a href="/" aria-label="홈">🏠<small>홈</small></a>';
    host.appendChild(r);
    r.querySelector('#mlist').addEventListener('click', function () { K.close(); });
    /* 홈: 지도 기록·팝업 상태와 상관없이 바로 메인으로 이동 */
    r.querySelector('a').addEventListener('click', function (e) { e.preventDefault(); location.assign('/'); });
  })();

  /* ───────── [ADD 2026-12-05] 🚑 응급실 · 🅿️ 주차장 — 카카오맵 사이트로 나가지 않고 이 지도 위에 바로 보여 준다 (PC·넓은 창) ─────────
     - 부르는 곳: festival/emergency-links.js 의 칩 → window.KMAP.poi('응급실' | '주차장')  (켜져 있으면 다시 누를 때 꺼짐)
     - 찾는 방법: 카카오 지도 SDK 장소 검색(services 라이브러리, 이 지도가 이미 불러온 것). 새 키·비용 없음.
         응급실: 키워드 "응급실"·"응급의료센터" → 병원(HP8)만, 동물병원 제외, 가까운 순.  반경: 지역을 고르지 않았으면 10km, 지역을 골랐으면 20km(카카오 최대).
         주차장: 카테고리 PK6, 지도 중심 반경 3km. 지도를 동네 크기(레벨 7 이하)로 확대했을 때만 찾는다.
     - 표시: 번호 마커 + 검색 범위 점선 원 + 왼쪽 아래 목록(거리순) + 마커를 누르면 이름·주소·전화·카카오맵 상세·길찾기.
     - [CHG 2026-12-08] 폰에서도 이 기능을 쓴다(PC와 같게). 폰은 목록 패널이 아래쪽에 깔리고, 전화번호는 눌러 걸 수 있고, "카카오맵에서 더 보기"는 앱으로 열린다. 지도 위 표시가 안 될 때만 emergency-links.js 가 카카오맵 앱으로 넘긴다.
     - 지역을 바꾸면(K.region) 이 표시는 꺼진다. 응답이 늦게 온 옛 검색은 seq 로 버린다. 카카오 SDK(services)가 없으면 false 를 돌려줘 옛 방식(카카오맵 새 탭)으로 넘어간다. */
  var POI_DEF = {
    '응급실': { cls: 'er', icon: '🚑', color: '#dc2626', note: '방문 전 전화로 진료 가능 여부를 꼭 확인하세요. 위급하면 119' },
    '주차장': { cls: 'pk', icon: '🅿️', color: '#2563eb', note: '요금·운영시간은 "카카오맵 상세"에서 확인하세요' }
  };
  var poi = { kind: '', ov: [], items: [], circle: null, pop: null, seq: 0, svc: null, panel: null, init: false, tt: 0 };

  function poiCss() {
    if (document.getElementById('hhpoicss')) return;
    var s = document.createElement('style'); s.id = 'hhpoicss';
    s.textContent = '' +
      '.poipin{display:flex;align-items:center;justify-content:center;min-width:26px;height:26px;padding:0 4px;border-radius:13px;color:#fff;font:800 12px/1 inherit;font-family:inherit;border:2px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,.4);cursor:pointer;box-sizing:border-box}' +
      '.poipin.er{background:#dc2626}.poipin.pk{background:#2563eb}.poipin.on{transform:scale(1.28);outline:2px solid #fde047}' +
      '#hhPoi{position:absolute;left:12px;bottom:22px;width:340px;max-width:calc(100% - 24px);z-index:6;background:var(--card,#fff);color:var(--ink,#0f172a);border:1px solid var(--line,#e2e8f0);border-radius:14px;box-shadow:0 6px 24px rgba(0,0,0,.25);overflow:hidden;font-family:inherit;display:none}' +
      '#hhPoi .ph{display:flex;align-items:center;gap:6px;padding:10px 12px 4px;font-size:14px;font-weight:800}#hhPoi .ph span{flex:1;min-width:0}#hhPoi .ph .x{border:0;background:none;color:var(--sub,#64748b);font-size:16px;padding:4px 6px;cursor:pointer}' +
      '#hhPoi .ps{padding:0 12px 4px;font-size:12px;color:var(--sub,#64748b)}#hhPoi .pn{margin:0 12px 6px;padding:6px 8px;border-radius:8px;background:rgba(220,38,38,.08);font-size:11px;font-weight:700;line-height:1.45}#hhPoi.pk .pn{background:rgba(37,99,235,.08)}' +
      '#hhPoi .pl{max-height:230px;overflow:auto;border-top:1px solid var(--line,#e2e8f0)}' +
      '#hhPoi .pi{display:flex;gap:8px;align-items:flex-start;width:100%;text-align:left;border:0;border-bottom:1px solid var(--line,#e2e8f0);background:none;color:inherit;padding:8px 12px;cursor:pointer;font-family:inherit}#hhPoi .pi:hover,#hhPoi .pi.on{background:rgba(250,204,21,.18)}' +
      '#hhPoi .pi b{flex:none;display:flex;align-items:center;justify-content:center;min-width:22px;height:22px;border-radius:11px;color:#fff;font-size:11px;font-weight:800}#hhPoi.er .pi b{background:#dc2626}#hhPoi.pk .pi b{background:#2563eb}' +
      '#hhPoi .pi strong{display:block;font-size:13px;line-height:1.35}#hhPoi .pi small{display:block;font-size:11px;color:var(--sub,#64748b);line-height:1.4}' +
      '#hhPoi .pf{display:flex;gap:6px;padding:8px 12px}#hhPoi .pf button,#hhPoi .pf a{flex:1;text-align:center;border:1px solid var(--pri,#4f46e5);color:var(--pri,#4f46e5);background:var(--card,#fff);border-radius:10px;padding:8px 4px;font:800 12px/1.2 inherit;font-family:inherit;text-decoration:none;cursor:pointer}' +
      '#hhPoi .pe{padding:10px 12px;font-size:12px;line-height:1.5;color:var(--sub,#64748b)}' +
      '#hhPoiToast{position:absolute;left:50%;top:92px;transform:translateX(-50%);z-index:9;max-width:80%;padding:9px 14px;border-radius:10px;background:rgba(15,23,42,.92);color:#fff;font:700 13px/1.45 inherit;font-family:inherit;text-align:center;pointer-events:none}' +
      '.mpop.poipop{width:280px}.mpop.poipop .md{margin:2px 0 8px;font-size:12px;line-height:1.5}' +
      '@media(max-width:1023px){#hhPoi{left:8px;right:76px;bottom:12px;width:auto;max-width:none}#hhPoi .pl{max-height:120px}}';
    document.head.appendChild(s);
  }
  function poiToast(msg) {
    poiCss();
    var t = host.querySelector('#hhPoiToast');
    if (!t) { t = document.createElement('div'); t.id = 'hhPoiToast'; host.appendChild(t); }
    t.textContent = msg; t.style.display = 'block';
    clearTimeout(poi.tt); poi.tt = setTimeout(function () { t.style.display = 'none'; }, 4000);
  }
  function poiEmit() { try { window.dispatchEvent(new CustomEvent('hhpoi', { detail: { kind: poi.kind } })); } catch (e) { } }
  function poiHidePop() { if (poi.pop) { poi.pop.setMap(null); poi.pop = null; } }
  function poiClearLayer() {
    poiHidePop();
    poi.ov.forEach(function (o) { o.setMap(null); }); poi.ov = [];
    if (poi.circle) { poi.circle.setMap(null); poi.circle = null; }
    poi.items = [];
  }
  function poiClear() {
    poi.seq++;
    poiClearLayer();
    poi.kind = '';
    if (poi.panel) poi.panel.style.display = 'none';
    poiEmit();
  }
  function poiFmtDist(m) { return m >= 1000 ? (m / 1000).toFixed(1) + 'km' : Math.round(m) + 'm'; }
  function poiKakaoUrl(kw) {
    var sel = document.getElementById('pcsel'), rg = '';
    if (sel && sel.value) { var o = sel.options[sel.selectedIndex]; rg = o ? String(o.textContent || '').trim() : ''; }
    var q = encodeURIComponent((rg ? rg + ' ' : '') + kw);
    return isPhoneUA() ? 'https://m.map.kakao.com/scheme/search?q=' + q : 'https://map.kakao.com/?q=' + q;   /* 폰은 카카오맵 앱 */
  }
  function isPhoneUA() {
    var u = navigator.userAgent || '';
    return /Android|iPhone|iPad|iPod/i.test(u) || (/Macintosh/.test(u) && navigator.maxTouchPoints > 1);
  }
  /* 장소 검색 한 묶음(최대 maxPages 쪽, 한 쪽 15곳). job = ['k', 키워드] | ['c', 카테고리코드] */
  function poiFetch(job, opt, maxPages, cb) {
    var out = [], page = 1, S = kakao.maps.services;
    (function next() {
      var o = {}, k; for (k in opt) o[k] = opt[k]; o.page = page;
      function fn(data, status, pg) {
        if (status === S.Status.OK) {
          out = out.concat(data);
          if (pg && pg.hasNextPage && page < maxPages) { page++; next(); return; }
          cb(out, true);
        } else if (status === S.Status.ZERO_RESULT) { cb(out, true); }
        else { cb(out, false); }
      }
      try {
        if (job[0] === 'c') poi.svc.categorySearch(job[1], fn, o); else poi.svc.keywordSearch(job[1], fn, o);
      } catch (e) { cb(out, false); }
    })();
  }
  function poiClean(kw, list) {
    var seen = {}, out = [];
    list.forEach(function (d) {
      if (!d || seen[d.id]) return; seen[d.id] = 1;
      if (kw === '응급실') {
        if (d.category_group_code !== 'HP8') return;                                           /* 병원만 */
        if (/동물|애견|펫|반려|수의/.test(String(d.place_name) + ' ' + String(d.category_name))) return;
      }
      d._la = +d.y; d._ln = +d.x; if (!isFinite(d._la) || !isFinite(d._ln)) return;
      d._m = +d.distance; if (!isFinite(d._m)) d._m = 0;
      out.push(d);
    });
    out.sort(function (a, b) { return a._m - b._m; });
    if (kw === '응급실') {   /* 같은 병원이 "○○병원"과 "○○병원 응급실"로 따로 나오면 응급실 이름 쪽만 남긴다(60m 안) */
      var keep = [];
      out.forEach(function (d) {
        var hit = -1;
        keep.forEach(function (e, i) { if (hit < 0 && hav(d._la, d._ln, e._la, e._ln) < 0.06) hit = i; });
        if (hit < 0) keep.push(d);
        else if (/응급/.test(d.place_name) && !/응급/.test(keep[hit].place_name)) keep[hit] = d;
      });
      out = keep;
    }
    return out.slice(0, kw === '응급실' ? 20 : 25);
  }
  function poiPanel() {
    if (poi.panel) return poi.panel;
    poiCss();
    var p = document.createElement('div'); p.id = 'hhPoi';
    p.addEventListener('click', function (e) {
      var t = e.target.closest ? e.target.closest('button,a') : null; if (!t) return;
      if (t.classList.contains('x')) { poiClear(); return; }
      if (t.getAttribute('data-a') === 're') { if (poi.kind) poiRun(poi.kind); return; }
      if (t.classList.contains('pi')) poiSelect(+t.getAttribute('data-i'), true);
    });
    host.appendChild(p); poi.panel = p; return p;
  }
  function poiPanelRender(kw, st, rad) {
    var d = POI_DEF[kw], p = poiPanel(), its = poi.items, h = '';
    p.className = d.cls; p.style.display = 'block';
    h += '<div class="ph"><span>' + d.icon + ' ' + kw + (its.length ? ' ' + its.length + '곳' : '') + '</span><button type="button" class="x" aria-label="닫기">✕</button></div>';
    if (st === 'load') {
      h += '<p class="pe">찾는 중…</p>';
    } else if (st === 'err') {
      h += '<p class="pe">장소 정보를 불러오지 못했어요. 잠시 뒤 다시 눌러 보시거나, 아래에서 카카오맵으로 찾아 보세요.</p>';
    } else if (!its.length) {
      h += '<p class="pe">지도 중심 반경 ' + (rad / 1000) + 'km 안에서 찾지 못했어요. 지도를 옮긴 뒤 "이 위치에서 다시 검색"을 눌러 보세요.</p>';
    } else {
      h += '<div class="ps">지도 중심 반경 ' + (rad / 1000) + 'km · 가까운 순</div><div class="pn">' + esc(d.note) + '</div><div class="pl">';
      its.forEach(function (it, i) {
        h += '<button type="button" class="pi" data-i="' + i + '"><b>' + (i + 1) + '</b><span><strong>' + esc(it.place_name) + '</strong><small>' + poiFmtDist(it._m) + ' · ' + esc(it.road_address_name || it.address_name || '') + '</small></span></button>';
      });
      h += '</div>';
    }
    h += '<div class="pf"><button type="button" data-a="re">이 위치에서 다시 검색</button><a href="' + esc(poiKakaoUrl(kw)) + '" target="_blank" rel="noopener">카카오맵에서 더 보기</a></div>';
    p.innerHTML = h;
  }
  function poiSelect(i, pan) {
    var it = poi.items[i], d = POI_DEF[poi.kind]; if (!it || !d) return;
    poiHidePop();
    poi.ov.forEach(function (o) { if (o._el) o._el.classList.toggle('on', o._i === i); });
    var rows = poi.panel ? poi.panel.querySelectorAll('.pi') : [];
    [].forEach.call(rows, function (r) { r.classList.toggle('on', +r.getAttribute('data-i') === i); });
    if (rows[i] && rows[i].scrollIntoView) { try { rows[i].scrollIntoView({ block: 'nearest' }); } catch (e) { } }
    var pos = ll(it._la, it._ln);
    var cat = String(it.category_name || '').split(' > ').pop();
    var nm = String(it.place_name).replace(/,/g, ' ');
    var detail = String(it.place_url || '').replace(/^http:/, 'https:');
    var w = document.createElement('div'); w.className = 'mpop poipop';
    w.innerHTML = '<button type="button" class="x" aria-label="닫기">✕</button><b>' + esc(it.place_name) + '</b><span>' + d.icon + ' ' + poiFmtDist(it._m) + (cat ? ' · ' + esc(cat) : '') + '</span>' +
      '<p class="md">' + esc(it.road_address_name || it.address_name || '') + (it.phone ? '<br>☎ ' + (/^[0-9+\-() ]{5,}$/.test(it.phone) ? '<a href="tel:' + esc(String(it.phone).replace(/[^0-9+]/g, '')) + '" style="color:inherit;font-weight:800;text-decoration:underline">' + esc(it.phone) + '</a>' : esc(it.phone)) : '') + '</p>' +
      '<div class="bt">' + (detail ? '<a href="' + esc(detail) + '" target="_blank" rel="noopener">카카오맵 상세</a>' : '') +
      '<a class="p" href="https://map.kakao.com/link/to/' + encodeURIComponent(nm) + ',' + it._la + ',' + it._ln + '" target="_blank" rel="noopener">길찾기</a></div>';
    w.querySelector('.x').addEventListener('click', function (e) { e.stopPropagation(); poiHidePop(); });
    poi.pop = new kakao.maps.CustomOverlay({ position: pos, content: w, xAnchor: 0.5, yAnchor: 0, zIndex: 40, clickable: true });
    poi.pop.setMap(map);
    if (pan) map.panTo(pos);
  }
  function poiRun(kw) {
    var d = POI_DEF[kw]; if (!d || !map) return;
    var sel = document.getElementById('pcsel'), hasRg = !!(sel && sel.value);
    /* 너무 넓게 보고 있으면 찾지 않고 안내만 한다(켜져 있던 표시는 그대로 둔다) */
    if (kw === '응급실' && !hasRg && map.getLevel() >= 10) { poiToast('전국 화면이에요. 지역을 고르거나 지도를 확대한 뒤 눌러 주세요'); return; }
    if (kw === '주차장' && map.getLevel() > 7) { poiToast('주차장은 가까운 곳만 보여 줘요. 지도를 동네 크기로 확대한 뒤 눌러 주세요'); return; }
    if (!poi.init) { poi.init = true; poi.svc = new kakao.maps.services.Places(); kakao.maps.event.addListener(map, 'click', poiHidePop); }
    var seq = ++poi.seq;
    poiClearLayer();
    poi.kind = kw; poiEmit();
    if (!isPC()) hideCard();   /* 폰: 아래 장소 카드와 응급실·주차장 목록이 겹치지 않게 카드를 닫는다 */
    var rad = kw === '응급실' ? (hasRg ? 20000 : 10000) : 3000;
    var c = map.getCenter();
    poiPanelRender(kw, 'load', rad);
    var opt = { location: c, radius: rad, sort: kakao.maps.services.SortBy.DISTANCE, size: 15 };
    var jobs = kw === '응급실' ? [['k', '응급실'], ['k', '응급의료센터']] : [['c', 'PK6']];
    var all = [], left = jobs.length, bad = 0;
    jobs.forEach(function (j) {
      poiFetch(j, opt, 2, function (list, ok) {
        if (!ok) bad++;
        all = all.concat(list);
        if (--left > 0 || seq !== poi.seq) return;   /* 마지막 묶음이 끝났을 때만, 그리고 그 사이 다른 검색·닫기가 없었을 때만 */
        var its = poiClean(kw, all);
        poi.items = its;
        if (!its.length && bad) { poiPanelRender(kw, 'err', rad); return; }
        poi.circle = new kakao.maps.Circle({ center: c, radius: rad, strokeWeight: 2, strokeColor: d.color, strokeOpacity: 0.55, strokeStyle: 'dash', fillColor: d.color, fillOpacity: 0.05 });
        poi.circle.setMap(map);
        its.forEach(function (it, i) {
          var el = document.createElement('button'); el.type = 'button'; el.className = 'poipin ' + d.cls; el.textContent = String(i + 1); el.title = it.place_name;
          var o = new kakao.maps.CustomOverlay({ position: ll(it._la, it._ln), content: el, xAnchor: 0.5, yAnchor: 0.5, zIndex: 25, clickable: true });
          o._el = el; o._i = i;
          el.addEventListener('click', function (e) { e.stopPropagation(); poiSelect(i, false); });
          o.setMap(map); poi.ov.push(o);
        });
        poiPanelRender(kw, 'ok', rad);
        if (its.length === 1) { map.setLevel(4); map.setCenter(ll(its[0]._la, its[0]._ln)); }
        else if (its.length > 1) {
          var b = new kakao.maps.LatLngBounds(); its.forEach(function (it) { b.extend(ll(it._la, it._ln)); });
          map.setBounds(b, 100, 70, (host.clientWidth >= 1024 ? 70 : 230), (host.clientWidth >= 1024 ? 380 : 70));   /* 위·오른쪽·아래·왼쪽 여백(PC는 왼쪽 아래, 폰은 아래쪽 목록 패널을 피한다) */
        }
      });
    });
  }
  K.poi = function (kw) {
    if (!POI_DEF[kw] || !K.ready || !map || !window.kakao || !kakao.maps.services) return false;
    if (poi.kind === kw) { poiClear(); return true; }
    poiRun(kw);
    return true;
  };

  window.KMAP = K;
  if (isPC()) ensure();
  window.addEventListener('resize', function () {
    if (K.ready && map) map.relayout();
    else if (isPC() && !loading) ensure();   /* 좁은 창에서 열었다가 창을 넓히면(최대화) 그때 지도를 불러온다 */
  });
})();
