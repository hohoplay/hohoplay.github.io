/*
 * 사진 크게 보기 — 아이랑 장소 상세페이지(/festival/detail/kids-*.html)의 대표 사진과 "📷 사진" 칸 사진을 눌렀을 때
 * 화면 가득 확대해서 한 장씩 넘겨 보는 뷰어.
 *
 * [ADD] 2026-12-08
 *  - 상세페이지에는 사진 <img data-pv="1">, 출처 문구가 든 숨김 칸 <div id="pv-credit" hidden>, 이 파일을 불러오는 <script> 한 줄만 있다.
 *    한 페이지의 data-pv 사진(대표 사진 → 📷 사진 순)을 한 묶음으로 넘겨 본다.
 *  - 넘기기: 화면 ◀ ▶ 버튼 · 키보드 ← → (Home/End) · 휴대폰 좌우 밀기. 닫기: 위쪽 ✕ · Esc · 바깥 어두운 곳.
 *    마지막 사진에서는 아래에 "처음부터 다시 보기"와 "닫기" 버튼이 나온다.
 *  - 사진을 자르지 않고 전체가 보이게 보여 준다(공공누리 3유형 = 변경 금지). 아래에 출처(기관명·저작권 보호정책 링크)를 함께 보여 준다.
 *  - 단독 페이지에서는 브라우저 뒤로가기가 확대 화면만 닫는다. 지도 팝업(detail-sheet.js 의 iframe) 안에서는 뒤로가기를 건드리지 않고
 *    ✕ 로만 닫는다(뒤로가기가 팝업 전체를 닫을 수 있어서).
 *  - 사진을 누를 때만 만들어진다 → 첫 화면 속도·광고·핵심 지표에 영향이 없다. 뷰어 모양·동작을 바꿀 땐 이 파일만 고친다.
 */
(function () {
    'use strict';

    if (!document.querySelector('img[data-pv]')) return;

    var inFrame = (function () { try { return window.self !== window.top; } catch (e) { return true; } })();
    var ov = null, list = [], idx = 0, lastFocus = null, pushed = false, tx = null, prevOverflow = '';

    function collect() {
        var out = [], seen = {};
        [].forEach.call(document.querySelectorAll('img[data-pv]'), function (im) {
            var u = im.currentSrc || im.src;
            if (!u || seen[u]) return;
            seen[u] = 1;
            out.push({ src: u, alt: im.getAttribute('alt') || '' });
        });
        return out;
    }

    function creditHtml() {
        var c = document.getElementById('pv-credit');
        return c ? c.innerHTML : '';
    }

    function css() {
        if (document.getElementById('pv-style')) return;
        var s = document.createElement('style');
        s.id = 'pv-style';
        s.textContent =
            'img[data-pv]{cursor:zoom-in}' +
            '#pv-ov{position:fixed;left:0;top:0;right:0;bottom:0;z-index:2147483000;background:#080c16;display:flex;flex-direction:column;font-family:inherit;color:#fff;-webkit-tap-highlight-color:transparent}' +
            '#pv-ov .pv-top{flex:0 0 auto;display:flex;align-items:center;justify-content:space-between;padding:10px 12px 6px 16px}' +
            '#pv-ov .pv-count{font-size:14px;font-weight:800;letter-spacing:.02em;color:#e2e8f0}' +
            '#pv-ov .pv-x{width:44px;height:44px;border:0;border-radius:50%;background:rgba(255,255,255,.14);color:#fff;font-size:22px;line-height:1;cursor:pointer}' +
            '#pv-ov .pv-stage{position:relative;flex:1 1 auto;min-height:0;display:flex;align-items:center;justify-content:center;padding:0 8px;touch-action:pan-y}' +
            '#pv-ov .pv-img{max-width:100%;max-height:100%;object-fit:contain;display:block;user-select:none;-webkit-user-drag:none}' +
            '#pv-ov .pv-msg{position:absolute;left:0;right:0;top:50%;transform:translateY(-50%);text-align:center;font-size:14px;color:#cbd5e1;pointer-events:none}' +
            '#pv-ov .pv-nav{position:absolute;top:50%;transform:translateY(-50%);width:48px;height:48px;border:0;border-radius:50%;background:rgba(255,255,255,.18);color:#fff;font-size:20px;cursor:pointer}' +
            '#pv-ov .pv-prev{left:10px}#pv-ov .pv-next{right:10px}' +
            '#pv-ov .pv-bot{flex:0 0 auto;padding:8px 16px calc(14px + env(safe-area-inset-bottom,0px));text-align:center}' +
            '#pv-ov .pv-credit{font-size:12px;line-height:1.5;color:#cbd5e1;word-break:keep-all}' +
            '#pv-ov .pv-credit a{color:#e2e8f0;text-decoration:underline}' +
            '#pv-ov .pv-end{display:flex;gap:10px;justify-content:center;margin-top:10px}' +
            '#pv-ov .pv-end button{min-width:120px;height:44px;border-radius:999px;border:1px solid rgba(255,255,255,.35);background:rgba(255,255,255,.12);color:#fff;font-size:14px;font-weight:800;cursor:pointer}' +
            '#pv-ov .pv-end button.pv-primary{background:#fff;color:#0f172a;border-color:#fff}' +
            '#pv-ov button:focus-visible{outline:3px solid #facc15;outline-offset:2px}';
        document.head.appendChild(s);
    }

    function build() {
        css();
        ov = document.createElement('div');
        ov.id = 'pv-ov';
        ov.setAttribute('role', 'dialog');
        ov.setAttribute('aria-modal', 'true');
        ov.setAttribute('aria-label', '사진 크게 보기');
        ov.innerHTML =
            '<div class="pv-top"><div class="pv-count" aria-live="polite"></div><button type="button" class="pv-x" data-pv-act="close" aria-label="닫기">✕</button></div>' +
            '<div class="pv-stage"><img class="pv-img" alt="" draggable="false"><div class="pv-msg"></div>' +
            '<button type="button" class="pv-nav pv-prev" data-pv-act="prev" aria-label="이전 사진">◀</button>' +
            '<button type="button" class="pv-nav pv-next" data-pv-act="next" aria-label="다음 사진">▶</button></div>' +
            '<div class="pv-bot"><div class="pv-credit"></div><div class="pv-end"></div></div>';
        ov.addEventListener('click', function (e) {
            var b = e.target.closest ? e.target.closest('[data-pv-act]') : null;
            if (b) {
                var a = b.getAttribute('data-pv-act');
                if (a === 'close') close();
                else if (a === 'prev') go(idx - 1);
                else if (a === 'next') go(idx + 1);
                else if (a === 'first') go(0);
                return;
            }
            var cl = e.target.classList;
            if (cl && (cl.contains('pv-stage') || cl.contains('pv-top') || cl.contains('pv-bot') || e.target === ov)) close();   // 어두운 바깥을 누르면 닫기
        });
        var stage = ov.querySelector('.pv-stage');
        stage.addEventListener('touchstart', function (e) { tx = e.touches.length === 1 ? { x: e.touches[0].clientX, y: e.touches[0].clientY } : null; }, { passive: true });
        stage.addEventListener('touchend', function (e) {
            if (!tx || !e.changedTouches.length) return;
            var dx = e.changedTouches[0].clientX - tx.x, dy = e.changedTouches[0].clientY - tx.y;
            tx = null;
            if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.4) go(dx < 0 ? idx + 1 : idx - 1);
        }, { passive: true });
        document.body.appendChild(ov);
    }

    function render() {
        var it = list[idx], n = list.length;
        var img = ov.querySelector('.pv-img'), msg = ov.querySelector('.pv-msg');
        msg.textContent = '';
        img.style.visibility = 'visible';
        img.onerror = function () { img.style.visibility = 'hidden'; msg.textContent = '사진을 불러오지 못했어요'; };
        img.alt = it.alt;
        img.src = it.src;
        ov.querySelector('.pv-count').textContent = n > 1 ? (idx + 1) + ' / ' + n : '';
        ov.querySelector('.pv-prev').style.display = idx > 0 ? '' : 'none';
        ov.querySelector('.pv-next').style.display = idx < n - 1 ? '' : 'none';
        ov.querySelector('.pv-credit').innerHTML = creditHtml();
        var end = ov.querySelector('.pv-end');
        end.innerHTML = '';
        if (idx === n - 1) {                                       // 마지막 사진: 처음부터 다시 보기 · 닫기
            if (n > 1) end.innerHTML += '<button type="button" data-pv-act="first">처음부터 다시 보기</button>';
            end.innerHTML += '<button type="button" class="pv-primary" data-pv-act="close">닫기</button>';
        }
        [list[idx - 1], list[idx + 1]].forEach(function (x) { if (x) { var p = new Image(); p.src = x.src; } });   // 앞뒤 사진 미리 받아 두기
    }

    function go(i) {
        if (i < 0 || i > list.length - 1) return;
        idx = i;
        render();
    }

    function onKey(e) {
        if (!ov) return;
        var k = e.key;
        if (k === 'Escape' || k === 'Esc') { e.preventDefault(); close(); }
        else if (k === 'ArrowRight') { e.preventDefault(); go(idx + 1); }
        else if (k === 'ArrowLeft') { e.preventDefault(); go(idx - 1); }
        else if (k === 'Home') { e.preventDefault(); go(0); }
        else if (k === 'End') { e.preventDefault(); go(list.length - 1); }
        else if (k === 'Tab') {                                     // 확대 화면 밖으로 초점이 나가지 않게
            var f = [].filter.call(ov.querySelectorAll('button'), function (b) { return b.offsetParent !== null; });
            if (!f.length) return;
            var first = f[0], last = f[f.length - 1], a = document.activeElement;
            if (e.shiftKey && (a === first || !ov.contains(a))) { e.preventDefault(); last.focus(); }
            else if (!e.shiftKey && (a === last || !ov.contains(a))) { e.preventDefault(); first.focus(); }
        }
    }

    function open(startSrc) {
        list = collect();
        if (!list.length) return;
        idx = 0;
        for (var i = 0; i < list.length; i++) if (list[i].src === startSrc) { idx = i; break; }
        if (!ov) build();
        lastFocus = document.activeElement;
        prevOverflow = document.documentElement.style.overflow;
        document.documentElement.style.overflow = 'hidden';
        ov.style.display = 'flex';
        render();
        document.addEventListener('keydown', onKey, true);
        if (!inFrame) { try { history.pushState({ pv: 1 }, ''); pushed = true; } catch (e) { pushed = false; } }
        var x = ov.querySelector('.pv-x'); if (x) x.focus();
    }

    function close(fromPop) {
        if (!ov || ov.style.display === 'none') return;
        ov.style.display = 'none';
        ov.querySelector('.pv-img').removeAttribute('src');
        document.documentElement.style.overflow = prevOverflow;
        document.removeEventListener('keydown', onKey, true);
        if (pushed) { pushed = false; if (!fromPop) { try { history.back(); } catch (e) {} } }
        if (lastFocus && lastFocus.focus) { try { lastFocus.focus(); } catch (e) {} }
    }

    window.addEventListener('popstate', function () {
        if (ov && ov.style.display !== 'none') { pushed = false; close(true); }
    });

    document.addEventListener('click', function (e) {
        var im = e.target.closest ? e.target.closest('img[data-pv]') : null;
        if (!im) return;
        e.preventDefault();
        open(im.currentSrc || im.src);
    });
    document.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter' && e.key !== ' ') return;
        var im = e.target && e.target.matches && e.target.matches('img[data-pv]') ? e.target : null;
        if (!im) return;
        e.preventDefault();
        open(im.currentSrc || im.src);
    });
})();
