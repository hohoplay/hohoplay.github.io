/* 호호플레이 장소 키워드 투표 — "이 장소, 어땠나요?" (festival/place-vote.js)
 *  - 아이랑 나들이 장소 상세페이지(festival/detail/kids-*.html)와 지도의 상세 팝업(iframe)에 같은 카드를 붙인다.
 *  - 불러오는 곳: /footer-nav.js 가 상세페이지에서만 읽는다(페이지마다 따로 고칠 필요 없음).
 *  - 서버: old-rain-16f7 Worker 의 /pv (GET 득표 조회 · POST 내 선택 저장). 로그인 없음.
 *  - 중복 방지: 이 브라우저가 만든 무작위 표식(hp_pv_v)당 장소·키워드 1표. 와이파이를 바꿔도 같은 기기는 다시 못 누른다.
 *  - 숫자는 투표자가 3명 이상일 때만 보여 준다(적을 땐 "아직 투표가 적어요" — 숫자를 만들어 보이지 않음).
 *  - 서버가 아직 준비되지 않았거나 응답이 없으면 카드를 아예 보이지 않게 한다(깨진 모양이 나오지 않음).
 *  - 되돌리려면 footer-nav.js 의 place-vote 줄만 지우면 된다. */
(function () {
  'use strict';
  if (window.__hppv) return;
  window.__hppv = 1;

  var API = 'https://old-rain-16f7.lyh0929mm.workers.dev';
  var MIN_SHOW = 3;                 // 이 인원 이상이어야 숫자를 보여 준다
  var SEND_DELAY = 500;             // 누른 뒤 이만큼 가만히 있으면 서버에 보낸다(연속으로 누를 때 요청 줄이기)

  var KEYS = {
    play:     { icon: '👶', label: '아이랑 놀기 좋아요' },
    wide:     { icon: '📐', label: '넓어서 좋아요' },
    parking:  { icon: '🅿️', label: '주차가 편해요' },
    stroller: { icon: '🚼', label: '유모차 가기 편해요' },
    rainy:    { icon: '☔', label: '비 오는 날 좋아요' },
    clean:    { icon: '✨', label: '깨끗해요' },
    photo:    { icon: '📸', label: '사진 찍기 좋아요' },
    crowded:  { icon: '👥', label: '사람이 많아요', warn: true }
  };
  var SETS = {
    'in':  ['play', 'wide', 'parking', 'stroller', 'rainy', 'clean', 'crowded'],
    out:   ['play', 'wide', 'parking', 'stroller', 'photo', 'clean', 'crowded'],
    both:  ['play', 'wide', 'parking', 'stroller', 'rainy', 'clean', 'photo', 'crowded']
  };

  function ready(fn) { if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fn); else fn(); }

  function voterToken() {
    var t = '';
    try { t = localStorage.getItem('hp_pv_v') || ''; } catch (e) {}
    if (/^[a-f0-9]{32}$/.test(t)) return t;
    var a = new Uint8Array(16);
    try { (window.crypto || window.msCrypto).getRandomValues(a); } catch (e) { for (var i = 0; i < 16; i++) a[i] = Math.floor(Math.random() * 256); }
    t = Array.prototype.map.call(a, function (b) { return ('0' + b.toString(16)).slice(-2); }).join('');
    try { localStorage.setItem('hp_pv_v', t); } catch (e) {}
    return t;
  }

  function placeKind() {
    var h = document.querySelector('.pt-hello');
    var t = h ? h.textContent : '';
    var hasIn = /실내/.test(t), hasOut = /(야외|실외)/.test(t);
    if (hasIn && !hasOut) return 'in';
    if (hasOut && !hasIn) return 'out';
    return 'both';
  }

  function css() {
    var s = document.createElement('style');
    s.textContent =
      '#place-vote .pv-t{font-size:15px;font-weight:900;color:#1e293b;margin:0 0 4px}' +
      '#place-vote .pv-s{font-size:12px;color:#94a3b8;line-height:1.5;margin:0 0 14px}' +
      '#place-vote .pv-chips{display:flex;flex-wrap:wrap;gap:8px}' +
      '#place-vote .pv-chip{display:inline-flex;align-items:center;gap:5px;border:1.5px solid #e2e8f0;background:#f8fafc;color:#334155;border-radius:999px;padding:8px 13px;font-size:13px;font-weight:700;line-height:1.2;cursor:pointer;font-family:inherit;transition:background .15s,border-color .15s,color .15s}' +
      '#place-vote .pv-chip:hover{border-color:#a5b4fc;background:#eef2ff}' +
      '#place-vote .pv-chip[aria-pressed="true"]{border-color:#4f46e5;background:#eef2ff;color:#3730a3}' +
      '#place-vote .pv-chip.warn[aria-pressed="true"]{border-color:#d97706;background:#fffbeb;color:#92400e}' +
      '#place-vote .pv-chip .pv-n{font-size:12px;font-weight:800;color:#6366f1;margin-left:2px}' +
      '#place-vote .pv-chip.warn .pv-n{color:#b45309}' +
      '#place-vote .pv-msg{font-size:12px;color:#64748b;margin:12px 0 0;line-height:1.5;min-height:18px}' +
      '#place-vote .pv-msg.err{color:#b91c1c}';
    return s;
  }

  function init() {
    var anchor = document.getElementById('nearby-pick');
    var id = anchor ? (anchor.getAttribute('data-id') || '') : '';
    if (!/^kids-\d{4}$/.test(id) || document.getElementById('place-vote')) return;
    var host = anchor.parentNode;
    // [CHANGE] 2026-12-17: 카드 자리를 페이지 맨 아래(나들이픽 위)에서 "🌤️ 이번 주말에 여기 어떠세요?" 카드 바로 아래로 옮겼다.
    //   그 카드(.pq-prose)가 없는 페이지(예전 형식 등)는 예전 자리(나들이픽 위)에 그대로 붙는다.
    var prose = document.querySelector('.pq .pq-prose');
    var pqCard = (prose && prose.closest) ? prose.closest('.pq-card') : null;
    var inPq = !!(pqCard && pqCard.parentNode);
    var v = voterToken();
    var keys = SETS[placeKind()];
    var mine = {}, voters = 0, counts = {}, timer = null, busy = false;

    var wrap = document.createElement('div');
    wrap.style.cssText = inPq ? 'margin:0 0 12px;box-sizing:border-box;display:none' : 'max-width:640px;margin:0 auto 16px;padding:0 20px;box-sizing:border-box;display:none';
    var card = document.createElement('div');
    card.className = 'detail-card'; card.id = 'place-vote';
    card.style.cssText = inPq ? 'background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:16px;margin:0' : 'background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:20px;margin-bottom:16px';
    var t = document.createElement('div'); t.className = 'pv-t'; t.textContent = '🗳️ 이 장소, 어땠나요?';
    var s = document.createElement('div'); s.className = 'pv-s'; s.textContent = '다녀오셨다면 해당되는 것을 골라 주세요. 로그인 없이 기기당 한 번씩 반영돼요.';
    var chips = document.createElement('div'); chips.className = 'pv-chips';
    var msg = document.createElement('div'); msg.className = 'pv-msg'; msg.setAttribute('aria-live', 'polite');
    card.appendChild(css()); card.appendChild(t); card.appendChild(s); card.appendChild(chips); card.appendChild(msg);
    wrap.appendChild(card);
    if (inPq) pqCard.parentNode.insertBefore(wrap, pqCard.nextSibling); else host.insertBefore(wrap, anchor);

    var btns = {};
    keys.forEach(function (k) {
      var d = KEYS[k], b = document.createElement('button');
      b.type = 'button'; b.className = 'pv-chip' + (d.warn ? ' warn' : ''); b.setAttribute('aria-pressed', 'false');
      b.addEventListener('click', function () { toggle(k); });
      btns[k] = b; chips.appendChild(b);
    });

    function say(text, err) { msg.textContent = text || ''; msg.className = 'pv-msg' + (err ? ' err' : ''); }
    function paint() {
      keys.forEach(function (k) {
        var d = KEYS[k], b = btns[k], n = counts[k] || 0;
        b.setAttribute('aria-pressed', mine[k] ? 'true' : 'false');
        b.textContent = '';
        b.appendChild(document.createTextNode(d.icon + ' ' + d.label));
        if (voters >= MIN_SHOW && n > 0) { var sp = document.createElement('span'); sp.className = 'pv-n'; sp.textContent = n; b.appendChild(sp); }
      });
    }
    function apply(j) {
      counts = j.counts || {}; voters = j.voters || 0; mine = {};
      (j.mine || []).forEach(function (k) { mine[k] = 1; });
      paint();
    }
    function idleMsg() {
      say(voters >= MIN_SHOW ? '방문자 ' + voters + '명이 의견을 남겼어요.' : '아직 투표가 적어서 숫자는 3명부터 보여 드려요. 첫 의견을 남겨 주세요.');
    }

    function send() {
      timer = null; busy = true;
      var sel = keys.filter(function (k) { return mine[k]; });
      fetch(API + '/pv', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ place_id: id, keys: sel, v: v }) })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (res) {
          busy = false;
          if (res.ok && res.j && res.j.ok && res.j.counts) { if (!timer) { apply(res.j); say('고마워요! 의견이 저장됐어요.'); } }
          else { say((res.j && res.j.error) || '저장하지 못했어요. 잠시 후 다시 시도해 주세요.', true); load(); }
        })
        .catch(function () { busy = false; say('저장하지 못했어요. 잠시 후 다시 시도해 주세요.', true); load(); });
    }
    function toggle(k) {
      if (mine[k]) delete mine[k]; else mine[k] = 1;
      paint(); say('');
      if (timer) clearTimeout(timer);
      timer = setTimeout(send, SEND_DELAY);
    }
    function load() {
      return fetch(API + '/pv?place_id=' + encodeURIComponent(id) + '&v=' + v)
        .then(function (r) { if (!r.ok) throw 0; return r.json(); })
        .then(function (j) { apply(j); wrap.style.display = ''; if (!msg.className.match(/err/)) idleMsg(); })
        .catch(function () { /* 서버가 아직 준비되지 않았으면 카드를 보이지 않는다 */ });
    }
    paint();
    load();
  }

  ready(init);
})();
