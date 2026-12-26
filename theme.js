/* HOHO PLAY 다크 모드 — /theme.js
 * 켜는 곳: footer.html 의 숨은 이미지 onload (nav-mega.js 와 같은 방식). 지워도 사이트는 정상 동작하고 라이트 모드로만 보임.
 * 적용 범위: 아래 ALLOW 에 있는 페이지만(홈·약관류·고객센터·매거진·나들이 도구·운세·게임). 나들이 지도·장소 상세·축제 포스터 등은 아무것도 바꾸지 않음.
 * 게임 화면(#play-game 바로 다음 블록)은 색을 건드리지 않음. 도구·운세·게임 페이지는 페이지 CSS를 읽어 어두운 버전을 즉석에서 만들어 <style id="hp-dyn"> 에 넣음.
 * 저장: localStorage 'hp-theme' = 'dark' | 'light' (기본은 라이트). */
(function () {
  if (window.__hpTheme) return;
  window.__hpTheme = 1;
  var V = '20261214a';
  var p = location.pathname;
  var ALLOW = [
    /^\/(index\.html)?$/,                                           // 홈
    /^\/(terms|privacy|about|partner|contact|guide)\/(index\.html)?$/,  // 약관·방침·소개·제휴·문의·FAQ
    /^\/blog\/(index\.html)?$/,                                     // 고객센터
    /^\/blog\/(posts|magazine)\//,                                  // 커뮤니티 글·호호 매거진
    /^\/festival\/(tools|worldcup|roulette|pick|camping-worldcup|today-outing|today-game|poster|plan-guide)\.html$/,   // 나들이 도구·포스터·일정표
    /^\/festival\/(index\.html)?$/,                                  // 아이랑 나들이(코스 추천·목록). 지도(map.html)·장소 상세는 제외
    /^\/(fortune|dream)\//,                                         // 운세
    /^\/(game|vote)\/(index\.html)?$/,                              // 게임 목록·투표
    /^\/quiz\/([a-z]+\/)?(index\.html)?$/,                          // 상식테스트(허브 /quiz/ 와 주제별 /quiz/general/ 등)
    /^\/psy\/([a-z0-9]+\/)?(index\.html)?$/,                                           // 심리테스트
    /^\/(mgame\d+|hoya-typing-rpg|hoho-typing-fps|hoho-tile-match|word-puzzle-dungeon|jelly-pop-7|hoya-proverb-typing|hoho-run|hoho-racing|hoho-dash|hoho-cherry-blossom-typing)\.html$/   // 게임 페이지
  ];
  var ok = false;
  for (var i = 0; i < ALLOW.length; i++) { if (ALLOW[i].test(p)) { ok = true; break; } }
  var root = document.documentElement;
  if (!ok) { root.classList.remove('hp-dark', 'hp-wait'); return; }
  var LEGACY = (ALLOW[0].test(p) || ALLOW[1].test(p) || ALLOW[2].test(p) || ALLOW[3].test(p)) && !/^\/partner\//.test(p);   // 제휴 페이지는 CSS를 스크립트로 넣어서 즉석 변환 쪽   // 처음 적용한 글 페이지는 theme.css 로, 나머지(도구·운세·게임)는 페이지의 CSS를 읽어 즉석에서 변환

  var KEY = 'hp-theme';
  function get() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function put(v) { try { localStorage.setItem(KEY, v); } catch (e) {} }

  if (!document.querySelector('link[href^="/theme.css"]')) {
    var l = document.createElement('link');
    l.rel = 'stylesheet'; l.href = '/theme.css?v=' + V;
    document.head.appendChild(l);
  }

  var btn = null;
  var MOON = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>';
  var SUN = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';

  function isDark() { return root.classList.contains('hp-dark'); }

  /* ── 글 안에 직접 적힌 색(style="...")도 어둡게: 연한 배경은 어둡게, 진한 글자는 밝게. 원래 style 은 data-hp-os 에 보관했다가 라이트로 돌아올 때 되살림 ── */
  function parseColor(c) {
    var m = /^rgba?\(\s*(\d+)[ ,]+(\d+)[ ,]+(\d+)(?:[ ,/]+([\d.]+))?\s*\)$/.exec((c || '').trim());
    return m ? [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]] : null;
  }
  function lum(r, g, b) { return 0.2126 * r / 255 + 0.7152 * g / 255 + 0.0722 * b / 255; }
  function hsl(r, g, b) {
    r /= 255; g /= 255; b /= 255;
    var mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, h = 0, s = 0, d = mx - mn;
    if (d) {
      s = l > 0.5 ? d / (2 - mx - mn) : d / (mx + mn);
      h = mx === r ? ((g - b) / d + (g < b ? 6 : 0)) : mx === g ? ((b - r) / d + 2) : ((r - g) / d + 4);
      h /= 6;
    }
    return [h, s, l];
  }
  function toRgb(h, s, l) {
    function f(p, q, t) { if (t < 0) t += 1; if (t > 1) t -= 1; return t < 1 / 6 ? p + (q - p) * 6 * t : t < 1 / 2 ? q : t < 2 / 3 ? p + (q - p) * (2 / 3 - t) * 6 : p; }
    var q = l < 0.5 ? l * (1 + s) : l + s - l * s, p = 2 * l - q;
    return [Math.round(f(p, q, h + 1 / 3) * 255), Math.round(f(p, q, h) * 255), Math.round(f(p, q, h - 1 / 3) * 255)];
  }
  function out(rgb, a) { return a < 1 ? 'rgba(' + rgb[0] + ',' + rgb[1] + ',' + rgb[2] + ',' + a + ')' : 'rgb(' + rgb[0] + ',' + rgb[1] + ',' + rgb[2] + ')'; }
  function isVivid(x) { var v = hsl(x[0], x[1], x[2]); return v[1] >= 0.6 && v[2] >= 0.35 && v[2] <= 0.75; }   // 노랑·초록 버튼 같은 선명한 브랜드색
  function darkBg(c) {                      // 연한 배경 → 어두운 배경(색상은 살짝 유지)
    var x = parseColor(c); if (!x || x[3] < 0.3) return null;
    if (lum(x[0], x[1], x[2]) <= 0.6) return null;
    if (isVivid(x)) return null;
    var v = hsl(x[0], x[1], x[2]), neutral = Math.max(x[0], x[1], x[2]) - Math.min(x[0], x[1], x[2]) < 22;
    return out(neutral ? toRgb(222 / 360, 0.32, 0.11 + (1 - v[2]) * 0.6) : toRgb(v[0], Math.min(v[1] * 0.55, 0.45), 0.13 + (1 - v[2]) * 1.4), x[3]);
  }
  function lightText(c) {                   // 진한 글자 → 밝은 글자(일반 글자는 거의 흰색)
    var x = parseColor(c); if (!x || x[3] < 0.5) return null;
    var L = lum(x[0], x[1], x[2]);
    var v = hsl(x[0], x[1], x[2]), neutral = Math.max(x[0], x[1], x[2]) - Math.min(x[0], x[1], x[2]) < 42;
    if (neutral) {
      if (L >= 0.55) return null;
      return out(L < 0.30 ? [241, 245, 249] : L < 0.40 ? [226, 232, 240] : [203, 213, 225], x[3]);
    }
    if (L >= 0.50) return null;
    var nl = Math.min(0.95, Math.max(0.74, 1.1 - v[2]));
    return out(toRgb(v[0], Math.min(v[1], 0.9) * 0.9, nl), x[3]);
  }
  function darkBorder(c) {
    var x = parseColor(c); if (!x || x[3] < 0.3) return null;
    if (lum(x[0], x[1], x[2]) <= 0.78) return null;
    var v = hsl(x[0], x[1], x[2]), neutral = Math.max(x[0], x[1], x[2]) - Math.min(x[0], x[1], x[2]) < 28;
    return out(neutral ? toRgb(222 / 360, 0.25, 0.22) : toRgb(v[0], Math.min(v[1] * 0.5, 0.4), 0.28), x[3]);
  }
  function mapGradient(g) {
    var ch = false;
    var r = g.replace(/rgba?\([^)]*\)/g, function (t) { var d = darkBg(t); if (d) { ch = true; return d; } return t; });
    return ch ? r : null;
  }
  /* ── 페이지 자체 CSS(<style>·스크립트로 넣는 CSS·:root 변수)를 읽어 어두운 버전을 만들어 <style id="hp-dyn"> 에 넣음 ── */
  var dynEl = null, dynDone = [];
  function tokColor(t) { return t === 'white' ? [255, 255, 255, 1] : parseColor(t); }
  function mapTokens(val, fn) {
    var ch = false;
    var r = val.replace(/rgba?\([^)]*\)|\bwhite\b/g, function (t) {
      var d = fn(t === 'white' ? 'rgb(255,255,255)' : t); if (d) { ch = true; return d; } return t;
    });
    return ch ? r : null;
  }
  var DYN_PROPS = { 'background': 'bg', 'background-color': 'bg', 'color': 'tx', 'border': 'bd', 'border-color': 'bd', 'border-top': 'bd', 'border-bottom': 'bd', 'border-left': 'bd', 'border-right': 'bd', 'border-top-color': 'bd', 'border-bottom-color': 'bd', 'border-left-color': 'bd', 'border-right-color': 'bd', 'outline': 'bd' };
  var VAR_TXT_SKIP = /bg|surface|fill|panel|card|btn|button|shadow|grad|bar|tile|cell|board/i;
  var VAR_BG_LIKE = /bg|background|surface|card|panel|line|border|bd|soft|pale|tint|paper|white|light|wash|fill/i;
  var VAR_TX_LIKE = /(^|-)(pd|tx|text|ink|fg|dark|title|head|heading|body|font|muted|sub|strong)(-|$)/i;
  function mapVar(name, val) {
    var hx = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(val);
    if (hx) { var h6 = hx[1].length === 3 ? hx[1].replace(/./g, '$&$&') : hx[1]; val = 'rgb(' + parseInt(h6.substr(0, 2), 16) + ',' + parseInt(h6.substr(2, 2), 16) + ',' + parseInt(h6.substr(4, 2), 16) + ')'; }
    var x = parseColor(val); if (!x || x[3] < 0.5) return null;
    var L = lum(x[0], x[1], x[2]);
    if (L > 0.6 && VAR_BG_LIKE.test(name) && !/text|tx|ink|fg|font/i.test(name)) return /line|border|bd|stroke|divid/i.test(name) ? darkBorder(val) || darkBg(val) : darkBg(val);
    if (L < 0.25 && VAR_TX_LIKE.test(name) && !VAR_TXT_SKIP.test(name)) return lightText(val);
    return null;
  }
  var rootVars = null;
  function hexRgb(v) {
    var hx = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec((v || '').trim()); if (!hx) return v;
    var h6 = hx[1].length === 3 ? hx[1].replace(/./g, '$&$&') : hx[1];
    return 'rgb(' + parseInt(h6.substr(0, 2), 16) + ',' + parseInt(h6.substr(2, 2), 16) + ',' + parseInt(h6.substr(4, 2), 16) + ')';
  }
  function collectRootVars() {              // 페이지의 :root { --이름: 색 } 를 모아 둠(var(--이름)을 실제 색으로 바꿔서 변환하려고)
    rootVars = {};
    var sheets = document.styleSheets;
    for (var i = 0; i < sheets.length; i++) {
      var rules; try { rules = sheets[i].cssRules; } catch (e) { continue; }
      if (!rules) continue;
      for (var k = 0; k < rules.length; k++) {
        var r = rules[k]; if (r.type !== 1 || !/^(:root|html)$/.test((r.selectorText || '').trim())) continue;
        for (var j = 0; j < r.style.length; j++) { var n = r.style[j]; if (n.indexOf('--') === 0) rootVars[n] = hexRgb(r.style.getPropertyValue(n)); }
      }
    }
  }
  function resolveVars(v) {
    return v.replace(/var\(\s*(--[\w-]+)\s*(?:,[^)]*)?\)/g, function (m, n) { return rootVars && rootVars[n] ? rootVars[n] : m; });
  }
  function ruleText(rule, out) {
    if (rule.type === 1) {                                           // 일반 규칙
      var sel = rule.selectorText || '', st = rule.style, decl = [], vars = [];
      if (/::-webkit|::selection|\.bn-|@/.test(sel)) return;
      var isRoot = /^(:root|html)$/.test(sel.trim());
      var keepTx = false, bgv = resolveVars(st.getPropertyValue('background-color') + ' ' + st.getPropertyValue('background'));
      bgv.replace(/rgba?\([^)]*\)/g, function (t) { var cc = parseColor(t); if (cc && cc[3] > 0.5 && isVivid(cc)) keepTx = true; return t; });
      if (/var\(/.test(bgv)) keepTx = true;   // 풀 수 없는 변수 배경이면 글자색도 그대로
      for (var i = 0; i < st.length; i++) {
        var pn = st[i], pv = st.getPropertyValue(pn);
        if (!pv) continue;
        if (/var\(/.test(pv) && DYN_PROPS[pn]) pv = resolveVars(pv);
        if (/var\(/.test(pv)) continue;
        if (isRoot && pn.indexOf('--') === 0) { var mv = mapVar(pn, pv.trim()); if (mv) vars.push(pn + ':' + mv); continue; }
        var kind = DYN_PROPS[pn]; if (!kind) continue;
        if (kind === 'tx' && keepTx) continue;
        var nv = mapTokens(pv, function (t) {
          var c = tokColor(t); if (!c) return null;
          return kind === 'bg' ? darkBg(t) : kind === 'tx' ? lightText(t) : darkBorder(t);
        });
        if (nv) decl.push(pn + ':' + nv + '!important');
      }
      if (vars.length) out.push('html.hp-dark{' + vars.join(';') + '}');
      if (decl.length && !isRoot) {
        var parts = sel.split(','), pref = [];
        for (var k = 0; k < parts.length; k++) {
          var q = parts[k].trim().replace(/^html\s+/, ''); if (!q || q === 'html' || q === ':root') continue;
          var pe = q.search(/::|:(before|after|first-line|first-letter)\b/), NOT = ':not([data-hp-stage]):not([data-hp-stage] *)';
          pref.push('html.hp-dark ' + (pe >= 0 ? q.slice(0, pe) + NOT + q.slice(pe) : q + NOT));     // 게임 화면(#play-game 다음 블록)은 그대로 둠
        }
        if (pref.length) out.push(pref.join(',') + '{' + decl.join(';') + '}');
      }
    } else if ((rule.type === 4 || rule.type === 12) && rule.cssRules) {   // @media / @supports
      var inner = [];
      for (var j = 0; j < rule.cssRules.length; j++) ruleText(rule.cssRules[j], inner);
      if (inner.length) out.push((rule.type === 4 ? '@media ' : '@supports ') + (rule.conditionText || (rule.media && rule.media.mediaText) || '') + '{' + inner.join('') + '}');
    }
  }
  function markStage() {                   // 색을 건드리지 않을 곳: 게임 화면(#play-game 다음 블록), 아이랑 나들이의 카카오 지도(#pcmap)
    var g = document.getElementById('play-game'); if (g && g.nextElementSibling) g.nextElementSibling.setAttribute('data-hp-stage', '1');
    var m = document.getElementById('pcmap'); if (m) m.setAttribute('data-hp-stage', '1');
  }
  function dynAll() {
    if (LEGACY || !isDark()) return;
    markStage();
    if (!rootVars) collectRootVars();
    var sheets = document.styleSheets, add = [];
    for (var i = 0; i < sheets.length; i++) {
      var sh = sheets[i], node = sh.ownerNode;
      if (dynDone.indexOf(sh) >= 0) continue;
      if (node && (node.id === 'hp-dyn' || node.getAttribute && /^\/theme\.css/.test(node.getAttribute('href') || ''))) { dynDone.push(sh); continue; }
      var rules; try { rules = sh.cssRules; } catch (e) { dynDone.push(sh); continue; }       // 다른 사이트 CSS는 읽을 수 없음
      if (!rules) continue;
      if (node && node.tagName === 'STYLE' && /--tw-/.test(node.textContent || '') && /tailwind/i.test(node.textContent || '')) { dynDone.push(sh); continue; }   // Tailwind 는 theme.css 가 처리
      dynDone.push(sh);
      for (var k = 0; k < rules.length; k++) ruleText(rules[k], add);
    }
    if (!add.length) return;
    if (!dynEl) { dynEl = document.createElement('style'); dynEl.id = 'hp-dyn'; document.head.appendChild(dynEl); }
    dynEl.appendChild(document.createTextNode(add.join('\n')));
  }
  function dynClear() { if (dynEl) { dynEl.textContent = ''; } dynDone = []; if (dynEl) dynDone.push(dynEl.sheet); }
  var SKIP = 'ins,iframe,svg,footer,#footer-placeholder,.hpb-panel,.hp-theme-btn,script,style,[data-hp-stage]';
  function fixEl(el) {
    if (!el || el.nodeType !== 1 || !el.hasAttribute('style') || el.hasAttribute('data-hp-os')) return;
    if (el.closest && el.closest(SKIP)) return;
    var st = el.style, orig = el.getAttribute('style'), set = [];
    var bg = st.backgroundColor, nbg = bg ? darkBg(bg) : null;
    if (nbg) set.push(['background-color', nbg]);
    var bi = st.backgroundImage;
    if (bi && /gradient/.test(bi)) { var g = mapGradient(bi); if (g) set.push(['background-image', g]); }
    var effBg = nbg || bg, ex = effBg ? parseColor(effBg) : null;
    var onLightFill = ex && ex[3] > 0.5 && lum(ex[0], ex[1], ex[2]) > 0.45;       // 노랑 버튼처럼 밝은 면 위의 글자는 그대로
    if (st.color && !onLightFill) { var tc = lightText(st.color); if (tc) set.push(['color', tc]); }
    ['Top', 'Right', 'Bottom', 'Left'].forEach(function (s) {
      var bc = st['border' + s + 'Color']; if (bc && st['border' + s + 'Style'] !== 'none' && st['border' + s + 'Width'] !== '0px') { var nb = darkBorder(bc); if (nb) set.push(['border-' + s.toLowerCase() + '-color', nb]); }
    });
    if (!set.length) return;
    el.setAttribute('data-hp-os', orig);
    set.forEach(function (p) { st.setProperty(p[0], p[1], 'important'); });
    el.__hpMine = el.getAttribute('style');
  }
  function fixTree(node) {
    if (!node || node.nodeType !== 1) return;
    fixEl(node);
    var all = node.querySelectorAll ? node.querySelectorAll('[style]') : [];
    for (var i = 0; i < all.length; i++) fixEl(all[i]);    markLinks(node);
  }
  var LKSKIP = 'header,footer,nav,#footer-placeholder,.hpbn,.hpb-panel,.hp-theme-btn,.bn-cta,script,style,ins,iframe,svg,[data-hp-stage]';
  function markLinks(node) {                // 문장 속 파랑·보라 글자 링크 → 진한 주황(.hp-lk). 버튼·카드형 링크는 제외
    var as = node.querySelectorAll ? Array.prototype.slice.call(node.querySelectorAll('a[href]')) : [];
    if (node.tagName === 'A') as.push(node);
    for (var i = 0; i < as.length; i++) {
      var a = as[i];
      if (a.closest && a.closest(LKSKIP)) continue;
      var cs = getComputedStyle(a), c = parseColor(cs.color), ok = false;
      if (c && cs.display === 'inline') {
        var h = hsl(c[0], c[1], c[2]), hue = h[0] * 360, bg = parseColor(cs.backgroundColor);
        ok = (a.classList.contains('hp-lk') || (h[1] >= 0.25 && hue >= 190 && hue <= 300)) &&
             !(bg && bg[3] > 0.05) && cs.backgroundImage === 'none' &&
             !(parseFloat(cs.borderTopWidth) > 0 && cs.borderTopStyle !== 'none') &&
             !(a.querySelector && a.querySelector('div,p,img,h1,h2,h3,h4,ul'));
      }
      a.classList.toggle('hp-lk', ok);
    }
  }
  function restoreAll() {
    var all = document.querySelectorAll('[data-hp-os]');
    for (var i = 0; i < all.length; i++) { all[i].setAttribute('style', all[i].getAttribute('data-hp-os')); all[i].removeAttribute('data-hp-os'); }    dynClear();
    var lk = document.querySelectorAll('.hp-lk');
    for (var j = 0; j < lk.length; j++) lk[j].classList.remove('hp-lk');
  }
  var mo = null, moTimer = 0, pending = [];
  var headMo = null, headTimer = 0;
  function watchHead() {                    // 스크립트가 나중에 <head> 에 넣는 <style> 도 변환
    if (LEGACY || headMo || !window.MutationObserver || !document.head) return;
    headMo = new MutationObserver(function () { clearTimeout(headTimer); headTimer = setTimeout(dynAll, 30); });
    headMo.observe(document.head, { childList: true });
  }
  function startWatch() {
    watchHead();
    dynAll();
    fixTree(document.body);
    if (mo || !window.MutationObserver) return;
    var pendAttr = [];
    mo = new MutationObserver(function (list) {
      if (!isDark()) return;
      for (var i = 0; i < list.length; i++) {
        var r = list[i], tg = r.target;
        if (tg && tg.closest && tg.closest('[data-hp-stage]')) continue;
        if (r.type === 'attributes') {                                   // 스크립트가 style 을 바꿈(선택 버튼 등) → 다시 어둡게
          if (tg.hasAttribute('data-hp-os') && tg.getAttribute('style') === tg.__hpMine) continue;   // 우리가 바꾼 것
          pendAttr.push(tg); continue;
        }
        for (var j = 0; j < r.addedNodes.length; j++) pending.push(r.addedNodes[j]);
      }
      clearTimeout(moTimer);
      moTimer = setTimeout(function () {
        var p = pending, pa = pendAttr; pending = []; pendAttr = []; dynAll();
        for (var k = 0; k < p.length; k++) fixTree(p[k]);
        for (var m = 0; m < pa.length; m++) { if (pa[m].hasAttribute('data-hp-os')) pa[m].removeAttribute('data-hp-os'); fixEl(pa[m]); }
      }, 60);
    });
    mo.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['style'] });
  }
  function recheck() { if (isDark() && document.body) markLinks(document.body); }
  function syncInline() { if (isDark()) { if (document.body) { startWatch(); setTimeout(recheck, 900); setTimeout(recheck, 2800); } } else restoreAll(); }
  function paint() {
    var on = isDark();
    var m = document.querySelector('meta[name="theme-color"]');
    if (on) {
      if (!m) { m = document.createElement('meta'); m.name = 'theme-color'; m.setAttribute('data-hp', '1'); document.head.appendChild(m); }
      m.setAttribute('content', '#0b1120');
    } else if (m && m.getAttribute('data-hp')) { m.parentNode.removeChild(m); }
    if (!btn) return;
    btn.innerHTML = on ? SUN : MOON;
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    btn.setAttribute('aria-label', on ? '라이트 모드로 바꾸기' : '다크 모드로 바꾸기');
    btn.title = on ? '라이트 모드' : '다크 모드';
  }
  function set(on) { root.classList.toggle('hp-dark', on); if (!on) root.classList.remove('hp-wait'); put(on ? 'dark' : 'light'); paint(); syncInline(); }

  root.classList.toggle('hp-dark', get() === 'dark');

  function makeBtn() {
    var b = document.createElement('button');
    b.type = 'button'; b.id = 'hp-theme-btn'; b.className = 'hp-theme-btn';
    b.addEventListener('click', function () { set(!isDark()); });
    return b;
  }
  function place() {
    if (document.getElementById('hp-theme-btn')) return true;
    var anchor = document.getElementById('hpb-btn') || document.getElementById('nt-btn');   // 벨 바로 앞에 붙임
    if (!anchor || !anchor.parentNode) return false;
    btn = makeBtn();
    anchor.parentNode.insertBefore(btn, anchor);
    document.documentElement.classList.add('hp-has-toggle');
    paint();
    return true;
  }
  function fallback() {                                              // 벨을 못 찾으면 화면 왼쪽 아래에 작은 버튼
    if (document.getElementById('hp-theme-btn')) return;
    btn = makeBtn(); btn.classList.add('hp-theme-float');
    document.body.appendChild(btn); paint();
  }
  var tries = 0;
  (function wait() {
    if (place()) return;
    if (++tries > 60) { fallback(); return; }                        // [FIX] 2026-12-24 처음 1초는 0.05초 간격(벨이 달리자마자 달 버튼도 붙게) × 20 + 0.25초 × 40 = 약 11초
    setTimeout(wait, tries <= 20 ? 50 : 250);
  })();
  paint();
  if (document.body) syncInline(); else document.addEventListener('DOMContentLoaded', syncInline);

  /* ── 페이지 머리말의 짧은 코드가 다크 모드 방문자에게 'hp-wait'(본문 잠깐 숨김, 배경만 어둡게)를 걸어 둠 → 변환이 끝나면 보여 줘서 흰 화면이 안 비치게 함 ── */
  function reveal() { root.classList.remove('hp-wait'); }
  if (root.classList.contains('hp-wait')) {
    if (!isDark()) reveal();
    else {
      var shown = false;
      var go = function () { if (shown) return; shown = true; if (document.body) syncInline(); (window.requestAnimationFrame || setTimeout)(function () { (window.requestAnimationFrame || setTimeout)(reveal); }); };
      if (document.readyState === 'complete') go(); else { window.addEventListener('load', go); setTimeout(go, 1500); }
    }
  }
})();
