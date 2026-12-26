/* HOHO PLAY 심리테스트 엔진 (v20261226d)
 * 페이지 종류는 PSY_CFG.mode 로 구분합니다.
 *   hub  : /psy/ 목록 페이지 — 카드는 정적 링크(<a>)이고, 여기서는 "해 봤어요" 표시·랜덤 시작·초기화만 해요.
 *   test : /psy/q01/ ~ q20/ (한 문제 테스트), /psy/m01/ ~ m20/ (여러 문항 테스트) — 해당 테스트를 CSV에서 읽어 바로 시작해요.
 *
 * 데이터는 같은 폴더의 CSV 3개입니다. (엑셀·메모장에서 바로 고칠 수 있어요)
 *  psy-tests.csv        한 문제 테스트  열: id, title, question, o1,t1,d1, o2,t2,d2, o3,t3,d3, o4,t4,d4  (o 보기, t 유형 이름, d 풀이)
 *  psy-multi.csv        여러 문항 테스트 열: tid, title, intro, no, question, a, b, c   (tid 가 같은 줄들이 한 테스트, a·b·c 는 A·B·C 유형)
 *  psy-multi-result.csv 여러 문항 결과   열: tid, type(A·B·C), name, desc
 * 줄을 고치거나 추가한 뒤 scripts/build_psy_pages.py 를 한 번 돌리면 페이지와 목록이 다시 만들어져요.
 * 결과 계산: A·B·C 중 가장 많이 고른 유형, 같으면 나중에 고른 쪽 유형. 푼 표시는 이 브라우저(localStorage)에만 저장돼요.
 */
(function () {
  'use strict';
  var LS_KEY = 'hpp-done-v2';
  var DOT = ['#6366f1', '#ec4899', '#f59e0b', '#10b981', '#0ea5e9', '#a855f7', '#f97316', '#14b8a6', '#ef4444', '#84cc16'];
  var KEYS = ['A', 'B', 'C'];
  var CFG = window.PSY_CFG || {};
  var BASE = CFG.base || '/psy/';
  var MODE = CFG.mode || 'hub';
  var done = {}, cur = null, shown = [], picked = -1;
  var mcur = null, mIdx = 0, mAns = [], mShown = [], mLock = false;

  function $(id) { return document.getElementById(id); }
  function esc(s) { var d = document.createElement('div'); d.textContent = s; return d.innerHTML; }
  function setText(id, t) { var el = $(id); if (el) el.textContent = t; }
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function allIds() {
    var a = [], i;
    for (i = 1; i <= (CFG.nq || 20); i++) a.push('q' + pad(i));
    for (i = 1; i <= (CFG.nm || 20); i++) a.push('m' + pad(i));
    return a;
  }
  function loadDone() { try { done = JSON.parse(localStorage.getItem(LS_KEY) || '{}') || {}; } catch (e) { done = {}; } }
  function saveDone() { try { localStorage.setItem(LS_KEY, JSON.stringify(done)); } catch (e) {} }
  function shuffle(a) {
    a = a.slice();
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }
  function pickNextId(excludeId) {
    var ids = allIds();
    var rest = ids.filter(function (x) { return !done[x] && x !== excludeId; });
    if (!rest.length) rest = ids.filter(function (x) { return x !== excludeId; });
    return rest[Math.floor(Math.random() * rest.length)];
  }
  function go(id) { location.href = BASE + id + '/'; }
  function doneCount() { return allIds().filter(function (x) { return done[x]; }).length; }
  function leftText() {
    var left = allIds().length - doneCount();
    return left > 0 ? '아직 안 해 본 테스트가 ' + left + '개 남았어요' : '모든 테스트를 해 봤어요! 다시 해 봐도 좋아요';
  }

  /* ───── CSV ───── */
  function parseCSV(text) {
    if (text.charCodeAt(0) === 0xFEFF) text = text.slice(1);
    var rows = [], row = [], f = '', q = false, i, c;
    for (i = 0; i < text.length; i++) {
      c = text[i];
      if (q) {
        if (c === '"') { if (text[i + 1] === '"') { f += '"'; i++; } else q = false; }
        else f += c;
      } else if (c === '"') q = true;
      else if (c === ',') { row.push(f); f = ''; }
      else if (c === '\n' || c === '\r') {
        if (c === '\r' && text[i + 1] === '\n') i++;
        row.push(f); f = '';
        if (row.length > 1 || row[0] !== '') rows.push(row);
        row = [];
      } else f += c;
    }
    if (f !== '' || row.length) { row.push(f); rows.push(row); }
    return rows;
  }
  function toObjs(rows) {
    var head = rows[0].map(function (h) { return h.trim(); }), out = [];
    for (var r = 1; r < rows.length; r++) {
      var o = {}; head.forEach(function (h, k) { o[h] = (rows[r][k] || '').trim(); });
      out.push(o);
    }
    return out;
  }
  function toTests(rows) {
    var out = [];
    toObjs(rows).forEach(function (o) {
      if (!o.title || !o.question) return;
      var opts = [];
      for (var n = 1; n <= 4; n++) if (o['o' + n]) opts.push({ text: o['o' + n], type: o['t' + n] || '', desc: o['d' + n] || '' });
      if (opts.length >= 2) out.push({ title: o.title, question: o.question, opts: opts });
    });
    return out;
  }
  function toMultis(qRows, rRows) {
    var map = {}, order = [];
    toObjs(qRows).forEach(function (o) {
      if (!o.tid || !o.question) return;
      if (!map[o.tid]) { map[o.tid] = { title: o.title, intro: o.intro, qs: [], types: {} }; order.push(o.tid); }
      var opts = [];
      KEYS.forEach(function (k) { var v = o[k.toLowerCase()]; if (v) opts.push({ text: v, type: k }); });
      if (opts.length >= 2) map[o.tid].qs.push({ no: Number(o.no) || 0, q: o.question, opts: opts });
    });
    toObjs(rRows).forEach(function (o) {
      if (map[o.tid] && o.type) map[o.tid].types[o.type.toUpperCase()] = { name: o.name, desc: o.desc };
    });
    return order.map(function (id) { var t = map[id]; t.qs.sort(function (a, b) { return a.no - b.no; }); return t; })
      .filter(function (t) { return t.qs.length >= 2 && Object.keys(t.types).length >= 2; });
  }
  function get(name) {
    return fetch(BASE + name + '?v=20261226d', { cache: 'no-cache' })
      .then(function (r) { if (!r.ok) throw new Error('http ' + r.status); return r.text(); });
  }

  /* ───── 화면 전환 ───── */
  function show(which) {
    ['p-load', 'p-play', 'p-end', 'p-mplay', 'p-mend'].forEach(function (id) { var el = $(id); if (el) el.classList.toggle('hidden', id !== which); });
  }
  function scrollToStage() {
    var st = document.querySelector('.quiz-stage');
    if (!st) return;
    var r = st.getBoundingClientRect();
    if (r.top < 0 || r.top > window.innerHeight * 0.6) window.scrollTo({ top: window.scrollY + r.top - 80, behavior: 'smooth' });
  }

  /* ───── 한 문제 테스트 ───── */
  function startTest(t) {
    cur = t; shown = shuffle(cur.opts); picked = -1;
    setText('p-q', cur.question);
    var wrap = $('p-options'), marks = ['①', '②', '③', '④'];
    wrap.innerHTML = '';
    shown.forEach(function (o, i) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'quiz-option';
      b.textContent = marks[i] + ' ' + o.text;
      b.onclick = function () { choose(i); };
      wrap.appendChild(b);
    });
    show('p-play');
  }
  function card(o, mark, mine) {
    return '<div class="psy-res' + (mine ? ' mine' : '') + '">'
      + '<div class="psy-res-h"><span class="psy-res-badge">' + (mine ? '내가 고른 선택' : '다른 선택') + '</span><b>' + mark + ' ' + esc(o.type) + '</b></div>'
      + '<p class="psy-res-o">“' + esc(o.text) + '”</p>'
      + '<p class="psy-res-d">' + esc(o.desc) + '</p></div>';
  }
  function choose(i) {
    if (picked >= 0) return;
    picked = i; done[CFG.id] = 1; saveDone();
    var marks = ['①', '②', '③', '④'];
    setText('p-end-q', cur.question);
    var h = card(shown[i], marks[i], true), others = '';
    shown.forEach(function (o, k) { if (k !== i) others += card(o, marks[k], false); });
    $('p-result').innerHTML = h + '<p class="psy-more-h">다른 선택은 이런 뜻이에요</p>' + others;
    setText('p-end-left', leftText());
    show('p-end'); scrollToStage();
  }

  /* ───── 여러 문항 테스트 ───── */
  function startMulti(t) {
    mcur = t; mIdx = 0; mAns = []; mLock = false;
    renderMQ(); show('p-mplay');
  }
  function renderMQ() {
    var q = mcur.qs[mIdx], total = mcur.qs.length;
    mLock = false; mShown = shuffle(q.opts);
    setText('p-mprog', '문항 ' + (mIdx + 1) + ' / ' + total);
    var bar = $('p-mbar'); if (bar) bar.style.width = (mIdx / total * 100) + '%';
    setText('p-mq', q.q);
    var wrap = $('p-moptions'), marks = ['①', '②', '③'];
    wrap.innerHTML = '';
    mShown.forEach(function (o, i) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'quiz-option';
      b.textContent = marks[i] + ' ' + o.text;
      b.onclick = function () { mChoose(i); };
      wrap.appendChild(b);
    });
    var pv = $('p-mprev'); if (pv) pv.style.visibility = mIdx > 0 ? 'visible' : 'hidden';
  }
  function mChoose(i) {
    if (mLock) return;
    mLock = true; mAns[mIdx] = mShown[i].type;
    var btns = $('p-moptions').querySelectorAll('.quiz-option');
    btns.forEach(function (b, k) { b.disabled = true; if (k === i) b.classList.add('picked'); });
    setTimeout(function () { mIdx++; if (mIdx < mcur.qs.length) renderMQ(); else showMResult(); }, 220);
  }
  function mPrev() { if (mIdx <= 0) return; mIdx--; mAns.length = mIdx; renderMQ(); }
  function tally() {
    var cnt = {}, last = {};
    mAns.forEach(function (k, i) { cnt[k] = (cnt[k] || 0) + 1; last[k] = i; });
    var order = Object.keys(mcur.types).sort(function (a, b) {
      var d = (cnt[b] || 0) - (cnt[a] || 0); if (d) return d;
      return (last[b] === undefined ? -1 : last[b]) - (last[a] === undefined ? -1 : last[a]);   // 같으면 나중에 고른 쪽
    });
    return { cnt: cnt, order: order };
  }
  function showMResult() {
    done[CFG.id] = 1; saveDone();
    var r = tally(), total = mAns.length, top = r.order[0];
    var h = '<div class="psy-res mine"><div class="psy-res-h"><span class="psy-res-badge">나의 결과</span><b>' + esc(mcur.types[top].name) + '</b></div>'
      + '<p class="psy-res-d">' + esc(mcur.types[top].desc) + '</p></div><div class="psy-dist" aria-label="내 선택 분포">';
    r.order.forEach(function (k, i) {
      var n = r.cnt[k] || 0, pct = Math.round(n / total * 100);
      h += '<div class="psy-dist-row"><span class="psy-dist-n">' + esc(mcur.types[k].name) + '</span><span class="psy-dist-bar"><i style="width:' + pct + '%;background:' + DOT[i % DOT.length] + '"></i></span><span class="psy-dist-v">' + n + '/' + total + '</span></div>';
    });
    h += '</div>';
    if (r.order.length > 1) {
      h += '<p class="psy-more-h">다른 유형은 이런 모습이에요</p>';
      r.order.slice(1).forEach(function (k) {
        h += '<div class="psy-res"><div class="psy-res-h"><span class="psy-res-badge">다른 유형</span><b>' + esc(mcur.types[k].name) + '</b></div><p class="psy-res-d">' + esc(mcur.types[k].desc) + '</p></div>';
      });
    }
    $('p-mresult').innerHTML = h;
    setText('p-mend-left', leftText());
    show('p-mend'); scrollToStage();
  }

  /* ───── 공개 함수 ───── */
  window.psyNext = function () { go(pickNextId(CFG.id)); };
  window.psyRandomStart = function () { go(pickNextId('')); };
  window.psyBackToList = function () { location.href = BASE + (CFG.id && CFG.id.charAt(0) === 'm' ? '#multi' : ''); };
  /* 허브 탭: 1 = 한 문제 테스트, 2 = 여러 문항 테스트 (두 목록 모두 HTML 에 들어 있고 하나만 보임) */
  window.psyTab = function (n, keep) {
    for (var k = 1; k <= 2; k++) {
      var pn = $('p-panel' + k), tb = $('p-tab' + k);
      if (pn) pn.classList.toggle('hidden', k !== n);
      if (tb) { tb.classList.toggle('on', k === n); tb.setAttribute('aria-selected', k === n ? 'true' : 'false'); }
    }
    if (!keep && window.history && history.replaceState) { try { history.replaceState(null, '', location.pathname + location.search + (n === 2 ? '#multi' : '')); } catch (e) {} }
  };
  window.psyPrev = mPrev;
  window.psyRestart = function () { if (mcur) startMulti(mcur); else if (cur) startTest(cur); scrollToStage(); };
  window.psyResetDone = function () { done = {}; saveDone(); markHub(); };

  document.addEventListener('keydown', function (e) {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    var t = document.activeElement && document.activeElement.tagName;
    if (t === 'INPUT' || t === 'TEXTAREA' || t === 'SELECT') return;
    var p1 = $('p-play'), p2 = $('p-mplay');
    if (p1 && !p1.classList.contains('hidden')) {
      if (e.key >= '1' && e.key <= '4' && picked < 0 && shown[Number(e.key) - 1]) choose(Number(e.key) - 1);
    } else if (p2 && !p2.classList.contains('hidden')) {
      if (e.key >= '1' && e.key <= '3' && !mLock && mShown[Number(e.key) - 1]) mChoose(Number(e.key) - 1);
    }
  });

  /* ───── 허브: 정적 링크 위에 "완료" 표시 ───── */
  function markHub() {
    var cards = document.querySelectorAll('a.psy-card[data-id]'), n = 0;
    for (var i = 0; i < cards.length; i++) {
      var id = cards[i].getAttribute('data-id'), ok = !!done[id], chk = cards[i].querySelector('.psy-chk');
      cards[i].classList.toggle('done', ok);
      if (chk) chk.textContent = ok ? '완료' : '';
      if (ok) n++;
    }
    var s = $('p-sum');
    if (s) s.textContent = '전체 ' + cards.length + '개 중 ' + n + '개를 해 봤어요';
  }

  /* ───── 시작 ───── */
  function init() {
    loadDone();
    if (MODE === 'hub') { markHub(); if ($('p-tab1')) psyTab(location.hash === '#multi' ? 2 : 1, true); return; }
    var id = CFG.id || '', idx = Number(id.slice(1)) - 1;
    var single = id.charAt(0) === 'q';
    var files = single ? ['psy-tests.csv'] : ['psy-multi.csv', 'psy-multi-result.csv'];
    Promise.all(files.map(get)).then(function (v) {
      if (single) {
        var t = toTests(parseCSV(v[0]))[idx];
        if (!t) throw new Error('no test');
        startTest(t);
      } else {
        var m = toMultis(parseCSV(v[0]), parseCSV(v[1]))[idx];
        if (!m) throw new Error('no test');
        startMulti(m);
      }
    }).catch(function () {
      var l = $('p-load');
      if (l) l.innerHTML += '<p style="color:#fca5a5;font-size:13px;margin-top:10px">테스트를 불러오지 못했어요. 잠시 후 새로고침해 주세요.</p>';
    });
  }
  init();
})();
