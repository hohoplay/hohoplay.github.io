/* 시간제 이용요금 계산기 — 아이랑 나들이 장소 상세페이지(festival/detail/kids-*.html, 지도 팝업 포함)의 "🧮 이용요금 계산기(시간제)"를 움직인다. (2026-12-17)
   - 마크업은 scripts/generate_kids_detail_pages.py 의 build_time_fee_block 이 만든다(#tfee-calc, data-tf = 시간별 요금·초과 요금·보호자·추가 구매).
   - 어린이 1명 요금 = 고른 시간의 금액 + (초과 칸 수 × 초과 요금). 합계 = 어린이 수 × 1명 요금 + 보호자 수 × 보호자 요금 + 추가 구매.
   - 서버·저장 없이 이 페이지 안에서만 계산한다. 스크립트가 안 돌아도 기본 구성(어린이 1 + 보호자 1)의 합계가 글자로 보인다. */
(function () {
  'use strict';
  function won(n) { return Number(n).toLocaleString('ko-KR') + '원'; }
  function dur(m) {
    var h = Math.floor(m / 60), mm = m % 60;
    return (h ? h + '시간' : '') + (mm ? (h ? ' ' : '') + mm + '분' : '') || '0분';
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  function init() {
    try {
      var box = document.getElementById('tfee-calc');
      if (!box || box.getAttribute('data-ready')) return;
      var D = JSON.parse(box.getAttribute('data-tf') || '{}');
      if (!D.s || !D.s.length) return;
      box.setAttribute('data-ready', '1');
      var chipsBox = box.querySelector('.tf-chips');
      var kidCnt = box.querySelector('.tf-kid .fee-cnt');
      var gCnt = box.querySelector('.tf-g .fee-cnt');
      var extRow = box.querySelector('.tf-extrow');
      var extCnt = extRow ? extRow.querySelector('.fee-cnt') : null;
      var extSub = box.querySelector('.tf-extsub');
      var xRows = box.querySelectorAll('.tf-x');
      var oKid = box.querySelector('.tf-o-kid'), oG = box.querySelector('.tf-o-g'), oX = box.querySelector('.tf-o-x'), oTotal = box.querySelector('.tf-o-total');
      var lKid = box.querySelector('.tf-l-kid');
      if (!chipsBox || !kidCnt || !oKid || !oTotal) return;
      var si = 0, ti = 0;

      function num(el) { return el ? (parseInt(el.textContent, 10) || 0) : 0; }
      function renderChips() {
        var s = D.s[si], html = '';
        for (var i = 0; i < s.t.length; i++) {
          var tr = s.t[i];
          html += '<button type="button" class="pk-chip tf-tier' + (i === ti ? ' on' : '') + '" data-i="' + i + '">' + esc(tr.l || dur(tr.m)) + ' · ' + won(tr.p) + '</button>';
        }
        chipsBox.innerHTML = html;
      }
      function calc() {
        var s = D.s[si];
        if (ti >= s.t.length) ti = 0;
        var tr = s.t[ti], e = s.e;
        var canExt = !!(e && !tr.nx);
        if (extRow) {
          extRow.classList.toggle('off', !canExt);
          if (!canExt && extCnt) extCnt.textContent = '0';
          if (extSub && e) extSub.textContent = '초과 ' + e.um + '분마다 ' + won(e.uf) + ' (1명 기준)';
        }
        var n = canExt ? num(extCnt) : 0;
        var one = tr.p + (canExt ? n * e.uf : 0);
        var kids = num(kidCnt);
        var kidTotal = kids * one;
        var gTotal = D.g ? num(gCnt) * D.g : 0;
        var xTotal = 0;
        for (var i = 0; i < xRows.length; i++) xTotal += num(xRows[i].querySelector('.fee-cnt')) * (D.x[i] || 0);
        var timeTxt = tr.l || dur(tr.m);
        if (canExt && n > 0 && !tr.l) timeTxt = dur(tr.m + n * e.um);
        else if (canExt && n > 0) timeTxt += ' + ' + dur(n * e.um);
        if (lKid) lKid.textContent = (D.s.length > 1 && s.l ? s.l + ' · ' : '') + timeTxt + ' × ' + kids + '명';
        oKid.textContent = won(kidTotal);
        if (oG) oG.textContent = won(gTotal);
        if (oX) oX.textContent = won(xTotal);
        oTotal.textContent = won(kidTotal + gTotal + xTotal);
      }

      box.addEventListener('click', function (ev) {
        var t = ev.target;
        var sb = t.closest && t.closest('.tf-set');
        if (sb && box.contains(sb)) {
          si = parseInt(sb.getAttribute('data-i'), 10) || 0;
          ti = 0;
          var all = box.querySelectorAll('.tf-set');
          for (var q = 0; q < all.length; q++) all[q].classList.toggle('on', all[q] === sb);
          renderChips(); calc(); return;
        }
        var tc = t.closest && t.closest('.tf-tier');
        if (tc && box.contains(tc)) {
          ti = parseInt(tc.getAttribute('data-i'), 10) || 0;
          var cs = chipsBox.querySelectorAll('.tf-tier');
          for (var j = 0; j < cs.length; j++) cs[j].classList.toggle('on', cs[j] === tc);
          calc(); return;
        }
        var b = t.closest && t.closest('.fee-b');
        if (b && box.contains(b)) {
          var cnt = b.parentNode.querySelector('.fee-cnt');
          var v = (parseInt(cnt.textContent, 10) || 0) + (parseInt(b.getAttribute('data-d'), 10) || 0);
          cnt.textContent = Math.max(0, Math.min(cnt === extCnt ? 30 : 20, v));
          calc();
        }
      });
      calc();
    } catch (e) { /* 실패해도 페이지는 그대로(기본 합계 글자가 남는다) */ }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
