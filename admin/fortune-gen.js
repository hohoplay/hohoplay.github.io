/* 호호플레이 관리자 — 운세·사주 글 만들기 (2026-12-23)
   네이버 블로그 글 → 스레드용 → 인스타용을 한 번에 만든다. 서버·API 없이 이 브라우저에서만 계산한다.
   - 별자리: 한국시간 정오의 달·태양 위치(저정밀 천문식, 오차 약 0.1도)와 12별자리가 이루는 각도로 풀이
   - 띠: 일진·월건·세운(60갑자)과 각 띠의 지지 관계(육합·삼합·충·형·해), 오행의 상생·상극으로 풀이
   - 사주: 세운(해마다 12띠 운세·삼재), 출생년별(연주·납음오행) 풀이, 12띠 기질·궁합
   점성술·명리는 재미용 참고 자료이며, 같은 날짜·같은 설정이면 같은 글이 나온다("다른 문장으로"는 문장 선택만 바꾼다). */
(function () {
  'use strict';
  /* ───────── 천문·간지 계산 (서버·API 없이 브라우저에서만) ───────── */
  var D2R = Math.PI / 180;
  function rev(x) { return x - Math.floor(x / 360) * 360; }
  function sinD(x) { return Math.sin(x * D2R); }
  function cosD(x) { return Math.cos(x * D2R); }
  function atan2D(y, x) { return Math.atan2(y, x) / D2R; }
  // 한국시간(KST) 날짜·시각 → 계산용 일수(Schlyter). 입력은 KST 연·월·일·시.
  function dnum(y, m, d, kstH) {
    var utH = kstH - 9, dd = d + utH / 24;
    return 367 * y - Math.floor(7 * (y + Math.floor((m + 9) / 12)) / 4) + Math.floor(275 * m / 9) + dd - 730530;
  }
  function sunMoon(dn) {
    var ws = 282.9404 + 4.70935e-5 * dn, es = 0.016709 - 1.151e-9 * dn, Ms = rev(356.0470 + 0.9856002585 * dn);
    var Es = Ms + es * (180 / Math.PI) * sinD(Ms) * (1 + es * cosD(Ms));
    var xv = cosD(Es) - es, yv = Math.sqrt(1 - es * es) * sinD(Es), vs = atan2D(yv, xv);
    var sunLon = rev(vs + ws);
    var N = rev(125.1228 - 0.0529538083 * dn), inc = 5.1454, w = rev(318.0634 + 0.1643573223 * dn), a = 60.2666, e = 0.0549, M = rev(115.3654 + 13.0649929509 * dn);
    var E = M + e * (180 / Math.PI) * sinD(M) * (1 + e * cosD(M)), k;
    for (k = 0; k < 8; k++) { var dE = (E - e * (180 / Math.PI) * sinD(E) - M) / (1 - e * cosD(E)); E -= dE; if (Math.abs(dE) < 0.0005) break; }
    var xm = a * (cosD(E) - e), ym = a * Math.sqrt(1 - e * e) * sinD(E), v = atan2D(ym, xm), r = Math.sqrt(xm * xm + ym * ym);
    var xh = r * (cosD(N) * cosD(v + w) - sinD(N) * sinD(v + w) * cosD(inc)), yh = r * (sinD(N) * cosD(v + w) + cosD(N) * sinD(v + w) * cosD(inc));
    var lon = atan2D(yh, xh);
    var Lm = rev(M + w + N), Ls = rev(Ms + ws), D = Lm - Ls, F = Lm - N;
    lon += -1.274 * sinD(M - 2 * D) + 0.658 * sinD(2 * D) - 0.186 * sinD(Ms) - 0.059 * sinD(2 * M - 2 * D) - 0.057 * sinD(M - 2 * D + Ms) + 0.053 * sinD(M + 2 * D) + 0.046 * sinD(2 * D - Ms) + 0.041 * sinD(M - Ms) - 0.035 * sinD(D) - 0.031 * sinD(M + Ms) - 0.015 * sinD(2 * F - 2 * D) + 0.011 * sinD(M - 4 * D);
    return { sun: sunLon, moon: rev(lon) };
  }
  function skyAt(y, m, d, h) { return sunMoon(dnum(y, m, d, h)); }
  function signOf(lon) { return Math.floor(rev(lon) / 30); }
  function elongOf(s) { return rev(s.moon - s.sun); }
  var PHASES = ['신월(삭)', '초승달', '상현달', '차오르는 달', '보름달', '기울어 가는 달', '하현달', '그믐달'];
  function phaseName(el) { return PHASES[Math.floor(rev(el + 22.5) / 45) % 8]; }

  // 날짜 도구(모두 한국시간 기준 연·월·일 숫자로 다룬다)
  function kstToday() { var n = new Date(Date.now() + 9 * 3600000); return { y: n.getUTCFullYear(), m: n.getUTCMonth() + 1, d: n.getUTCDate() }; }
  function addDays(o, n) { var t = new Date(Date.UTC(o.y, o.m - 1, o.d + n)); return { y: t.getUTCFullYear(), m: t.getUTCMonth() + 1, d: t.getUTCDate() }; }
  function dowOf(o) { return new Date(Date.UTC(o.y, o.m - 1, o.d)).getUTCDay(); }
  var DOW = ['일', '월', '화', '수', '목', '금', '토'];
  function dim(y, m) { return new Date(Date.UTC(y, m, 0)).getUTCDate(); }
  function mdStr(o) { return o.m + '월 ' + o.d + '일'; }

  // 간지
  function jdn(y, m, d) { var a = Math.floor((14 - m) / 12), y2 = y + 4800 - a, m2 = m + 12 * a - 3; return d + Math.floor((153 * m2 + 2) / 5) + 365 * y2 + Math.floor(y2 / 4) - Math.floor(y2 / 100) + Math.floor(y2 / 400) - 32045; }
  function dayIdx(o) { return (jdn(o.y, o.m, o.d) + 49) % 60; }
  var STH = ['甲', '乙', '丙', '丁', '戊', '己', '庚', '辛', '壬', '癸'], ST = ['갑', '을', '병', '정', '무', '기', '경', '신', '임', '계'];
  var BRH = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥'], BR = ['자', '축', '인', '묘', '진', '사', '오', '미', '신', '유', '술', '해'];
  var SE = [0, 0, 1, 1, 2, 2, 3, 3, 4, 4], BE = [4, 2, 0, 0, 2, 1, 1, 2, 3, 3, 2, 4], ELN = ['목', '화', '토', '금', '수'], ELH = ['木', '火', '土', '金', '水'];
  var ELCOL = ['초록', '붉은', '황토', '흰', '검푸른'];
  function relOf(me, t) { if (t == me) return '비화'; if ((t + 1) % 5 == me) return '인성'; if ((me + 1) % 5 == t) return '식상'; if ((me + 2) % 5 == t) return '재성'; return '관성'; }
  function monthBranch(m, d) {
    var t = [[12, 7, 0], [11, 7, 11], [10, 8, 10], [9, 8, 9], [8, 8, 8], [7, 7, 7], [6, 6, 6], [5, 6, 5], [4, 5, 4], [3, 6, 3], [2, 4, 2], [1, 6, 1]];
    for (var i = 0; i < t.length; i++) { if (m > t[i][0] || (m == t[i][0] && d >= t[i][1])) return t[i][2]; }
    return 0;
  }
  function yearIdx(y) { return (((y - 4) % 60) + 60) % 60; }          // 60갑자 순번(입춘 기준 연도)
  function ganjiName(idx) { return ST[idx % 10] + BR[idx % 12]; }
  function ganjiHanja(idx) { return STH[idx % 10] + BRH[idx % 12]; }
  function monthStem(y, m, d) { var ly = (m > 2 || (m == 2 && d >= 4)) ? y : y - 1, ys = (((ly - 4) % 10) + 10) % 10, mb = monthBranch(m, d); return (((ys % 5) * 2 + 2) % 10 + ((mb - 2 + 12) % 12)) % 10; }
  var NAPEUM = ['해중금(海中金)|바닷속에 잠든 금', '노중화(爐中火)|화로 속의 불', '대림목(大林木)|큰 숲의 나무', '노방토(路傍土)|길가의 흙', '검봉금(劍鋒金)|칼끝의 쇠', '산두화(山頭火)|산꼭대기의 불', '간하수(澗下水)|골짜기 아래 흐르는 물', '성두토(城頭土)|성벽 위의 흙', '백랍금(白蠟金)|밀랍처럼 부드러운 금', '양류목(楊柳木)|버드나무', '천중수(泉中水)|샘 속의 물', '옥상토(屋上土)|지붕 위의 흙', '벽력화(霹靂火)|벼락 같은 불', '송백목(松柏木)|소나무와 잣나무', '장류수(長流水)|길게 흐르는 강물', '사중금(砂中金)|모래 속의 금', '산하화(山下火)|산 아래의 불', '평지목(平地木)|들판의 나무', '벽상토(壁上土)|벽을 바른 흙', '금박금(金箔金)|금박처럼 얇고 빛나는 금', '복등화(覆燈火)|등불 속의 불', '천하수(天河水)|하늘의 은하수 같은 물', '대역토(大驛土)|큰 길목의 흙', '차천금(釵釧金)|비녀와 팔찌의 금', '상자목(桑柘木)|뽕나무', '대계수(大溪水)|큰 시냇물', '사중토(沙中土)|모래 섞인 흙', '천상화(天上火)|하늘 위의 불', '석류목(石榴木)|석류나무', '대해수(大海水)|넓은 바다의 물'];
  function napeum(idx) { var p = NAPEUM[Math.floor(idx / 2)].split('|'); return { n: p[0], d: p[1] }; }

  // 지지 관계
  var HAP6 = [[0, 1], [2, 11], [3, 10], [4, 9], [5, 8], [6, 7]], SAMHAP = [[8, 0, 4], [11, 3, 7], [2, 6, 10], [5, 9, 1]], HAE = [[0, 7], [1, 6], [2, 5], [3, 4], [8, 11], [9, 10]];
  function branchRel(a, b) {
    var i, g;
    if (a == b) return '같음';
    for (i = 0; i < HAP6.length; i++) { if ((HAP6[i][0] == a && HAP6[i][1] == b) || (HAP6[i][0] == b && HAP6[i][1] == a)) return '육합'; }
    if (((a - b) % 12 + 12) % 12 == 6) return '충';
    var hy = function (x, y) { return (x == 2 || x == 5 || x == 8) && (y == 2 || y == 5 || y == 8) || (x == 1 || x == 10 || x == 7) && (y == 1 || y == 10 || y == 7) || (x == 0 && y == 3) || (x == 3 && y == 0); };
    if (hy(a, b)) return '형';
    for (g = 0; g < SAMHAP.length; g++) { if (SAMHAP[g].indexOf(a) >= 0 && SAMHAP[g].indexOf(b) >= 0) return '삼합'; }
    for (i = 0; i < HAE.length; i++) { if ((HAE[i][0] == a && HAE[i][1] == b) || (HAE[i][0] == b && HAE[i][1] == a)) return '해'; }
    return '평';
  }
  /* ───────── 문장 재료 ───────── */
  var SIGNS = [
    { n: '양자리', e: '♈', el: 0, rl: '화성', rg: '3/21~4/19', kw: '도전과 추진력', tr: '양자리는 화성의 영향을 받아 먼저 움직이고 빠르게 결정하는 자리입니다.' },
    { n: '황소자리', e: '♉', el: 1, rl: '금성', rg: '4/20~5/20', kw: '안정과 꾸준함', tr: '황소자리는 금성의 영향을 받아 안정과 편안함, 확실한 실속을 중시하는 자리입니다.' },
    { n: '쌍둥이자리', e: '♊', el: 2, rl: '수성', rg: '5/21~6/21', kw: '소통과 호기심', tr: '쌍둥이자리는 수성의 영향을 받아 말과 정보, 호기심이 풍부한 자리입니다.' },
    { n: '게자리', e: '♋', el: 3, rl: '달', rg: '6/22~7/22', kw: '보살핌과 공감', tr: '게자리는 달의 영향을 받아 감정에 민감하고 가까운 사람을 살뜰히 챙기는 자리입니다.' },
    { n: '사자자리', e: '♌', el: 0, rl: '태양', rg: '7/23~8/22', kw: '자신감과 표현력', tr: '사자자리는 태양의 영향을 받아 당당하고 따뜻하게 주변을 이끄는 자리입니다.' },
    { n: '처녀자리', e: '♍', el: 1, rl: '수성', rg: '8/23~9/22', kw: '분석과 섬세함', tr: '처녀자리는 수성의 영향을 받아 세부를 살피고 완성도를 높이는 데 강한 자리입니다.' },
    { n: '천칭자리', e: '♎', el: 2, rl: '금성', rg: '9/23~10/22', kw: '균형과 조화', tr: '천칭자리는 금성의 영향을 받아 관계의 균형과 조화, 공정함을 중시하는 자리입니다.' },
    { n: '전갈자리', e: '♏', el: 3, rl: '명왕성', rg: '10/23~11/22', kw: '집중과 통찰', tr: '전갈자리는 명왕성의 영향을 받아 한 가지에 깊이 몰입하고 본질을 꿰뚫는 자리입니다.' },
    { n: '사수자리', e: '♐', el: 0, rl: '목성', rg: '11/23~12/21', kw: '자유와 낙관', tr: '사수자리는 목성의 영향을 받아 자유롭고 낙관적이며 먼 곳을 바라보는 자리입니다.' },
    { n: '염소자리', e: '♑', el: 1, rl: '토성', rg: '12/22~1/19', kw: '책임과 인내', tr: '염소자리는 토성의 영향을 받아 책임감 있게 목표를 향해 차근차근 오르는 자리입니다.' },
    { n: '물병자리', e: '♒', el: 2, rl: '천왕성', rg: '1/20~2/18', kw: '독창성과 자유', tr: '물병자리는 천왕성의 영향을 받아 독창적이고 틀에 갇히지 않는 자리입니다.' },
    { n: '물고기자리', e: '♓', el: 3, rl: '해왕성', rg: '2/19~3/20', kw: '감성과 상상력', tr: '물고기자리는 해왕성의 영향을 받아 감수성과 상상력이 풍부하고 공감 능력이 높은 자리입니다.' }
  ];
  var ELEM4 = ['불', '흙', '공기', '물'];
  var ANIMALS = [
    { n: '쥐', e: '🐭', st: '영리하고 눈치가 빠르며 기회를 잘 포착합니다.', ct: '걱정이 많아지면 결정이 늦어지고 사소한 것에 예민해지기 쉽습니다.' },
    { n: '소', e: '🐮', st: '성실하고 인내심이 강하며 약속을 끝까지 지킵니다.', ct: '고집이 세지면 융통성이 부족해 보일 수 있습니다.' },
    { n: '호랑이', e: '🐯', st: '용감하고 추진력이 있으며 책임감 있게 앞장섭니다.', ct: '자존심이 앞서면 충돌이 생기기 쉬우니 한 박자 쉬어 가는 여유가 필요합니다.' },
    { n: '토끼', e: '🐰', st: '온화하고 섬세하며 사람 사이의 분위기를 잘 맞춥니다.', ct: '상처받기 쉬워 결정을 미루는 경향이 있으니 마음을 표현하는 연습이 필요합니다.' },
    { n: '용', e: '🐲', st: '스케일이 크고 자신감이 넘치며 사람을 끌어모으는 힘이 있습니다.', ct: '기대가 커서 실망도 크기 쉬우니 작은 성취를 챙기는 것이 중요합니다.' },
    { n: '뱀', e: '🐍', st: '통찰력이 깊고 신중하며 한번 마음먹으면 끝까지 파고듭니다.', ct: '속마음을 숨기다 오해를 사기 쉬우니 필요한 말은 표현하는 편이 좋습니다.' },
    { n: '말', e: '🐴', st: '활동적이고 솔직하며 자유로운 에너지가 넘칩니다.', ct: '성급해지면 마무리가 약해질 수 있으니 시작한 일을 끝내는 습관이 필요합니다.' },
    { n: '양', e: '🐑', st: '따뜻하고 배려심이 깊으며 예술적 감수성이 풍부합니다.', ct: '남의 눈치를 보다 자신의 의견을 접기 쉬우니 원하는 바를 분명히 하는 것이 좋습니다.' },
    { n: '원숭이', e: '🐵', st: '재치 있고 머리 회전이 빠르며 어떤 환경에서도 잘 적응합니다.', ct: '흥미가 빨리 식어 산만해지기 쉬우니 우선순위를 정해 두는 것이 좋습니다.' },
    { n: '닭', e: '🐔', st: '꼼꼼하고 정직하며 맡은 일을 깔끔하게 처리합니다.', ct: '완벽을 따지다 주변을 피곤하게 할 수 있으니 여유를 갖는 연습이 필요합니다.' },
    { n: '개', e: '🐶', st: '의리가 깊고 정직하며 믿음을 주는 사람입니다.', ct: '걱정과 불안이 커지면 의심이 늘 수 있으니 사람을 믿는 용기도 필요합니다.' },
    { n: '돼지', e: '🐷', st: '너그럽고 낙천적이며 복을 나누는 마음이 큽니다.', ct: '편안함에 안주하면 기회를 놓칠 수 있으니 목표를 하나 세워 두는 것이 좋습니다.' }
  ];
  var STEM_TR = ['곧게 뻗는 큰 나무처럼 정직하고 리더십이 있습니다.', '바람에 휘어도 꺾이지 않는 풀처럼 유연하고 끈기가 있습니다.', '한낮의 해처럼 밝고 열정적이며 숨김이 없습니다.', '촛불처럼 따뜻하고 섬세하며 집중력이 좋습니다.', '큰 산처럼 믿음직하고 포용력이 있습니다.', '논밭의 흙처럼 실속 있고 사람을 잘 보살핍니다.', '단단한 쇠처럼 결단력이 있고 의리를 중시합니다.', '보석처럼 예민하고 깔끔하며 완성도를 따집니다.', '큰 강물처럼 스케일이 크고 지혜롭습니다.', '이슬비처럼 차분하고 감수성이 풍부하며 생각이 깊습니다.'];
  var COLORS = ['빨강', '주황', '노랑', '연두', '초록', '하늘색', '파랑', '남색', '보라', '분홍', '흰색', '은색', '베이지', '검정', '금색', '민트'];
  var ITEMS = ['따뜻한 차', '손수건', '이어폰', '메모장', '텀블러', '작은 화분', '향 좋은 핸드크림', '시계', '립밤', '실내 슬리퍼', '노트', '머플러', '양말', '책 한 권', '볼펜', '보조배터리', '안경닦이', '귤', '초콜릿', '스트레칭 밴드', '캔들', '장갑', '사진 한 장', '핸드폰 거치대'];
  var CATS = ['애정운', '금전운', '직장·학업운', '건강운'];
  var CATP = {
    love: {
      hi: { a: ['마음을 표현하기 좋은 흐름이라 대화가 부드럽게 이어집니다.', '관계에서 호감이 자연스럽게 전해지는 시기입니다.', '먼저 건네는 한마디가 좋은 반응으로 돌아옵니다.', '함께 있는 시간이 편안하게 느껴지는 흐름입니다.', '새로운 만남이나 오랜 인연과의 대화에서 즐거움이 커집니다.'], b: ['솔직한 마음을 짧게 전해 보시기 바랍니다.', '작은 선물이나 안부 인사가 효과적입니다.', '상대의 이야기를 끝까지 들어 주면 신뢰가 깊어집니다.', '약속을 잡기에 좋은 때이니 미루지 않는 편이 좋습니다.', '과한 기대보다 편안한 분위기를 유지하는 것이 좋습니다.'] },
      mid: { a: ['큰 변화는 없지만 안정적인 관계의 흐름입니다.', '감정의 기복이 크지 않아 평소처럼 지내기 무난합니다.', '연락이 뜸했던 사람과 가벼운 대화를 나누기 좋습니다.', '마음을 확인하기보다 지켜보는 편이 어울립니다.', '서로의 생활 리듬을 존중할 때 관계가 편해집니다.'], b: ['무리한 약속보다 편한 자리를 고르시기 바랍니다.', '말투를 한 번 더 다듬으면 오해를 줄일 수 있습니다.', '혼자만의 시간도 충분히 챙기시기 바랍니다.', '작은 배려를 꾸준히 이어 가는 것이 도움이 됩니다.', '서두르지 않는 태도가 관계에 여유를 줍니다.'] },
      lo: { a: ['사소한 말 한마디에 서운함이 생기기 쉬운 흐름입니다.', '기대와 현실의 차이가 크게 느껴질 수 있습니다.', '감정이 앞서 오해가 생기기 쉬운 시기입니다.', '상대의 반응에 지나치게 마음을 쓰게 될 수 있습니다.', '연락의 타이밍이 어긋나 답답함을 느낄 수 있습니다.'], b: ['중요한 이야기는 감정이 가라앉은 뒤에 하시기 바랍니다.', '확인되지 않은 말은 사실로 받아들이지 않는 편이 좋습니다.', '결론을 서두르지 말고 시간을 두고 지켜보시기 바랍니다.', '메시지는 보내기 전에 한 번 더 읽어 보시기 바랍니다.', '혼자 곱씹기보다 가까운 사람과 가볍게 이야기해 보시기 바랍니다.'] }
    },
    money: {
      hi: { a: ['수입과 지출의 균형이 잘 맞는 흐름입니다.', '예상하지 못한 작은 이익이나 절약 기회가 생깁니다.', '금전 관련 대화나 협의가 유리하게 진행됩니다.', '미뤄 둔 정산이나 정리가 마무리되기 좋은 시기입니다.', '꾸준히 해 온 노력이 수입으로 이어질 조짐이 있습니다.'], b: ['필요한 소비라면 비교한 뒤 결정하시기 바랍니다.', '여유 자금은 일부를 따로 떼어 두는 것이 좋습니다.', '큰 결정은 서류와 조건을 꼼꼼히 확인한 뒤 진행하시기 바랍니다.', '기분이 좋다고 충동구매로 이어지지 않도록 유의하시기 바랍니다.', '가계부나 지출 내역을 한 번 정리해 보시기 바랍니다.'] },
      mid: { a: ['큰 변동 없이 현재 상태가 유지되는 흐름입니다.', '지출이 조금 늘 수 있으나 감당할 만한 수준입니다.', '새로운 수입보다 관리에 집중하기 좋은 시기입니다.', '필요한 지출과 불필요한 지출을 가려내기 좋습니다.', '작은 금액이 쌓여 체감되는 시기입니다.'], b: ['고정 지출부터 점검해 보시기 바랍니다.', '할인이나 혜택은 꼭 필요한 항목에만 활용하시기 바랍니다.', '빌려주거나 빌리는 일은 신중하게 판단하시기 바랍니다.', '계획에 없던 결제는 잠시 미루어 보시기 바랍니다.', '목표 금액을 정해 두면 흐름을 지키기 쉽습니다.'] },
      lo: { a: ['계획에 없던 지출이 생기기 쉬운 흐름입니다.', '판단이 흐려져 손해를 보기 쉬운 시기입니다.', '눈에 보이는 이익에 마음이 흔들리기 쉽습니다.', '결제나 계약에서 작은 실수가 생길 수 있습니다.', '수입보다 지출이 앞서는 느낌이 들 수 있습니다.'], b: ['큰 금액이 오가는 결정은 뒤로 미루시기 바랍니다.', '조건과 약관을 끝까지 읽은 뒤 진행하시기 바랍니다.', '충동적인 소비는 장바구니에 담아만 두시기 바랍니다.', '지출 내역을 확인하고 새는 곳을 점검하시기 바랍니다.', '투자성 제안은 서두르지 말고 충분히 알아보시기 바랍니다.'] }
    },
    work: {
      hi: { a: ['집중력이 높아 맡은 일을 깔끔하게 끝낼 수 있습니다.', '협업이 잘 이루어져 성과가 눈에 보이는 흐름입니다.', '아이디어가 잘 떠올라 제안이나 발표에 유리합니다.', '공부나 준비한 내용이 머릿속에 잘 정리되는 시기입니다.', '주변의 도움과 지지를 얻기 쉬운 시기입니다.'], b: ['미뤄 둔 핵심 업무를 먼저 처리하시기 바랍니다.', '의견을 적극적으로 내 보시기 바랍니다.', '도움을 준 사람에게 감사 인사를 전하시기 바랍니다.', '결과물은 마감 전에 한 번 더 점검하시기 바랍니다.', '새로운 도전의 첫걸음을 내딛기에 좋습니다.'] },
      mid: { a: ['큰 이변 없이 차분하게 업무가 이어지는 흐름입니다.', '속도는 느려도 꾸준함이 평가받는 시기입니다.', '정리와 복습처럼 기초를 다지기 좋은 흐름입니다.', '일정 조율이 필요한 일이 생길 수 있습니다.', '반복되는 일 속에서 개선할 점을 발견하게 됩니다.'], b: ['우선순위를 세 가지로 줄여 진행하시기 바랍니다.', '메모와 기록으로 놓치는 일을 줄이시기 바랍니다.', '무리한 욕심보다 확실한 한 가지에 집중하시기 바랍니다.', '동료와의 소통은 짧고 분명하게 하시기 바랍니다.', '쉬는 시간을 정해 두면 효율이 올라갑니다.'] },
      lo: { a: ['집중이 흐트러지고 실수가 늘기 쉬운 흐름입니다.', '의견 충돌이나 일정 지연이 생길 수 있습니다.', '생각보다 일이 더디게 진행되는 느낌이 듭니다.', '주변의 말에 쉽게 흔들릴 수 있는 시기입니다.', '해야 할 일이 한꺼번에 몰려 부담이 커질 수 있습니다.'], b: ['중요한 문서는 제출 전에 두 번 확인하시기 바랍니다.', '새로운 일을 벌이기보다 진행 중인 일을 마무리하시기 바랍니다.', '감정적인 대응은 피하고 사실 위주로 말씀하시기 바랍니다.', '일정에 여유를 두고 계획하시기 바랍니다.', '도움이 필요하면 미루지 말고 요청하시기 바랍니다.'] }
    },
    health: {
      hi: { a: ['몸이 가볍고 활력이 오르는 흐름입니다.', '컨디션이 안정되어 활동량을 늘리기 좋습니다.', '마음이 편안해 잠도 잘 이루어지는 시기입니다.', '가벼운 운동의 효과를 크게 느낄 수 있습니다.', '피로가 풀리고 기분이 맑아지는 흐름입니다.'], b: ['산책이나 스트레칭으로 활력을 이어 가시기 바랍니다.', '수분 섭취를 챙기시기 바랍니다.', '과한 활동으로 무리하지 않도록 유의하시기 바랍니다.', '규칙적인 식사 시간을 지키시기 바랍니다.', '좋은 컨디션일 때 미뤄 둔 건강 관리를 시작해 보시기 바랍니다.'] },
      mid: { a: ['큰 불편은 없으나 피로가 조금씩 쌓일 수 있는 흐름입니다.', '컨디션이 평범하게 유지되는 시기입니다.', '날씨와 환경 변화에 몸이 민감해질 수 있습니다.', '식사와 수면 리듬이 흐트러지기 쉬운 시기입니다.', '어깨와 목 주변이 뻐근해질 수 있습니다.'], b: ['충분한 수면 시간을 확보하시기 바랍니다.', '따뜻한 물을 자주 마시시기 바랍니다.', '자세를 바꾸며 스트레칭을 하시기 바랍니다.', '카페인과 야식은 줄이시기 바랍니다.', '잠깐이라도 바깥 공기를 쐬시기 바랍니다.'] },
      lo: { a: ['피로와 긴장이 쌓여 컨디션이 떨어지기 쉬운 흐름입니다.', '예민해진 마음이 몸의 불편으로 이어질 수 있습니다.', '소화기나 수면 쪽에서 불편함이 나타날 수 있습니다.', '무리한 일정으로 체력이 빨리 소모될 수 있습니다.', '작은 부상이나 실수에 주의가 필요한 시기입니다.'], b: ['일정을 줄이고 충분히 쉬시기 바랍니다.', '무거운 운동보다 가벼운 걷기를 권합니다.', '자극적인 음식은 피하시기 바랍니다.', '이동이나 운전 시 서두르지 않으시기 바랍니다.', '몸의 신호를 무시하지 말고 불편이 이어지면 진료를 받으시기 바랍니다.'] }
    }
  };
  var CATKEYS = ['love', 'money', 'work', 'health'];
  var ELEMLINE = [
    { hi: ['불의 기운이 강해 추진력과 자신감이 살아납니다.', '불의 기운이 더해져 망설이던 일에 용기가 붙습니다.'], mid: ['불의 기운이 활동성을 높여 주니 몸을 움직이면 균형이 잡힙니다.', '불의 기운이 은근히 작용해 가벼운 운동이나 외출이 도움이 됩니다.'], lo: ['불의 기운이 과열되기 쉬우니 말과 행동의 속도를 늦추시기 바랍니다.', '불의 기운이 조급함을 부추기니 결정은 한 박자 늦추는 편이 좋습니다.'] },
    { hi: ['흙의 기운이 안정감을 주어 현실적인 선택이 잘 맞습니다.', '흙의 기운이 든든한 바탕이 되어 계획한 일이 차분히 진행됩니다.'], mid: ['흙의 기운이 차분함을 더해 꾸준히 해 온 일에 힘이 실립니다.', '흙의 기운이 일상을 안정시켜 루틴을 지키기 좋습니다.'], lo: ['흙의 기운이 무겁게 느껴져 고집이나 답답함이 커질 수 있습니다.', '흙의 기운이 몸과 마음을 굼뜨게 하니 가벼운 환기가 필요합니다.'] },
    { hi: ['공기의 기운이 소통을 도와 정보와 인연이 잘 연결됩니다.', '공기의 기운이 생각을 맑게 하여 대화와 아이디어가 잘 풀립니다.'], mid: ['공기의 기운이 생각을 활발하게 하니 메모로 정리해 두면 좋습니다.', '공기의 기운이 관심사를 넓혀 주니 새로운 정보를 가볍게 살펴보기 좋습니다.'], lo: ['공기의 기운이 산만함을 부르니 한 번에 한 가지씩 처리하시기 바랍니다.', '공기의 기운이 말을 앞세우게 하니 전달 전에 한 번 더 생각하시기 바랍니다.'] },
    { hi: ['물의 기운이 공감 능력을 높여 사람 사이가 따뜻해집니다.', '물의 기운이 마음을 부드럽게 하여 관계가 한결 편안해집니다.'], mid: ['물의 기운이 감수성을 깊게 하니 마음을 돌보는 시간이 필요합니다.', '물의 기운이 감정을 섬세하게 하니 혼자 쉬는 시간을 챙기시기 바랍니다.'], lo: ['물의 기운이 감정을 크게 흔들 수 있으니 판단은 마음이 가라앉은 뒤에 하시기 바랍니다.', '물의 기운이 예민함을 키우니 자극적인 말과 장소는 잠시 피하시기 바랍니다.'] }
  ];
  var ADV = {
    hi: ['좋은 흐름일수록 겸손하게, 주변과 나누는 마음이 운을 키웁니다.', '기회가 보이면 망설이지 말고 작은 행동부터 옮겨 보시기 바랍니다.', '잘 풀릴 때 한 번 더 점검하는 습관이 흐름을 오래 지켜 줍니다.', '오늘의 자신감을 믿고 미뤄 둔 일을 하나만 끝내 보시기 바랍니다.', '고마운 사람에게 먼저 안부를 전하면 흐름이 한층 좋아집니다.', '좋은 소식은 나누어야 두 배가 됩니다.'],
    mid: ['평범한 흐름 속에서 작은 즐거움 하나를 챙겨 보시기 바랍니다.', '서두르지 않고 할 일을 하나씩 처리하면 충분히 좋은 흐름입니다.', '무리하지 않는 것이 가장 좋은 전략인 날입니다.', '익숙한 일상을 정리하는 것만으로도 마음이 가벼워집니다.', '오늘은 내 페이스를 지키는 데 집중해 보시기 바랍니다.', '작은 습관 하나가 내일의 흐름을 바꿉니다.'],
    lo: ['잠시 속도를 늦추고 숨을 고르는 것이 가장 좋은 선택입니다.', '결정은 미루고 휴식과 정리에 집중해 보시기 바랍니다.', '불편한 일은 지나가는 구름처럼 곧 흩어질 것입니다.', '말은 줄이고 들어 주는 쪽을 택하면 마찰이 줄어듭니다.', '따뜻한 차 한 잔과 이른 잠이 가장 좋은 처방입니다.', '혼자 해결하려 하지 말고 필요한 도움은 요청하시기 바랍니다.']
  };
  var ASPN = ['같은 자리에서 만남', '가까이 이웃한 자리', '우호적인 60도 각도', '긴장을 주는 90도 각도', '조화로운 120도 각도', '어긋나는 150도 각도', '마주 보는 180도 각도'];
  var ASPLEAD = [
    ['달이 {m}에 머물러 감정과 컨디션이 평소의 나와 겹치는 {P}입니다.', '{P}은 달이 내 별자리에 머물며 마음의 움직임이 한층 또렷해집니다.'],
    ['달이 바로 옆 자리인 {m}를 지나며 작은 변화가 조용히 스며드는 {P}입니다.', '달이 {m}에 머물러 일상에 약간의 낯선 자극이 더해지는 {P}입니다.'],
    ['달이 {m}를 지나며 나와 손발이 맞는 흐름이 열리는 {P}입니다.', '{m}의 달이 우호적인 각도로 비추어 사람과 정보가 자연스럽게 모이는 {P}입니다.'],
    ['달이 {m}에 머물며 계획과 감정이 서로 어긋나기 쉬운 {P}입니다.', '{m}의 달과 직각을 이루어 사소한 일에도 예민함이 올라오기 쉬운 {P}입니다.'],
    ['달이 {m}를 지나며 마음과 일이 한 방향으로 흐르는 조화로운 {P}입니다.', '{m}의 달이 삼각 조화를 이루어 하던 일에 힘이 실리는 {P}입니다.'],
    ['달이 {m}에 머물러 일정과 기분을 조금씩 맞추어 가야 하는 {P}입니다.', '{m}의 달과 서로 맞물리지 않는 각도라 작은 조정이 필요한 {P}입니다.'],
    ['달이 정반대 자리인 {m}에 머물러 사람과의 관계가 크게 부각되는 {P}입니다.', '{m}의 달이 마주 보며 상대의 마음과 입장을 살피게 되는 {P}입니다.']
  ];
  var ASPBASE = [76, 66, 82, 58, 90, 62, 60];     // 합·약한연결·우호·긴장·조화·어긋남·대면(월·주간 계산에서 쓰지 않는 값은 일간용)
  var NEWW = [10, 2, 6, -4, 8, -1, 0], FULLW = [4, 1, 5, -3, 6, -2, 3], SUNW = [5, 0, 4, -3, 6, -1, 1];
  var NEWTXT = [
    '이번 신월이 내 별자리에서 일어나 새로운 시작과 다짐에 가장 힘이 실립니다.',
    '이번 신월이 바로 옆 자리에서 일어나 조용한 준비와 정리가 먼저 필요합니다.',
    '이번 신월이 우호적인 각도에서 일어나 새 계획에 도움이 되는 사람과 정보가 따릅니다.',
    '이번 신월이 긴장을 주는 각도에서 일어나 시작을 서두르기보다 조건을 점검해야 합니다.',
    '이번 신월이 조화로운 각도에서 일어나 새로운 시작이 자연스럽게 풀립니다.',
    '이번 신월이 어긋나는 각도에서 일어나 계획을 조금씩 고쳐 가며 진행해야 합니다.',
    '이번 신월이 마주 보는 자리에서 일어나 상대와의 합의와 균형을 먼저 살펴야 합니다.'
  ];
  var FULLTXT = [
    '보름달이 내 별자리에서 떠올라 감정과 성과가 선명하게 드러납니다.',
    '보름달이 이웃한 자리에서 떠올라 마무리할 일이 조용히 정리됩니다.',
    '보름달이 우호적인 각도에서 떠올라 그동안의 노력이 인정받기 쉽습니다.',
    '보름달이 긴장을 주는 각도에서 떠올라 감정이 올라올 수 있으니 한 박자 쉬어 가시기 바랍니다.',
    '보름달이 조화로운 각도에서 떠올라 관계와 일에서 결실을 느낄 수 있습니다.',
    '보름달이 어긋나는 각도에서 떠올라 생각과 현실의 차이를 조율해야 합니다.',
    '보름달이 마주 보는 자리에서 떠올라 관계에서 속마음이 드러나기 쉽습니다.'
  ];
  var RELLEAD = {
    '같음': '{T}의 지지 {tb}가 {a}와 같아 나의 기운이 겹치는 {P}입니다. 존재감이 커지는 만큼 말과 행동이 눈에 띄기 쉽습니다.',
    '육합': '{T}의 지지 {tb}와 {a}가 서로 끌어당기는 육합(六合) 관계입니다. 사람과 협력의 기운이 열리는 {P}입니다.',
    '삼합': '{T}의 지지 {tb}와 {a}가 삼합(三合)으로 이어지는 관계입니다. 뜻이 맞는 사람을 만나 힘을 얻기 쉬운 {P}입니다.',
    '충': '{T}의 지지 {tb}와 {a}가 서로 부딪히는 충(沖) 관계입니다. 변동과 이동이 생기기 쉬우니 서두르지 않는 것이 좋은 {P}입니다.',
    '형': '{T}의 지지 {tb}와 {a}가 형(刑) 관계에 놓여 있습니다. 신경 쓸 일이나 작은 마찰이 생기기 쉬운 {P}입니다.',
    '해': '{T}의 지지 {tb}와 {a}가 해(害) 관계입니다. 작은 오해와 서운함에 유의해야 하는 {P}입니다.',
    '평': '{T}의 지지 {tb}와 {a} 사이에는 특별한 합이나 충이 없어 비교적 평온하게 흘러가는 {P}입니다.'
  };
  var RELBASE = { '육합': 88, '삼합': 84, '같음': 72, '평': 70, '해': 60, '형': 55, '충': 50 };
  var TENLEAD = {
    '인성': '{S}의 기운이 {a}를 도와 배움과 문서, 귀인과 관련된 일이 순조롭습니다.',
    '식상': '{S}의 기운이 {a}의 표현력과 재능을 끌어내 말과 창작에서 빛을 냅니다.',
    '재성': '{S}의 기운이 재물 쪽으로 향해 수입과 실속을 챙기기 좋습니다.',
    '관성': '{S}의 기운이 책임과 규칙을 강조해 부담이 따르지만 평가받을 기회도 됩니다.',
    '비화': '{S}의 기운이 {a}와 같은 결이라 자신감이 높아지나 경쟁과 고집도 함께 커질 수 있습니다.'
  };
  var TENBONUS = { '인성': 4, '식상': 2, '재성': 4, '관성': -2, '비화': 1 };
  var TENCAT = { '인성': { work: 5 }, '식상': { love: 5 }, '재성': { money: 5 }, '관성': { work: 3, health: -3 }, '비화': { health: 3, money: -2 } };
  var WEEKLEAD = {
    hi: ['이번 주는 전반적으로 흐름이 우호적이어서 계획을 실행에 옮기기 좋은 한 주입니다.', '주 초반부터 분위기가 잘 풀려 성과를 챙기기 쉬운 한 주입니다.', '사람과 일 모두 순조롭게 이어져 자신감을 얻는 한 주입니다.', '미뤄 둔 일을 시작하기에 좋은 기운이 이어지는 한 주입니다.'],
    mid: ['이번 주는 큰 변화 없이 차분하게 흘러가며 기본을 다지기 좋은 한 주입니다.', '무난한 흐름 속에서 작은 성과를 쌓아 가는 한 주입니다.', '속도를 조절하며 꾸준히 가면 안정적으로 마무리되는 한 주입니다.', '기복이 크지 않아 생활 리듬을 정돈하기 좋은 한 주입니다.'],
    lo: ['이번 주는 변수가 많아 서두르지 않고 점검하며 가는 것이 좋은 한 주입니다.', '감정과 일정이 엇갈리기 쉬워 여유 있게 계획을 세워야 하는 한 주입니다.', '무리한 시도보다 정리와 휴식이 도움이 되는 한 주입니다.', '작은 마찰이 생기기 쉬워 말과 약속을 한 번 더 확인해야 하는 한 주입니다.']
  };
  var MONTHLEAD = {
    hi: ['이번 달은 새로운 시작과 결실이 이어져 흐름을 타기 좋은 달입니다.', '이번 달은 주변의 도움과 기회가 늘어나 계획을 진전시키기 좋은 달입니다.', '이번 달은 노력한 만큼 성과가 눈에 보이기 시작하는 달입니다.', '이번 달은 인연과 기회가 자연스럽게 연결되는 달입니다.'],
    mid: ['이번 달은 큰 기복 없이 차분하게 목표를 다지기 좋은 달입니다.', '이번 달은 현재의 생활을 안정시키며 준비를 이어 가기 좋은 달입니다.', '이번 달은 속도보다 꾸준함이 힘이 되는 달입니다.', '이번 달은 정리와 점검으로 다음 단계를 준비하기 좋은 달입니다.'],
    lo: ['이번 달은 변수와 감정 기복이 있을 수 있어 무리하지 않고 정리하며 가야 하는 달입니다.', '이번 달은 속도를 늦추고 점검에 힘쓰면 오히려 손실을 줄이는 달입니다.', '이번 달은 기대와 현실의 간격을 조율하며 나아가야 하는 달입니다.', '이번 달은 새로운 일보다 마무리와 휴식에 무게를 두면 좋은 달입니다.']
  };
  /* ───────── 공통 도구 ───────── */
  function hstr(s) { var h = 2166136261, i; for (i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
  function rnd(seed) { var t = (hstr(seed) + 0x6D2B79F5) >>> 0; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }
  function ri(seed, n) { return Math.floor(rnd(seed) * n); }
  function pick(arr, seed) { return arr[ri(seed, arr.length)]; }
  function advFix(t, per) {   // 조언 문장의 '오늘/내일'을 글의 기간에 맞게 바꾼다
    var k = per.kind, P = per.P, now, nxt, unit;
    if (k === 'day') { now = P; nxt = P === '오늘' ? '내일' : '다음 날'; unit = '날'; }
    else if (k === 'week') { now = '이번 주'; nxt = '다음 주'; unit = '주'; }
    else if (k === 'month') { now = '이번 달'; nxt = '다음 달'; unit = '달'; }
    else { now = per.year + '년'; nxt = '다음 해'; unit = '해'; }
    return t.replace(/인 날입니다/g, '인 ' + unit + '입니다').replace(/오늘/g, now).replace(/내일/g, nxt);
  }
  var JONG = { '자': 0, '축': 1, '인': 1, '묘': 0, '진': 1, '사': 0, '오': 0, '미': 0, '신': 1, '유': 0, '술': 1, '해': 0 };
  function eunBr(i) { return JONG[BR[i]] ? '은' : '는'; }
  var used = {};
  function resetUsed() { used = {}; }
  function pickU(arr, seed, key) {   // 한 글 안에서 같은 문장이 되도록 덜 반복되게 고른다(가장 적게 쓴 문장 중에서 무작위)
    var u = used[key] || (used[key] = []), i, min = 1e9, c = [];
    for (i = 0; i < arr.length; i++) { u[i] = u[i] || 0; if (u[i] < min) min = u[i]; }
    for (i = 0; i < arr.length; i++) { if (u[i] === min) c.push(i); }
    var k = c[ri(seed, c.length)]; u[k]++; return arr[k];
  }
  function normScores(arr) {   // 주간·월간처럼 점수가 한쪽으로 몰릴 때 12개 안에서 상대적으로 펼친다
    var mn = 1e9, mx = -1e9, i; for (i = 0; i < arr.length; i++) { if (arr[i] < mn) mn = arr[i]; if (arr[i] > mx) mx = arr[i]; }
    return arr.map(function (v) { return Math.round(57 + (v - mn) / ((mx - mn) || 1) * 36); });
  }
  function clamp(x, a, b) { return Math.max(a, Math.min(b, x)); }
  function tierOf(sc) { return sc >= 75 ? 'hi' : (sc >= 60 ? 'mid' : 'lo'); }
  function starN(sc) { return sc >= 85 ? 5 : sc >= 75 ? 4 : sc >= 65 ? 3 : sc >= 55 ? 2 : 1; }
  function stars(sc) { var n = starN(sc), s = '', i; for (i = 0; i < 5; i++) s += i < n ? '★' : '☆'; return s; }
  function word(sc) { return sc >= 85 ? '매우 좋음' : sc >= 75 ? '좋음' : sc >= 65 ? '보통' : sc >= 55 ? '다소 주의' : '신중'; }
  function batch(s) { var c = String(s).charCodeAt(String(s).length - 1); if (c >= 0xAC00 && c <= 0xD7A3) return (c - 0xAC00) % 28 !== 0; return /[0136780]/.test(String.fromCharCode(c)); }
  function fill(str, v) {
    return str.replace(/\{P\}은/g, function () { return v.P + (batch(v.P) ? '은' : '는'); }).replace(/\{(\w+)\}/g, function (_, k) { return v[k] == null ? '' : v[k]; });
  }
  function sgn(o) { return o.y + '-' + o.m + '-' + o.d; }
  var TW = [[0, -2, 5, 3], [-2, 5, 3, 2], [4, 0, 3, -3], [5, -1, -2, 2]];      // 원소별 (애정·금전·직장·건강) 가감
  var RELTW = { '육합': { love: 5, work: 3 }, '삼합': { work: 5, money: 3 }, '충': { health: -4, money: -2 }, '형': { work: -3, health: -3 }, '해': { love: -4 }, '같음': { health: 2 }, '평': {} };
  var RELSHORT = { '육합': '육합(六合)', '삼합': '삼합(三合)', '충': '충(沖)', '형': '형(刑)', '해': '해(害)', '같음': '같은 지지', '평': '무난한 관계' };

  function catLines(seedBase, score, tw, extra) {
    // tw: [애정,금전,직장,건강] 가감, extra: {love:..} 가감 → 4개 분야 점수와 문장
    var out = [], i;
    for (i = 0; i < 4; i++) {
      var k = CATKEYS[i], add = (extra && extra[k]) || 0;
      var sc = clamp(Math.round(score + tw[i] + add + ri(seedBase + '|c' + i, 15) - 7), 42, 98), t = tierOf(sc), p = CATP[k][t];
      out.push({ k: k, label: CATS[i], sc: sc, text: pickU(p.a, seedBase + '|a' + i, 'c' + k + t + 'a') + ' ' + pickU(p.b, seedBase + '|b' + i, 'c' + k + t + 'b') });
    }
    return out;
  }
  function luckyOf(seed) {
    var n1 = 1 + ri(seed + '|n1', 45), n2 = 1 + ri(seed + '|n2', 45);
    if (n2 === n1) n2 = n1 % 45 + 1;
    return { color: pickU(COLORS, seed + '|col', 'col'), num: Math.min(n1, n2) + ', ' + Math.max(n1, n2), item: pickU(ITEMS, seed + '|it', 'item') };
  }
  function bestWorst(cats) {
    var b = 0, w = 0, i; for (i = 1; i < 4; i++) { if (cats[i].sc > cats[b].sc) b = i; if (cats[i].sc < cats[w].sc) w = i; }
    return { b: b, w: w };
  }

  /* ───────── 기간 ───────── */
  function mondayOf(o) { var w = dowOf(o); return addDays(o, -((w + 6) % 7)); }
  function sameDay(a, b) { return a.y === b.y && a.m === b.m && a.d === b.d; }
  function makePeriod(kind, base, variant) {
    var today = kstToday(), per = { kind: kind, base: base, variant: variant || 0, days: [] }, i;
    if (kind === 'day') {
      per.days = [base]; per.start = base; per.end = base;
      per.P = sameDay(base, today) ? '오늘' : sameDay(base, addDays(today, 1)) ? '내일' : mdStr(base);
      per.name = per.P === '오늘' || per.P === '내일' ? per.P : mdStr(base);
      per.range = mdStr(base) + ' ' + DOW[dowOf(base)] + '요일';
      per.short = base.m + '/' + base.d + '(' + DOW[dowOf(base)] + ')';
    } else if (kind === 'week') {
      var mon = mondayOf(base), thisMon = mondayOf(today);
      for (i = 0; i < 7; i++) per.days.push(addDays(mon, i));
      per.start = mon; per.end = per.days[6];
      per.P = sameDay(mon, thisMon) ? '이번 주' : sameDay(mon, addDays(thisMon, 7)) ? '다음 주' : '해당 주';
      per.range = mdStr(mon) + '~' + mdStr(per.end);
      per.short = mon.m + '/' + mon.d + '~' + per.end.m + '/' + per.end.d;
      per.name = per.P === '해당 주' ? per.range + ' 주' : per.P;
    } else if (kind === 'month') {
      var n = dim(base.y, base.m);
      for (i = 1; i <= n; i++) per.days.push({ y: base.y, m: base.m, d: i });
      per.start = per.days[0]; per.end = per.days[n - 1];
      var tm = today.y * 12 + today.m, bm = base.y * 12 + base.m;
      per.P = bm === tm ? '이번 달' : bm === tm + 1 ? '다음 달' : base.m + '월';
      per.range = base.y + '년 ' + base.m + '월'; per.short = base.y + '.' + base.m;
      per.name = per.P === base.m + '월' ? per.range : per.P;
    } else {   // year
      per.days = []; per.year = base.y; per.P = base.y + '년'; per.range = base.y + '년'; per.short = '' + base.y; per.name = base.y + '년';
    }
    return per;
  }
  function seedOf(per, extra) { return per.kind + '|' + sgn(per.start || { y: per.year, m: 1, d: 1 }) + '|v' + per.variant + '|' + extra; }

  /* ───────── 달·태양 사건(신월·보름·입궁) ───────── */
  function kstHourToDate(o, h) { var d = addDays(o, 0), hh = h, add = 0; while (hh >= 24) { hh -= 24; add++; } return { o: addDays(d, add), h: hh }; }
  function scanEvents(start, nDays) {
    // 한국시간 1시간 간격으로 훑어 신월(삭)·보름·태양 별자리 이동·달 별자리 이동 시각을 찾는다
    var ev = [], prev = null, h, i, n = nDays * 24;
    for (i = 0; i <= n; i++) {
      var q = kstHourToDate(start, i), s = skyAt(q.o.y, q.o.m, q.o.d, q.h), el = elongOf(s), cur = { el: el, sun: signOf(s.sun), moon: signOf(s.moon), s: s, q: q };
      if (prev) {
        var pe = ((prev.el + 180) % 360) - 180, ce = ((el + 180) % 360) - 180;
        if (pe < 0 && ce >= 0 && Math.abs(ce - pe) < 90) ev.push({ t: 'new', i: i, q: q, sign: signOf(s.moon) });
        if (prev.el < 180 && el >= 180) ev.push({ t: 'full', i: i, q: q, sign: signOf(s.moon) });
        if (prev.sun !== cur.sun) ev.push({ t: 'sun', i: i, q: q, sign: cur.sun });
        if (prev.moon !== cur.moon) ev.push({ t: 'moon', i: i, q: q, sign: cur.moon });
      }
      prev = cur;
    }
    return ev;
  }
  function hourWord(h) { var ap = h < 12 ? '오전' : '오후', hh = h % 12 === 0 ? 12 : h % 12; return ap + ' ' + hh + '시경'; }

  /* ───────── 별자리 ───────── */
  function aspT(k) { return Math.min(k, 12 - k); }
  function zodiacItems(per) {
    resetUsed();
    var items = [], i, j, seedP = seedOf(per, 'z'), skies = [], moonSigns = [], days = per.days, pre = [];
    if (per.kind !== 'month') { for (j = 0; j < days.length; j++) { var s = skyAt(days[j].y, days[j].m, days[j].d, 12); skies.push(s); moonSigns.push(signOf(s.moon)); } }
    var newE = [], fullE = [], sunE = [], sunMid1 = 0, sunMid2 = 0;
    if (per.kind === 'month') {
      scanEvents(per.start, per.days.length).forEach(function (e) { if (e.i >= per.days.length * 24) return; if (e.t === 'new') newE.push(e); else if (e.t === 'full') fullE.push(e); else if (e.t === 'sun') sunE.push(e); });
      sunMid1 = signOf(skyAt(per.base.y, per.base.m, 8, 12).sun); sunMid2 = signOf(skyAt(per.base.y, per.base.m, 23, 12).sun);
    }
    for (i = 0; i < 12; i++) {
      var sd = seedP + '|' + i, o = { score: 0, t: 0, best: 0, worst: 0, nt: -1, ft: -1 };
      if (per.kind === 'day') { o.t = aspT((moonSigns[0] - i + 12) % 12); o.score = clamp(ASPBASE[o.t] + ri(sd + '|j', 9) - 4, 45, 98); }
      else if (per.kind === 'week') {
        var tot = 0, sc = [];
        for (j = 0; j < 7; j++) { var v = clamp(ASPBASE[aspT((moonSigns[j] - i + 12) % 12)] + ri(sd + '|d' + j, 9) - 4, 40, 98); sc.push(v); tot += v; if (v > sc[o.best]) o.best = j; if (v < sc[o.worst]) o.worst = j; }
        o.score = tot / 7 + (ri(sd + '|w', 7) - 3);
      } else {
        var sw = (SUNW[aspT((sunMid1 - i + 12) % 12)] + SUNW[aspT((sunMid2 - i + 12) % 12)]) / 2, nw = 0, fw = 0;
        newE.forEach(function (e) { var tt = aspT((e.sign - i + 12) % 12); nw += NEWW[tt] / newE.length; o.nt = tt; });
        fullE.forEach(function (e) { var tt = aspT((e.sign - i + 12) % 12); fw += FULLW[tt] / fullE.length; o.ft = tt; });
        o.score = 64 + 1.2 * (sw + nw + fw) + ri(sd + '|j', 7) - 3;
      }
      pre.push(o);
    }
    if (per.kind !== 'day') { var ns = normScores(pre.map(function (o) { return o.score; })); pre.forEach(function (o, i) { o.score = ns[i]; }); }
    for (i = 0; i < 12; i++) {
      var S = SIGNS[i], o2 = pre[i], sd2 = seedP + '|' + i, score = o2.score, tier = tierOf(score), lead, reason, extraTxt = '', tw = TW[S.el], t = o2.t;
      if (per.kind === 'day') {
        var moonEl = moonSigns[0] % 4; tw = TW[moonEl];
        lead = fill(pickU(ASPLEAD[t], sd2 + '|l', 'asp' + t), { m: SIGNS[moonSigns[0]].n, P: per.P });
        extraTxt = pickU(ELEMLINE[moonEl][tier], sd2 + '|e', 'el' + moonEl + tier);
        reason = ['달이 같은 자리에 머무는 날', '달과 이웃한 자리', '달과 우호적인 각도', '달과 직각, 긴장 주의', '달과 삼각 조화', '달과 어긋난 각도', '달과 정반대 자리'][t];
      } else if (per.kind === 'week') {
        var bd = days[o2.best], wdy = days[o2.worst];
        lead = pickU(WEEKLEAD[tier], sd2 + '|l', 'wl' + tier) + ' 가장 좋은 날은 ' + DOW[dowOf(bd)] + '요일(' + mdStr(bd) + '), 신중하게 움직일 날은 ' + DOW[dowOf(wdy)] + '요일(' + mdStr(wdy) + ')입니다.';
        reason = '좋은 날 ' + DOW[dowOf(bd)] + '요일';
      } else {
        lead = pickU(MONTHLEAD[tier], sd2 + '|l', 'ml' + tier);
        if (o2.nt >= 0) extraTxt = '신월(' + mdStr(newE[0].q.o) + ', ' + SIGNS[newE[0].sign].n + ') 영향: ' + NEWTXT[o2.nt];
        if (o2.ft >= 0) extraTxt += (extraTxt ? ' ' : '') + '보름달(' + mdStr(fullE[0].q.o) + ', ' + SIGNS[fullE[0].sign].n + ') 영향: ' + FULLTXT[o2.ft];
        reason = o2.nt >= 0 ? ['신월이 내 자리', '신월과 이웃', '신월과 우호 각도', '신월과 직각', '신월과 삼각 조화', '신월과 어긋난 각도', '신월과 마주 봄'][o2.nt] : '달의 흐름';
      }
      var cats = catLines(sd2, score, tw, null), bw = bestWorst(cats), lk = luckyOf(sd2);
      items.push({
        name: S.e + ' ' + S.n, nm: S.n, em: S.e, sub: S.rg, score: score, reason: reason, tr: S.tr, kw: S.kw,
        total: lead + (extraTxt ? ' ' + extraTxt : ''), cats: cats, lucky: lk, tip: advFix(pickU(ADV[tier], sd2 + '|adv', 'adv' + tier), per),
        one: reason + ' · ' + CATS[bw.b] + ' 상승, ' + CATS[bw.w] + ' 주의'
      });
    }
    return { items: items, skies: skies, moonSigns: moonSigns, newE: newE, fullE: fullE, sunE: sunE };
  }

  /* ───────── 띠 ───────── */
  function samjae(animal, yb) {
    var groups = [[8, 0, 4, [2, 3, 4]], [11, 3, 7, [5, 6, 7]], [2, 6, 10, [8, 9, 10]], [5, 9, 1, [11, 0, 1]]], g;
    for (g = 0; g < 4; g++) { if (groups[g][0] === animal || groups[g][1] === animal || groups[g][2] === animal) { var ix = groups[g][3].indexOf(yb); return ix < 0 ? null : ['들삼재', '눌삼재', '날삼재'][ix]; } }
    return null;
  }
  function targetInfo(per, dayObj) {
    // 일·월·연 → 간지
    if (per.kind === 'day' || per.kind === 'week') { var di = dayIdx(dayObj); return { b: di % 12, s: di % 10, T: '일진 ' + ST[di % 10] + BR[di % 12] + '(' + STH[di % 10] + BRH[di % 12] + ')일', ganji: ST[di % 10] + BR[di % 12] }; }
    if (per.kind === 'month') { var mb = monthBranch(per.base.m, 15), ms = monthStem(per.base.y, per.base.m, 15); return { b: mb, s: ms, T: '월건 ' + ST[ms] + BR[mb] + '(' + STH[ms] + BRH[mb] + ')월', ganji: ST[ms] + BR[mb] }; }
    var yi = yearIdx(per.year); return { b: yi % 12, s: yi % 10, T: '세운 ' + ST[yi % 10] + BR[yi % 12] + '(' + STH[yi % 10] + BRH[yi % 12] + ')년', ganji: ST[yi % 10] + BR[yi % 12] };
  }
  function scoreBS(a, tb, ts, seed) {
    var rel = branchRel(a, tb), ten = relOf(BE[a], SE[ts]);
    return { rel: rel, ten: ten, score: clamp(RELBASE[rel] + TENBONUS[ten] + ri(seed, 7) - 3, 42, 98) };
  }
  function extraOf(rel, ten) {
    var ex = {}, k, a = RELTW[rel] || {}, b = TENCAT[ten] || {};
    for (k in a) ex[k] = (ex[k] || 0) + a[k]; for (k in b) ex[k] = (ex[k] || 0) + b[k];
    return ex;
  }
  function animalYears(b, lo, hi) { var r = [], y; for (y = lo || 1960; y <= (hi || 2019); y++) { if ((((y - 4) % 12) + 12) % 12 === b) r.push(y); } return r; }
  function zodiacAnimalItems(per) {
    resetUsed();
    var items = [], a, j, seedP = seedOf(per, 'a'), days = per.days, infos = [], pre = [];
    if (per.kind === 'week') { for (j = 0; j < 7; j++) infos.push(targetInfo(per, days[j])); }
    var ti = per.kind === 'week' ? null : targetInfo(per, per.base);
    for (a = 0; a < 12; a++) {
      var sd = seedP + '|' + a, o = { score: 0, best: -1, worst: -1, rels: [], rel: '', ten: '' };
      if (per.kind === 'week') {
        var tot = 0, sc = [];
        for (j = 0; j < 7; j++) { var r = scoreBS(a, infos[j].b, infos[j].s, sd + '|d' + j); sc.push(r.score); o.rels.push(r); tot += r.score; if (o.best < 0 || r.score > sc[o.best]) o.best = j; if (o.worst < 0 || r.score < sc[o.worst]) o.worst = j; }
        o.score = tot / 7; o.rel = o.rels[o.best].rel; o.ten = o.rels[o.best].ten;
      } else { var r1 = scoreBS(a, ti.b, ti.s, sd + '|j'); o.score = r1.score; o.rel = r1.rel; o.ten = r1.ten; }
      pre.push(o);
    }
    if (per.kind === 'week') { var ns = normScores(pre.map(function (o) { return o.score; })); pre.forEach(function (o, i) { o.score = ns[i]; }); }
    for (a = 0; a < 12; a++) {
      var A = ANIMALS[a], o2 = pre[a], sd2 = seedP + '|' + a, aName = A.n + '띠', score = o2.score, tier = tierOf(score), lead, reason, extra, sjLine = '', rel = o2.rel, ten = o2.ten;
      var yrs = animalYears(a), sub = yrs.map(function (y) { return String(y).slice(2); }).join('·') + '년생';
      if (per.kind === 'week') {
        var bi = infos[o2.best], wi = infos[o2.worst];
        lead = pickU(WEEKLEAD[tier], sd2 + '|l', 'wl' + tier) + ' 가장 좋은 날은 ' + DOW[dowOf(days[o2.best])] + '요일(' + mdStr(days[o2.best]) + ', ' + bi.ganji + '일, ' + RELSHORT[o2.rels[o2.best].rel] + '), 신중하게 움직일 날은 ' + DOW[dowOf(days[o2.worst])] + '요일(' + mdStr(days[o2.worst]) + ', ' + wi.ganji + '일, ' + RELSHORT[o2.rels[o2.worst].rel] + ')입니다.';
        reason = '좋은 날 ' + DOW[dowOf(days[o2.best])] + '요일';
        var ex = extraOf(rel, ten); extra = { love: (ex.love || 0) / 2, money: (ex.money || 0) / 2, work: (ex.work || 0) / 2, health: (ex.health || 0) / 2 };
      } else {
        var v = { T: ti.T, tb: BR[ti.b] + '(' + BRH[ti.b] + ')', a: aName, P: per.P, S: ST[ti.s] + '(' + STH[ti.s] + ')' + ELN[SE[ti.s]] };
        lead = fill(RELLEAD[rel], v) + ' ' + fill(TENLEAD[ten], v);
        reason = ti.ganji + (per.kind === 'day' ? '일' : per.kind === 'month' ? '월' : '년') + '과 ' + RELSHORT[rel];
        extra = extraOf(rel, ten);
        if (per.kind === 'year') { var sj = samjae(a, ti.b); if (sj) sjLine = per.year + '년은 ' + aName + '의 ' + sj + '에 해당한다고 전해집니다. 전통 속설이므로 겁먹기보다 건강 검진과 안전 점검, 큰 결정 전 신중함의 계기로 삼으시기 바랍니다.'; }
      }
      var cats = catLines(sd2, score, [0, 0, 0, 0], extra), bw = bestWorst(cats), lk = luckyOf(sd2);
      items.push({
        name: A.e + ' ' + aName, nm: aName, em: A.e, sub: sub, score: score, reason: reason, tr: A.st, kw: '', total: lead + (sjLine ? ' ' + sjLine : ''), cats: cats, lucky: lk,
        tip: advFix(pickU(ADV[tier], sd2 + '|adv', 'adv' + tier), per), one: reason + ' · ' + CATS[bw.b] + ' 상승, ' + CATS[bw.w] + ' 주의', rel: rel, ten: ten, sj: sjLine ? 1 : 0
      });
    }
    return { items: items, ti: ti };
  }
  /* ───────── 글(문서) 만들기 ───────── */
  function degIn(lon) { return Math.floor(rev(lon) % 30); }
  function sortRank(items, per) { return items.slice().sort(function (a, b) { return (b.score - a.score) || (hstr(a.nm + per.variant) - hstr(b.nm + per.variant)); }); }
  function blocksOf(it, withCats) {
    var bl = [['총운', it.total]], i;
    for (i = 0; i < it.cats.length; i++) bl.push([it.cats[i].label + ' ' + stars(it.cats[i].sc), it.cats[i].text]);
    return bl;
  }
  function finishItems(items) { items.forEach(function (it) { if (!it.blocks) it.blocks = blocksOf(it); }); }
  function wd(o) { return DOW[dowOf(o)] + '요일'; }
  function commonFaqTail() { return '이 글은 재미와 참고를 위한 읽을거리이며 의학·법률·투자 등 전문적인 판단을 대신하지 않습니다.'; }

  function buildZodiacDoc(per) {
    var R = zodiacItems(per), items = R.items, rank = sortRank(items, per), doc = { kind: '별자리', per: per, items: items, rank: rank, hasScore: true };
    var tags = ['#별자리운세', '#12별자리', '#운세', '#별자리', '#점성술'];
    if (per.kind === 'day') {
      var ms = R.moonSigns[0], s0 = R.skies[0], ph = phaseName(elongOf(s0)), me = ELEM4[ms % 4];
      doc.title = '[' + mdStr(per.base) + ' 별자리 운세] ' + wd(per.base) + ', 달이 ' + SIGNS[ms].n + '에 머무는 날 — 12별자리 운세 TOP5';
      doc.intro = ['안녕하세요. ' + per.range + '의 12별자리 운세를 정리했습니다.', '이 글은 한국시간 정오를 기준으로 달이 어느 별자리에 머무는지 계산하고, 그 별자리와 12별자리 각각이 이루는 각도(같은 자리·우호·긴장·조화·대면 등)를 바탕으로 풀이했습니다. 점성술의 전통 해석을 따른 재미용 참고 자료입니다.'];
      doc.skyTitle = '하늘 읽기: ' + per.range;
      doc.sky = ['달의 위치: ' + SIGNS[ms].n + ' ' + degIn(s0.moon) + '도 부근 · ' + ph, '태양의 위치: ' + SIGNS[signOf(s0.sun)].n, '달의 원소: ' + me + ' (' + SIGNS[ms].kw + '의 기운이 강조되는 날)'];
      var ev = scanEvents(per.base, 1).filter(function (e) { return e.t === 'moon' && e.i > 0 && e.i < 24; });
      if (ev.length) doc.sky.push('달이 ' + hourWord(ev[0].q.h) + ' ' + SIGNS[ev[0].sign].n + '로 옮겨 갑니다. 이 시간 이후에는 ' + SIGNS[ev[0].sign].n + '의 성향도 함께 참고하시기 바랍니다.');
      doc.summary = ['달은 ' + SIGNS[ms].n + '에서 ' + ph + '의 모습입니다.', '가장 흐름이 좋은 별자리: ' + rank.slice(0, 3).map(function (x) { return x.nm; }).join(', '), '신중하게 보낼 별자리: ' + rank.slice(-2).map(function (x) { return x.nm; }).join(', ')];
      doc.hook = SIGNS[ms].n + ' 달 · ' + ph; doc.headline = per.short + ' 별자리 운세'; doc.dateTag = '#' + per.base.m + '월' + per.base.d + '일운세';
      tags.push('#오늘의운세', '#오늘의별자리', doc.dateTag, '#달의별자리');
      doc.faq = [
        ['별자리 운세는 어떤 기준으로 나오나요?', '한국시간 정오 기준의 달과 태양 위치를 계산하고, 달이 머무는 별자리와 각 별자리가 이루는 각도를 점성술의 전통 해석에 따라 풀이한 것입니다. 날짜가 바뀌면 달이 옮겨 가므로 결과도 달라집니다.'],
        ['생일이 별자리 경계일이면 어떻게 보나요?', '경계일 전후에 태어났다면 앞뒤 별자리를 모두 읽어 보시고, 더 와닿는 쪽을 참고하시기 바랍니다. 정확한 태양 별자리는 출생 시각까지 반영해야 확인됩니다.'],
        ['달이 별자리를 옮겨 가는 시간에는 어떻게 하나요?', '하루 안에 달이 다음 별자리로 넘어가는 날에는 넘어간 이후의 시간대에 다음 별자리의 성향이 더해집니다. 본문 상단의 하늘 읽기에 이동 시각을 적어 두었습니다.']
      ];
    } else if (per.kind === 'week') {
      var evw = scanEvents(per.start, 7).filter(function (e) { return (e.t === 'new' || e.t === 'full') && e.i < 168; });
      doc.title = '[주간 별자리 운세] ' + per.range + ' ' + per.P + ' 12별자리 운세 TOP5';
      doc.intro = ['안녕하세요. ' + per.range + ' ' + per.P + '의 12별자리 주간 운세를 정리했습니다.', '월요일부터 일요일까지 매일 한국시간 정오의 달 위치를 계산하고, 달이 12별자리 각각과 이루는 각도를 모아 한 주의 흐름과 좋은 날·신중해야 할 날을 뽑았습니다. 점성술의 전통 해석을 따른 재미용 참고 자료입니다.'];
      doc.skyTitle = '이번 주 달의 이동';
      doc.sky = per.days.map(function (d, i) { return DOW[dowOf(d)] + '(' + d.m + '/' + d.d + ') 달: ' + SIGNS[R.moonSigns[i]].n; });
      evw.forEach(function (e) { doc.sky.push((e.t === 'new' ? '신월(삭)' : '보름달') + ': ' + mdStr(e.q.o) + ' ' + wd(e.q.o) + ', ' + SIGNS[e.sign].n); });
      doc.summary = ['가장 흐름이 좋은 별자리: ' + rank.slice(0, 3).map(function (x) { return x.nm; }).join(', '), '신중하게 보낼 별자리: ' + rank.slice(-2).map(function (x) { return x.nm; }).join(', ')];
      doc.hook = per.P + ' 달의 이동'; doc.headline = per.short + ' 주간 별자리 운세'; doc.dateTag = '#주간운세';
      tags.push('#주간운세', '#이번주운세', '#주간별자리운세');
      doc.faq = [
        ['주간 운세는 어떻게 계산하나요?', '일주일 동안 매일 정오의 달 위치와 각 별자리가 이루는 각도를 계산해 평균 흐름을 내고, 그중 가장 좋은 날과 신중해야 할 날을 따로 표시했습니다.'],
        ['좋은 날이 이미 지났다면요?', '좋은 날은 상대적인 흐름일 뿐입니다. 지나간 날은 돌아보는 용도로 보시고 남은 날의 흐름을 참고하시기 바랍니다.'],
        ['신월과 보름달은 운세에 어떤 영향을 주나요?', '점성술에서는 신월을 새로운 시작, 보름달을 결실과 감정의 정리로 해석합니다. 해당 주에 있으면 본문 상단에 날짜와 별자리를 적어 두었습니다.']
      ];
    } else {
      doc.title = '[' + per.range + ' 별자리 운세] 신월과 보름달로 보는 12별자리 월간 운세 TOP5';
      var sunTxt = R.sunE.map(function (e) { return mdStr(e.q.o) + ' 태양이 ' + SIGNS[e.sign].n + '로 이동'; });
      doc.intro = ['안녕하세요. ' + per.range + '의 12별자리 월간 운세를 정리했습니다.', '이 글은 한 달 동안의 태양 위치, 신월(삭)과 보름달이 일어나는 별자리를 계산하고, 12별자리 각각과 이루는 각도를 바탕으로 풀이했습니다. 점성술의 전통 해석을 따른 재미용 참고 자료입니다.'];
      doc.skyTitle = per.range + ' 하늘 읽기';
      doc.sky = [];
      R.newE.forEach(function (e) { doc.sky.push('신월(삭): ' + mdStr(e.q.o) + ' ' + wd(e.q.o) + ', ' + SIGNS[e.sign].n + ' (새로운 시작·다짐)'); });
      R.fullE.forEach(function (e) { doc.sky.push('보름달: ' + mdStr(e.q.o) + ' ' + wd(e.q.o) + ', ' + SIGNS[e.sign].n + ' (결실·감정의 정리)'); });
      sunTxt.forEach(function (t) { doc.sky.push('태양: ' + t); });
      doc.summary = ['가장 흐름이 좋은 별자리: ' + rank.slice(0, 3).map(function (x) { return x.nm; }).join(', '), '신중하게 보낼 별자리: ' + rank.slice(-2).map(function (x) { return x.nm; }).join(', ')];
      doc.hook = per.range + ' 신월·보름달'; doc.headline = per.range + ' 별자리 운세'; doc.dateTag = '#' + per.base.m + '월운세';
      tags.push('#월간운세', '#' + per.base.m + '월운세', '#신월', '#보름달');
      doc.faq = [
        ['월간 운세는 어떻게 계산하나요?', '한 달 동안의 태양 별자리 이동과 신월·보름달이 일어나는 별자리를 계산하고, 각 별자리와 이루는 각도를 점성술의 전통 해석에 따라 풀이했습니다.'],
        ['신월과 보름달은 무엇인가요?', '신월(삭)은 달이 보이지 않는 시기로 새로운 시작을, 보름달은 달이 가득 차는 시기로 결실과 감정의 정리를 상징한다고 해석합니다.'],
        ['월초와 월말의 흐름이 다르게 느껴지는데요?', '월간 운세는 한 달의 큰 흐름이며, 태양이 별자리를 옮기는 시점을 전후로 분위기가 달라질 수 있습니다. 본문 상단의 날짜를 참고하시기 바랍니다.']
      ];
    }
    doc.tags = tags;
    doc.closing = ['지금까지 ' + per.name + '의 12별자리 운세를 살펴보았습니다. 운세는 방향을 가늠하는 참고일 뿐, 나의 선택과 행동이 가장 큰 힘입니다.', '도움이 되셨다면 공감과 이웃 추가로 다음 운세도 받아 보시기 바랍니다.'];
    doc.itemsTitle = '12별자리별 운세';
    finishItems(items);
    return doc;
  }

  function buildAnimalDoc(per) {
    var R = zodiacAnimalItems(per), items = R.items, rank = sortRank(items, per), doc = { kind: '띠', per: per, items: items, rank: rank, hasScore: true }, ti = R.ti;
    var tags = ['#띠별운세', '#12지신', '#운세', '#띠운세', '#사주'];
    if (per.kind === 'day') {
      var s = skyAt(per.base.y, per.base.m, per.base.d, 12);
      doc.title = '[' + mdStr(per.base) + ' 띠별 운세] ' + wd(per.base) + ' ' + ti.ganji + '일 — 12띠 운세 TOP5';
      doc.intro = ['안녕하세요. ' + per.range + '의 12띠별 운세를 정리했습니다.', '이 글은 그날의 일진(日辰)인 ' + ti.T.replace('일진 ', '') + '과 각 띠의 지지가 이루는 관계(육합·삼합·충·형·해)와 오행의 상생·상극을 바탕으로 풀이했습니다. 전통 간지 해석을 따른 재미용 참고 자료입니다.'];
      doc.skyTitle = '오늘의 일진 읽기';
      doc.sky = ['일진(日辰): ' + ti.T.replace('일진 ', ''), '일진의 오행: 천간 ' + ELN[SE[ti.s]] + '(' + ELH[SE[ti.s]] + '), 지지 ' + ELN[BE[ti.b]] + '(' + ELH[BE[ti.b]] + ') · ' + ANIMALS[ti.b].n + '의 날', '같은 ' + ANIMALS[ti.b].n + '띠는 일진과 지지가 같은 날입니다.'];
      doc.summary = ['오늘은 ' + ANIMALS[ti.b].n + '의 날(' + ti.ganji + '일)입니다.', '가장 흐름이 좋은 띠: ' + rank.slice(0, 3).map(function (x) { return x.nm; }).join(', '), '신중하게 보낼 띠: ' + rank.slice(-2).map(function (x) { return x.nm; }).join(', ')];
      doc.hook = ti.ganji + '일 · ' + ANIMALS[ti.b].n + '의 날'; doc.headline = per.short + ' 띠별 운세'; doc.dateTag = '#' + per.base.m + '월' + per.base.d + '일운세';
      tags.push('#오늘의운세', '#오늘의띠별운세', doc.dateTag);
      doc.faq = [
        ['일진은 무엇인가요?', '날짜마다 붙는 60갑자의 이름으로, 천간 10개와 지지 12개가 순서대로 짝을 지어 60일 주기로 돌아옵니다. 이 글은 일진의 지지와 각 띠의 지지가 이루는 관계를 중심으로 풀이했습니다.'],
        ['띠는 어떻게 정하나요?', '일반적으로 입춘(양력 2월 4일경)을 한 해의 시작으로 봅니다. 1월 또는 2월 초에 태어났다면 전년도의 띠를 참고하시기 바랍니다.'],
        ['육합과 충은 무슨 뜻인가요?', '육합은 지지 두 개가 서로 끌어당겨 협력하는 관계, 충은 서로 부딪쳐 변동이 생기는 관계로 전통적으로 해석합니다. 좋고 나쁨을 단정하기보다 흐름을 가늠하는 참고로 보시기 바랍니다.']
      ];
    } else if (per.kind === 'week') {
      doc.title = '[주간 띠별 운세] ' + per.range + ' ' + per.P + ' 12띠 운세 TOP5';
      doc.intro = ['안녕하세요. ' + per.range + ' ' + per.P + '의 12띠별 주간 운세를 정리했습니다.', '월요일부터 일요일까지 매일의 일진과 각 띠의 지지가 이루는 관계를 모아 한 주의 흐름과 가장 좋은 날, 신중해야 할 날을 뽑았습니다. 전통 간지 해석을 따른 재미용 참고 자료입니다.'];
      doc.skyTitle = '이번 주 일진';
      doc.sky = per.days.map(function (d) { var di = dayIdx(d); return DOW[dowOf(d)] + '(' + d.m + '/' + d.d + ') ' + ST[di % 10] + BR[di % 12] + '일(' + STH[di % 10] + BRH[di % 12] + ') · ' + ANIMALS[di % 12].n + '의 날'; });
      doc.summary = ['가장 흐름이 좋은 띠: ' + rank.slice(0, 3).map(function (x) { return x.nm; }).join(', '), '신중하게 보낼 띠: ' + rank.slice(-2).map(function (x) { return x.nm; }).join(', ')];
      doc.hook = per.P + ' 일진 흐름'; doc.headline = per.short + ' 주간 띠별 운세'; doc.dateTag = '#주간운세';
      tags.push('#주간운세', '#이번주운세', '#주간띠별운세');
      doc.faq = [
        ['주간 띠별 운세는 어떻게 계산하나요?', '일주일 동안 매일의 일진과 각 띠의 지지가 이루는 관계(육합·삼합·충·형·해)와 오행을 점수로 환산해 평균 흐름을 내고, 가장 좋은 날과 신중해야 할 날을 표시했습니다.'],
        ['내 띠와 같은 지지의 날은 어떤가요?', '같은 지지의 날은 나의 기운이 겹쳐 존재감이 커지는 날로 봅니다. 좋은 일은 커지고 말실수도 눈에 띄기 쉬우니 차분함을 유지하시기 바랍니다.'],
        ['띠는 음력 기준인가요?', '일반적으로 입춘(양력 2월 4일경)을 기준으로 합니다. 1월이나 2월 초에 태어났다면 전년도의 띠를 함께 참고하시기 바랍니다.']
      ];
    } else if (per.kind === 'month') {
      doc.title = '[' + per.range + ' 띠별 운세] ' + ti.ganji + '월 12띠 월간 운세 TOP5';
      doc.intro = ['안녕하세요. ' + per.range + '의 12띠별 월간 운세를 정리했습니다.', '이 글은 달의 기운인 월건(月建) ' + ti.T.replace('월건 ', '') + '과 각 띠의 지지가 이루는 관계, 그리고 오행의 상생·상극을 바탕으로 풀이했습니다. 월이 바뀌는 시점은 절기(월초 4~8일경)를 기준으로 하므로 월 초반은 전달의 기운이 남아 있을 수 있습니다. 전통 간지 해석을 따른 재미용 참고 자료입니다.'];
      doc.skyTitle = '이달의 월건 읽기';
      doc.sky = ['월건(月建): ' + ti.T.replace('월건 ', ''), '월건의 오행: 천간 ' + ELN[SE[ti.s]] + '(' + ELH[SE[ti.s]] + '), 지지 ' + ELN[BE[ti.b]] + '(' + ELH[BE[ti.b]] + ') · ' + ANIMALS[ti.b].n + '의 달'];
      doc.summary = ['가장 흐름이 좋은 띠: ' + rank.slice(0, 3).map(function (x) { return x.nm; }).join(', '), '신중하게 보낼 띠: ' + rank.slice(-2).map(function (x) { return x.nm; }).join(', ')];
      doc.hook = ti.ganji + '월 · ' + ANIMALS[ti.b].n + '의 달'; doc.headline = per.range + ' 띠별 운세'; doc.dateTag = '#' + per.base.m + '월운세';
      tags.push('#월간운세', '#' + per.base.m + '월운세', '#월간띠별운세');
      doc.faq = [
        ['월건은 무엇인가요?', '달마다 붙는 간지로, 절기를 기준으로 한 달이 바뀝니다. 이 글은 월건의 지지와 각 띠의 지지가 이루는 관계를 중심으로 풀이했습니다.'],
        ['월초에는 전달 운세를 봐야 하나요?', '월이 바뀌는 기준이 양력 1일이 아니라 절기(4~8일경)이므로, 월 초반은 전달의 기운이 남아 있을 수 있습니다.'],
        ['띠는 어떻게 정하나요?', '일반적으로 입춘(양력 2월 4일경)을 한 해의 시작으로 봅니다. 1월이나 2월 초에 태어났다면 전년도의 띠를 참고하시기 바랍니다.']
      ];
    }
    doc.tags = tags;
    doc.closing = ['지금까지 ' + per.name + '의 12띠별 운세를 살펴보았습니다. 운세는 방향을 가늠하는 참고일 뿐, 나의 선택과 행동이 가장 큰 힘입니다.', '도움이 되셨다면 공감과 이웃 추가로 다음 운세도 받아 보시기 바랍니다.'];
    doc.itemsTitle = '12띠별 운세';
    finishItems(items);
    return doc;
  }

  /* ───────── 사주 ───────── */
  function buildSajuSeun(year, variant) {
    var per = makePeriod('year', { y: year, m: 1, d: 1 }, variant), R = zodiacAnimalItems(per), items = R.items, rank = sortRank(items, per), ti = R.ti, yi = yearIdx(year), np = napeum(yi);
    var doc = { kind: '띠', per: per, items: items, rank: rank, hasScore: true, saju: 'se' }, i;
    var sj = items.filter(function (x) { return x.sj; });
    var sjNames = sj.map(function (x) { return x.nm + '(' + samjae(ANIMALS.map(function (a) { return a.n + '띠'; }).indexOf(x.nm), ti.b) + ')'; });
    doc.title = '[' + year + '년 띠별 운세] ' + ti.ganji + '(' + STH[ti.s] + BRH[ti.b] + ')년 12띠 신년운세 — 삼재·재물·연애운 총정리';
    doc.intro = ['안녕하세요. ' + year + '년 ' + ti.ganji + '(' + STH[ti.s] + BRH[ti.b] + ')년 12띠 운세를 사주의 세운(歲運) 방식으로 정리했습니다.',
      '세운은 해마다 바뀌는 하늘의 기운(천간)과 땅의 기운(지지)을 뜻합니다. ' + year + '년은 천간 ' + ST[ti.s] + '(' + STH[ti.s] + ')으로 ' + ELN[SE[ti.s]] + '(' + ELH[SE[ti.s]] + ') 기운, 지지 ' + BR[ti.b] + '(' + BRH[ti.b] + ')로 ' + ANIMALS[ti.b].n + '의 해이며 ' + ELN[BE[ti.b]] + '(' + ELH[BE[ti.b]] + ') 기운입니다. 납음오행으로는 ' + np.n + ', 곧 ' + np.d + '에 해당합니다. 새해는 입춘(양력 2월 4일경)부터 시작하는 것으로 봅니다. 전통 간지 해석을 따른 재미용 참고 자료입니다.'];
    doc.skyTitle = year + '년 세운 읽기';
    doc.sky = ['세운: ' + ti.ganji + '(' + STH[ti.s] + BRH[ti.b] + ')년 · ' + ANIMALS[ti.b].n + '의 해', '오행: 천간 ' + ELN[SE[ti.s]] + ', 지지 ' + ELN[BE[ti.b]] + ' · 납음 ' + np.n, ANIMALS[ti.b].n + '띠는 본명년(자기 띠의 해)입니다.'];
    if (sjNames.length) doc.sky.push('삼재 띠(전통 속설): ' + sjNames.join(', '));
    var good = items.filter(function (x) { return x.rel === '육합' || x.rel === '삼합'; }).map(function (x) { return x.nm; }), bad = items.filter(function (x) { return x.rel === '충' || x.rel === '형' || x.rel === '해'; }).map(function (x) { return x.nm; });
    doc.summary = ['가장 흐름이 좋은 띠: ' + rank.slice(0, 3).map(function (x) { return x.nm; }).join(', '), '합(合)의 인연이 있는 띠: ' + (good.join(', ') || '없음'), '충·형·해로 신중해야 할 띠: ' + (bad.join(', ') || '없음')];
    doc.hook = ti.ganji + '년 · ' + ANIMALS[ti.b].n + '의 해'; doc.headline = year + '년 띠별 신년운세'; doc.dateTag = '#' + year + '년운세';
    doc.tags = ['#' + year + '년운세', '#신년운세', '#띠별운세', '#사주', '#삼재', '#' + ANIMALS[ti.b].n + '띠'];
    doc.faq = [
      ['세운은 무엇인가요?', '해마다 바뀌는 간지의 기운을 뜻합니다. 해의 지지와 내 띠의 지지가 이루는 관계(합·충·형·해)와 천간의 오행을 함께 보아 한 해의 흐름을 풀이합니다.'],
      ['삼재는 정말 나쁜 일이 생기는 해인가요?', '삼재는 3년 동안 이어진다고 전해지는 전통 속설입니다. 나쁜 일이 정해져 있다는 뜻이 아니라, 건강과 안전을 점검하고 큰 결정을 신중히 하라는 의미로 받아들이시기 바랍니다.'],
      [year + '년은 언제부터 시작하나요?', '사주에서는 양력 1월 1일이 아니라 입춘(양력 2월 4일경)부터 새해로 봅니다. 입춘 이전에 태어난 분은 전년도 띠를 기준으로 보시기 바랍니다.']
    ];
    doc.closing = ['지금까지 ' + year + '년 12띠 신년운세를 살펴보았습니다. 사주는 방향을 가늠하는 참고일 뿐, 나의 선택과 노력이 가장 큰 힘입니다.', '도움이 되셨다면 공감과 이웃 추가로 다음 글도 받아 보시기 바랍니다.'];
    doc.itemsTitle = year + '년 12띠별 운세';
    items.forEach(function (it) { it.name = it.name + ' (' + it.sub + ')'; it.sub = ''; });
    finishItems(items);
    return doc;
  }

  function buildSajuBirth(animalIdx, year, variant) {
    var per = makePeriod('year', { y: year, m: 1, d: 1 }, variant), A = ANIMALS[animalIdx], aName = A.n + '띠', yrs = animalYears(animalIdx), ti = targetInfo(per, per.base), items = [], i;
    yrs.forEach(function (by, ix) {
      var yi = yearIdx(by), s = yi % 10, b = yi % 12, np = napeum(yi), sd = seedOf(per, 'b' + by);
      var rel = branchRel(b, ti.b), ten = relOf(SE[s], SE[ti.s]), score = clamp(RELBASE[rel] + TENBONUS[ten] + ri(sd + '|j', 7) - 3, 42, 98);
      var v = { T: ti.T, tb: BR[ti.b] + '(' + BRH[ti.b] + ')', a: aName, P: year + '년', S: ST[ti.s] + '(' + STH[ti.s] + ')' + ELN[SE[ti.s]] };
      var cats = catLines(sd, score, [0, 0, 0, 0], extraOf(rel, ten)), lk = luckyOf(sd), tier = tierOf(score);
      var minAge = year - by - 1, ageTxt = minAge < 0 ? '' : ' · ' + year + '년 기준 만 ' + minAge + '~' + (minAge + 1) + '세';
      var bl = [['연주(年柱)', ST[s] + BR[b] + '(' + STH[s] + BRH[b] + ')년 · 납음오행 ' + np.n + ' — ' + np.d + '. 천간은 ' + ELN[SE[s]] + '(' + ELH[SE[s]] + '), 지지는 ' + ELN[BE[b]] + '(' + ELH[BE[b]] + ')의 기운입니다.'],
        ['타고난 기질', ST[s] + '(' + STH[s] + ')의 기운이라 ' + STEM_TR[s] + ' ' + A.st],
        ['주의할 점', A.ct],
        [year + '년 운세', fill(RELLEAD[rel], v) + ' ' + fill(TENLEAD[ten], v)]];
      var sjt = samjae(animalIdx, ti.b); if (sjt) bl.push(['삼재', year + '년은 ' + aName + '의 ' + sjt + '에 해당한다고 전해지는 전통 속설입니다. 건강과 안전 점검, 큰 결정 전 신중함의 계기로 삼으시기 바랍니다.']);
      for (var c = 0; c < 4; c++) bl.push([cats[c].label + ' ' + stars(cats[c].sc), cats[c].text]);
      items.push({ name: by + '년생 ' + ST[s] + BR[b] + '(' + STH[s] + BRH[b] + ')년 ' + aName, nm: by + '년생', em: A.e, sub: np.n + ageTxt, score: score, blocks: bl, lucky: lk, tip: advFix(pick(ADV[tier], sd + '|adv'), per), reason: year + '년 ' + RELSHORT[rel], one: np.n + ' · ' + year + '년 ' + RELSHORT[rel], rel: rel });
    });
    var rank = sortRank(items, per);
    var doc = { kind: '띠', per: per, items: items, rank: rank, hasScore: true, saju: 'by' };
    var ys = yrs.map(function (y) { return y + '년생'; }).join(', ');
    doc.title = '[' + aName + ' 사주] ' + ys + ' 출생년별 타고난 기질과 ' + year + '년 운세';
    doc.intro = ['안녕하세요. ' + aName + '(' + BR[animalIdx] + '·' + BRH[animalIdx] + ')의 출생년별 사주를 정리했습니다.',
      '같은 ' + aName + '라도 태어난 해의 천간(甲乙丙丁…)이 달라 기질과 운의 결이 다릅니다. 태어난 해의 연주(年柱)와 납음오행을 바탕으로 타고난 기질을 풀고, ' + year + '년 세운(' + ti.ganji + '년)과의 관계로 ' + year + '년 운세를 더했습니다. 입춘(양력 2월 4일경) 이전 출생은 전년도 기준으로 보시기 바랍니다. 전통 간지 해석을 따른 재미용 참고 자료입니다.'];
    doc.skyTitle = aName + ' 한눈에 보기';
    doc.sky = ['지지: ' + BR[animalIdx] + '(' + BRH[animalIdx] + ') · ' + ELN[BE[animalIdx]] + '(' + ELH[BE[animalIdx]] + ') 기운', '출생년: ' + ys, year + '년 세운: ' + ti.T.replace('세운 ', '')];
    doc.summary = ['가장 흐름이 좋은 출생년: ' + rank.slice(0, 2).map(function (x) { return x.nm; }).join(', '), aName + '의 강점: ' + A.st];
    doc.hook = aName + ' 출생년별 사주'; doc.headline = aName + ' 출생년별 사주'; doc.dateTag = '#' + aName + '사주';
    doc.tags = ['#' + aName + '사주', '#' + aName + '운세', '#' + year + '년운세', '#사주', '#띠별운세', '#납음오행'];
    doc.faq = [
      ['같은 띠인데 왜 출생년마다 풀이가 다른가요?', '띠는 지지(12가지)만 나타내고, 출생년에는 천간(10가지)도 함께 붙기 때문입니다. 천간이 달라 오행과 납음이 달라지므로 같은 띠라도 기질의 결이 달라집니다.'],
      ['연주와 납음오행은 무엇인가요?', '태어난 해의 간지가 연주이고, 60갑자를 둘씩 묶어 오행의 상징을 붙인 것이 납음오행입니다. 예를 들어 노방토는 길가의 흙, 천하수는 하늘의 은하수 같은 물을 뜻합니다.'],
      ['1월이나 2월 초에 태어났는데 띠는 어떻게 보나요?', '사주에서는 입춘(양력 2월 4일경)을 새해로 봅니다. 입춘 이전에 태어났다면 전년도 띠를 기준으로 읽어 보시기 바랍니다.']
    ];
    doc.closing = ['지금까지 ' + aName + ' 출생년별 사주를 살펴보았습니다. 사주는 방향을 가늠하는 참고일 뿐, 나의 선택과 노력이 가장 큰 힘입니다.', '도움이 되셨다면 공감과 이웃 추가로 다른 띠의 사주도 받아 보시기 바랍니다.'];
    doc.itemsTitle = aName + ' 출생년별 사주';
    return doc;
  }

  function buildSajuKi(variant) {
    var per = makePeriod('year', kstToday(), variant), items = [], a;
    for (a = 0; a < 12; a++) {
      var A = ANIMALS[a], yrs = animalYears(a), sd = 'ki|' + a + '|v' + variant, hp = [], bad = [], samh = [], hap = '';
      var b;
      for (b = 0; b < 12; b++) { var r = branchRel(a, b); if (r === '육합') hap = ANIMALS[b].n + '띠'; if (r === '삼합') samh.push(ANIMALS[b].n + '띠'); if (r === '충') bad.push(ANIMALS[b].n + '띠(충)'); if (r === '형') bad.push(ANIMALS[b].n + '띠(형)'); if (r === '해') bad.push(ANIMALS[b].n + '띠(해)'); }
      var elTr = ['성장과 시작의 기운', '열정과 표현의 기운', '안정과 신뢰의 기운', '결단과 원칙의 기운', '지혜와 유연함의 기운'][BE[a]];
      var bl = [['지지와 오행', BR[a] + '(' + BRH[a] + ')' + eunBr(a) + ' ' + ELN[BE[a]] + '(' + ELH[BE[a]] + ') 기운으로 ' + elTr + '을 상징합니다.'], ['타고난 강점', A.st], ['주의할 점', A.ct], ['잘 맞는 띠', (hap ? hap + '(육합)' : '') + (samh.length ? ', ' + samh.join(', ') + '(삼합)' : '') + '와 서로 힘을 모으기 좋은 인연으로 봅니다.'], ['신중히 대할 띠', bad.join(', ') + '와는 의견 충돌이 생기기 쉬우니 말투와 거리를 조절하시기 바랍니다.'], ['출생년', yrs.map(function (y) { return y + '년'; }).join(', ') + ' (입춘 이전 출생은 전년도 기준)']];
      items.push({ name: A.e + ' ' + A.n + '띠', nm: A.n + '띠', em: A.e, sub: yrs.map(function (y) { return String(y).slice(2); }).join('·') + '년생', score: null, blocks: bl, lucky: null, tip: '', one: A.st });
    }
    var doc = { kind: '띠', per: per, items: items, rank: items, hasScore: false, saju: 'ki' };
    doc.title = '[12띠 사주] 띠별 타고난 기질·궁합 한눈에 보기 (쥐띠부터 돼지띠까지)';
    doc.intro = ['안녕하세요. 12띠의 타고난 기질과 궁합을 사주의 지지(地支) 관계로 정리했습니다.', '띠는 태어난 해의 지지에 해당하며, 두 띠가 이루는 육합·삼합·충·형·해 관계에 따라 서로 끌리거나 부딪히는 정도를 전통적으로 해석합니다. 입춘(양력 2월 4일경) 이전 출생은 전년도 띠로 봅니다. 전통 간지 해석을 따른 재미용 참고 자료입니다.'];
    doc.skyTitle = '용어 간단 정리';
    doc.sky = ['육합: 서로 끌어당겨 협력하는 짝 (자-축, 인-해, 묘-술, 진-유, 사-신, 오-미)', '삼합: 세 띠가 한 기운으로 뭉치는 관계 (신·자·진 / 해·묘·미 / 인·오·술 / 사·유·축)', '충: 정반대 위치의 띠끼리 부딪히는 관계 (자-오, 축-미, 인-신, 묘-유, 진-술, 사-해)'];
    doc.summary = ['12띠의 강점과 주의점을 한 번에 정리했습니다.', '띠마다 잘 맞는 띠와 신중히 대할 띠를 함께 적었습니다.'];
    doc.hook = '12띠 기질·궁합'; doc.headline = '12띠 사주 · 궁합'; doc.dateTag = '#띠궁합';
    doc.tags = ['#12띠', '#띠별성격', '#띠궁합', '#사주', '#띠별운세', '#육합삼합'];
    doc.faq = [
      ['띠 궁합은 얼마나 정확한가요?', '띠 궁합은 지지 두 개의 관계만 보는 간단한 방법입니다. 실제 관계는 성격과 환경, 서로의 노력에 크게 좌우되므로 재미로 참고하시기 바랍니다.'],
      ['충이 있으면 안 맞는 건가요?', '충은 정반대에 놓여 서로 자극이 크다는 뜻입니다. 부딪히기 쉽지만 서로의 부족한 점을 채우는 관계가 되기도 합니다.'],
      ['띠는 음력 설을 기준으로 하나요?', '사주에서는 입춘(양력 2월 4일경)을 기준으로 합니다. 음력 설과 달라 1월이나 2월 초 출생은 전년도 띠일 수 있습니다.']
    ];
    doc.closing = ['지금까지 12띠의 타고난 기질과 궁합을 살펴보았습니다. 띠는 나를 이해하는 하나의 렌즈일 뿐 사람의 가능성을 정하지 않습니다.', '도움이 되셨다면 공감과 이웃 추가로 다음 글도 받아 보시기 바랍니다.'];
    doc.itemsTitle = '12띠별 기질과 궁합';
    return doc;
  }
  /* ───────── 출력 형식: 네이버 블로그 · 스레드 · 인스타 ───────── */
  var DISCLAIMER = '※ 이 글은 점성술·사주 명리의 전통 해석을 바탕으로 한 재미용 읽을거리이며 과학적 근거는 없습니다. 의학·법률·투자 등 중요한 결정은 반드시 전문가와 상의하시기 바랍니다.';
  function topList(doc, n) { return doc.rank.slice(0, Math.min(n, doc.rank.length)); }
  function firstSentence(t) { var m = /^[^.]*\./.exec(t || ''); return m ? m[0] : (t || ''); }
  function itemText(it, doc) {
    var L = ['━━━━━━━━━━━━━━', it.name + (it.sub ? ' (' + it.sub + ')' : '')];
    if (it.score != null) L.push('종합 ' + it.score + '점 ' + stars(it.score) + ' ' + word(it.score));
    if (it.tr && doc.kind === '별자리') L.push(it.tr);
    it.blocks.forEach(function (b) { L.push('▶ ' + b[0] + ': ' + b[1]); });
    if (it.lucky) L.push('🍀 행운의 색 ' + it.lucky.color + ' / 행운의 숫자 ' + it.lucky.num + ' / 행운 아이템 ' + it.lucky.item);
    if (it.tip) L.push('💬 한 줄 조언: ' + it.tip);
    return L.join('\n');
  }
  function blogText(doc) {
    var L = [], n = doc.items.length > 6 ? 5 : 3;
    doc.intro.forEach(function (p) { L.push(p); L.push(''); });
    L.push('📌 한눈에 보기'); doc.summary.forEach(function (s) { L.push('• ' + s); }); L.push('');
    L.push('🌙 ' + doc.skyTitle); doc.sky.forEach(function (s) { L.push('• ' + s); }); L.push('');
    if (doc.hasScore) {
      L.push('🏆 TOP' + n);
      topList(doc, n).forEach(function (it, i) { L.push((i + 1) + '위 ' + it.name + (it.sub ? ' (' + it.sub + ')' : '') + ' ' + it.score + '점 — ' + it.reason); });
      L.push('');
      if (doc.items.length >= 12) { L.push('⚠️ 신중하게 보낼 ' + (doc.kind === '띠' ? '띠' : '별자리')); doc.rank.slice(-2).forEach(function (it) { L.push('• ' + it.name + ' ' + it.score + '점 — ' + it.reason); }); L.push(''); }
    }
    L.push('📖 ' + doc.itemsTitle); L.push('');
    (doc.hasScore && doc.saju !== 'by' ? doc.items : doc.items).forEach(function (it) { L.push(itemText(it, doc)); L.push(''); });
    L.push('━━━━━━━━━━━━━━'); L.push('');
    doc.closing.forEach(function (p) { L.push(p); L.push(''); });
    L.push('❓ 자주 묻는 질문'); L.push('');
    doc.faq.forEach(function (f) { L.push('Q. ' + f[0]); L.push('A. ' + f[1]); L.push(''); });
    L.push(DISCLAIMER); L.push('');
    L.push(doc.tags.join(' '));
    return L.join('\n');
  }
  function oneLine(it) { return it.name + (it.score != null ? ' ' + it.score + '점' : '') + '\n' + it.one + (it.lucky ? '\n🍀 ' + it.lucky.color + ' · ' + it.lucky.num : ''); }
  function threadsPosts(doc) {
    var P = [], tag = doc.tags[0], n = doc.items.length > 6 ? 5 : 3, i, head, top = '';
    if (doc.hasScore) { topList(doc, n).forEach(function (it, k) { top += (k + 1) + '위 ' + it.name + ' ' + it.score + '점\n'; }); }
    head = '🔮 ' + doc.headline + (doc.hasScore ? ' TOP' + Math.min(n, doc.rank.length) : '') + '\n\n' + top + (top ? '\n' : '') + doc.hook + '\n👇 한 줄 풀이는 답글에 이어서 올립니다\n\n' + tag;
    P.push(head);
    for (i = 0; i < doc.items.length; i += 3) {
      var chunk = doc.items.slice(i, i + 3), t = chunk.map(oneLine).join('\n\n');
      if (t.length > 480) t = chunk.map(function (it) { return it.name + (it.score != null ? ' ' + it.score + '점' : '') + '\n' + it.one; }).join('\n\n');
      P.push(t);
    }
    P.push('끝까지 읽어 주셔서 감사합니다 🙏\n내 ' + (doc.kind === '띠' ? '띠' : '별자리') + '는 어떤 흐름이었나요? 댓글로 알려 주세요.\n전체 풀이는 블로그에서 확인하실 수 있습니다.\n\n※ 재미로 보는 참고용입니다.');
    return P.map(function (t) { return t.length > 500 ? t.slice(0, 497) + '…' : t; });
  }
  function instaCaption(doc) {
    var L = ['🔮 ' + doc.headline, doc.hook + ' ✨', ''], n = doc.items.length > 6 ? 5 : 3, grp = doc.kind === '띠' ? '띠' : '별자리';
    if (doc.hasScore) { L.push('🏆 TOP' + Math.min(n, doc.rank.length)); topList(doc, n).forEach(function (it, k) { L.push((k + 1) + '위 ' + it.name + ' ' + it.score + '점'); }); L.push(''); }
    L.push('📋 한 줄 요약');
    doc.items.forEach(function (it) { L.push(it.name + (it.score != null ? ' ' + it.score + '점' : '') + ' — ' + it.one); });
    L.push('', '💬 내 ' + grp + '는 몇 점이었나요? 댓글로 남겨 주세요!', '📌 저장해 두고 필요할 때 다시 확인해 보세요.', '※ 재미로 보는 참고용입니다.', '');
    var extra = doc.kind === '별자리' ? SIGNS.map(function (s) { return '#' + s.n; }) : ANIMALS.map(function (a) { return '#' + a.n + '띠'; });
    var tags = doc.tags.concat(extra), seen = {}, out = [];
    tags.forEach(function (t) { if (!seen[t] && out.length < 28) { seen[t] = 1; out.push(t); } });
    L.push(out.join(' '));
    return L.join('\n');
  }
  function instaSlides(doc) {
    var S = [], grp = doc.kind === '띠' ? '12띠' : '12별자리';
    S.push({ t: '표지', x: doc.headline + '\n' + doc.hook + '\n\n내 ' + (doc.kind === '띠' ? '띠' : '별자리') + '는? 옆으로 넘겨 보세요 →' });
    doc.items.forEach(function (it, i) {
      var body = (it.score != null ? it.score + '점 ' + stars(it.score) + ' ' + word(it.score) + '\n' : '') + firstSentence(it.blocks[0][1]) + '\n' + (it.lucky ? '🍀 행운의 색 ' + it.lucky.color + ' · 숫자 ' + it.lucky.num + '\n' : '') + '👉 ' + it.one;
      S.push({ t: (i + 1) + '. ' + it.name, x: body });
    });
    S.push({ t: '마무리', x: doc.headline + ' 끝!\n저장해 두고 필요할 때 다시 확인해 보세요 📌\n친구에게 공유하면 함께 볼 수 있어요 💌\n\n※ 재미로 보는 참고용입니다.' });
    return S;
  }
  /* ───────── 화면(관리자 탭) ───────── */
  function $(id) { return document.getElementById(id); }
  function mk(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function copyText(text, btn) {
    var done = function () { if (!btn) return; var o = btn.getAttribute('data-o') || btn.textContent; btn.setAttribute('data-o', o); btn.textContent = '✔ 복사됨'; setTimeout(function () { btn.textContent = o; }, 1400); };
    var fb = function () { var ta = document.createElement('textarea'); ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0'; document.body.appendChild(ta); ta.select(); try { document.execCommand('copy'); done(); } catch (e) { alert('복사하지 못했어요. 글상자를 직접 선택해 복사해 주세요.'); } document.body.removeChild(ta); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, fb); else fb();
  }
  function box(title, sub) { var b = mk('div', 'fg-box'), h = mk('div', 'fg-bh'); h.appendChild(mk('b', '', title)); if (sub) h.appendChild(mk('span', 'fg-sub', sub)); b.appendChild(h); return b; }
  function textCard(label, text, limit) {
    var c = mk('div', 'fg-card'), h = mk('div', 'fg-ch'), ta = mk('textarea', 'fg-ta'), cnt = mk('span', 'fg-cnt'), bt = mk('button', 'fg-copy', '복사');
    h.appendChild(mk('b', '', label)); cnt.textContent = text.length + '자' + (limit ? ' / ' + limit : ''); if (limit && text.length > limit) cnt.className = 'fg-cnt over';
    h.appendChild(cnt); h.appendChild(bt); ta.value = text; ta.readOnly = true; ta.rows = Math.min(14, Math.max(3, text.split('\n').length + 1));
    bt.type = 'button'; bt.onclick = function () { copyText(ta.value, bt); }; ta.onclick = function () { ta.select(); };
    c.appendChild(h); c.appendChild(ta); return c;
  }
  /* ───────── 인스타 카드 이미지 (1080×1350) ───────── */
  var CW = 1080, CH = 1350, FONT = '"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR","Noto Sans CJK KR","Nanum Gothic",sans-serif';
  var EMOJI = '"Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji"';
  var GEMINI_PROMPT = {
    star: '인스타그램 세로 카드용 배경 이미지를 만들어 주세요. 비율 4:5(1080×1350). 깊은 남색·보라색 밤하늘에 은은한 별빛과 초승달, 부드러운 오로라 빛. 글자·숫자·로고·워터마크·사람 얼굴은 넣지 말 것. 가운데 70%는 단순하고 어둡게 비워 두고 장식은 가장자리에만. 신비롭고 고급스러운 분위기.',
    ani: '인스타그램 세로 카드용 배경 이미지를 만들어 주세요. 비율 4:5(1080×1350). 따뜻한 한지 질감에 붉은색·금색 전통 문양(구름무늬·단청 느낌)을 가장자리에만 얇게 두를 것. 글자·숫자·로고·워터마크·동물 그림은 넣지 말 것. 가운데 70%는 단순하고 차분하게 비워 둘 것. 어두운 톤으로 흰 글씨가 잘 읽히게.',
    saju: '인스타그램 세로 카드용 배경 이미지를 만들어 주세요. 비율 4:5(1080×1350). 짙은 청록·먹색 바탕에 금색 가는 선의 전통 테두리와 은은한 오행(木火土金水) 색 번짐. 글자·한자·숫자·로고·워터마크는 넣지 말 것. 가운데 70%는 단순하게 비워 둘 것. 고급스럽고 차분한 분위기.'
  };
  function themeOf(doc) { return doc.kind === '별자리' ? 'star' : (doc.saju ? 'saju' : 'ani'); }
  function rnd01(seed) { var h = 2166136261, i; for (i = 0; i < seed.length; i++) { h ^= seed.charCodeAt(i); h = Math.imul(h, 16777619); } return function () { h ^= h << 13; h ^= h >>> 17; h ^= h << 5; return ((h >>> 0) % 100000) / 100000; }; }
  function drawDefaultBg(c, theme, idx) {
    var g = c.createLinearGradient(0, 0, CW * 0.3, CH), r = rnd01(theme + idx), i;
    if (theme === 'star') { g.addColorStop(0, '#0b1026'); g.addColorStop(0.55, '#2b2a6b'); g.addColorStop(1, '#4a2175'); }
    else if (theme === 'saju') { g.addColorStop(0, '#05211c'); g.addColorStop(0.6, '#0b3b33'); g.addColorStop(1, '#141c2b'); }
    else { g.addColorStop(0, '#5c1414'); g.addColorStop(0.6, '#8a3b12'); g.addColorStop(1, '#3d1a0d'); }
    c.fillStyle = g; c.fillRect(0, 0, CW, CH);
    if (theme === 'star') {
      for (i = 0; i < 120; i++) { var a = 0.25 + r() * 0.7, s = 1 + r() * 2.6; c.fillStyle = 'rgba(255,255,255,' + a.toFixed(2) + ')'; c.beginPath(); c.arc(r() * CW, r() * CH, s, 0, 6.2832); c.fill(); }
      var m = c.createRadialGradient(CW - 190, 190, 10, CW - 190, 190, 210); m.addColorStop(0, 'rgba(255,244,200,.95)'); m.addColorStop(0.25, 'rgba(255,244,200,.35)'); m.addColorStop(1, 'rgba(255,244,200,0)');
      c.fillStyle = m; c.fillRect(CW - 420, 0, 420, 420);
    } else {
      c.strokeStyle = theme === 'saju' ? 'rgba(234,196,106,.75)' : 'rgba(250,214,140,.6)'; c.lineWidth = 3; c.strokeRect(46, 46, CW - 92, CH - 92); c.lineWidth = 1.5; c.strokeRect(62, 62, CW - 124, CH - 124);
      for (i = 0; i < 5; i++) { c.fillStyle = 'rgba(255,255,255,0.035)'; c.beginPath(); c.arc(r() * CW, r() * CH, 120 + r() * 220, 0, 6.2832); c.fill(); }
    }
  }
  function drawBg(c, theme, idx, img) {
    if (!img) { drawDefaultBg(c, theme, idx); return; }
    var s = Math.max(CW / img.width, CH / img.height), w = img.width * s, h = img.height * s;
    c.drawImage(img, (CW - w) / 2, (CH - h) / 2, w, h);
    c.fillStyle = 'rgba(8,10,24,.30)'; c.fillRect(0, 0, CW, CH);
  }
  function rrect(c, x, y, w, h, r) { c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); }
  function wrapLines(c, text, maxW) {
    var out = [], paras = String(text).split('\n');
    paras.forEach(function (p) {
      if (!p) { out.push(''); return; }
      var line = '', i, ch;
      for (i = 0; i < p.length; i++) { ch = p[i]; if (c.measureText(line + ch).width > maxW && line) { var sp = line.lastIndexOf(' '); if (ch !== ' ' && sp > line.length * 0.4) { out.push(line.slice(0, sp)); line = line.slice(sp + 1) + ch; } else { out.push(line); line = ch === ' ' ? '' : ch; } } else line += ch; }
      out.push(line);
    });
    return out;
  }
  function drawCard(canvas, slide, i, total, theme, img) {
    canvas.width = CW; canvas.height = CH;
    var c = canvas.getContext('2d'), PAD = 96, BW = CW - PAD * 2, isCover = slide.t === '표지', isEnd = slide.t === '마무리';
    drawBg(c, theme, i, img);
    var lines = String(slide.x).split('\n');
    // 본문 영역 패널
    var top = 190, bottom = CH - 170, scale = 1, blocks, h;
    function layout(sc) {
      var out = [], y = 0;
      var title = isCover || isEnd ? null : slide.t;
      if (title) { c.font = '800 ' + Math.round(74 * sc) + 'px ' + FONT + ',' + EMOJI; wrapLines(c, title, BW - 20).forEach(function (t) { out.push({ t: t, f: 800, s: 74 * sc, col: '#fde68a', lh: 1.25 }); }); out.push({ t: '', s: 22 * sc, lh: 1 }); }
      lines.forEach(function (ln, k) {
        var big = (isCover && k === 0) || (!isCover && !isEnd && k === 0 && /점/.test(ln)), size = isCover ? (k === 0 ? 84 : 54) : (isEnd ? 52 : (big ? 88 : 52)), wt = big ? 900 : (/^(🍀|👉)/.test(ln) ? 700 : 500), col = big ? '#ffffff' : (/^🍀/.test(ln) ? '#bbf7d0' : (/^👉/.test(ln) ? '#fde68a' : '#f1f5f9'));
        if (/^※/.test(ln)) { size = 34; col = '#cbd5e1'; }
        c.font = wt + ' ' + Math.round(size * sc) + 'px ' + FONT + ',' + EMOJI;
        if (!ln) { out.push({ t: '', s: 20 * sc, lh: 1 }); return; }
        wrapLines(c, ln, BW - 20).forEach(function (t) { out.push({ t: t, f: wt, s: size * sc, col: col, lh: 1.42 }); });
      });
      return out;
    }
    blocks = layout(scale); h = blocks.reduce(function (a, b) { return a + b.s * b.lh; }, 0);
    while (h > bottom - top - 80 && scale > 0.5) { scale -= 0.04; blocks = layout(scale); h = blocks.reduce(function (a, b) { return a + b.s * b.lh; }, 0); }
    var boxH = Math.min(bottom - top, h + 80), boxY = isCover || isEnd ? (CH - boxH) / 2 : top + ((bottom - top) - boxH) / 2;
    c.fillStyle = 'rgba(8,10,28,.52)'; rrect(c, PAD - 30, boxY, BW + 60, boxH, 36); c.fill();
    c.textBaseline = 'top'; c.textAlign = isCover || isEnd ? 'center' : 'left';
    var y = boxY + (boxH - h) / 2, x = isCover || isEnd ? CW / 2 : PAD;
    blocks.forEach(function (b) { if (b.t) { c.font = b.f + ' ' + Math.round(b.s) + 'px ' + FONT + ',' + EMOJI; c.fillStyle = b.col; c.shadowColor = 'rgba(0,0,0,.55)'; c.shadowBlur = 8; c.fillText(b.t, x, y); c.shadowBlur = 0; } y += b.s * b.lh; });
    // 상단 라벨 / 하단 페이지
    c.textAlign = 'left'; c.font = '700 34px ' + FONT; c.fillStyle = 'rgba(255,255,255,.85)'; c.fillText('HOHO PLAY', PAD - 30, 96);
    c.textAlign = 'right'; c.fillText((i + 1) + ' / ' + total, CW - PAD + 30, 96);
    c.textAlign = 'center'; c.font = '500 28px ' + FONT; c.fillStyle = 'rgba(255,255,255,.6)'; c.fillText('재미로 보는 참고용', CW / 2, CH - 118);
  }
  /* 아주 작은 ZIP(무압축) 만들기 — 카드 전체를 한 번에 받기 */
  var CRCT = null;
  function crc32(u8) { if (!CRCT) { CRCT = []; for (var n = 0, k; n < 256; n++) { k = n; for (var j = 0; j < 8; j++) k = k & 1 ? 0xEDB88320 ^ (k >>> 1) : k >>> 1; CRCT[n] = k >>> 0; } } var c = 0xFFFFFFFF; for (var i = 0; i < u8.length; i++) c = CRCT[(c ^ u8[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }
  function makeZip(files) {   // files: [{name, data:Uint8Array}]
    var parts = [], central = [], off = 0, enc = new TextEncoder();
    files.forEach(function (f) {
      var nm = enc.encode(f.name), crc = crc32(f.data), sz = f.data.length, h = new DataView(new ArrayBuffer(30));
      h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x0800, true); h.setUint16(8, 0, true); h.setUint16(10, 0, true); h.setUint16(12, 0x21, true);
      h.setUint32(14, crc, true); h.setUint32(18, sz, true); h.setUint32(22, sz, true); h.setUint16(26, nm.length, true); h.setUint16(28, 0, true);
      parts.push(new Uint8Array(h.buffer), nm, f.data);
      var ch = new DataView(new ArrayBuffer(46));
      ch.setUint32(0, 0x02014b50, true); ch.setUint16(4, 20, true); ch.setUint16(6, 20, true); ch.setUint16(8, 0x0800, true); ch.setUint16(10, 0, true); ch.setUint16(12, 0, true); ch.setUint16(14, 0x21, true);
      ch.setUint32(16, crc, true); ch.setUint32(20, sz, true); ch.setUint32(24, sz, true); ch.setUint16(28, nm.length, true); ch.setUint32(42, off, true);
      central.push(new Uint8Array(ch.buffer), nm); off += 30 + nm.length + sz;
    });
    var csz = central.reduce(function (a, b) { return a + b.length; }, 0), e = new DataView(new ArrayBuffer(22));
    e.setUint32(0, 0x06054b50, true); e.setUint16(8, files.length, true); e.setUint16(10, files.length, true); e.setUint32(12, csz, true); e.setUint32(16, off, true);
    return new Blob(parts.concat(central, [new Uint8Array(e.buffer)]), { type: 'application/zip' });
  }
  function saveBlob(blob, name) { var a = document.createElement('a'), u = URL.createObjectURL(blob); a.href = u; a.download = name; document.body.appendChild(a); a.click(); document.body.removeChild(a); setTimeout(function () { URL.revokeObjectURL(u); }, 4000); }
  function cardPanel(sl, doc) {
    var theme = themeOf(doc), wrap = mk('div', 'fg-cards'), bgImg = null, ctl = mk('div', 'fg-ctl'), grid = mk('div', 'fg-grid'), canvases = [];
    wrap.appendChild(mk('div', 'fg-sh', '🖼️ 카드 이미지 (1080×1350 · 인스타 4:5)'));
    wrap.appendChild(mk('div', 'fg-note', '배경은 기본 그림으로도 만들어지고, 제미나이로 만든 배경 파일을 올리면 그 위에 글씨를 얹습니다. 아래 "제미나이 배경 요청 문구"를 복사해 제미나이에 붙여 넣고, 만들어진 그림을 저장해서 올려 주세요. 글씨는 가운데에 들어가니 가장자리 장식형 배경이 잘 어울립니다.'));
    wrap.appendChild(textCard('제미나이 배경 요청 문구 (' + (theme === 'star' ? '별자리' : theme === 'saju' ? '사주' : '띠') + '용)', GEMINI_PROMPT[theme]));
    var file = document.createElement('input'); file.type = 'file'; file.accept = 'image/*'; file.id = 'fgBgFile' + Math.random().toString(36).slice(2, 7);
    var lab = mk('label', '', '배경 이미지 올리기'); lab.setAttribute('for', file.id);
    var clr = mk('button', 'fg-more', '기본 배경으로'); clr.type = 'button';
    var mkb = mk('button', 'fg-go', '카드 이미지 만들기'); mkb.type = 'button';
    var zipb = mk('button', 'fg-copy', '전체 ZIP으로 받기'); zipb.type = 'button'; zipb.style.display = 'none';
    var st = mk('span', 'fg-sub', '배경: 기본');
    ctl.appendChild(lab); ctl.appendChild(file); ctl.appendChild(clr); ctl.appendChild(mkb); ctl.appendChild(zipb); ctl.appendChild(st);
    wrap.appendChild(ctl); wrap.appendChild(grid);
    function render() {
      grid.innerHTML = ''; canvases = [];
      sl.forEach(function (s, i) {
        var cell = mk('div', 'fg-cell'), cv = document.createElement('canvas'), dl = mk('button', 'fg-copy', '이미지 저장'); dl.type = 'button';
        drawCard(cv, s, i, sl.length, theme, bgImg); canvases.push(cv);
        dl.onclick = function () { cv.toBlob(function (b) { saveBlob(b, 'card_' + (i < 9 ? '0' : '') + (i + 1) + '.png'); }, 'image/png'); };
        cell.appendChild(cv); cell.appendChild(dl); grid.appendChild(cell);
      });
      zipb.style.display = '';
    }
    mkb.onclick = render;
    file.onchange = function () {
      var f = file.files && file.files[0]; if (!f) return;
      var im = new Image(), u = URL.createObjectURL(f);
      im.onload = function () { bgImg = im; st.textContent = '배경: ' + f.name + ' (' + im.width + '×' + im.height + ')'; if (canvases.length) render(); };
      im.onerror = function () { alert('이미지를 열 수 없어요. png·jpg 파일을 올려 주세요.'); };
      im.src = u;
    };
    clr.onclick = function () { bgImg = null; file.value = ''; st.textContent = '배경: 기본'; if (canvases.length) render(); };
    zipb.onclick = function () {
      var done = 0, files = [];
      canvases.forEach(function (cv, i) { cv.toBlob(function (b) { b.arrayBuffer().then(function (ab) { files[i] = { name: 'card_' + (i < 9 ? '0' : '') + (i + 1) + '.png', data: new Uint8Array(ab) }; if (++done === canvases.length) saveBlob(makeZip(files), 'insta_cards.zip'); }); }, 'image/png'); });
    };
    return wrap;
  }
  function renderDoc(doc, mount) {
    mount.innerHTML = '';
    var blog = blogText(doc), b1 = box('📝 네이버 블로그 글', '제목과 본문을 각각 복사해 글쓰기 창에 붙여 넣으세요'), th = threadsPosts(doc), b2 = box('🧵 스레드용', '본글 1개 + 답글 ' + (th.length - 1) + '개 (각 500자 이내)'), cap = instaCaption(doc), sl = instaSlides(doc), b3 = box('📸 인스타용', '캡션 1개 + 카드 슬라이드 문구 ' + sl.length + '장');
    b1.appendChild(textCard('제목', doc.title)); var bc = textCard('본문', blog); bc.querySelector('textarea').rows = 22; b1.appendChild(bc);
    var all = mk('button', 'fg-copy fg-wide', '제목 + 본문 한꺼번에 복사'); all.type = 'button'; all.onclick = function () { copyText(doc.title + '\n\n' + blog, all); }; b1.appendChild(all);
    th.forEach(function (t, i) { b2.appendChild(textCard(i === 0 ? '본글' : '답글 ' + i, t, 500)); });
    b3.appendChild(textCard('캡션 (해시태그 포함)', cap, 2200));
    var sh = mk('div', 'fg-sh', '카드 이미지에 넣을 문구'); b3.appendChild(sh);
    sl.forEach(function (s, i) { b3.appendChild(textCard('슬라이드 ' + (i + 1) + ' · ' + s.t, s.x)); });
    var allS = mk('button', 'fg-copy fg-wide', '슬라이드 문구 전체 복사'); allS.type = 'button'; allS.onclick = function () { copyText(sl.map(function (s, i) { return '[슬라이드 ' + (i + 1) + '] ' + s.t + '\n' + s.x; }).join('\n\n'), allS); }; b3.appendChild(allS); b3.appendChild(cardPanel(sl, doc));
    mount.appendChild(b1); mount.appendChild(b2); mount.appendChild(b3);
  }
  function fgCss() {
    if ($('fgStyle')) return;
    var st = document.createElement('style'); st.id = 'fgStyle';
    st.textContent = '.fg-ctl{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:10px 0}.fg-ctl label{font-size:12.5px;color:#475569;font-weight:700}.fg-ctl select,.fg-ctl input[type=date],.fg-ctl input[type=number]{padding:8px 10px;border:1px solid #cbd5e1;border-radius:8px;font:inherit;width:auto;margin:0;background:#fff}' +
      '.fg-go{background:#4f46e5;color:#fff;border:0;border-radius:8px;padding:9px 18px;font-weight:800;cursor:pointer;font-size:14px}.fg-more{background:#eef2ff;color:#4338ca;border:1px solid #c7d2fe;border-radius:8px;padding:9px 14px;font-weight:700;cursor:pointer;font-size:13px}' +
      '.fg-note{background:#fffbeb;border:1px solid #fde68a;border-radius:8px;padding:8px 10px;font-size:12.5px;color:#92400e;line-height:1.6;margin:8px 0}.fg-box{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:12px 14px;margin-top:14px}.fg-bh{display:flex;flex-wrap:wrap;gap:8px;align-items:baseline;margin-bottom:8px}.fg-bh b{font-size:15px}.fg-sub{font-size:12px;color:#64748b}' +
      '.fg-card{margin-bottom:10px}.fg-ch{display:flex;align-items:center;gap:8px;margin-bottom:4px}.fg-ch b{font-size:13px;flex:1}.fg-cnt{font-size:12px;color:#64748b}.fg-cnt.over{color:#dc2626;font-weight:800}.fg-ta{width:100%;box-sizing:border-box;border:1px solid #e2e8f0;border-radius:8px;padding:8px 10px;font:13px/1.6 inherit;font-family:inherit;resize:vertical;background:#f8fafc;color:#1e293b}' +
      '.fg-copy{background:#1e293b;color:#fff;border:0;border-radius:6px;padding:6px 12px;font-size:12.5px;cursor:pointer;font-weight:700}.fg-wide{display:block;width:100%;padding:10px;margin-top:4px;font-size:13.5px}.fg-sh{font-size:13px;font-weight:800;margin:10px 0 6px;color:#334155}.fg-empty{color:#94a3b8;font-size:13px;padding:14px 0}.fg-cards{margin-top:14px;border-top:1px dashed #cbd5e1;padding-top:6px}.fg-cards label{background:#eef2ff;color:#4338ca;border:1px solid #c7d2fe;border-radius:8px;padding:9px 14px;font-weight:700;cursor:pointer;font-size:13px}.fg-cards input[type=file]{display:none}.fg-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px;margin-top:10px}.fg-cell{display:flex;flex-direction:column;gap:6px}.fg-cell canvas{width:100%;height:auto;border-radius:8px;border:1px solid #e2e8f0;background:#0f172a}';
    document.head.appendChild(st);
  }
  var state = { f: 0, s: 0 };
  function todayStr() { var t = kstToday(); return t.y + '-' + (t.m < 10 ? '0' : '') + t.m + '-' + (t.d < 10 ? '0' : '') + t.d; }
  function parseDate(v) { var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(v || ''); if (!m) return kstToday(); return { y: +m[1], m: +m[2], d: +m[3] }; }
  function runFortune(bump) {
    if (bump) state.f++;
    var kind = $('fgKind').value, pk = $('fgPeriod').value, per = makePeriod(pk, parseDate($('fgDate').value), state.f);
    var doc = kind === 'animal' ? buildAnimalDoc(per) : buildZodiacDoc(per);
    renderDoc(doc, $('fgOut')); $('fgMore').style.display = '';
  }
  function runSaju(bump) {
    if (bump) state.s++;
    var mode = $('sjMode').value, yr = +$('sjYear').value, doc;
    if (mode === 'by') doc = buildSajuBirth(+$('sjAnimal').value, yr, state.s); else if (mode === 'ki') doc = buildSajuKi(state.s); else doc = buildSajuSeun(yr, state.s);
    renderDoc(doc, $('sjOut')); $('sjMore').style.display = '';
  }
  function init() {
    fgCss();
    if (!$('fgGo') || $('fgGo').getAttribute('data-ready')) return;
    $('fgGo').setAttribute('data-ready', '1'); $('fgDate').value = todayStr();
    $('fgGo').onclick = function () { state.f = 0; runFortune(false); }; $('fgMore').onclick = function () { runFortune(true); };
    var sy = $('sjYear'), t = kstToday(), y0 = t.y - 1, y;
    for (y = y0; y <= t.y + 4; y++) { var o = document.createElement('option'); o.value = y; o.textContent = y + '년 (' + ganjiName(yearIdx(y)) + '년)'; sy.appendChild(o); }
    sy.value = t.m >= 11 ? t.y + 1 : t.y;
    var sa = $('sjAnimal'); ANIMALS.forEach(function (a, i) { var o = document.createElement('option'); o.value = i; o.textContent = a.e + ' ' + a.n + '띠'; sa.appendChild(o); });
    function sync() { var m = $('sjMode').value; $('sjYearWrap').style.display = m === 'ki' ? 'none' : ''; $('sjAnimalWrap').style.display = m === 'by' ? '' : 'none'; }
    $('sjMode').onchange = sync; sync();
    $('sjGo').onclick = function () { state.s = 0; runSaju(false); }; $('sjMore').onclick = function () { runSaju(true); };
  }
  window.FG = { init: init, makePeriod: makePeriod, buildZodiacDoc: buildZodiacDoc, buildAnimalDoc: buildAnimalDoc, buildSajuSeun: buildSajuSeun, buildSajuBirth: buildSajuBirth, buildSajuKi: buildSajuKi, blogText: blogText, threadsPosts: threadsPosts, instaCaption: instaCaption, instaSlides: instaSlides, skyAt: skyAt, signOf: signOf, _t: { dayIdx: dayIdx, branchRel: branchRel, samjae: samjae, napeum: napeum, yearIdx: yearIdx } };
})();
