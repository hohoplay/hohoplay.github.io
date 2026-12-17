/* 운영 달력 — 아이랑 나들이 장소 상세페이지(festival/detail/kids-*.html, 지도 팝업 포함)의 "📅 운영 달력"을 그린다. (2026-12-17)
   - 마크업은 scripts/generate_kids_detail_pages.py 의 build_hours_block 이 만든다(#wk-cal, data-wk = 요일별 운영시간·휴관 규칙).
   - 오늘(한국 시간)이 든 주(월~일)부터 7일씩 보여 주고, ▶ 로 최대 3주 뒤까지 넘겨 볼 수 있다. 서버·저장 없이 이 페이지 안에서만 계산한다.
   - 정기 휴무 기준이다(임시휴무는 알 수 없다). 공휴일 표는 2028년까지 들어 있고 그 뒤 날짜는 공휴일 표시 없이 요일 규칙만 적용한다.
   - 스크립트가 안 돌아도 서버가 만들어 둔 "규칙 요약"과 요일별 표가 그대로 보인다. */
(function () {
  'use strict';
  // 공휴일(대체공휴일 포함). 태그: ''=일반, S0=설날 당일, S=설 연휴·대체, C0=추석 당일, C=추석 연휴·대체
  // 출처: 우주항공청 2027년 월력요항(2026-06-29 발표), 2028년은 현행 「관공서의 공휴일에 관한 규정」 기준 계산(정식 월력요항 발표 전).
  var HOL = {
    '2026-12-25': '',
    '2027-01-01': '', '2027-02-06': 'S', '2027-02-07': 'S0', '2027-02-08': 'S', '2027-02-09': 'S',
    '2027-03-01': '', '2027-05-01': '', '2027-05-03': '', '2027-05-05': '', '2027-05-13': '', '2027-06-06': '',
    '2027-07-17': '', '2027-07-19': '', '2027-08-15': '', '2027-08-16': '',
    '2027-09-14': 'C', '2027-09-15': 'C0', '2027-09-16': 'C',
    '2027-10-03': '', '2027-10-04': '', '2027-10-09': '', '2027-10-11': '', '2027-12-25': '', '2027-12-27': '',
    '2028-01-01': '', '2028-01-26': 'S', '2028-01-27': 'S0', '2028-01-28': 'S',
    '2028-03-01': '', '2028-04-12': '', '2028-05-01': '', '2028-05-02': '', '2028-05-05': '', '2028-06-06': '',
    '2028-07-17': '', '2028-08-15': '',
    '2028-10-02': 'C', '2028-10-03': 'C0', '2028-10-04': 'C', '2028-10-05': 'C',
    '2028-10-09': '', '2028-12-25': ''
  };
  var WDN = ['월', '화', '수', '목', '금', '토', '일'];
  function p2(n) { return (n < 10 ? '0' : '') + n; }
  function key(t) { var d = new Date(t); return d.getUTCFullYear() + '-' + p2(d.getUTCMonth() + 1) + '-' + p2(d.getUTCDate()); }
  function wdOf(t) { return (new Date(t).getUTCDay() + 6) % 7; }
  var DAY = 86400000;
  function isHol(t) { return Object.prototype.hasOwnProperty.call(HOL, key(t)); }
  function tagOf(t) { var k = key(t); return Object.prototype.hasOwnProperty.call(HOL, k) ? HOL[k] : null; }

  function weekly(E, month) {
    if (E.ss && E.ss.length) {
      for (var i = 0; i < E.ss.length; i++) if (E.ss[i].m.indexOf(month) >= 0) return E.ss[i].w;
      return null; // 이 달 운영시간 정보 없음
    }
    return E.w;
  }
  function firstOpen(w) { for (var i = 0; i < w.length; i++) if (w[i]) return w[i]; return ''; }

  // 하루의 상태: {c:1 휴무, r:이유} / {o:'09:00-18:00'} / {u:1 정보 없음}
  function status(E, t) {
    var dt = new Date(t), m = dt.getUTCMonth() + 1, d = dt.getUTCDate();
    var md = p2(m) + '-' + p2(d), wd = wdOf(t), nth = Math.ceil(d / 7);
    var tag = tagOf(t);
    if (E.d && E.d.indexOf(md) >= 0) return { c: 1, r: m + '월 ' + d + '일 휴관' };
    var nextTag = tagOf(t + DAY);
    if (E.sc) {
      var big = (tag === 'S0' || tag === 'C0');
      if ((E.sc === 'day' && big) || (E.sc === 'all' && tag && /^[SC]/.test(tag)) ||
          (E.sc === 'eve' && (big || nextTag === 'S0' || nextTag === 'C0'))) return { c: 1, r: '설·추석 연휴 휴관' };
    }
    var w = weekly(E, m);
    if (!w) return { u: 1 };
    if (E.nth) for (var i = 0; i < E.nth.length; i++) if (E.nth[i].wd === wd && E.nth[i].n === nth) return { c: 1, r: '매월 ' + nth + '째 주 ' + WDN[wd] + '요일 휴관' };
    if (E.only) for (var j = 0; j < E.only.length; j++) if (E.only[j].wd === wd && E.only[j].n.indexOf(nth) < 0) return { c: 1, r: WDN[wd] + '요일은 ' + E.only[j].n.join('·') + '째 주만 운영' };
    var base = w[wd];
    if (tag !== null) { // 공휴일
      if (E.hc && !(E.ex && E.ex.indexOf(md) >= 0)) return { c: 1, r: '공휴일 휴관' };
      if (base === '') {
        if (E.ho || E.nx === 'next') return { o: E.hh || firstOpen(w) };
        return { c: 1, r: '매주 ' + WDN[wd] + '요일 휴무' };
      }
      return { o: E.hh || base };
    }
    if (base === '') return { c: 1, r: '매주 ' + WDN[wd] + '요일 휴무' };
    if (E.nx === 'after') {
      if (isHol(t - DAY)) return { c: 1, r: '공휴일 다음날 휴관' };
    } else if (E.nx === 'next' || E.nx === 'both') {
      var k = 1;
      while (isHol(t - k * DAY)) k++;
      for (var q = 1; q < k; q++) {
        var x = t - q * DAY, wx = weekly(E, new Date(x).getUTCMonth() + 1);
        if (wx && wx[wdOf(x)] === '' && !E.ho) return { c: 1, r: '휴관일이 공휴일이라 다음 평일 휴관' };
      }
    }
    return { o: base };
  }

  function kstNow() {
    var f = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
    var o = {}, ps = f.formatToParts(new Date());
    for (var i = 0; i < ps.length; i++) o[ps[i].type] = ps[i].value;
    return { t: Date.UTC(+o.year, +o.month - 1, +o.day), min: (+o.hour) * 60 + (+o.minute) };
  }
  function mins(s) { var a = s.split(':'); return (+a[0]) * 60 + (+a[1]); }
  function span(s) { var a = s.split('-'); return [a[0], a[1]]; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function md(t) { var d = new Date(t); return (d.getUTCMonth() + 1) + '/' + d.getUTCDate(); }

  window.HoHoHours = { status: status, key: key, HOL: HOL };

  function init() {
    try {
      var box = document.getElementById('wk-cal');
      if (!box || box.getAttribute('data-ready')) return;
      var E = JSON.parse(box.getAttribute('data-wk') || '{}');
      if (!E.w) return;
      box.setAttribute('data-ready', '1');
      var grid = box.querySelector('.wk-grid'), todayEl = box.querySelector('.wk-today'), label = box.querySelector('.wk-range');
      var prev = box.querySelector('.wk-prev'), next = box.querySelector('.wk-next');
      var now = kstNow(), todayT = now.t, off = 0, MAXW = 3;
      var monday = todayT - wdOf(todayT) * DAY;

      function renderToday() {
        var s = status(E, todayT), html;
        if (s.u) { html = '<b>오늘</b> 이 시기 운영시간 정보가 없어요. 방문 전 확인해 주세요.'; }
        else if (s.c) {
          var nx = null;
          for (var i = 1; i <= 28; i++) { var ss = status(E, todayT + i * DAY); if (ss.o) { nx = { t: todayT + i * DAY, h: ss.o }; break; } }
          html = '🔴 <b>오늘은 쉬어요</b> (' + esc(s.r) + ')' + (nx ? ' · 다음 운영일 <b>' + md(nx.t) + '(' + WDN[wdOf(nx.t)] + ')</b> ' + esc(span(nx.h)[0] + '~' + span(nx.h)[1]) : '');
        } else {
          var sp = span(s.o), a = mins(sp[0]), b = mins(sp[1]);
          if (now.min < a) html = '🕘 <b>오늘 운영</b> · ' + sp[0] + '에 열어요 (' + sp[0] + '~' + sp[1] + ')';
          else if (now.min >= b) html = '⚪ <b>오늘 운영은 끝났어요</b> (' + sp[0] + '~' + sp[1] + ')';
          else html = '🟢 <b>지금 운영 중</b> · ' + sp[0] + '~' + sp[1];
        }
        todayEl.innerHTML = html;
      }
      function render() {
        var start = monday + off * 7 * DAY, h = '';
        for (var i = 0; i < 7; i++) {
          var t = start + i * DAY, s = status(E, t), dt = new Date(t), hol = isHol(t);
          var cls = 'wk-c' + (s.u ? ' u' : s.c ? ' c' : ' o') + (t === todayT ? ' today' : '') + (t < todayT ? ' past' : '') + (i === 5 ? ' sat' : i === 6 ? ' sun' : '');
          var mo = (i === 0 || dt.getUTCDate() === 1) ? (dt.getUTCMonth() + 1) + '월' : '';
          var st, tm = '';
          if (s.u) { st = '확인'; }
          else if (s.c) { st = '휴무'; }
          else { var sp = span(s.o); st = '운영'; tm = '<span class="tm">' + sp[0] + '<br>' + sp[1] + '</span>'; }
          var title = md(t) + '(' + WDN[i] + ') ' + (s.u ? '운영시간 정보 없음' : s.c ? '휴무 · ' + s.r : '운영 ' + span(s.o).join('~')) + (hol ? ' · 공휴일' : '');
          h += '<div class="' + cls + '" title="' + esc(title) + '"><span class="mo">' + (mo || '&nbsp;') + '</span><span class="dw">' + WDN[i] + '</span><span class="dn">' + dt.getUTCDate() + '</span>' +
            '<span class="hl">' + (hol ? '공휴일' : '&nbsp;') + '</span><span class="st">' + st + '</span>' + tm + '</div>';
        }
        grid.innerHTML = h;
        label.textContent = md(start) + '(월) ~ ' + md(start + 6 * DAY) + '(일)' + (off === 0 ? ' · 이번 주' : off === 1 ? ' · 다음 주' : '');
        prev.disabled = off <= 0; next.disabled = off >= MAXW;
      }
      prev.addEventListener('click', function () { if (off > 0) { off--; render(); } });
      next.addEventListener('click', function () { if (off < MAXW) { off++; render(); } });
      renderToday(); render();
    } catch (e) { /* 실패해도 페이지는 그대로(규칙 요약·요일별 표가 남는다) */ }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
