/* HOHO PLAY 심리테스트 엔진 (v20261226c)
 * 데이터는 같은 폴더의 CSV 파일 3개입니다. (엑셀·메모장에서 바로 고칠 수 있어요)
 *
 * 1) psy-tests.csv — 질문 1개 + 보기 4개 테스트 (보기마다 풀이가 나옴)
 *    열: id, title, question, o1,t1,d1, o2,t2,d2, o3,t3,d3, o4,t4,d4
 *    (o = 보기 문장, t = 유형 이름, d = 풀이)
 * 2) psy-multi.csv — 여러 문항(5~10개) 테스트. 문항마다 보기 3개, 끝까지 풀면 결과가 나옴
 *    열: tid, title, intro, no, question, a, b, c   (tid 가 같은 줄들이 한 테스트, a·b·c 는 각각 A·B·C 유형)
 * 3) psy-multi-result.csv — 여러 문항 테스트의 결과 3가지
 *    열: tid, type(A·B·C), name, desc
 *
 * 테스트를 늘리려면 CSV에 줄만 추가하면 됩니다. 이 파일은 고칠 필요가 없어요.
 * 결과 계산: A·B·C 중 가장 많이 고른 유형. 같으면 나중에 고른 쪽 유형을 보여 줘요.
 * 푼 테스트 표시는 이 브라우저(localStorage)에만 저장됩니다. 고른 보기는 서버로 보내지 않아요.
 */
(function () {
  'use strict';
  var LS_KEY = 'hpp-done-v1';
  var DOT = ['#6366f1', '#ec4899', '#f59e0b', '#10b981', '#0ea5e9', '#a855f7', '#f97316', '#14b8a6', '#ef4444', '#84cc16'];
  var KEYS = ['A', 'B', 'C'];
  var tests = [], multis = [], done = {}, cur = null, shown = [], picked = -1;
  var mcur = null, mIdx = 0, mAns = [], mShown = [], mLock = false, lastId = '';

  function $(id) { return document.getElementById(id); }
  function esc(s) { var d = document.createElement('div'); d.textContent = s; return d.innerHTML; }

  /* 따옴표·쉼표·줄바꿈을 지원하는 CSV 파서 (BOM 제거) */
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
    toObjs(rows).forEach(function (o, r) {
      if (!o.title || !o.question) return;
      var opts = [];
      for (var n = 1; n <= 4; n++) if (o['o' + n]) opts.push({ text: o['o' + n], type: o['t' + n] || '', desc: o['d' + n] || '' });
      if (opts.length < 2) return;
      out.push({ id: o.id || String(r + 1), title: o.title, question: o.question, opts: opts });
    });
    return out;
  }
  function toMultis(qRows, rRows) {
    var map = {}, order = [];
    toObjs(qRows).forEach(function (o) {
      if (!o.tid || !o.question) return;
      if (!map[o.tid]) { map[o.tid] = { id: o.tid, title: o.title, intro: o.intro, qs: [], types: {} }; order.push(o.tid); }
      var opts = [];
      KEYS.forEach(function (k) { var v = o[k.toLowerCase()]; if (v) opts.push({ text: v, type: k }); });
      if (opts.length >= 2) map[o.tid].qs.push({ no: Number(o.no) || 0, q: o.question, opts: opts });
    });
    toObjs(rRows).forEach(function (o) {
      if (map[o.tid] && o.type) map[o.tid].types[o.type.toUpperCase()] = { name: o.name, desc: o.desc };
    });
    return order.map(function (id) {
      var t = map[id]; t.qs.sort(function (a, b) { return a.no - b.no; }); return t;
    }).filter(function (t) { return t.qs.length >= 2 && Object.keys(t.types).length >= 2; });
  }

  function loadDone() { try { done = JSON.parse(localStorage.getItem(LS_KEY) || '{}') || {}; } catch (e) { done = {}; } }
  function saveDone() { try { localStorage.setItem(LS_KEY, JSON.stringify(done)); } catch (e) {} }
  function shuffle(a) {
    a = a.slice();
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }
  function show(which) {
    ['p-start', 'p-play', 'p-end', 'p-mplay', 'p-mend'].forEach(function (id) { var el = $(id); if (el) el.classList.toggle('hidden', id !== which); });
  }
  function scrollToStage() {
    var st = document.querySelector('.quiz-stage');
    if (!st) return;
    var r = st.getBoundingClientRect();
    if (r.top < 0 || r.top > window.innerHeight * 0.6) window.scrollTo({ top: window.scrollY + r.top - 80, behavior: 'smooth' });
  }
  function all() { return tests.concat(multis); }
  function doneCount() { return all().filter(function (t) { return done[t.id]; }).length; }
  function pad(n) { return (n < 10 ? '0' : '') + n; }

  function cardHtml(t, no, tag) {
    var ok = !!done[t.id], c = DOT[(no - 1) % DOT.length];
    return '<button type="button" class="psy-card' + (ok ? ' done' : '') + '" data-id="' + esc(t.id) + '" aria-label="' + esc(t.title) + ' 심리테스트 하기' + (ok ? ' (해 본 테스트)' : '') + '">'
      + '<i class="psy-dia" style="background:' + c + '"></i>'
      + '<span class="psy-no">' + pad(no) + '</span>'
      + '<span class="psy-name">' + esc(t.title) + (tag ? '<em class="psy-tag">' + tag + '</em>' : '') + '</span>'
      + '<span class="psy-chk" aria-hidden="true">' + (ok ? '완료' : '') + '</span></button>';
  }
  function bindCards(box) {
    var cards = box.querySelectorAll('.psy-card');
    for (var k = 0; k < cards.length; k++) cards[k].addEventListener('click', function () { startAny(this.getAttribute('data-id')); });
  }
  function renderList() {
    var h = '', h2 = '';
    tests.forEach(function (t, i) { h += cardHtml(t, i + 1, ''); });
    multis.forEach(function (t, i) { h2 += cardHtml(t, i + 1, t.qs.length + '문항'); });
    $('p-list').innerHTML = h;
    var l2 = $('p-list2');
    if (l2) l2.innerHTML = h2;
    bindCards($('p-list')); if (l2) bindCards(l2);
    var s = $('p-sum');
    if (s) s.textContent = '전체 ' + all().length + '개 중 ' + doneCount() + '개를 해 봤어요';
    var c1 = $('p-cnt1'), c2 = $('p-cnt2');
    if (c1) c1.textContent = tests.length;
    if (c2) c2.textContent = multis.length;
  }

  function byId(id) { var a = all(); for (var i = 0; i < a.length; i++) if (a[i].id === id) return a[i]; return null; }
  function startAny(id) { var t = byId(id); if (!t) return; lastId = t.id; if (t.qs) startMulti(t); else startTest(t); }

  /* ───── 질문 1개 테스트 ───── */
  function startTest(t) {
    cur = t;
    shown = shuffle(cur.opts); picked = -1;
    var idx = tests.indexOf(cur) + 1;
    $('p-progress').textContent = '심리테스트 ' + pad(idx) + ' / ' + tests.length;
    $('p-title').textContent = cur.title;
    $('p-q').textContent = cur.question;
    var wrap = $('p-options'), marks = ['①', '②', '③', '④'];
    wrap.innerHTML = '';
    shown.forEach(function (o, i) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'quiz-option';
      b.textContent = marks[i] + ' ' + o.text;
      b.onclick = function () { choose(i); };
      wrap.appendChild(b);
    });
    show('p-play'); scrollToStage();
  }
  function card(o, mark, mine) {
    return '<div class="psy-res' + (mine ? ' mine' : '') + '">'
      + '<div class="psy-res-h"><span class="psy-res-badge">' + (mine ? '내가 고른 선택' : '다른 선택') + '</span><b>' + mark + ' ' + esc(o.type) + '</b></div>'
      + '<p class="psy-res-o">“' + esc(o.text) + '”</p>'
      + '<p class="psy-res-d">' + esc(o.desc) + '</p></div>';
  }
  function choose(i) {
    if (picked >= 0) return;
    picked = i;
    done[cur.id] = 1; saveDone();
    var marks = ['①', '②', '③', '④'];
    $('p-end-title').textContent = cur.title;
    $('p-end-q').textContent = cur.question;
    var h = card(shown[i], marks[i], true), others = '';
    shown.forEach(function (o, k) { if (k !== i) others += card(o, marks[k], false); });
    h += '<p class="psy-more-h">다른 선택은 이런 뜻이에요</p>' + others;
    $('p-result').innerHTML = h;
    var left = all().length - doneCount();
    $('p-end-left').textContent = left > 0 ? '아직 안 해 본 테스트가 ' + left + '개 남았어요' : '모든 테스트를 해 봤어요! 다시 해 봐도 좋아요';
    show('p-end'); scrollToStage();
  }

  /* ───── 여러 문항 테스트 ───── */
  function startMulti(t) {
    mcur = t; mIdx = 0; mAns = []; mLock = false;
    $('p-mtitle').textContent = t.title;
    $('p-mintro').textContent = t.intro || '';
    renderMQ();
    show('p-mplay'); scrollToStage();
  }
  function renderMQ() {
    var q = mcur.qs[mIdx], total = mcur.qs.length;
    mLock = false;
    mShown = shuffle(q.opts);
    $('p-mprog').textContent = '문항 ' + (mIdx + 1) + ' / ' + total;
    $('p-mbar').style.width = ((mIdx) / total * 100) + '%';
    $('p-mq').textContent = q.q;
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
    mLock = true;
    mAns[mIdx] = mShown[i].type;
    var btns = $('p-moptions').querySelectorAll('.quiz-option');
    btns.forEach(function (b, k) { b.disabled = true; if (k === i) b.classList.add('picked'); });
    setTimeout(function () {
      mIdx++;
      if (mIdx < mcur.qs.length) renderMQ(); else showMResult();
    }, 220);
  }
  function mPrev() {
    if (mIdx <= 0) return;
    mIdx--; mAns.length = mIdx; renderMQ();
  }
  function tally() {
    var cnt = {}, last = {};
    mAns.forEach(function (k, i) { cnt[k] = (cnt[k] || 0) + 1; last[k] = i; });
    var types = Object.keys(mcur.types).sort(function (a, b) {
      var d = (cnt[b] || 0) - (cnt[a] || 0);
      if (d) return d;
      return (last[b] === undefined ? -1 : last[b]) - (last[a] === undefined ? -1 : last[a]);   // 같으면 나중에 고른 쪽
    });
    return { cnt: cnt, order: types };
  }
  function showMResult() {
    done[mcur.id] = 1; saveDone();
    var r = tally(), total = mAns.length, top = r.order[0];
    $('p-mend-title').textContent = mcur.title;
    var h = '<div class="psy-res mine"><div class="psy-res-h"><span class="psy-res-badge">나의 결과</span><b>' + esc(mcur.types[top].name) + '</b></div>'
      + '<p class="psy-res-d">' + esc(mcur.types[top].desc) + '</p></div>';
    h += '<div class="psy-dist" aria-label="내 선택 분포">';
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
    var left = all().length - doneCount();
    $('p-mend-left').textContent = left > 0 ? '아직 안 해 본 테스트가 ' + left + '개 남았어요' : '모든 테스트를 해 봤어요! 다시 해 봐도 좋아요';
    show('p-mend'); scrollToStage();
  }

  function nextTest(kind) {
    var pool = all();
    if (kind === 'single') pool = tests; else if (kind === 'multi') pool = multis;
    if (!pool.length) return;
    var curId = lastId;
    var rest = pool.filter(function (t) { return !done[t.id] && t.id !== curId; });
    if (!rest.length) rest = pool.filter(function (t) { return t.id !== curId; });
    if (!rest.length) rest = pool;
    startAny(rest[Math.floor(Math.random() * rest.length)].id);
  }
  function backToList() { renderList(); show('p-start'); scrollToStage(); }
  function resetDone() { done = {}; saveDone(); renderList(); }
  function restartMulti() { if (mcur) startMulti(mcur); }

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

  window.psyRandomStart = function () { nextTest(); };
  window.psyNext = function () { nextTest('single'); };
  window.psyNextMulti = function () { nextTest('multi'); };
  window.psyPrev = mPrev;
  window.psyRestartMulti = restartMulti;
  window.psyBackToList = backToList;
  window.psyResetDone = resetDone;

  function get(url) {
    return fetch(url + '?v=20261226c', { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw new Error('http ' + r.status); return r.text(); });
  }
  function init() {
    loadDone();
    var cfg = window.PSY_CFG || {};
    var base = cfg.base || '/psy/';
    var missing = [];
    function safe(name) { return get(base + name).catch(function () { missing.push(name); return ''; }); }
    Promise.all([safe('psy-tests.csv'), safe('psy-multi.csv'), safe('psy-multi-result.csv')]).then(function (v) {
      try { if (v[0]) tests = toTests(parseCSV(v[0])); } catch (e) { missing.push('psy-tests.csv'); }
      try { if (v[1] && v[2]) multis = toMultis(parseCSV(v[1]), parseCSV(v[2])); } catch (e) { missing.push('psy-multi.csv'); }
      renderList();
      // 한쪽 파일만 못 불러온 경우, 그 목록 자리에 어떤 파일이 문제인지 알려 줘요(운영자 확인용)
      var msg = function (names) { return '<p style="grid-column:1/-1;color:#fca5a5;font-size:13px;text-align:center;line-height:1.6">테스트를 불러오지 못했어요. 잠시 후 새로고침해 주세요.<br><span style="font-size:11px;color:#94a3b8">(' + names + ' 파일 확인)</span></p>'; };
      if (!tests.length) $('p-list').innerHTML = msg('psy-tests.csv');
      if (!multis.length && $('p-list2')) $('p-list2').innerHTML = msg('psy-multi.csv · psy-multi-result.csv');
      var go = $('p-go'); if (go) go.disabled = !(tests.length || multis.length);
      var qs = new URLSearchParams(location.search).get('t');
      if (qs && byId(qs)) startAny(qs);
    });
  }
  init();
})();
