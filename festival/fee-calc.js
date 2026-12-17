/* 이용요금 계산기 — 아이랑 나들이 장소 상세페이지(festival/detail/kids-*.html, 지도 팝업 포함)의 "💰 인원별 이용요금 / 🧮 이용요금 계산기" 칸을 움직인다. (2026-12-17)
   - 마크업은 scripts/generate_kids_detail_pages.py 가 만든다(.fee-calc). 각 대상 줄(.fee-row)의 data-p 가 1명 금액, +/- 버튼이 인원을 바꾼다.
   - 이용요금(대상별 금액×인원) + 주차요금(직접 입력·고정, 또는 주차 시간을 골라 요금표대로 자동 계산) = 합계. 서버·저장 없이 이 페이지 안에서만 계산한다.
   - 스크립트가 안 돌아도 기본 구성(성인 1 + 어린이 1)의 합계가 글자로 그대로 보인다. */
(function () {
  'use strict';
  function won(n) { return Number(n).toLocaleString('ko-KR') + '원'; }

  function init() {
    try {
      var box = document.getElementById('fee-calc');
      if (!box || box.getAttribute('data-ready')) return;
      box.setAttribute('data-ready', '1');
      var rows = box.querySelectorAll('.fee-row');
      var pk = box.querySelector('.fee-pk');          // 주차요금 입력(없으면 주차 무료로 고정)
      var oAdmit = box.querySelector('.fee-o-admit');
      var oPark = box.querySelector('.fee-o-park');
      var oTotal = box.querySelector('.fee-o-total');
      if (!rows.length || !oAdmit || !oPark || !oTotal) return;

      // 주차 시간 선택형(data-rate): 주차 시간별 요금표 규칙으로 주차요금을 계산한다. (festival/parking-calc.js 와 같은 식)
      var rate = null;
      try { rate = box.getAttribute('data-rate') ? JSON.parse(box.getAttribute('data-rate')) : null; } catch (e) { rate = null; }
      var sh = box.querySelector('.pk-h'), sm = box.querySelector('.pk-m'), oWhy = box.querySelector('.pk-o-why');
      var chips = box.querySelectorAll('.pk-chip');
      var byTime = !!(rate && sh && sm);
      function pkFee(r, t) {
        if (t <= 0) return 0;
        if (r.fm && t <= r.fm) return 0;
        var f = r.bf || 0;
        if (r.um && t > (r.bm || 0)) f += Math.ceil((t - (r.bm || 0)) / r.um) * (r.uf || 0);
        if (r.mx) f = Math.min(f, r.mx);
        return f;
      }
      function label(m) {
        var h = Math.floor(m / 60), mm = m % 60;
        return (h ? h + '시간' : '') + (mm ? (h ? ' ' : '') + mm + '분' : '') || '0분';
      }
      function minutes() { return (parseInt(sh.value, 10) || 0) * 60 + (parseInt(sm.value, 10) || 0); }
      function why(r, t) {
        if (t <= 0) return '주차하지 않아요 (대중교통 등).';
        if (r.fm && t <= r.fm) return '최초 ' + r.fm + '분 이내 출차라 무료예요.';
        var parts = [], raw = r.bf || 0;
        if (r.bm >= 1440 && !r.um) {
          parts.push('1회(1일) ' + won(r.bf));
        } else {
          if (r.bm) parts.push('기본 ' + r.bm + '분 ' + (r.bf ? won(r.bf) : '무료'));
          if (r.um && t > (r.bm || 0)) {
            var n = Math.ceil((t - (r.bm || 0)) / r.um);
            raw += n * (r.uf || 0);
            parts.push('추가 ' + (t - (r.bm || 0)) + '분 → ' + r.um + '분 ' + n + '칸 × ' + won(r.uf) + ' = ' + won(n * (r.uf || 0)));
          }
        }
        var txt = '주차 ' + label(t) + ': ' + parts.join(' + ');
        if (r.mx && raw > r.mx) txt += ' → 합계 ' + won(raw) + '이지만 1일 최대 ' + won(r.mx) + '까지만 받아요.';
        return txt;
      }
      function parkValue() {
        if (byTime) return pkFee(rate, minutes());
        if (!pk) return 0;
        var v = parseInt(String(pk.value || '').replace(/[^0-9]/g, ''), 10);
        return isNaN(v) ? 0 : v;
      }
      var mode = 'g';   // g=일반, r=거주자(구민·시민 등). 거주자 요금이 있는 장소에만 선택 버튼이 있다.
      function unitPrice(row) {
        var v = (mode === 'r' && row.hasAttribute('data-pr')) ? row.getAttribute('data-pr') : row.getAttribute('data-p');
        return parseInt(v, 10) || 0;
      }
      function calc() {
        var admit = 0;
        for (var i = 0; i < rows.length; i++) {
          var n = parseInt(rows[i].querySelector('.fee-cnt').textContent, 10) || 0;
          var up = unitPrice(rows[i]);
          admit += n * up;
          var u = rows[i].querySelector('.fee-u');
          if (u) u.textContent = up ? won(up) : '무료';
        }
        var park = parkValue();
        oAdmit.textContent = admit ? won(admit) : '무료';
        oPark.textContent = byTime ? (park ? won(park) : '무료') : (pk ? (park ? won(park) : '0원') : '무료');
        if (byTime) {
          var t = minutes();
          if (oWhy) oWhy.textContent = why(rate, t);
          for (var k = 0; k < chips.length; k++) chips[k].classList.toggle('on', parseInt(chips[k].getAttribute('data-m'), 10) === t);
        }
        oTotal.textContent = (admit + park) ? won(admit + park) : '무료';
      }

      var segs = box.querySelectorAll('.fee-sb');
      for (var s = 0; s < segs.length; s++) {
        segs[s].addEventListener('click', function () {
          mode = this.getAttribute('data-m') === 'r' ? 'r' : 'g';
          for (var q = 0; q < segs.length; q++) segs[q].classList.toggle('on', segs[q] === this);
          calc();
        });
      }
      box.addEventListener('click', function (e) {
        var b = e.target.closest && e.target.closest('.fee-b');
        if (!b || !box.contains(b)) return;
        var cnt = b.parentNode.querySelector('.fee-cnt');
        var n = (parseInt(cnt.textContent, 10) || 0) + (parseInt(b.getAttribute('data-d'), 10) || 0);
        cnt.textContent = Math.max(0, Math.min(20, n));
        calc();
      });
      if (byTime) {
        sh.addEventListener('change', calc);
        sm.addEventListener('change', calc);
        for (var c = 0; c < chips.length; c++) {
          chips[c].addEventListener('click', function () {
            var m = parseInt(this.getAttribute('data-m'), 10) || 0;
            sh.value = String(Math.floor(m / 60));
            sm.value = String(m % 60);
            calc();
          });
        }
      }
      if (pk) {
        pk.addEventListener('input', function () {
          var digits = String(pk.value || '').replace(/[^0-9]/g, '').slice(0, 7);
          if (digits !== pk.value) pk.value = digits;
          calc();
        });
        pk.addEventListener('focus', function () { try { pk.select(); } catch (e) {} });
      }
      calc();
    } catch (e) { /* 실패해도 페이지는 그대로(기본 합계 글자가 남는다) */ }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
