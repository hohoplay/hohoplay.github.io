/* HOHO PLAY 심리테스트 엔진 (v20261226a)
 * 문항 데이터는 같은 폴더의 psy-tests.csv 한 파일입니다. (엑셀·메모장에서 바로 고칠 수 있어요)
 * 열: id, title, question, o1,t1,d1, o2,t2,d2, o3,t3,d3, o4,t4,d4
 *     o = 보기 문장, t = 유형 이름(짧게), d = 풀이(2~3문장)
 * 테스트를 늘리려면 CSV에 줄만 추가하면 됩니다. 이 파일은 고칠 필요가 없어요.
 * 푼 테스트 표시는 이 브라우저(localStorage)에만 저장됩니다.
 */
(function () {
  'use strict';
  var LS_KEY = 'hpp-done-v1';
  var DOT = ['#6366f1', '#ec4899', '#f59e0b', '#10b981', '#0ea5e9', '#a855f7', '#f97316', '#14b8a6', '#ef4444', '#84cc16'];
  var tests = [], done = {}, cur = null, shown = [], picked = -1;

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
  function toTests(rows) {
    var head = rows[0], out = [];
    for (var r = 1; r < rows.length; r++) {
      var o = {}; head.forEach(function (h, k) { o[h.trim()] = (rows[r][k] || '').trim(); });
      if (!o.title || !o.question) continue;
      var opts = [];
      for (var n = 1; n <= 4; n++) {
        if (o['o' + n]) opts.push({ text: o['o' + n], type: o['t' + n] || '', desc: o['d' + n] || '' });
      }
      if (opts.length < 2) continue;
      out.push({ id: o.id || String(r), title: o.title, question: o.question, opts: opts });
    }
    return out;
  }

  function loadDone() { try { done = JSON.parse(localStorage.getItem(LS_KEY) || '{}') || {}; } catch (e) { done = {}; } }
  function saveDone() { try { localStorage.setItem(LS_KEY, JSON.stringify(done)); } catch (e) {} }
  function shuffle(a) {
    a = a.slice();
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }
  function show(which) {
    ['p-start', 'p-play', 'p-end'].forEach(function (id) { var el = $(id); if (el) el.classList.toggle('hidden', id !== which); });
  }
  function scrollToStage() {
    var st = document.querySelector('.quiz-stage');
    if (!st) return;
    var r = st.getBoundingClientRect();
    if (r.top < 0 || r.top > window.innerHeight * 0.6) window.scrollTo({ top: window.scrollY + r.top - 80, behavior: 'smooth' });
  }
  function doneCount() { return tests.filter(function (t) { return done[t.id]; }).length; }

  function renderList() {
    var h = '';
    tests.forEach(function (t, i) {
      var ok = !!done[t.id], c = DOT[i % DOT.length];
      h += '<button type="button" class="psy-card' + (ok ? ' done' : '') + '" data-id="' + esc(t.id) + '" aria-label="' + esc(t.title) + ' 심리테스트 하기' + (ok ? ' (해 본 테스트)' : '') + '">'
        + '<i class="psy-dia" style="background:' + c + '"></i>'
        + '<span class="psy-no">' + (i < 9 ? '0' : '') + (i + 1) + '</span>'
        + '<span class="psy-name">' + esc(t.title) + '</span>'
        + '<span class="psy-chk" aria-hidden="true">' + (ok ? '완료' : '') + '</span></button>';
    });
    $('p-list').innerHTML = h;
    var cards = $('p-list').querySelectorAll('.psy-card');
    for (var k = 0; k < cards.length; k++) cards[k].addEventListener('click', function () { startTest(this.getAttribute('data-id')); });
    var s = $('p-sum');
    if (s) s.textContent = '전체 ' + tests.length + '개 중 ' + doneCount() + '개를 해 봤어요';
  }

  function byId(id) { for (var i = 0; i < tests.length; i++) if (tests[i].id === id) return tests[i]; return null; }

  function startTest(id) {
    cur = byId(id); if (!cur) return;
    shown = shuffle(cur.opts); picked = -1;
    var idx = tests.indexOf(cur) + 1;
    $('p-progress').textContent = '심리테스트 ' + (idx < 10 ? '0' : '') + idx + ' / ' + tests.length;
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
    var h = card(shown[i], marks[i], true);
    var others = '';
    shown.forEach(function (o, k) { if (k !== i) others += card(o, marks[k], false); });
    h += '<p class="psy-more-h">다른 선택은 이런 뜻이에요</p>' + others;
    $('p-result').innerHTML = h;
    var left = tests.length - doneCount();
    $('p-end-left').textContent = left > 0 ? '아직 안 해 본 테스트가 ' + left + '개 남았어요' : '모든 테스트를 해 봤어요! 다시 해 봐도 좋아요';
    show('p-end'); scrollToStage();
  }

  function nextTest() {
    if (!tests.length) return;
    var rest = tests.filter(function (t) { return !done[t.id] && t !== cur; });
    if (!rest.length) rest = tests.filter(function (t) { return t !== cur; });
    if (!rest.length) rest = tests;
    startTest(rest[Math.floor(Math.random() * rest.length)].id);
  }
  function randomStart() { nextTest(); }
  function backToList() { renderList(); show('p-start'); scrollToStage(); }
  function resetDone() { done = {}; saveDone(); renderList(); }

  document.addEventListener('keydown', function (e) {
    var play = $('p-play');
    if (!play || play.classList.contains('hidden')) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    var t = document.activeElement && document.activeElement.tagName;
    if (t === 'INPUT' || t === 'TEXTAREA' || t === 'SELECT') return;
    if (e.key >= '1' && e.key <= '4' && picked < 0 && shown[Number(e.key) - 1]) choose(Number(e.key) - 1);
  });

  window.psyRandomStart = randomStart;
  window.psyNext = nextTest;
  window.psyBackToList = backToList;
  window.psyResetDone = resetDone;

  function init() {
    loadDone();
    var src = (window.PSY_CFG && window.PSY_CFG.csv) || '/psy/psy-tests.csv';
    fetch(src + '?v=20261226a', { cache: 'no-cache' })
      .then(function (r) { if (!r.ok) throw new Error('http ' + r.status); return r.text(); })
      .then(function (txt) {
        tests = toTests(parseCSV(txt));
        if (!tests.length) throw new Error('empty');
        renderList();
        var go = $('p-go'); if (go) go.disabled = false;
        var qs = new URLSearchParams(location.search).get('t');
        if (qs && byId(qs)) startTest(qs);
      })
      .catch(function () {
        var l = $('p-list');
        if (l) l.innerHTML = '<p style="grid-column:1/-1;color:#fca5a5;font-size:13px;text-align:center">테스트를 불러오지 못했어요. 잠시 후 새로고침해 주세요.</p>';
      });
  }
  init();
})();
