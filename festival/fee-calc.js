/* 이용요금 계산기 — 아이랑 나들이 장소 상세페이지(festival/detail/kids-*.html, 지도 팝업 포함)의 "💰 인원별 이용요금 / 🧮 이용요금 계산기" 칸을 움직인다. (2026-12-17)
   - 마크업은 scripts/generate_kids_detail_pages.py 가 만든다(.fee-calc). 각 대상 줄(.fee-row)의 data-p 가 1명 금액, +/- 버튼이 인원을 바꾼다.
   - 이용요금(대상별 금액×인원) + 주차요금(직접 입력 또는 고정) = 합계. 서버·저장 없이 이 페이지 안에서만 계산한다.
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

      function parkValue() {
        if (!pk) return 0;
        var v = parseInt(String(pk.value || '').replace(/[^0-9]/g, ''), 10);
        return isNaN(v) ? 0 : v;
      }
      function calc() {
        var admit = 0;
        for (var i = 0; i < rows.length; i++) {
          var n = parseInt(rows[i].querySelector('.fee-cnt').textContent, 10) || 0;
          admit += n * (parseInt(rows[i].getAttribute('data-p'), 10) || 0);
        }
        var park = parkValue();
        oAdmit.textContent = admit ? won(admit) : '무료';
        oPark.textContent = pk ? (park ? won(park) : '0원') : '무료';
        oTotal.textContent = (admit + park) ? won(admit + park) : '무료';
      }

      box.addEventListener('click', function (e) {
        var b = e.target.closest && e.target.closest('.fee-b');
        if (!b || !box.contains(b)) return;
        var cnt = b.parentNode.querySelector('.fee-cnt');
        var n = (parseInt(cnt.textContent, 10) || 0) + (parseInt(b.getAttribute('data-d'), 10) || 0);
        cnt.textContent = Math.max(0, Math.min(20, n));
        calc();
      });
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
