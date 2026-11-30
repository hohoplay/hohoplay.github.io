/*
 * 나들이 지도(/festival/) 글자 드래그(마우스 왼쪽 클릭 + 끌기) 선택·복사 방지 (festival/no-copy.js)
 *
 * [ADD] 2026-11-30
 *  - 상세페이지(festival/detail/*.html)에 이미 넣어 둔 것과 같은 규칙: 본문 글자를 끌어서 선택(파란 블록)하지 못하게 한다.
 *  - 입력칸(input·textarea·select)·편집 가능한 칸·class="allow-copy" 는 그대로 선택할 수 있다(검색창·지역 선택 등이 막히지 않음).
 *  - 사진을 끌어서 빼내는 동작(img 드래그)도 막는다. 지도(카카오맵) 끌어서 이동은 영향 없음 — 글자 선택만 막는 CSS 이다.
 *  - 버튼·링크 클릭, 스크롤, 터치는 그대로 동작한다.
 * 붙이는 법: festival/index.html 맨 아래(explore-map.js 줄 옆)에 한 줄 추가
 *   <script src="/festival/no-copy.js?v=20261130a"></script>
 *   (되돌리려면 이 줄만 지우면 된다.)
 */
(function () {
    'use strict';
    if (document.getElementById('hp-nocopy')) return;   // 이미 있으면(페이지에 직접 넣어 둔 경우) 중복으로 넣지 않는다
    var st = document.createElement('style');
    st.id = 'hp-nocopy';
    st.textContent =
        'html,body{-webkit-user-select:none;user-select:none}' +
        'input,textarea,select,[contenteditable="true"],.allow-copy{-webkit-user-select:text;user-select:text}' +
        'img{-webkit-user-drag:none;user-drag:none}';
    (document.head || document.documentElement).appendChild(st);
})();
