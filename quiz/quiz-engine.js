/* HOHO PLAY 상식테스트 공용 엔진 (v20261217a)
 * 각 주제 페이지가 아래 두 값을 먼저 정의한 뒤 이 파일을 불러옵니다.
 *   window.QUIZ_CFG  = { topic:'song', name:'노래·가수', defaultTime:12 };
 *   window.QUIZ_BANK = [ {q, options:[4개], answer:정답 번호(0부터), explanation}, ... ];
 * 문제 수(10/20/30)와 문항당 시간(3~30초)은 시작 화면에서 고르고, 이 브라우저(localStorage)에 기억해 둡니다.
 */
(function () {
  'use strict';
  var CFG = window.QUIZ_CFG || {};
  var BANK = window.QUIZ_BANK || [];
  var LS_KEY = 'hpq-settings-v1';
  var COUNTS = [10, 20, 30];
  var MIN_T = 3, MAX_T = 30;
  var settings = { count: 10, time: CFG.defaultTime || 12 };

  var quiz = [], idx = 0, score = 0, answered = false;
  var timerId = null, seen = [];

  function $(id) { return document.getElementById(id); }

  function loadSettings() {
    try {
      var o = JSON.parse(localStorage.getItem(LS_KEY) || '{}');
      if (COUNTS.indexOf(o.count) >= 0) settings.count = o.count;
      if (typeof o.time === 'number' && o.time >= MIN_T && o.time <= MAX_T) settings.time = Math.round(o.time);
    } catch (e) {}
  }
  function saveSettings() {
    try { localStorage.setItem(LS_KEY, JSON.stringify(settings)); } catch (e) {}
  }

  function shuffle(a) {
    a = a.slice();
    for (var i = a.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1));
      var t = a[i]; a[i] = a[j]; a[j] = t;
    }
    return a;
  }
  function withShuffledOptions(q) {
    var order = shuffle(q.options.map(function (_, i) { return i; }));
    return {
      q: q.q,
      options: order.map(function (i) { return q.options[i]; }),
      answer: order.indexOf(q.answer),
      explanation: q.explanation
    };
  }
  function pick() {
    var n = Math.min(settings.count, BANK.length);
    var pool = [];
    for (var i = 0; i < BANK.length; i++) if (seen.indexOf(i) === -1) pool.push(i);
    if (pool.length < n) { seen = []; pool = BANK.map(function (_, i) { return i; }); }
    var chosen = shuffle(pool).slice(0, n);
    seen = seen.concat(chosen);
    return chosen.map(function (i) { return withShuffledOptions(BANK[i]); });
  }

  function syncSettingsUI() {
    var segs = document.querySelectorAll('#q-count-seg button');
    for (var i = 0; i < segs.length; i++) {
      var on = Number(segs[i].getAttribute('data-count')) === settings.count;
      segs[i].setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    var rng = $('q-time');
    if (rng) rng.value = settings.time;
    var val = $('q-time-val');
    if (val) val.textContent = settings.time + '초';
    var chips = document.querySelectorAll('#q-time-chips button');
    for (var k = 0; k < chips.length; k++) {
      var on2 = Number(chips[k].getAttribute('data-time')) === settings.time;
      chips[k].setAttribute('aria-pressed', on2 ? 'true' : 'false');
    }
    var sum = $('q-set-summary');
    if (sum) {
      var total = Math.min(settings.count, BANK.length);
      var est = Math.ceil(total * (settings.time + 3) / 60);
      sum.textContent = total + '문제 · 문제당 ' + settings.time + '초 · 보통 ' + est + '분 안팎이면 끝나요';
    }
  }

  function bindSettings() {
    var segs = document.querySelectorAll('#q-count-seg button');
    for (var i = 0; i < segs.length; i++) {
      segs[i].addEventListener('click', function () {
        settings.count = Number(this.getAttribute('data-count'));
        saveSettings(); syncSettingsUI();
      });
    }
    var rng = $('q-time');
    if (rng) rng.addEventListener('input', function () {
      var v = Math.round(Number(rng.value));
      settings.time = Math.min(MAX_T, Math.max(MIN_T, v));
      saveSettings(); syncSettingsUI();
    });
    var chips = document.querySelectorAll('#q-time-chips button');
    for (var k = 0; k < chips.length; k++) {
      chips[k].addEventListener('click', function () {
        settings.time = Number(this.getAttribute('data-time'));
        saveSettings(); syncSettingsUI();
      });
    }
  }

  function scrollToStage() {
    var st = document.querySelector('.quiz-stage');
    if (!st) return;
    var r = st.getBoundingClientRect();
    if (r.top < 0 || r.top > window.innerHeight * 0.6) {
      window.scrollTo({ top: window.scrollY + r.top - 80, behavior: 'smooth' });
    }
  }

  function show(which) {
    ['q-start', 'q-play', 'q-end'].forEach(function (id) {
      var el = $(id);
      if (el) el.classList.toggle('hidden', id !== which);
    });
  }

  function startTimer() {
    clearInterval(timerId);
    var bar = $('timer-progress'), sec = $('q-sec');
    var total = settings.time * 1000;
    var endAt = Date.now() + total;
    bar.style.width = '100%';
    bar.style.background = '#3b82f6';
    sec.textContent = settings.time + '초';
    timerId = setInterval(function () {
      var rem = endAt - Date.now();
      var pct = Math.max(0, rem / total);
      bar.style.width = (pct * 100) + '%';
      bar.style.background = pct > 0.6 ? '#3b82f6' : (pct > 0.3 ? '#fbbf24' : '#ef4444');
      sec.textContent = Math.max(0, Math.ceil(rem / 1000)) + '초';
      if (rem <= 0) {
        clearInterval(timerId);
        if (!answered) reveal(-1);
      }
    }, 100);
  }

  function render() {
    answered = false;
    var q = quiz[idx];
    $('q-progress').textContent = (CFG.name || '') + ' · ' + (idx + 1) + ' / ' + quiz.length;
    $('q-text').textContent = q.q;
    var wrap = $('q-options');
    wrap.innerHTML = '';
    var marks = ['①', '②', '③', '④'];
    q.options.forEach(function (opt, i) {
      var b = document.createElement('button');
      b.className = 'quiz-option';
      b.textContent = marks[i] + ' ' + opt;
      b.onclick = function () { choose(i); };
      wrap.appendChild(b);
    });
    $('q-explanation').classList.add('hidden');
    $('q-next-btn').classList.add('hidden');
    startTimer();
  }

  function choose(i) {
    if (answered) return;
    clearInterval(timerId);
    reveal(i);
  }

  function reveal(sel) {
    if (answered) return;
    answered = true;
    var q = quiz[idx];
    if (sel === q.answer) score++;
    var btns = document.querySelectorAll('#q-options .quiz-option');
    btns.forEach(function (b, i) {
      b.disabled = true;
      if (i === q.answer) b.classList.add('correct');
      else if (i === sel) b.classList.add('wrong');
    });
    var ex = $('q-explanation');
    var text = (sel === -1 ? '⏰ 시간 초과! ' : '') + (q.explanation ? '💡 ' + q.explanation : '');
    if (text) { ex.textContent = text; ex.classList.remove('hidden'); }
    var nb = $('q-next-btn');
    nb.textContent = (idx + 1 < quiz.length) ? '다음 문제 →' : '결과 보기 →';
    nb.classList.remove('hidden');
  }

  function showResult() {
    var total = quiz.length;
    $('q-score').textContent = (CFG.name || '') + ' · ' + total + '문제 중 ' + score + '문제 정답!';
    var msg;
    if (score === total) msg = '모두 맞혔어요! 대단해요 👏';
    else if (score >= total * 0.8) msg = '정말 잘 아시네요!';
    else if (score >= total * 0.5) msg = '좋아요, 해설을 보며 조금만 더 알아가 볼까요?';
    else msg = '해설을 읽으며 하나씩 알아가면 돼요 💡';
    $('q-score-msg').textContent = msg;
    $('q-end-set').textContent = total + '문제 · 문제당 ' + settings.time + '초 설정으로 진행했어요';
    show('q-end');
    scrollToStage();
  }

  function startQuiz() {
    if (!BANK.length) return;
    clearInterval(timerId);
    quiz = pick();
    idx = 0; score = 0;
    show('q-play');
    render();
    scrollToStage();
  }

  function backToSettings() {
    clearInterval(timerId);
    syncSettingsUI();
    show('q-start');
    scrollToStage();
  }

  function goToNextQuestion() {
    idx++;
    if (idx < quiz.length) render(); else showResult();
  }

  document.addEventListener('keydown', function (e) {
    var play = $('q-play');
    if (!play || play.classList.contains('hidden')) return;
    var t = document.activeElement && document.activeElement.tagName;
    if (t === 'INPUT' || t === 'TEXTAREA' || t === 'SELECT') return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key >= '1' && e.key <= '4') {
      if (!answered) choose(Number(e.key) - 1);
    } else if (e.key === 'Enter' && answered) {
      var nb = $('q-next-btn');
      if (nb && !nb.classList.contains('hidden') && document.activeElement !== nb) { e.preventDefault(); goToNextQuestion(); }
    }
  });

  window.startQuiz = startQuiz;
  window.backToSettings = backToSettings;
  window.goToNextQuestion = goToNextQuestion;

  loadSettings();
  bindSettings();
  syncSettingsUI();
})();
