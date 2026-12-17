/* 주차요금 계산기 — 아이랑 나들이 장소 상세페이지(festival/detail/kids-*.html, 지도 팝업 포함)의 "🧮 주차요금 계산기"를 움직인다. (2026-12-17)
   - 마크업은 scripts/generate_kids_detail_pages.py 가 만든다(#pk-calc, data-rate = 요금 규칙).
   - 규칙: 최초 fm분 이내 0원 → 기본 bm분까지 bf원 → 이후 um분마다 uf원(올림) → 1일 최대 mx원을 넘지 않음. (생성 스크립트의 _pk_fee 와 같은 식)
   - 서버·저장 없이 이 페이지 안에서만 계산한다. 스크립트가 안 돌아도 기본(1시간) 요금이 글자로 보인다. */
(function () {
  'use strict';
  function won(n) { return Number(n).toLocaleString('ko-KR') + '원'; }
  function label(m) {
    var h = Math.floor(m / 60), mm = m % 60;
    return (h ? h + '시간' : '') + (mm ? (h ? ' ' : '') + mm + '분' : '') || '0분';
  }
  function fee(r, t) {
    if (t <= 0) return 0;
    if (r.fm && t <= r.fm) return 0;
    var f = r.bf || 0;
    if (r.um && t > (r.bm || 0)) f += Math.ceil((t - (r.bm || 0)) / r.um) * (r.uf || 0);
    if (r.mx) f = Math.min(f, r.mx);
    return f;
  }
  function why(r, t) {
    if (t <= 0) return '주차 시간을 골라 주세요.';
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
    var txt = parts.join(' + ');
    if (r.mx && raw > r.mx) txt += ' → 합계 ' + won(raw) + '이지만 1일 최대 ' + won(r.mx) + '까지만 받아요.';
    return txt;
  }

  function init() {
    try {
      var box = document.getElementById('pk-calc');
      if (!box || box.getAttribute('data-ready')) return;
      var r = JSON.parse(box.getAttribute('data-rate') || '{}');
      var sh = box.querySelector('.pk-h'), sm = box.querySelector('.pk-m');
      var oTime = box.querySelector('.pk-o-time'), oFee = box.querySelector('.pk-o-fee'), oWhy = box.querySelector('.pk-o-why');
      var chips = box.querySelectorAll('.pk-chip');
      if (!sh || !sm || !oTime || !oFee || !oWhy) return;
      box.setAttribute('data-ready', '1');

      function minutes() { return (parseInt(sh.value, 10) || 0) * 60 + (parseInt(sm.value, 10) || 0); }
      function calc() {
        var t = minutes(), f = fee(r, t);
        oTime.textContent = '주차 ' + label(t);
        oFee.textContent = f ? won(f) : '무료';
        oWhy.textContent = why(r, t);
        for (var i = 0; i < chips.length; i++) chips[i].classList.toggle('on', parseInt(chips[i].getAttribute('data-m'), 10) === t);
      }
      sh.addEventListener('change', calc);
      sm.addEventListener('change', calc);
      for (var i = 0; i < chips.length; i++) {
        chips[i].addEventListener('click', function () {
          var m = parseInt(this.getAttribute('data-m'), 10) || 0;
          sh.value = String(Math.floor(m / 60));
          sm.value = String(m % 60);
          calc();
        });
      }
      calc();
    } catch (e) { /* 실패해도 기본(1시간) 요금 글자가 그대로 남는다 */ }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
