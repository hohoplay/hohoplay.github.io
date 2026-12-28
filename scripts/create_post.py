"""
운세 자동화 (2026-10-21 기준)
  매일     : 오늘의 명언 1개
  일요일   : 별과띠가만나는시간 주간판 1개 (다음 주 월~일, 별자리×띠 12개 조합의 조화 지수 TOP5 + 전체 순위표)
  월요일   : 별자리 주간운세 1개 (12별자리 통합, 본문 3,000자 이상)
  마지막 월요일 : 띠별 월간운세 1개 (12띠 통합, 본문 3,000자 이상)
  발행 중단 : 띠운세·별자리운세 개별 12개씩(10/4~), 별자리통합·띠통합(10/21~)
  ※ fortune_feed.json(샵콜용) 계산은 개별 12개 빌더 호출로 계속 수행
"""

import os, random, time, re, json
import pandas as pd
import requests
from datetime import datetime, date, timezone, timedelta

# KST = UTC+9
KST = timezone(timedelta(hours=9))

def now_kst():
    """항상 KST 기준 현재 시각 반환"""
    return datetime.now(KST)

def _euro(word):
    """단어 받침 유무에 따라 '로' 또는 '으로' 조사 반환 (받침 없거나 ㄹ받침 → '로', 그 외 → '으로')"""
    if not word:
        return "로"
    last = word.strip()[-1]
    code = ord(last) - 0xAC00
    if 0 <= code <= 11171:
        final = code % 28
        if final == 0 or final == 8:  # 받침 없음 또는 ㄹ받침
            return "로"
        return "으로"
    return "로"

def _gwa(word):
    """단어 받침 유무에 따라 '과' 또는 '와' 조사 반환 (받침 있으면 '과', 없으면 '와')"""
    if not word:
        return "와"
    last = word.strip()[-1]
    code = ord(last) - 0xAC00
    if 0 <= code <= 11171:
        final = code % 28
        return "과" if final != 0 else "와"
    return "와"

def _iga(word):
    """단어 받침 유무에 따라 '이' 또는 '가' 조사 반환 (받침 있으면 '이', 없으면 '가')"""
    if not word:
        return "가"
    last = word.strip()[-1]
    code = ord(last) - 0xAC00
    if 0 <= code <= 11171:
        final = code % 28
        return "이" if final != 0 else "가"
    return "가"

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, '..', 'data')
# GitHub Actions에서 DATA_DIR 환경변수로 경로 오버라이드 가능
if os.environ.get('DATA_DIR'):
    DATA = os.environ['DATA_DIR']

# ─────────────────────────────────────────
# 포스트 타입별 대표 이미지 URL
# GitHub raw URL 형식:
#   https://raw.githubusercontent.com/{유저명}/{저장소명}/main/data/파일명.png
# ※ 아래 _GITHUB_RAW 의 {유저명}/{저장소명} 을 실제 값으로 교체하세요
# ─────────────────────────────────────────
IMG = {
    "zodiac":  "https://raw.githubusercontent.com/hohoplay/hohoplay.github.io/main/data/todayhoroscopelaboratory03.png",  # 별자리 오늘 운세
    "chinese": "https://raw.githubusercontent.com/hohoplay/hohoplay.github.io/main/data/todayhoroscopelaboratory04.png",  # 띠 오늘 운세
    "weekly":  "https://raw.githubusercontent.com/hohoplay/hohoplay.github.io/main/data/todayhoroscopelaboratory05.png",  # 주간운세 (띠+별자리)
    "monthly": "https://raw.githubusercontent.com/hohoplay/hohoplay.github.io/main/data/todayhoroscopelaboratory06.png",  # 띠별 월간운세
}

def post_img(key, alt=None):
    """포스트 상단 히어로 아래 삽입용 이미지 HTML"""
    url = IMG.get(key, "")
    if not url:
        return ""
    alt_text = alt or "오늘의운세로그"
    return (
        '<div style="text-align:center;margin-bottom:20px">'
        f'<img src="{url}" alt="{alt_text}" '
        'style="width:100%;max-width:680px;border-radius:16px;'
        'box-shadow:0 4px 20px rgba(0,0,0,0.12)" '
        "onerror=\"this.style.display='none'\">"
        '</div>'
    )

def csv(name):
    try:
        return pd.read_csv(os.path.join(DATA, name))
    except:
        return pd.DataFrame()

# ─────────────────────────────────────────
# CSV 로드
# ─────────────────────────────────────────
fortune_emotion   = csv("fortune_emotion_5000.csv")
fortune_1000      = csv("fortune_sentences_1000.csv")
fortune_4000      = csv("fortune_sentences_4000.csv")
daily_365         = csv("daily_fortunes_365.csv")
fortune_365       = csv("fortune_365_days.csv")
fortune_quotes    = csv("fortune_quotes_10000.csv")   # ← 오늘의명언용
proverbs          = csv("proverbs_200.csv")            # ← 별자리주간·띠별월간 속담용
seo_keywords      = csv("fortune_seo_keywords_3000.csv") # ← SEO 키워드 풀
library_bridge    = csv("fortune_library_bridge.csv")    # ← 서재 브릿지 (카테고리 매칭)
farewell_bridge   = csv("fortune_farewell_bridge.csv")   # ← 배웅 인사
library_entrance  = csv("library_entrance.csv")          # ← 달빛서재 입장/책발견/계산대 문장

def pick_seo_keywords(name, day_seed, n=2):
    """이름(별자리/띠)이 포함된 SEO 키워드를 날짜 시드로 n개 선택"""
    if seo_keywords.empty or 'keyword' not in seo_keywords.columns:
        return []
    pool = seo_keywords[seo_keywords['keyword'].astype(str).str.contains(name, na=False)]
    if pool.empty:
        return []
    pool = pool.reset_index(drop=True)
    result = []
    for i in range(n):
        idx = (day_seed + i * 37) % len(pool)
        result.append(str(pool.iloc[idx]['keyword']))
    return result
zodiac_kr         = csv("zodiac_fortune_1000.csv")
chinese_fortune_1000 = csv("chinese_fortune_1000.csv")   # ← 신규: grow_chinese_fortune.yml이 매달 확장 (SEO 개선안 ③)
fortune_score     = csv("fortune_score.csv")          # ← 운세 지수
lucky_items       = csv("lucky_items_1000.csv")        # ← 행운의 아이템 (별자리용)
chinese_zodiac    = csv("chinese_zodiac_fortunes.csv")
colors_200        = csv("lucky_colors_200.csv")
numbers_500       = csv("lucky_numbers_500.csv")
seo_keywords      = csv("fortune_seo_keywords_3000.csv")
seo_patterns      = csv("seo_patterns.csv")

# 주간/월간 CSV
weekly_500        = csv("weekly_fortune_500.csv")
monthly_500       = csv("monthly_fortune_500.csv")
zodiac_weekly     = csv("zodiac_weekly_1000.csv")
zodiac_monthly    = csv("zodiac_monthly_1000.csv")
chinese_weekly    = csv("chinese_weekly_1000.csv")
chinese_monthly   = csv("chinese_monthly_1000.csv")

# ─────────────────────────────────────────
# 정적 데이터
# ─────────────────────────────────────────
ZODIACS = [
    {"en":"aries",       "kr":"양자리",    "date":"3/21~4/19",  "emoji":""},
    {"en":"taurus",      "kr":"황소자리",  "date":"4/20~5/20",  "emoji":""},
    {"en":"gemini",      "kr":"쌍둥이자리","date":"5/21~6/21",  "emoji":""},
    {"en":"cancer",      "kr":"게자리",    "date":"6/22~7/22",  "emoji":""},
    {"en":"leo",         "kr":"사자자리",  "date":"7/23~8/22",  "emoji":""},
    {"en":"virgo",       "kr":"처녀자리",  "date":"8/23~9/22",  "emoji":""},
    {"en":"libra",       "kr":"천칭자리",  "date":"9/23~10/22", "emoji":""},
    {"en":"scorpio",     "kr":"전갈자리",  "date":"10/23~11/21","emoji":""},
    {"en":"sagittarius", "kr":"사수자리",  "date":"11/22~12/21","emoji":""},
    {"en":"capricorn",   "kr":"염소자리",  "date":"12/22~1/19", "emoji":""},
    {"en":"aquarius",    "kr":"물병자리",  "date":"1/20~2/18",  "emoji":""},
    {"en":"pisces",      "kr":"물고기자리","date":"2/19~3/20",  "emoji":""},
]

def _make_chinese_years(base_year: int) -> list:
    """base_year부터 12년 주기로 1940년 이후 ~ 작년까지 연도 생성. 미래 연도 제외."""
    START = 1940
    current_year = now_kst().year
    y = base_year
    while y < START:
        y += 12
    years = []
    while y <= current_year - 1:
        years.append(int(y))
        y += 12
    return years

# 각 띠의 기준 연도(1900년대 최초 해당 연도)
_CHINESE_BASE = {
    "rat":1900,"ox":1901,"tiger":1902,"rabbit":1903,
    "dragon":1904,"snake":1905,"horse":1906,"sheep":1907,
    "monkey":1908,"rooster":1909,"dog":1910,"pig":1911,
}

CHINESE = [
    {"en":"rat",     "kr":"쥐띠",    "years":_make_chinese_years(_CHINESE_BASE["rat"]),     "emoji":"🐭"},
    {"en":"ox",      "kr":"소띠",    "years":_make_chinese_years(_CHINESE_BASE["ox"]),      "emoji":"🐮"},
    {"en":"tiger",   "kr":"호랑이띠","years":_make_chinese_years(_CHINESE_BASE["tiger"]),   "emoji":"🐯"},
    {"en":"rabbit",  "kr":"토끼띠",  "years":_make_chinese_years(_CHINESE_BASE["rabbit"]),  "emoji":"🐰"},
    {"en":"dragon",  "kr":"용띠",    "years":_make_chinese_years(_CHINESE_BASE["dragon"]),  "emoji":"🐲"},
    {"en":"snake",   "kr":"뱀띠",    "years":_make_chinese_years(_CHINESE_BASE["snake"]),   "emoji":"🐍"},
    {"en":"horse",   "kr":"말띠",    "years":_make_chinese_years(_CHINESE_BASE["horse"]),   "emoji":"🐴"},
    {"en":"sheep",   "kr":"양띠",    "years":_make_chinese_years(_CHINESE_BASE["sheep"]),   "emoji":"🐑"},
    {"en":"monkey",  "kr":"원숭이띠","years":_make_chinese_years(_CHINESE_BASE["monkey"]),  "emoji":"🐵"},
    {"en":"rooster", "kr":"닭띠",    "years":_make_chinese_years(_CHINESE_BASE["rooster"]), "emoji":"🐓"},
    {"en":"dog",     "kr":"개띠",    "years":_make_chinese_years(_CHINESE_BASE["dog"]),     "emoji":"🐶"},
    {"en":"pig",     "kr":"돼지띠",  "years":_make_chinese_years(_CHINESE_BASE["pig"]),     "emoji":"🐷"},
]

CHINESE_ZODIACS = CHINESE  # 별칭 — build_chinese_monthly_post 등에서 사용

RATINGS = ["★★★☆☆","★★★★☆","★★★★★","★★☆☆☆","★★★★☆","★★★☆☆"]

# ═══════════════════════════════════════════════════════════════════
# ① 요일·월 보정값 (수치 계산 근거 제공)
# ═══════════════════════════════════════════════════════════════════
# 요일별 각 운세 보정치 (월=0 ~ 일=6)
# 값의 의미: 기본 CSV 점수에 더하거나 뺄 보정 포인트
_DOW_ADJUST = {
    # (총운, 금전, 건강, 연애)
    0: ( 2, -3,  4,  1),   # 월: 체력 회복 유리, 금전 신중
    1: ( 4,  5,  2,  2),   # 화: 전반적 상승, 금전 특히 활발
    2: (-2,  3, -1,  4),   # 수: 연애 활성, 컨디션 주의
    3: ( 5,  4,  3,  3),   # 목: 주 최고 에너지, 결정에 유리
    4: ( 3,  6,  1,  5),   # 금: 연애·금전 동반 상승
    5: (-3, -4,  5,  3),   # 토: 건강 투자 유리, 충동 소비 주의
    6: (-1, -5,  6, -2),   # 일: 휴식·회복 최적, 금전 보수적
}
# 월별 전체 운세 분위기 보정 (1~12월)
_MON_ADJUST = {
    1:  3,   # 1월: 새해 상승 에너지
    2: -2,   # 2월: 전환기, 소폭 하락
    3:  4,   # 3월: 봄 시작, 활력 상승
    4:  2,   # 4월: 안정적 흐름
    5:  5,   # 5월: 연중 최고 활동기
    6:  1,   # 6월: 소강 상태
    7: -1,   # 7월: 여름 무기력 구간
    8:  0,   # 8월: 중립
    9:  3,   # 9월: 하반기 재도약
    10: 4,   # 10월: 결실의 계절
    11: 2,   # 11월: 마무리 에너지 상승
    12:-3,   # 12월: 연말 소진, 재충전 필요
}
# 시간대 추천 문구 (요일·보정값 기반)
_DOW_GOLDEN_TIME = {
    0: "오전 10시~12시 (주초 집중력이 살아있는 황금 타임)",
    1: "오후 2시~4시 (화요일 오후 업무 추진력 최고조)",
    2: "오전 9시~11시 (수요일 오전 창의력 활성 구간)",
    3: "오전 10시~오후 1시 (목요일 전체 에너지 피크 타임)",
    4: "오후 3시~6시 (금요일 대인관계·마무리 최적 시간)",
    5: "오전 7시~10시 (토요일 이른 아침, 하루 에너지 충전 타임)",
    6: "오후 4시~7시 (일요일 저녁, 내일을 위한 준비 골든타임)",
}

def _apply_adjustments(total, money, health, love):
    """요일·월 보정을 적용해 최종 지수 및 계산 내역을 반환"""
    kst = now_kst()
    dow = kst.weekday()   # 0=월 … 6=일
    mon = kst.month
    dt, dm, dh, dl = _DOW_ADJUST[dow]
    ma = _MON_ADJUST[mon]
    dow_names = ["월요일","화요일","수요일","목요일","금요일","토요일","일요일"]
    mon_names = ["1월","2월","3월","4월","5월","6월","7월","8월","9월","10월","11월","12월"]

    # 보정 적용 (0~100 클램프)
    adj_total  = max(1, min(100, total  + dt + ma))
    adj_money  = max(1, min(100, money  + dm + ma))
    adj_health = max(1, min(100, health + dh + ma))
    adj_love   = max(1, min(100, love   + dl + ma))

    golden = _DOW_GOLDEN_TIME[dow]
    dow_sign = "▲" if dt >= 0 else "▼"
    mon_sign = "▲" if ma >= 0 else "▼"

    # 계산 내역 HTML (포스팅에 삽입할 수치 근거 카드)
    calc_html = f'''
<div class="card" style="background:#f8faff;border-left:5px solid #3b82f6">
  <span class="badge" style="background:#dbeafe;color:#1d4ed8">📐 오늘의 운세 지수 계산 방식</span>
  <div style="margin-top:12px;font-size:13px;color:#374151;line-height:1.9">
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:12px">
      <div style="background:#fff;border-radius:8px;padding:10px;border:1px solid #e5e7eb">
        <div style="font-size:11px;color:#6b7280;margin-bottom:4px">📅 요일 보정 ({dow_names[dow]})</div>
        <div style="font-weight:700;color:#1d4ed8">{dow_sign} 총운 {abs(dt):+d} · 금전 {abs(dm):+d} · 건강 {abs(dh):+d} · 연애 {abs(dl):+d}</div>
      </div>
      <div style="background:#fff;border-radius:8px;padding:10px;border:1px solid #e5e7eb">
        <div style="font-size:11px;color:#6b7280;margin-bottom:4px">🗓 월별 분위기 ({mon_names[mon-1]})</div>
        <div style="font-weight:700;color:#7c3aed">{mon_sign} 전체 지수 {ma:+d}점 조정</div>
      </div>
    </div>
    <div style="background:#eff6ff;border-radius:8px;padding:10px;margin-bottom:10px">
      <div style="font-size:12px;color:#1e40af;font-weight:600;margin-bottom:6px">🔢 최종 보정 지수</div>
      <div style="display:flex;gap:12px;flex-wrap:wrap;font-size:13px">
        <span>🌟 종합 <b>{adj_total}점</b> <span style="font-size:11px;color:#6b7280">(기본 {total} {dt+ma:+d})</span></span>
        <span>💰 금전 <b>{adj_money}점</b> <span style="font-size:11px;color:#6b7280">(기본 {money} {dm+ma:+d})</span></span>
        <span>💪 건강 <b>{adj_health}점</b> <span style="font-size:11px;color:#6b7280">(기본 {health} {dh+ma:+d})</span></span>
        <span>❤️ 연애 <b>{adj_love}점</b> <span style="font-size:11px;color:#6b7280">(기본 {love} {dl+ma:+d})</span></span>
      </div>
    </div>
    <div style="font-size:12px;color:#374151">
      ⏰ <b>오늘의 골든 타임:</b> {golden}
    </div>
  </div>
</div>'''
    return adj_total, adj_money, adj_health, adj_love, calc_html


# ═══════════════════════════════════════════════════════════════════
# ② 색상별·아이템별 효과 매핑 딕셔너리 (VLOOKUP 대체 로직)
# ═══════════════════════════════════════════════════════════════════
# 색상명 → (효과 영역, 운세 타입, 상승 %, 추천 아이템 목록, 착용/활용법)
COLOR_EFFECT = {
    "골드":      ("자신감과 풍요로움", "금전·사업운", 18,
                  "골드 시계·반지·명함케이스·금색 볼펜",
                  "오늘 중요한 미팅이나 협상 자리에 골드 소품을 하나 챙겨보시기 바랍니다. 시선을 끄는 동시에 자신감 있는 인상을 줍니다."),
    "라벤더":    ("차분함과 직관력",   "대인관계·연애운", 15,
                  "라벤더 향수·스카프·쿠션·노트",
                  "오늘 감정 기복이 있을 수 있습니다. 라벤더 계열 소품을 가까이 두면 마음이 안정되고 상대방에게도 편안한 인상을 줍니다."),
    "민트그린":  ("회복력과 신선함",   "건강·활력", 14,
                  "민트 계열 텀블러·수첩·에코백",
                  "점심 먹고 나면 괜히 늘어지는 날입니다. 민트 계열 텀블러나 소품 하나 책상에 두면 오후가 조금 달라집니다."),
    "스카이블루": ("소통과 신뢰감",    "연애·대인관계운", 16,
                  "하늘색 셔츠·파우치·손수건·이어폰케이스",
                  "오늘 말 한마디가 중요한 날입니다. 스카이블루 소품을 착용하면 신뢰감 있는 이미지를 전달하는 데 도움이 됩니다."),
    "코랄":      ("활력과 긍정 에너지","연애·사교운", 20,
                  "코랄 립스틱·귀걸이·가방·파일케이스",
                  "활기찬 분위기를 만들고 싶은 날에 코랄 컬러가 빛을 발합니다. 새로운 만남이 있는 자리에 특히 효과적입니다."),
    "퍼플":      ("창의력과 직관",     "아이디어·예술운", 13,
                  "보라색 다이어리·마스킹테이프·파우치",
                  "오늘 아이디어가 샘솟는 날입니다. 퍼플 계열 소품을 책상에 두면 창의적인 사고를 촉진하는 데 도움이 됩니다."),
    "로즈핑크":  ("사랑과 감수성",     "연애·감성운", 19,
                  "로즈핑크 핸드크림·메모지·파우치·양말",
                  "감수성이 풍부해지는 날입니다. 소중한 사람에게 작은 선물이나 메시지를 전해보시기 바랍니다. 로즈핑크 소품이 따뜻한 분위기를 만들어 줍니다."),
    "버건디":    ("깊이감과 카리스마", "직장·사업운", 17,
                  "버건디 넥타이·머플러·다이어리·케이스",
                  "중요한 프레젠테이션이나 보고가 있는 날 버건디 소품은 신뢰감과 전문성을 높여줍니다."),
    "웜그레이":  ("집중력과 안정감",   "업무 효율·직장운", 12,
                  "회색 계열 노트북 파우치·머그컵·마우스패드",
                  "오늘 집중이 필요한 업무가 있다면 웜그레이 소품으로 데스크를 정리해 보시기 바랍니다. 산만함을 줄이고 집중력을 높여줍니다."),
    "화이트":    ("청결함과 새 시작",  "정신 건강·리셋", 11,
                  "흰색 노트·손수건·텀블러·파우치",
                  "머릿속이 복잡하게 느껴지는 날입니다. 책상 위 물건 하나만 치워보시기 바랍니다. 공간이 정리되면 생각도 따라 정리됩니다."),
    "딥블루":    ("집중과 냉철한 판단","직장·금전 결정운", 15,
                  "네이비 지갑·볼펜·파일·넥타이",
                  "중요한 결정이나 계약이 있는 날입니다. 딥블루 계열을 하나 걸치면 말투가 자연스럽게 차분해지는 효과가 있습니다."),
    "오렌지":    ("열정과 도전",       "활동·창업·도전운", 16,
                  "오렌지 계열 파우치·케이스·스티커·양말",
                  "무언가 시작하고 싶은데 첫 발이 안 떨어지는 날입니다. 오렌지 소품 하나 곁에 두고, 일단 파일부터 열어보시기 바랍니다."),
    "그린":      ("성장과 치유",       "건강·금전 성장운", 13,
                  "초록색 화분·텀블러·노트·에코백",
                  "자연의 기운이 필요한 날입니다. 작은 화분 하나를 책상에 두거나 그린 계열 소품을 활용해 보시기 바랍니다."),
}

# 행운 아이템 → 사용법 매핑 (아이템 키워드 기반 매칭)
ITEM_USAGE = [
    # (키워드 리스트, 사용법 설명)
    (["수정","크리스탈","돌","원석"],
     "오늘 수정은 왼손에 쥐거나 주머니에 넣고 다니시기 바랍니다. 머릿속이 복잡한 날일수록 손에 무언가 잡히는 감각이 집중에 도움이 됩니다."),
    (["동전","코인"],
     "지갑 깊숙이 넣어두시기 바랍니다. 작은 행동이지만 돈 자리를 비워두지 않는다는 감각이 오늘 지출 습관에 영향을 줍니다."),
    (["꽃","꽃잎","식물","화분"],
     "오늘 책상이나 창가에 꽃이나 식물 하나를 두시기 바랍니다. 초록이 눈에 들어오는 것만으로도 기분이 달라지는 날입니다."),
    (["반지","팔찌","목걸이","귀걸이","주얼리"],
     "오늘 이 아이템을 착용할 때 거울을 한 번 보시기 바랍니다. 작은 확인이 하루의 분위기를 바꿀 수 있습니다."),
    (["향초","향","아로마"],
     "아침에 5분만 켜두시기 바랍니다. 후각이 뇌를 자극합니다. 향 하나로 오전 집중력이 달라지는 경우가 많습니다."),
    (["거울","미러"],
     "외출 전 거울을 한 번 보시기 바랍니다. 결과를 미리 단정하지 말고 오늘 하루를 시작하는 마음으로 접근하면 충분합니다."),
    (["책","노트","수첩","다이어리"],
     "오늘 머릿속에 떠오르는 것들을 짧게라도 적어보시기 바랍니다. 생각이 글이 되면 무게가 달라집니다. 나중에 도움이 되는 경우가 많습니다."),
    (["열쇠","키"],
     "오늘 막혀있던 일의 실마리가 뜻밖의 방향에서 나올 수 있습니다. 고집하던 방향을 한 번 바꿔보시기 바랍니다."),
    (["조약돌","돌","스톤"],
     "힘들 때 손으로 쥐어보시기 바랍니다. 손에 무언가 잡히는 감각이 마음을 차분하게 만들어주는 경우가 있습니다."),
]

def get_color_guide(color_name):
    """행운 색상 → 활용 가이드 문자열 반환"""
    info = COLOR_EFFECT.get(color_name)
    if not info:
        # 부분 매칭 시도
        for key, val in COLOR_EFFECT.items():
            if key in color_name or color_name in key:
                info = val
                break
    if info:
        effect_area, fortune_type, boost_pct, items, usage = info
        return (
            f"오늘 행운 색상은 <b>'{color_name}'</b>입니다. "
            f"{items} 중 하나를 오늘 곁에 두거나 착용해보시기 바랍니다. "
            f"{usage}"
        )
    return f"오늘 '{color_name}' 컬러를 소품이나 옷에 활용해보시기 바랍니다. 기분이 달라지는 날입니다."

def get_item_guide(item_name):
    """행운 아이템 → 활용법 문자열 반환"""
    item_lower = str(item_name)
    for keywords, usage in ITEM_USAGE:
        if any(kw in item_lower for kw in keywords):
            return usage
    return f"오늘 '{item_name}'을 가방이나 책상 위에 두시기 바랍니다. 작은 것이지만 오늘은 그 자리가 의미가 있습니다."


# ═══════════════════════════════════════════════════════════════════
# ③ 별자리 배경 지식 딕셔너리 (포스팅 하단 고정 카드용)
# ═══════════════════════════════════════════════════════════════════
ZODIAC_INFO = {
    "양자리": {
        "element": "불 (Fire)", "ruling": "화성 (Mars)",
        "trait": "행동력과 추진력이 넘치는 리더형 별자리입니다. 새로운 도전을 두려워하지 않는 용감함이 최대 강점입니다.",
        "strength": "결단력, 열정, 리더십, 개척 정신",
        "weakness": "성급함, 지속력 부족, 충동적 결정",
        "compatible": "사자자리, 사수자리, 쌍둥이자리",
        "tip": "오늘 중요한 결정을 내리기 전에 잠시 멈추는 습관이 필요합니다. 충동적으로 결정하고 싶은 순간일수록 3분만 기다리는 것이 더 나은 결과를 만들어 냅니다.",
        "color": "빨간색, 오렌지", "stone": "다이아몬드, 루비", "number": "1, 9",
    },
    "황소자리": {
        "element": "흙 (Earth)", "ruling": "금성 (Venus)",
        "trait": "안정과 신뢰를 중시하는 현실주의자입니다. 한번 시작한 일은 끝까지 해내는 끈기와 성실함이 빛납니다.",
        "strength": "인내심, 신뢰성, 현실 감각, 심미안",
        "weakness": "고집스러움, 변화 거부, 소유욕",
        "compatible": "처녀자리, 염소자리, 게자리",
        "tip": "오늘 새로운 방식을 한 가지만 시도해 보시기 바랍니다. 변화를 받아들이기 어려운 상황에서도 단 하나만 다르게 해보면 예상보다 안정적으로 진행됩니다.",
        "color": "초록색, 베이지", "stone": "에메랄드, 로즈쿼츠", "number": "2, 6",
    },
    "쌍둥이자리": {
        "element": "공기 (Air)", "ruling": "수성 (Mercury)",
        "trait": "지적 호기심과 소통 능력이 뛰어난 다재다능한 별자리입니다. 상황에 따라 유연하게 적응하는 능력이 탁월합니다.",
        "strength": "적응력, 커뮤니케이션 능력, 창의성, 유머",
        "weakness": "변덕, 집중력 부족, 우유부단함",
        "compatible": "천칭자리, 물병자리, 양자리",
        "tip": "오늘 여러 가지에 분산하기보다 두 가지에만 집중하는 것이 효과적입니다. 할 일 목록이 많다면 가장 중요한 두 가지만 선택하여 완성하시기 바랍니다.",
        "color": "노란색, 하늘색", "stone": "아게이트, 시트린", "number": "3, 5",
    },
    "게자리": {
        "element": "물 (Water)", "ruling": "달 (Moon)",
        "trait": "감수성과 공감 능력이 풍부한 보살핌의 별자리입니다. 가족과 소중한 사람을 위해 헌신하는 따뜻한 마음이 특징입니다.",
        "strength": "공감력, 직관력, 보살핌, 기억력",
        "weakness": "감정 기복, 소극성, 과도한 집착",
        "compatible": "전갈자리, 물고기자리, 황소자리",
        "tip": "오늘 자신을 돌보는 시간을 반드시 확보하시기 바랍니다. 타인을 챙기는 데 에너지를 쏟기 전에 자신의 상태를 먼저 점검하는 것이 더 중요한 날입니다.",
        "color": "은색, 흰색", "stone": "문스톤, 진주", "number": "2, 7",
    },
    "사자자리": {
        "element": "불 (Fire)", "ruling": "태양 (Sun)",
        "trait": "카리스마와 자신감이 넘치는 무대의 주인공 별자리입니다. 타고난 리더십으로 주변을 밝히고 이끄는 힘이 있습니다.",
        "strength": "카리스마, 관대함, 창의력, 자신감",
        "weakness": "자존심, 지나친 인정 욕구, 고집",
        "compatible": "양자리, 사수자리, 쌍둥이자리",
        "tip": "오늘 다른 사람의 의견을 경청하는 자세가 필요합니다. 대화에서 말하기 전에 상대방의 말을 먼저 충분히 듣는 것이 전체 분위기를 긍정적으로 만듭니다.",
        "color": "금색, 주황색", "stone": "루비, 호박", "number": "1, 4",
    },
    "처녀자리": {
        "element": "흙 (Earth)", "ruling": "수성 (Mercury)",
        "trait": "분석력과 완벽주의적 성향을 지닌 세심한 별자리입니다. 디테일을 놓치지 않는 꼼꼼함이 큰 강점입니다.",
        "strength": "분석력, 성실함, 실용성, 정확성",
        "weakness": "완벽주의, 지나친 비판, 걱정이 많음",
        "compatible": "황소자리, 염소자리, 게자리",
        "tip": "오늘 80% 완성도에서 진행하는 것이 더 나은 선택입니다. 완벽을 추구하다 전달이 늦어지는 것보다 충분한 수준에서 내보내는 것이 오늘은 더 중요합니다.",
        "color": "네이비, 회색", "stone": "사파이어, 카넬리안", "number": "5, 6",
    },
    "천칭자리": {
        "element": "공기 (Air)", "ruling": "금성 (Venus)",
        "trait": "균형과 조화를 중시하는 외교적 별자리입니다. 아름다움과 공정함에 대한 감각이 뛰어나며 관계를 소중히 여깁니다.",
        "strength": "균형 감각, 외교력, 심미안, 협력",
        "weakness": "우유부단함, 갈등 회피, 의존성",
        "compatible": "쌍둥이자리, 물병자리, 사수자리",
        "tip": "오늘 결정을 미루고 싶은 순간이 온다면 자신이 진정으로 원하는 것이 무엇인지 먼저 확인하시기 바랍니다. 계속 미뤄온 결정이 있다면 오늘 안에 하나만 마무리하는 것이 좋습니다.",
        "color": "파스텔 핑크, 라벤더", "stone": "오팔, 로즈쿼츠", "number": "6, 9",
    },
    "전갈자리": {
        "element": "물 (Water)", "ruling": "명왕성 (Pluto)",
        "trait": "깊이 있는 통찰력과 강인한 의지를 지닌 신비의 별자리입니다. 한번 목표를 정하면 어떤 어려움도 뚫고 나가는 집중력이 있습니다.",
        "strength": "통찰력, 집중력, 강인함, 변화 적응력",
        "weakness": "집착, 의심, 복수심, 비밀주의",
        "compatible": "게자리, 물고기자리, 염소자리",
        "tip": "오늘 신뢰하는 사람에게 마음을 조금 열어보시기 바랍니다. 말투가 평소보다 차갑게 전달되고 있지는 않은지 확인하는 것이 관계 유지에 도움이 됩니다.",
        "color": "검정, 진홍색", "stone": "토파즈, 옵시디언", "number": "8, 11",
    },
    "사수자리": {
        "element": "불 (Fire)", "ruling": "목성 (Jupiter)",
        "trait": "자유와 모험을 사랑하는 낙관주의 별자리입니다. 넓은 시야로 세상을 바라보며 끊임없이 새로운 지식과 경험을 추구합니다.",
        "strength": "낙관성, 철학적 사고, 모험심, 솔직함",
        "weakness": "무책임함, 성급한 약속, 무신경함",
        "compatible": "양자리, 사자자리, 물병자리",
        "tip": "오늘 지킬 수 있는 약속만 하시기 바랍니다. 무리한 부탁이 들어온다면 솔직하게 어렵다는 의사를 표현하는 것이 장기적인 관계를 위해 더 좋은 선택입니다.",
        "color": "보라색, 파란색", "stone": "터키석, 라피스라줄리", "number": "3, 9",
    },
    "염소자리": {
        "element": "흙 (Earth)", "ruling": "토성 (Saturn)",
        "trait": "책임감과 인내로 목표를 향해 묵묵히 나아가는 별자리입니다. 시간이 걸리더라도 반드시 정상에 오르는 지구력이 특징입니다.",
        "strength": "책임감, 인내심, 실용성, 야망",
        "weakness": "고집, 지나친 실용주의, 감정 억제",
        "compatible": "황소자리, 처녀자리, 전갈자리",
        "tip": "오늘 잠시 멈추고 쉬어가는 것도 전략입니다. 오래 달려왔다면 속도를 줄이는 것이 멈추는 것이 아니라 더 오래, 더 멀리 가기 위한 준비입니다.",
        "color": "갈색, 카키", "stone": "가넷, 호안석", "number": "8, 10",
    },
    "물병자리": {
        "element": "공기 (Air)", "ruling": "천왕성 (Uranus)",
        "trait": "독창성과 혁신적 사고를 지닌 미래 지향적 별자리입니다. 기존의 틀을 깨고 새로운 방식으로 세상을 바라보는 능력이 있습니다.",
        "strength": "독창성, 인도주의, 미래 지향, 개방성",
        "weakness": "감정 표현 어려움, 고집, 거리감",
        "compatible": "쌍둥이자리, 천칭자리, 사수자리",
        "tip": "오늘 아이디어가 너무 앞서간다 싶다면 먼저 메모해두시기 바랍니다. 상대방이 받아들일 준비가 되었을 때 꺼내는 것이 더 효과적인 전달 방법입니다.",
        "color": "일렉트릭 블루, 청록색", "stone": "아메시스트, 아쿠아마린", "number": "4, 7",
    },
    "물고기자리": {
        "element": "물 (Water)", "ruling": "해왕성 (Neptune)",
        "trait": "공감 능력이 탁월하고 예술적 감수성이 풍부한 별자리입니다. 타인의 감정을 직관적으로 읽어내는 능력이 탁월합니다.",
        "strength": "직관력, 창의성, 공감력, 헌신",
        "weakness": "우유부단함, 현실 도피, 감정 기복",
        "compatible": "게자리, 전갈자리, 황소자리",
        "tip": "오늘 감정에 치우치지 않도록 하루 한 번 현재 감정이 사실에 근거한 것인지 점검하시기 바랍니다. 직감이 강하게 느껴지더라도 반드시 사실 확인을 병행하는 것이 실수를 줄여줍니다.",
        "color": "바다색, 연보라", "stone": "아쿠아마린, 문스톤", "number": "7, 12",
    },
}

def zodiac_info_card(z_kr, emoji):
    """별자리 배경 지식 — 알약형 배지 스타일"""
    info = ZODIAC_INFO.get(z_kr)
    if not info:
        return ""
    return f'''
<p class="fortune-lead">{emoji} {z_kr} — {info["trait"]}</p>
<div class="z-traits">
  <span class="z-trait">🌿 <b>{info["element"]}</b></span>
  <span class="z-trait">☿ <b>{info["ruling"]}</b></span>
  <span class="z-trait">✅ {info["strength"]}</span>
  <span class="z-trait">⚠️ {info["weakness"]}</span>
  <span class="z-trait">💑 {info["compatible"]}</span>
</div>'''


# ─────────────────────────────────────────
# 유틸 함수
# ─────────────────────────────────────────
def sentence():
    pool = []
    for df in [fortune_emotion, fortune_1000, fortune_4000]:
        if not df.empty and 'sentence' in df.columns:
            pool += df['sentence'].dropna().tolist()
    return random.choice(pool) if pool else "오늘도 좋은 하루가 되시기 바랍니다."

def pick_quote():
    """fortune_quotes_real.csv에서 오늘 날짜 기반으로 명언 선택"""
    if not fortune_quotes.empty and 'quote_ko' in fortune_quotes.columns:
        kst = now_kst()
        seed = kst.month * 100 + kst.day
        idx  = seed % len(fortune_quotes)
        row  = fortune_quotes.iloc[idx]
        quote      = str(row.get('quote_ko', ''))
        quote_en   = str(row.get('quote_en', ''))
        author_ko  = str(row.get('author_ko', ''))
        author_en  = str(row.get('author_en', ''))
        birth      = str(row.get('birth_death', ''))
        profession = str(row.get('profession', ''))
        meaning    = str(row.get('meaning', ''))
        background = str(row.get('background', ''))
        apply_     = str(row.get('apply', ''))
        category   = str(row.get('category', ''))
        # 2026-10-21 추가 컬럼 — 인물 이야기 / 말의 배경 / 영어 표현 / 출처 불확실 여부
        def _g(k):
            v = row.get(k, '')
            return '' if str(v) == 'nan' else str(v).strip()
        bio        = _g('bio')
        context    = _g('context')
        en_note    = _g('en_note')
        unsure     = _g('attrib_unsure') == '1'
        return (quote, quote_en, author_ko, author_en, birth, profession, meaning, background, apply_, category,
                bio, context, en_note, unsure)
    return ('', '', '', '', '', '', '', '', '', '', '', '', '', False)

def daily_fortune():
    today = now_kst().strftime("%Y-%m-%d")
    for df in [daily_365, fortune_365]:
        if not df.empty and 'date' in df.columns:
            m = df[df['date'] == today]
            if not m.empty:
                return m.iloc[0]['fortune']
    return sentence()

def zodiac_fortune(kr_name):
    if not zodiac_kr.empty and 'zodiac' in zodiac_kr.columns:
        m = zodiac_kr[zodiac_kr['zodiac'] == kr_name].reset_index(drop=True)
        if not m.empty:
            # 날짜(월*100+일)를 시드로 — 같은 날 같은 별자리는 항상 같은 문장
            kst = now_kst()
            seed = kst.month * 100 + kst.day
            idx  = seed % len(m)
            text = m.iloc[idx]['fortune']
            return str(text).replace('\n\n', '<br><br>').replace('\n', '<br>')
    return sentence()

def zodiac_fortune_by_type(kr_name, type_name, day_seed):
    """zodiac_fortune_1000.csv에서 특정 타입(애정운/금전운/직장운/총운 등) 문장을
    날짜 시드로 하나 골라 반환. grow_fortune.yml이 매달 확장해주는 풀이라
    시간이 지날수록 반복 빈도가 자연히 낮아진다. (SEO 개선안 ③, API 비용 없음)"""
    if zodiac_kr.empty or 'zodiac' not in zodiac_kr.columns or 'type' not in zodiac_kr.columns:
        return ""
    pool = zodiac_kr[(zodiac_kr['zodiac'] == kr_name) & (zodiac_kr['type'] == type_name)].reset_index(drop=True)
    if pool.empty:
        return ""
    idx = day_seed % len(pool)
    text = str(pool.iloc[idx]['fortune'])
    return text.replace('\n\n', '<br><br>').replace('\n', '<br>')

def chinese_fortune(en_name):
    if not chinese_zodiac.empty:
        m = chinese_zodiac[chinese_zodiac['animal_zodiac'] == en_name]
        if not m.empty:
            text = str(m.sample(1).iloc[0]['fortune'])
            return _to_formal(text)
    return sentence()

def chinese_fortune_by_type(kr_name, type_name, day_seed):
    """chinese_fortune_1000.csv(신규 — grow_chinese_fortune.yml이 매달 확장)에서
    특정 타입 문장을 날짜 시드로 하나 골라 반환. 파일이 아직 없거나 비어 있으면
    빈 문자열을 반환하므로(csv() 헬퍼가 실패 시 빈 DataFrame을 주기 때문) 이 CSV가
    아직 생성되지 않은 상태로 배포해도 안전하다. (SEO 개선안 ③, API 비용 없음)"""
    if chinese_fortune_1000.empty or 'chinese' not in chinese_fortune_1000.columns or 'type' not in chinese_fortune_1000.columns:
        return ""
    pool = chinese_fortune_1000[(chinese_fortune_1000['chinese'] == kr_name) & (chinese_fortune_1000['type'] == type_name)].reset_index(drop=True)
    if pool.empty:
        return ""
    idx = day_seed % len(pool)
    text = str(pool.iloc[idx]['fortune'])
    return text.replace('\n\n', '<br><br>').replace('\n', '<br>')

def _to_formal(text):
    """구어체 → 격식체 자동 변환 (CSV 원본 데이터 보정용)"""
    fixes = [
        (r'거든요\.', '습니다.'), (r'잖아요\.', '습니다.'),
        (r'이에요\.', '입니다.'), (r'아니에요\.', '아닙니다.'),
        (r'아니에요\b', '아닙니다'), (r'거예요\.', '것입니다.'),
        (r'거예요\b', '것입니다'), (r'이에요\b', '입니다'),
        (r'네요\.', '습니다.'), (r'에요\.', '입니다.'),
        (r'에요\b', '입니다'), (r'봐요\.', '보시기 바랍니다.'),
        (r'보세요\.', '보시기 바랍니다.'), (r'하세요\.', '하시기 바랍니다.'),
        (r'하세요\b', '하시기 바랍니다'), (r'마세요\.', '마시기 바랍니다.'),
        (r'주세요\.', '주시기 바랍니다.'), (r'나요\.', '습니다.'),
        (r'가요\.', '갑니다.'), (r'아요\.', '습니다.'),
        (r'있어요\.', '있습니다.'), (r'없어요\.', '없습니다.'),
        (r'해요\.', '합니다.'), (r'돼요\.', '됩니다.'),
        (r'돼요\b', '됩니다'), (r'와요\.', '옵니다.'),
        (r'줘요\.', '줍니다.'), (r'줘요\b', '줍니다'),
        (r'이죠\?', '입니까?'), (r'이죠\b', '입니다'),
        (r'죠\?', '습니까?'), (r'죠\b', '습니다'),
        (r'거든요\b', '습니다'), (r'잖아요\b', '습니다'),
        (r'네요\b', '습니다'), (r'해요\b', '합니다'),
        (r'있어요\b', '있습니다'), (r'없어요\b', '없습니다'),
        (r'지쳐요\.', '지칩니다.'), (r'지쳐요\b', '지칩니다'),
        (r'힘들어요\.', '힘듭니다.'), (r'힘들어요\b', '힘듭니다'),
        (r'어려워요\.', '어렵습니다.'), (r'어려워요\b', '어렵습니다'),
        (r'좋아요\.', '좋습니다.'), (r'좋아요\b', '좋습니다'),
        (r'맞아요\.', '맞습니다.'), (r'맞아요\b', '맞습니다'),
        (r'이에요\.', '입니다.'), (r'이에요\b', '입니다'),
        # 추가 구어체 패턴
        (r'살아있어요\.', '살아있습니다.'), (r'살아있어요\b', '살아있습니다'),
        (r'폭발해요\.', '폭발합니다.'), (r'폭발해요\b', '폭발합니다'),
        (r'날카로워요\.', '날카롭습니다.'), (r'날카로워요\b', '날카롭습니다'),
        (r'최고예요\.', '최고입니다.'), (r'최고예요\b', '최고입니다'),
        (r'남아요\.', '남습니다.'), (r'남아요\b', '남습니다'),
        (r'달라요\.', '다릅니다.'), (r'달라요\b', '다릅니다'),
        (r'쌓여요\.', '쌓입니다.'), (r'쌓여요\b', '쌓입니다'),
        (r'내려가요\.', '내려갑니다.'), (r'내려가요\b', '내려갑니다'),
        (r'올라가요\.', '올라갑니다.'), (r'올라가요\b', '올라갑니다'),
        (r'나아요\.', '낫습니다.'), (r'나아요\b', '낫습니다'),
        (r'쉬워요\.', '쉽습니다.'), (r'쉬워요\b', '쉽습니다'),
        (r'해소예요\.', '해소입니다.'), (r'해소예요\b', '해소입니다'),
        (r'선명해요\.', '선명합니다.'), (r'선명해요\b', '선명합니다'),
        (r'높아요\.', '높습니다.'), (r'높아요\b', '높습니다'),
        (r'올라와요\.', '올라옵니다.'), (r'올라와요\b', '올라옵니다'),
        (r'내리세요\.', '내리시기 바랍니다.'), (r'내리세요\b', '내리시기 바랍니다'),
    ]
    for pattern, replacement in fixes:
        text = re.sub(pattern, replacement, text)
    return text

# ═══════════════════════════════════════════════════════════════════
# 별자리별 고유 성격 기반 현실 디테일 풀 (AI 티 제거 + "헉 맞는데?" 포인트)
# ═══════════════════════════════════════════════════════════════════

# ── 별자리별 구어체 오프닝 (사람이 쓴 느낌, 각 별자리 성격 반영) ──
_ZODIAC_HUMAN_VOICE = {
    "양자리": [
        "솔직히 오늘 아침부터 무언가 답답한 느낌 들지 않으셨습니다?",
        "오늘 유독 참기 어려운 날입니다. 그것은 개인의 잘못이 아닙니다.",
        "새로 무언가 시작하고 싶은 충동이 생기는 날입니다. 나쁘지 않습니다, 그런데 지갑은 닫으시기 바랍니다.",
        "요즘 빨리 결과가 나오길 기다리다 지친 것 같습니다. 오늘 한 가지만 실행해 보시기 바랍니다. 작아도 움직이는 것 자체가 흐름을 만듭니다.",
    ],
    "황소자리": [
        "오늘 유독 '이거 꼭 사야 해' 싶은 물건이 눈에 밟힌다면, 내일 다시 보시기 바랍니다.",
        "변화를 원하지 않는데 상황이 바뀌려 할 때 불편함이 생기는 날입니다. 자연스러운 반응입니다.",
        "오늘은 사실 혼자 있는 것이 제일 편할 날입니다. 억지로 맞출 필요 없습니다.",
        "요즘 혼자 버티는 느낌이 강했을 수 있습니다. 오늘 저녁 한 가지 작은 것으로 자신을 챙겨 보시기 바랍니다. 큰 것 아니어도 됩니다.",
    ],
    "쌍둥이자리": [
        "오늘 대화 중에 말이 너무 많아지거나, 반대로 갑자기 하기 싫어지는 순간이 올 수 있습니다.",
        "머릿속에서 생각이 10개씩 동시에 돌아가는 날입니다. 그중 정확히 2개만 오늘 처리하면 됩니다.",
        "갑자기 옛날 연락처를 열어보고 싶어지는 날입니다. 한 번만 더 생각하고 누르시기 바랍니다.",
        "오늘 여러 가지가 동시에 들어와서 뭐부터 해야 할지 모르는 상태일 수 있습니다. 그 중에서 오늘 안에 끝낼 수 있는 것 하나만 먼저 골라보시기 바랍니다.",
    ],
    "게자리": [
        "오늘은 이유 없이 감수성이 올라오는 날입니다. 그냥 느끼게 두시기 바랍니다, 다 이유가 있습니다.",
        "누군가 지나가는 말 한마디가 오늘은 유독 마음에 걸릴 수 있습니다. 의도를 먼저 확인해보시기 바랍니다.",
        "오늘 집에서 무언가 따뜻한 것 먹고 싶은 날입니다. 그 감각, 무시하지 마시기 바랍니다.",
        "남 챙기다 자신은 못 챙긴 날들이 쌓여서 오늘 유독 지친 것 같습니다. 오늘만큼은 나 먼저 챙겨도 됩니다.",
    ],
    "사자자리": [
        "오늘 내가 당연히 인정받아야 하는데 그렇지 않으면 유독 속상한 날입니다. 당연한 감정입니다.",
        "솔직히 오늘 약간 빛나고 싶은 날인데, 그 에너지를 잘 쓰면 진짜로 빛납니다.",
        "오늘 혼자 너무 많이 짊어지고 있는 건 아닌지 돌아보시기 바랍니다. 주인공도 쉬어야 합니다.",
        "열심히 했는데 티가 안 나는 것 같아서 답답했을 수 있습니다. 오늘 오전에 그게 조금 보이기 시작합니다. 포기하지 말고 조금만 더 보여주시기 바랍니다.",
    ],
    "처녀자리": [
        "오늘 무언가 찝찝하게 마무리된 일이 계속 머릿속을 맴돌 수 있습니다. 완벽주의 모드 잠깐 꺼도 됩니다.",
        "남이 대충 한 일이 눈에 밟히는 날입니다. 지적하고 싶은 마음, 오늘만큼은 잠깐 참아보시기 바랍니다.",
        "사실 오늘은 억지로 힘내는 것보다 그냥 조금 쉬어가는 것이 더 맞는 날 같습니다.",
        "요즘 너무 꼼꼼하게 확인하다 보니 오히려 판단이 늦어지고 있는 건 아닌갑니다? 오늘 80%에서 한 번 내보내 보시기 바랍니다. 생각보다 괜찮습니다.",
    ],
    "천칭자리": [
        "오늘 결정 못 하고 계속 미루고 있는 것이 있지 않으시기 바랍니다? 오늘 안에 하나만 끝내시기 바랍니다.",
        "좋은 것이 좋다 싶어서 참았는데 오늘은 괜히 그게 더 억울한 날입니다.",
        "괜히 예민해지는 이유가 있습니다. 오늘은 당신 잘못만은 아닐 수도 있습니다.",
        "맞추다 맞추다 지친 날일 수 있습니다. 오늘만큼은 솔직하게 '나는 이게 싫습니다'라고 말해도 됩니다. 관계는 무너지지 않습니다.",
    ],
    "전갈자리": [
        "오늘 누군가의 행동이 무언가 수상하게 느껴진다면, 그 직감 한 번은 믿어보시기 바랍니다.",
        "겉으로 아무렇지 않은 척하고 있지만 오늘 속으로는 상당히 복잡한 날일 수 있습니다.",
        "오늘 말을 꺼내기 전에 한 번 더 생각하는 것만으로 꽤 많은 게 달라집니다.",
        "참아왔던 말이 오늘 터질 것 같은 날입니다. 한 번만 더 참는 것이 아니라, 오늘 저녁에 차분하게 꺼내 보시기 바랍니다. 터뜨리는 것과 전달하는 것은 달라요.",
    ],
    "사수자리": [
        "오늘 또 충동적으로 무언가 계획 세우고 싶어지는 날인데, 이번엔 메모라도 해두시기 바랍니다.",
        "솔직히 오늘 조금 갑갑한 느낌이 드는 날입니다. 잠깐이라도 바깥 바람 쐬면 달라집니다.",
        "오늘은 말 한마디가 생각보다 멀리 퍼지는 날입니다. 농담도 조금 신경 써서 하시기 바랍니다.",
        "무언가 새로 시작하고 싶은 에너지가 차오르는 날입니다. 그 에너지, 지금 당장 큰 결정에 쓰지 말고 오늘은 아이디어만 정리해 보시기 바랍니다. 실행은 내일부터여도 늦지 않습니다.",
    ],
    "염소자리": [
        "오늘 계획대로 안 풀리는 것이 생길 수 있습니다. 그래도 당신이 무너질 사람이 아니습니다.",
        "남들 눈에 안 보이는 데서 열심히 하고 있는 것 알습니다. 오늘 그게 조금 보이기 시작합니다.",
        "쉬는 것도 능력입니다. 오늘 하루 무리하지 않는 것 자체가 가장 현명한 선택일 수 있습니다.",
        "너무 오래 달려왔다면 오늘만큼은 속도를 줄여도 됩니다. 멈추는 것이 아니입니다. 더 오래 가기 위해 페이스를 조절하는 거입니다.",
    ],
    "물병자리": [
        "오늘 왜인지 모르게 혼자이고 싶은데 동시에 누군가 알아줬으면 하는 날입니다. 둘 다 자연스러워요.",
        "오늘 아이디어가 갑자기 떠오르면 반드시 메모하시기 바랍니다. 나중에 기억 못 합니다.",
        "남들이 이상하게 볼까봐 못 하고 있는 것 있으면, 오늘 한 번만 그냥 해보시기 바랍니다.",
        "설명하기 피곤한 날입니다. 오늘은 모든 것을 이해시키려 하지 말고, 내 생각을 짧게 메모해두는 것만으로도 오늘은 잘 한 거입니다.",
    ],
    "물고기자리": [
        "오늘 감이 유독 잘 맞는 날입니다. 논리보다 직감이 먼저 반응한다면 그쪽을 믿어보시기 바랍니다.",
        "경계가 흐릿해지기 쉬운 날입니다. 내 기분인지 상대 기분인지 헷갈리면 잠깐 혼자 있어보시기 바랍니다.",
        "오늘 유독 감성적인 콘텐츠나 음악이 당기는 날입니다. 그냥 느끼게 두시기 바랍니다.",
        "누군가의 부탁을 또 들어주다 내 것을 못 챙긴 날일 수 있습니다. 오늘만큼은 거절해도 됩니다. 상대도 이해합니다.",
    ],
}

# ── "헉 맞는데?" 현실 디테일 블록 (별자리별) ──
_ZODIAC_REAL_DETAIL = {
    "양자리": {
        "contact_time": "오후 1시~3시",
        "money_leak": "충동적으로 '일단 담아놓고 보기'",
        "annoying_person": "말은 맞는데 타이밍이 너무 늦은 사람",
        "regret_tonight": "화가 난 상태에서 보낸 메시지",
    },
    "황소자리": {
        "contact_time": "저녁 7시~9시",
        "money_leak": "할인이라는 이유만으로 사는 물건",
        "annoying_person": "갑자기 계획을 바꾸자는 사람",
        "regret_tonight": "잠들기 전 떠올리는 '그때 그 말 왜 했을까'",
    },
    "쌍둥이자리": {
        "contact_time": "오전 10시~낮 12시",
        "money_leak": "앱에서 '오늘만' 뜨는 세일",
        "annoying_person": "대화 중에 핸드폰 보는 사람",
        "regret_tonight": "너무 많이 말해버린 것",
    },
    "게자리": {
        "contact_time": "저녁 8시~10시",
        "money_leak": "선물 사다가 내 것도 같이 사기",
        "annoying_person": "무심코 던진 말이 칼처럼 박히는 사람",
        "regret_tonight": "말했어야 했는데 못 한 것",
    },
    "사자자리": {
        "contact_time": "오후 2시~4시",
        "money_leak": "분위기상 내가 계산하는 상황",
        "annoying_person": "공은 다 가져가고 실수는 남기는 사람",
        "regret_tonight": "너무 크게 반응한 것",
    },
    "처녀자리": {
        "contact_time": "오전 9시~11시",
        "money_leak": "더 좋은 버전이 있을 것 같아 계속 검색하기",
        "annoying_person": "대충 마무리하고 OK라는 사람",
        "regret_tonight": "완벽하게 못 끝낸 일 목록 떠올리기",
    },
    "천칭자리": {
        "contact_time": "오후 4시~6시",
        "money_leak": "분위기 맞추다가 원하지 않는 걸 같이 구매",
        "annoying_person": "당신한테만 솔직한 척하는 사람",
        "regret_tonight": "확실하게 말하지 못한 것",
    },
    "전갈자리": {
        "contact_time": "밤 9시~11시",
        "money_leak": "감정이 격해진 상태에서의 충동구매",
        "annoying_person": "속 빤히 보이는데 모르는 척하는 사람",
        "regret_tonight": "참을 걸 괜히 말해버린 것",
    },
    "사수자리": {
        "contact_time": "낮 12시~오후 2시",
        "money_leak": "여행·경험·체험 관련 즉흥 결제",
        "annoying_person": "왜 그렇게 해야 하냐고 묻는 사람",
        "regret_tonight": "또 미루기로 한 것",
    },
    "염소자리": {
        "contact_time": "오전 8시~10시",
        "money_leak": "장기적으로 필요하다는 명목의 과소비",
        "annoying_person": "결과 없이 과정만 나열하는 사람",
        "regret_tonight": "쉬지 않고 무리한 것",
    },
    "물병자리": {
        "contact_time": "오후 3시~5시",
        "money_leak": "독특하고 특이해서 사는 물건",
        "annoying_person": "틀에 박힌 방식만 고집하는 사람",
        "regret_tonight": "설명을 생략했더니 오해가 생긴 것",
    },
    "물고기자리": {
        "contact_time": "저녁 6시~8시",
        "money_leak": "누군가를 위한다는 이유로 쓰는 돈",
        "annoying_person": "감정을 숫자로만 판단하는 사람",
        "regret_tonight": "경계를 지키지 못한 것",
    },
}

# ── 띠별 고유 구어체 오프닝 ──
_CHINESE_HUMAN_VOICE = {
    "쥐띠": [
        "오늘 뭔가 기회가 보이는데 타이밍을 못 잡고 있는 느낌 드시나요?",
        "머리가 너무 빠르게 돌아가다 보니 오히려 결정이 늦어지는 날입니다.",
        "오늘은 계산보다 직감이 먼저인 날입니다. 두 번 생각하면 이미 늦습니다.",
        "생각 못 한 사람이 오늘 먼저 연락해 올 수 있습니다. 그 연락, 흘려보내지 마시기 바랍니다.",
        "오늘 정보가 하나 들어오면 바로 메모하시기 바랍니다. 머릿속에 두면 오늘 저녁쯤 증발합니다.",
    ],
    "소띠": [
        "오늘 조용히 혼자 처리하고 싶은 일이 생길 수 있습니다. 그렇게 해도 됩니다.",
        "변하기 싫은 마음은 이해하는데, 오늘 정확히 하나만 새로운 방식으로 해보시기 바랍니다.",
        "당신이 말없이 해온 일들이 오늘 슬며시 빛을 발하기 시작합니다.",
        "오래된 일이 오늘 갑자기 해결 실마리를 보일 수 있습니다. 서두르지 말고 잡아두시기 바랍니다.",
        "오늘 약속 하나가 갑자기 바뀔 수 있습니다. 짜증나겠지만 결과적으로 나쁘지 않을 수 있습니다.",
    ],
    "호랑이띠": [
        "오늘 에너지가 넘치는 날입니다. 그걸 엉뚱한 곳에 쓰지 않도록 방향을 잡아두시기 바랍니다.",
        "충동적으로 결정 내리고 싶은 날입니다. 정확히 10분만 기다려보시기 바랍니다.",
        "솔직히 오늘 이겨야 직성이 풀리는 날인데, 꼭 이겨야 하는 싸움인지 먼저 확인하시기 바랍니다.",
        "오늘 예상 못 한 방향에서 일이 들어올 수 있습니다. 처음엔 번거로워 보여도 거절하기 전에 한번 들어보시기 바랍니다.",
        "이번 주 약속이 두 번 바뀔 수 있습니다. 미리 여유 있게 계획 잡아두시기 바랍니다.",
    ],
    "토끼띠": [
        "오늘 누군가 상처 주는 말을 할 수 있습니다. 그 말이 진심인지 확인하고 받아들이시기 바랍니다.",
        "부드럽게 흘러가는 날입니다. 억지로 무언가 하려고 하지 않아도 됩니다.",
        "오늘 본인 챙기는 것 잊지 마시기 바랍니다. 남 걱정하다가 정작 자신이 지칩니다.",
        "오늘 오래 연락 안 하던 사람이 갑자기 생각날 수 있습니다. 그냥 짧게 안부 넣어도 됩니다.",
        "거절했다가 은근 마음에 걸리는 상황이 생길 수 있습니다. 오늘은 그냥 솔직하게 말하는 것이 낫습니다.",
    ],
    "용띠": [
        "오늘 크게 한 방 노리고 싶은 날인데, 그 전에 기초가 단단한지 확인하시기 바랍니다.",
        "주목받고 싶은 마음, 오늘은 자연스럽게 드러내도 됩니다. 때가 맞습니다.",
        "혼자 다 하려고 하지 마시기 바랍니다. 오늘 도움을 받는 것이 더 빠른 길입니다.",
        "오늘 누군가 뜻밖의 제안을 해올 수 있습니다. 즉흥적으로 결정하지 말고 조건 먼저 확인하시기 바랍니다.",
        "막혀있던 일이 오늘 갑자기 뚫리는 느낌이 올 수 있습니다. 그 순간 바로 움직이는 것이 좋습니다.",
    ],
    "뱀띠": [
        "오늘 직감이 맞는 날입니다. 무언가 이상하다 싶으면 그냥 이상한 겁니다.",
        "겉으로 말하지 않아도 속으로 다 보이는 날입니다. 표정 관리 약간 필요합니다.",
        "오늘 설명 없이 행동하면 오해가 생겨요. 한마디 더 하는 게 낫습니다.",
        "평소 의심스러웠던 일이 오늘 확인될 수 있습니다. 그때 바로 결론 짓지 말고 조금 더 지켜보시기 바랍니다.",
        "오늘 말 한마디가 오래 남는 날입니다. 좋은 쪽으로도 나쁜 쪽으로도요. 신경 써서 하시기 바랍니다.",
    ],
    "말띠": [
        "오늘 움직이고 싶어서 가만있기 힘든 날입니다. 에너지 쓸 곳을 미리 정해두시기 바랍니다.",
        "자유롭게 하고 싶은데 무언가 발목 잡히는 느낌이 드는 날입니다. 그 이유를 먼저 파악하시기 바랍니다.",
        "오늘 결정이 빠른 날입니다. 그만큼 후회도 빠를 수 있으니 잠깐 숨 고르고 가시기 바랍니다.",
        "오늘 갑자기 연락이 오거나, 아니면 반대로 기다리던 연락이 안 오는 날일 수 있습니다. 둘 다 대비해 두시기 바랍니다.",
        "일정이 갑자기 생기거나 없어지는 날입니다. 오전에 메모 하나 해두면 혼란이 줄어듭니다.",
    ],
    "양띠": [
        "오늘 감성이 예민하게 열려있는 날입니다. 나쁜 것이 아니라 특별히 잘 느끼는 날입니다.",
        "오늘은 거절을 잘 못하는 날입니다. 미리 '오늘은 힘들어'를 연습해두시기 바랍니다.",
        "혼자 있는 시간이 오늘 특히 필요한 날입니다. 충전하고 나면 달라집니다.",
        "은근히 서운했던 것이 오늘 갑자기 생각날 수 있습니다. 바로 꺼내기보다 글로 한번 써보는 것이 낫습니다.",
        "오늘 별것 아닌 말 한마디가 오래 남는 날입니다. 좋은 말은 흘리지 말고 나쁜 말은 오래 붙들지 마시기 바랍니다.",
    ],
    "원숭이띠": [
        "머리는 잘 돌아가는데 오늘 유독 말이 안 먹히는 상대가 있을 수 있습니다.",
        "오늘 꾀를 너무 많이 쓰다가 오히려 꼬이는 경우가 생길 수 있습니다. 단순하게 가시기 바랍니다.",
        "재치 있는 말이 오늘은 가끔 역효과가 날 수 있습니다. 타이밍을 한 박자 늦추시기 바랍니다.",
        "오늘 예상치 못한 변수가 하나 들어올 수 있습니다. 당황하지 말고 그 변수를 활용할 방법을 먼저 찾아보시기 바랍니다.",
        "애매하게 걸리는 사람이 오늘 갑자기 연락해 올 수 있습니다. 어떻게 대응할지 미리 생각해두시기 바랍니다.",
    ],
    "닭띠": [
        "오늘 기준이 너무 높아서 내 것도 남의 것도 다 마음에 안 드는 날입니다.",
        "완벽하게 준비되지 않아도 시작할 수 있습니다. 오늘이 그 날입니다.",
        "솔직히 오늘은 칭찬 한마디가 유독 당기는 날입니다. 스스로 한마디 해주시기 바랍니다.",
        "미뤄뒀던 일이 오늘 갑자기 처리해야 하는 상황이 될 수 있습니다. 오전에 미리 정리해 두시기 바랍니다.",
        "충동구매보다 '원래 사려던 것'을 다시 보는 것이 돈을 아끼는 흐름입니다. 오늘 특히요.",
    ],
    "개띠": [
        "오늘 믿었던 사람이 약간 실망스러울 수 있습니다. 기대치를 조금 내려두시기 바랍니다.",
        "충성스럽게 다 해줬는데 돌아오는 것이 없다면, 오늘 그 관계를 한 번 점검하시기 바랍니다.",
        "오늘 의리 때문에 손해 보는 상황이 생길 수 있습니다. 그래도 당신은 할 겁니다. 그게 당신입니다.",
        "오늘 누군가의 작은 배신 같은 느낌이 들 수 있습니다. 크게 반응하기 전에 사실인지 확인하시기 바랍니다.",
        "갑자기 도움 요청이 들어올 수 있습니다. 거절하고 싶어도 한 번만 더 들어보시기 바랍니다. 나쁘지 않은 인연일 수 있습니다.",
    ],
    "돼지띠": [
        "오늘 너무 좋은 것이 많아서 욕심이 생기는 날입니다. 하나씩만 챙기시기 바랍니다.",
        "사람들이 당신을 좋아하는 날입니다. 그 에너지 잘 받아서 오늘 하루 펼쳐보시기 바랍니다.",
        "오늘 지갑이 열리기 쉬운 날입니다. 가격표 먼저 보는 습관을 오늘만큼은 지켜주시기 바랍니다.",
        "생각 못 했던 사람이 오늘 먼저 안부를 물어올 수 있습니다. 반갑게 받아도 됩니다.",
        "좋은 흐름이니까 더 욕심 내고 싶어지는 날입니다. 지금 가진 것도 충분하다는 것을 잊지 마시기 바랍니다.",
    ],
}

# ── 띠별 "헉 맞는데?" 현실 디테일 ──
_CHINESE_REAL_DETAIL = {
    "쥐띠":     {
        "contact_time": "오전 11시~오후 1시",
        "money_leak":   "비교하다가 세 군데서 조금씩 다 결제",
        "annoying_person": "아무 준비 없이 '일단 만나자'는 사람",
        "regret_tonight":  "좋은 정보를 메모 안 해서 잊어버린 것",
    },
    "소띠":     {
        "contact_time": "저녁 7시~9시",
        "money_leak":   "천천히 아낀다면서 한 번에 큰 것 사기",
        "annoying_person": "갑자기 계획을 바꾸자는 사람",
        "regret_tonight":  "한마디 더 했으면 달랐을 것 같은 순간",
    },
    "호랑이띠": {
        "contact_time": "낮 12시~오후 2시",
        "money_leak":   "지금 안 사면 후회할 것 같은 기분에 충동 결제",
        "annoying_person": "결론 없이 우물쭈물 계속 미루는 사람",
        "regret_tonight":  "너무 크게 반응해서 분위기 이상해진 것",
    },
    "토끼띠":   {
        "contact_time": "오후 3시~5시",
        "money_leak":   "분위기 맞추다가 사고 싶지 않은 것 구매",
        "annoying_person": "배려해줬더니 당연하게 여기는 사람",
        "regret_tonight":  "거절하지 못하고 그냥 OK한 것",
    },
    "용띠":     {
        "contact_time": "오전 10시~낮 12시",
        "money_leak":   "스케일 크게 시작했다가 유지비가 생각보다 많이 나오는 것",
        "annoying_person": "큰 그림은 없고 디테일만 계속 따지는 사람",
        "regret_tonight":  "혼자 너무 많이 짊어진 것",
    },
    "뱀띠":     {
        "contact_time": "밤 9시~11시",
        "money_leak":   "갖고 싶었던 것 마침 할인이라서 결제",
        "annoying_person": "겉만 보고 다 안다는 듯이 판단하는 사람",
        "regret_tonight":  "직감이 맞았는데 무시했던 것",
    },
    "말띠":     {
        "contact_time": "오후 1시~3시",
        "money_leak":   "에너지 넘칠 때 계획 없이 즉흥 결제",
        "annoying_person": "느리게 진행하면서 이유도 설명 안 하는 사람",
        "regret_tonight":  "또 충동적으로 결정했다는 걸 저녁에 깨달은 것",
    },
    "양띠":     {
        "contact_time": "저녁 6시~8시",
        "money_leak":   "선물·나눔·후원에 감정적으로 쓰는 돈",
        "annoying_person": "내 감정을 이해 못 하는 척하는 사람",
        "regret_tonight":  "No라고 못 했던 것",
    },
    "원숭이띠": {
        "contact_time": "오후 2시~4시",
        "money_leak":   "재미있을 것 같아서 시작한 구독 서비스 여러 개",
        "annoying_person": "융통성 없이 원칙만 내세우는 사람",
        "regret_tonight":  "너무 영리하게 굴려다 오히려 역효과 난 것",
    },
    "닭띠":     {
        "contact_time": "오전 8시~10시",
        "money_leak":   "더 좋은 게 있을 것 같아서 계속 비교하다가 결국 다 구매",
        "annoying_person": "기준도 없이 '그냥 하면 되지'하는 사람",
        "regret_tonight":  "완벽하게 못 끝낸 항목이 머릿속에서 맴도는 것",
    },
    "개띠":     {
        "contact_time": "오후 4시~6시",
        "money_leak":   "의리로 대신 계산했는데 나만 손해인 상황",
        "annoying_person": "말만 하고 행동이 없는 사람",
        "regret_tonight":  "감정은 있었는데 표현하지 못한 것",
    },
    "돼지띠":   {
        "contact_time": "낮 12시~오후 2시",
        "money_leak":   "맛있는 것, 좋아 보이는 것, 일단 사고 나서 생각하기",
        "annoying_person": "부정적인 얘기를 계속 가져다주는 사람",
        "regret_tonight":  "오늘 너무 많이 쓰거나 먹은 것",
    },
}

def _get_zodiac_human_voice(kr_name):
    """별자리별 구어체 오프닝 랜덤 선택"""
    pool = _ZODIAC_HUMAN_VOICE.get(kr_name, [])
    if pool:
        return random.choice(pool)
    return ""

def _get_zodiac_real_detail_html(kr_name, lucky_color):
    """'헉 맞는데?' 현실 디테일 블록 — 통합 박스 내부용 (래퍼 없음, 연락시간 제거, 격식체)"""
    d = _ZODIAC_REAL_DETAIL.get(kr_name, {})
    if not d:
        return ""
    return f'''
    <div style="font-size:12px;font-weight:700;color:#92400e;margin-bottom:2px">🔍 오늘의 현실 체크 — {kr_name} 한정</div>
    <div style="background:#fff;border-radius:10px;padding:12px 14px;border:1px solid #fee2e2">
      <div style="font-size:11px;color:#9ca3af;margin-bottom:4px">💸 오늘 돈 새기 가장 쉬운 행동</div>
      <div style="font-size:14px;font-weight:700;color:#dc2626">{d["money_leak"]}</div>
      <div style="font-size:12px;color:#6b7280;margin-top:4px">결제 전 한 번 더 생각해보시기 바랍니다.</div>
    </div>
    <div style="background:#fff;border-radius:10px;padding:12px 14px;border:1px solid #e0e7ff">
      <div style="font-size:11px;color:#9ca3af;margin-bottom:4px">😤 오늘 은근히 신경 쓰이는 사람 유형</div>
      <div style="font-size:14px;font-weight:700;color:#4338ca">{d["annoying_person"]}</div>
      <div style="font-size:12px;color:#6b7280;margin-top:4px">마주치더라도 오늘만큼은 넘기시기 바랍니다.</div>
    </div>
    <div style="background:#fff;border-radius:10px;padding:12px 14px;border:1px solid #d1fae5">
      <div style="font-size:11px;color:#9ca3af;margin-bottom:4px">🌙 오늘 밤 후회할 가능성 높은 행동</div>
      <div style="font-size:14px;font-weight:700;color:#065f46">{d["regret_tonight"]}</div>
      <div style="font-size:12px;color:#6b7280;margin-top:4px">미리 알았으니 피할 수 있습니다.</div>
    </div>'''

def _get_chinese_human_voice(kr_name):
    """띠별 구어체 오프닝 랜덤 선택"""
    pool = _CHINESE_HUMAN_VOICE.get(kr_name, [])
    if pool:
        return random.choice(pool)
    return ""

def _get_chinese_real_detail_html(kr_name):
    """띠별 '헉 맞는데?' 현실 디테일 블록 — 통합박스 내부용 (래퍼 없음, 연락시간 제거, 격식체)
    현재 build_chinese_post에서는 호출되지 않음 (참고용으로 보관)"""
    d = _CHINESE_REAL_DETAIL.get(kr_name, {})
    if not d:
        return ""
    return f'''
    <div style="font-size:12px;font-weight:700;color:#92400e;margin-bottom:2px">🔍 오늘의 현실 체크 — {kr_name} 한정</div>
    <div style="background:#fff;border-radius:10px;padding:12px 14px;border:1px solid #fee2e2">
      <div style="font-size:11px;color:#9ca3af;margin-bottom:4px">💸 오늘 돈 새기 가장 쉬운 행동</div>
      <div style="font-size:14px;font-weight:700;color:#dc2626">{d["money_leak"]}</div>
      <div style="font-size:12px;color:#6b7280;margin-top:4px">결제 전 한 번 더 생각해보시기 바랍니다.</div>
    </div>
    <div style="background:#fff;border-radius:10px;padding:12px 14px;border:1px solid #e0e7ff">
      <div style="font-size:11px;color:#9ca3af;margin-bottom:4px">😤 오늘 은근히 신경 쓰이는 사람 유형</div>
      <div style="font-size:14px;font-weight:700;color:#4338ca">{d["annoying_person"]}</div>
      <div style="font-size:12px;color:#6b7280;margin-top:4px">마주치더라도 오늘만큼은 넘기시기 바랍니다.</div>
    </div>
    <div style="background:#fff;border-radius:10px;padding:12px 14px;border:1px solid #d1fae5">
      <div style="font-size:11px;color:#9ca3af;margin-bottom:4px">🌙 오늘 밤 후회할 가능성 높은 행동</div>
      <div style="font-size:14px;font-weight:700;color:#065f46">{d["regret_tonight"]}</div>
      <div style="font-size:12px;color:#6b7280;margin-top:4px">미리 알았으니 피할 수 있습니다.</div>
    </div>'''

def weekly_fortune_general():
    if not weekly_500.empty and 'sentence' in weekly_500.columns:
        row = weekly_500.sample(1).iloc[0]
        return row['sentence'], row.get('advice', '')
    return sentence(), ""

def monthly_fortune_general():
    if not monthly_500.empty and 'sentence' in monthly_500.columns:
        row = monthly_500.sample(1).iloc[0]
        return row['sentence'], row.get('advice', '')
    return sentence(), ""

def pick_score(name):
    """운세 지수 랜덤 선택"""
    if not fortune_score.empty and 'zodiac' in fortune_score.columns:
        m = fortune_score[fortune_score['zodiac'] == name]
        if not m.empty:
            row = m.sample(1).iloc[0]
            return int(row['total']), int(row['money']), int(row['health']), int(row['love'])
    # 백업 랜덤
    return random.randint(60,95), random.randint(45,99), random.randint(50,99), random.randint(40,99)

def score_bar(label, emoji, pct, color):
    """운세 지수 막대 그래프 HTML"""
    filled = round(pct / 10)
    bar = '█' * filled + '░' * (10 - filled)
    return f'<div style="display:flex;align-items:center;gap:10px;margin-bottom:8px"><span style="min-width:70px;font-size:13px">{emoji} {label}</span><span style="font-family:monospace;color:{color};font-size:14px">{bar}</span><span style="font-size:13px;font-weight:700;color:{color}">{pct}%</span></div>'

def score_card(name):
    """운세 지수 카드 HTML"""
    total, money, health, love = pick_score(name)
    return f'''<div class="card" style="background:#f8f0ff">
    <span class="badge">📊 오늘의 운세 지수</span>
    <div style="margin-top:10px">
        {score_bar("종합운", "🌟", total,  "#6c3483")}
        {score_bar("금전운", "💰", money,  "#d4ac0d")}
        {score_bar("건강운", "💪", health, "#1e8449")}
        {score_bar("애정운", "❤️", love,   "#e74c3c")}
    </div>
</div>'''

def pick_lucky_item(zodiac_name):
    """별자리 행운의 아이템 선택"""
    if not lucky_items.empty and 'zodiac' in lucky_items.columns:
        m = lucky_items[lucky_items['zodiac'] == zodiac_name]
        if not m.empty:
            return m.sample(1).iloc[0]['item']
    return random.choice(['수정 팔찌', '네잎클로버', '파란 돌', '은반지', '향초'])

def pick_color():
    if not colors_200.empty and 'color' in colors_200.columns:
        return colors_200.sample(1).iloc[0]['color']
    return "골드"

def pick_number():
    if not numbers_500.empty and 'number' in numbers_500.columns:
        num = numbers_500.sample(1).iloc[0]['number']
        # 1~99 범위로 제한
        return str(int(num) % 99 + 1)
    return str(random.randint(1, 99))

def seo_title(target):
    if not seo_patterns.empty:
        p = seo_patterns.sample(1).iloc[0]['pattern']
        return p.replace("{대상}", target)
    return f"{target} 오늘의 운세"

def seo_kw(n=8):
    if not seo_keywords.empty and 'keyword' in seo_keywords.columns:
        return ", ".join(seo_keywords.sample(n)['keyword'].tolist())
    return ""

def stars():
    return random.choice(RATINGS)

def get_week_range():
    today = now_kst().date()
    mon_day = today.toordinal() - today.weekday()   # 이번 주 월요일
    mon = date.fromordinal(mon_day).strftime("%m/%d")
    sun = date.fromordinal(mon_day + 6).strftime("%m/%d")
    return f"{mon} ~ {sun}"

def get_month():
    return now_kst().strftime("%Y년 %m월")

import re as _re

def _plain(text, max_len=None):
    """HTML 태그 제거 + 공백 정리 + (선택) 길이 제한"""
    if not text:
        return ""
    clean = _re.sub(r'<br\s*/?>', ' ', str(text))
    clean = _re.sub(r'<[^>]+>', '', clean)
    clean = _re.sub(r'\s+', ' ', clean).strip()
    if max_len and len(clean) > max_len:
        clean = clean[:max_len].rstrip() + '...'
    return clean


def _plain_paragraphs(html_str):
    """story_html(스타일 붙은 HTML)을 샵콜 팝업에 넣기 좋은 문단 단위 평문으로 변환.
    <br>/</p>/</div>/<h2> 등 블록 경계를 문단 구분(빈 줄)으로 바꾼 뒤 태그를 전부 제거한다."""
    if not html_str:
        return ""
    s = str(html_str)
    s = _re.sub(r'<br\s*/?>', '\n', s)
    s = _re.sub(r'</span>', '\n', s)
    s = _re.sub(r'</(p|div|h1|h2|h3|h4|li)>', '\n\n', s)
    s = _re.sub(r'<[^>]+>', '', s)
    s = (s.replace('&nbsp;', ' ').replace('&amp;', '&')
           .replace('&quot;', '"').replace('&#39;', "'"))
    paragraphs, buf = [], []
    for raw_line in s.split('\n'):
        ln = raw_line.strip()
        if ln == '':
            if buf:
                paragraphs.append(' '.join(buf).strip())
                buf = []
        else:
            buf.append(ln)
    if buf:
        paragraphs.append(' '.join(buf).strip())
    # 숨김 마커/빈 문단 제거
    paragraphs = [p for p in paragraphs if p and p != '오늘의 흐름']
    return '\n\n'.join(paragraphs)


def _extract_fortune_message(html_str):
    """story_html에서 "💭 오늘의 핵심 메시지" 박스(z-today/c-today)의 본문 한 줄만 뽑는다."""
    if not html_str:
        return ""
    m = _re.search(r'<div class="[zc]-today">(.*?)</div>', str(html_str), _re.DOTALL)
    if not m:
        return ""
    p_m = _re.search(r'<p>(.*?)</p>', m.group(1), _re.DOTALL)
    return _plain(p_m.group(1)) if p_m else ""


def _extract_fortune_sections(html_str):
    """story_html의 각 "z-section ●●●"/"c-section ●●●" 박스(총운·애정운·금전운·업무운·
    운세흐름·궁합 등)를 {icon, title, text} 리스트로 뽑는다. 출생연도별 표(years)는
    팝업에 넣기엔 너무 길어서 제외한다. 이 박스들은 안에 다른 div가 중첩되지 않는다는
    전제로 정규식만으로 안전하게 자를 수 있다(story_html 자체를 건드리지 않으므로
    블로그에 실제로 올라가는 글에는 아무 영향이 없다)."""
    if not html_str:
        return []
    s = str(html_str)
    sections = []
    for m in _re.finditer(r'<div class="[zc]-section (\w+)">(.*?)</div>', s, _re.DOTALL):
        name, body = m.group(1), m.group(2)
        if name == 'years':
            continue
        h2_m = _re.search(r'<h2>(.*?)</h2>', body, _re.DOTALL)
        icon_m = _re.search(r'<span class="z-icon">(.*?)</span>', body)
        icon = icon_m.group(1) if icon_m else ""
        title = _plain(h2_m.group(1)) if h2_m else ""
        if icon and title.startswith(icon):
            title = title[len(icon):].strip()
        rest = _re.sub(r'<h2>.*?</h2>', '', body, count=1, flags=_re.DOTALL)
        text = _plain_paragraphs(rest)
        if title or text:
            sections.append({"icon": icon, "title": title, "text": text})
    return sections


def _extract_fortune_quote(html_str):
    """story_html의 "📖 오늘 이 흐름에 어울리는 말" 인용 박스(z-quote-block/c-quote-block)를
    {text, author, profession} 딕셔너리로 뽑는다. 없으면 None."""
    if not html_str:
        return None
    m = _re.search(r'<div class="[zc]-quote-block">(.*?)</div>', str(html_str), _re.DOTALL)
    if not m:
        return None
    block = m.group(1)
    q_m = _re.search(r'<p class="[zc]-quote-text">"(.*?)"</p>', block, _re.DOTALL)
    a_m = _re.search(r'<p class="[zc]-quote-author">—\s*(.*?)\s*\((.*?)\)</p>', block, _re.DOTALL)
    if not q_m:
        return None
    return {
        "text": _plain(q_m.group(1)),
        "author": _plain(a_m.group(1)) if a_m else "",
        "profession": _plain(a_m.group(2)) if a_m else "",
    }


def _extract_core_sentence(raw, max_len=90):
    """운세 원문에서 핵심 문장 한 개를 추출 (HTML 제거 후 첫 문단의 첫 문장)"""
    if not raw:
        return ""
    plain = _plain(raw)
    # 문장 단위 분리 (. ! ? 다음 공백 기준)
    sentences = _re.split(r'(?<=[.!?])\s+', plain)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 5]
    if not sentences:
        return _plain(raw, max_len)
    core = sentences[0]
    if len(core) > max_len:
        core = core[:max_len].rstrip() + '...'
    return core


def _omnibus_bridge(z_kr, z_core, c_kr, c_core, theme, idx,
                     z_contact_time='', z_contact_reason='',
                     c_peak_time='', c_peak_tip='', c_low_time='', c_low_tip='',
                     z_item='', z_color='', z_lucky_num='', z_compatible='',
                     c_best='', c_avoid='', best_time_label='', avoid_action='',
                     z_signal=''):
    """별자리×띠 한 쌍의 연결 문단 생성"""
    parts = []

    def _clean(text, subject):
        """주어 이중 반복 제거 + 구어체 후처리"""
        if not text:
            return text
        text = _to_formal(text)
        # "OO자리는 OO자리는" / "OO띠는 OO띠는" 패턴 제거
        import re as _re
        text = _re.sub(rf'{re.escape(subject)}[은는이가]\s*', '', text, count=1)
        return text.strip()

    # CSV에서 온 텍스트 격식체 보정
    z_contact_reason = _to_formal(z_contact_reason) if z_contact_reason else z_contact_reason
    c_peak_tip = _to_formal(c_peak_tip) if c_peak_tip else c_peak_tip
    c_low_tip  = _to_formal(c_low_tip)  if c_low_tip  else c_low_tip

    # 시작 — 별자리 핵심 운세
    if z_core:
        _z_core = z_core.lstrip()
        _z_core = re.sub(r'^오늘도?\s*', '', _z_core)
        if not _z_core:
            _z_core = z_core.lstrip()
        parts.append(f"{z_kr}는 오늘 {_z_core}")

    # 연결 — 띠 핵심 운세
    if c_core:
        _c_core = c_core.lstrip()
        _c_core = re.sub(r'^오늘도?\s*', '', _c_core)
        if not _c_core:
            _c_core = c_core.lstrip()
        parts.append(f"한편 {c_kr}에게는 {_c_core}")

    # 테마 기반 한 줄 정리 — 8가지 문장 패턴 순환
    if theme:
        _th_last = theme[-1]
        _th_code = ord(_th_last) - 0xAC00
        _th_josa = "이" if _th_code % 28 != 0 else "가"
        _theme_templates = [
            f"오늘은 '{theme}'{_th_josa} 두 사람을 이어주는 키워드입니다.",
            f"'{theme}'{_th_josa} 오늘 두 사람을 이어주는 열쇠가 됩니다.",
            f"오늘의 흐름은 '{theme}'라는 한 단어로 요약됩니다.",
            f"두 사람 사이에는 오늘 '{theme}'라는 공통의 흐름이 흐릅니다.",
            f"'{theme}', 오늘 이 조합을 설명하는 단어입니다.",
            f"오늘 하루를 관통하는 단어를 하나 고르자면 '{theme}'입니다.",
            f"이 조합에서는 '{theme}'라는 기운이 자연스럽게 흐릅니다.",
            f"굳이 한 단어로 줄이면, 오늘은 '{theme}'에 가깝습니다.",
        ]
        parts.append(_theme_templates[idx % len(_theme_templates)])

    # 추가 정보 — 주어 중복 방지 처리
    if idx % 2 == 0:
        if z_contact_reason:
            reason = _clean(z_contact_reason, z_kr)
            parts.append(f"{z_kr}는 오늘 {reason}")
        if c_peak_tip:
            tip = _clean(c_peak_tip, c_kr)
            parts.append(f"{c_kr}는 오늘 {tip}")
    else:
        if c_low_tip:
            tip = _clean(c_low_tip, c_kr)
            parts.append(f"{c_kr}는 오늘 {tip}")
        if z_compatible:
            parts.append(f"{z_kr}와 잘 맞는 별자리는 {z_compatible}입니다.")

    return " ".join(parts) if parts else f"{z_kr}와 {c_kr}, 오늘은 서로에게 좋은 자극이 되는 하루입니다."


# ── 오늘의 이야기 오프닝/클로징 문구 ──
_OMNIBUS_OPENINGS = [
    "오늘 하늘은 열두 개의 별자리와 열두 개의 띠에게 각자 다른 이야기를 건넵니다.",
    "별과 띠가 만나는 시간, 오늘 당신의 이야기는 어디서부터 시작될까요.",
    "오늘 밤, 별자리와 띠가 만들어내는 열두 개의 짧은 이야기를 들려드립니다.",
    "하루가 시작되기 전, 별과 띠가 먼저 오늘의 흐름을 살짝 알려줍니다.",
    "오늘은 어떤 별이 당신의 어깨를 두드릴까요. 열두 가지 이야기를 펼쳐봅니다.",
]

_OMNIBUS_CLOSINGS = [
    "오늘 하루도, 당신의 별과 띠가 함께합니다.",
    "내일은 또 다른 이야기가 펼쳐집니다. 오늘도 좋은 하루가 되시기 바랍니다.",
    "별과 띠가 전하는 이야기는 여기까지입니다. 편안한 하루를 보내시기 바랍니다.",
    "오늘의 이야기가 작은 힌트가 되었기를 바랍니다.",
    "당신의 오늘을, 별과 띠가 조용히 응원합니다.",
]

# ── 마무리 — 통찰 / 다리(연결) / 오늘의 행동 제안 (날짜별 순환) ──
_COMMON_ENDINGS = [
    {"insight": "오늘은 서두르기보다 차분히 흐름을 따라가는 것이 더 좋은 결과를 만듭니다.",
     "bridge":  "별자리든 띠든, 결국 오늘 하루를 채우는 것은 당신의 선택입니다.",
     "action":  "오늘 마음에 걸리는 일 한 가지를 먼저 정리해보시기 바랍니다"},
    {"insight": "작은 변화가 오늘 하루의 분위기를 크게 바꿀 수 있는 날입니다.",
     "bridge":  "운세는 방향을 알려줄 뿐, 걸음을 옮기는 것은 언제나 당신입니다.",
     "action":  "평소와 다른 길로 한 번 걸어보시기 바랍니다"},
    {"insight": "오늘은 누군가에게 먼저 다가가면 예상보다 좋은 반응이 돌아옵니다.",
     "bridge":  "사람과의 연결이 오늘 하루의 행운에 영향을 줄 수 있습니다.",
     "action":  "오늘 한동안 연락하지 못한 사람에게 안부를 전해보시기 바랍니다"},
    {"insight": "무리하지 않고 컨디션을 살피는 것이 오늘의 핵심입니다.",
     "bridge":  "몸과 마음의 신호에 귀를 기울이면 하루가 훨씬 편안해집니다.",
     "action":  "오늘은 평소보다 10분 더 쉬어가는 시간을 가져보시기 바랍니다"},
    {"insight": "오늘은 미뤄둔 일을 마무리하기에 좋은 흐름이 흐릅니다.",
     "bridge":  "작은 마무리 하나가 마음의 무게를 가볍게 해줍니다.",
     "action":  "오늘 미뤄둔 일 중 가장 작은 것부터 끝내보시기 바랍니다"},
    {"insight": "오늘은 돈과 관련된 결정을 내리기 전에 한 번 더 생각해보는 것이 좋습니다.",
     "bridge":  "신중함이 오늘 하루의 운을 지켜주는 방패가 됩니다.",
     "action":  "오늘 지출 계획을 한 번 점검해보시기 바랍니다"},
    {"insight": "오늘은 평소보다 직감이 또렷하게 작동하는 날입니다.",
     "bridge":  "머리로 따지기보다 마음이 먼저 말하는 답에 귀 기울여보시기 바랍니다.",
     "action":  "오늘 고민하던 일은 첫 느낌대로 결정해보시기 바랍니다"},
    {"insight": "정리되지 않은 공간이 마음까지 어수선하게 만들 수 있는 시기입니다.",
     "bridge":  "주변 환경을 정돈하면 생각도 함께 맑아집니다.",
     "action":  "책상 위 물건 몇 개만이라도 제자리에 두어보시기 바랍니다"},
    {"insight": "몸을 움직이는 것만으로도 막혔던 생각이 풀리는 흐름입니다.",
     "bridge":  "걷는 동안 떠오르는 생각이 오늘의 답이 될 수 있습니다.",
     "action":  "짧게라도 15분 정도 걸어보시기 바랍니다"},
    {"insight": "컨디션이 은근히 몸의 수분 상태에 좌우되는 날입니다.",
     "bridge":  "작은 습관 하나가 하루 전체의 컨디션을 바꿔놓습니다.",
     "action":  "평소보다 물을 한두 잔 더 마셔보시기 바랍니다"},
    {"insight": "가까운 사람에게 소홀했던 마음이 오늘따라 유독 걸리는 날입니다.",
     "bridge":  "짧은 통화 한 통이 생각보다 큰 안심을 전해줍니다.",
     "action":  "부모님이나 가족에게 짧게라도 전화 한 통 해보시기 바랍니다"},
    {"insight": "공간의 공기가 바뀌면 생각의 흐름도 함께 바뀌는 시기입니다.",
     "bridge":  "환기 한 번이 답답했던 기분을 씻어낼 수 있습니다.",
     "action":  "창문을 열고 잠깐 환기를 시켜보시기 바랍니다"},
    {"insight": "사소해 보이는 것에도 감사할 거리가 숨어 있는 하루입니다.",
     "bridge":  "기록으로 남긴 감사는 며칠 뒤에도 다시 힘이 되어줍니다.",
     "action":  "오늘 감사했던 일 한 가지를 적어보시기 바랍니다"},
    {"insight": "귀로 들어오는 것이 기분을 좌우하기 쉬운 시기입니다.",
     "bridge":  "익숙한 노래 한 곡이 하루의 리듬을 되찾아줄 수 있습니다.",
     "action":  "좋아하는 음악을 한 곡 틀어놓고 잠시 쉬어보시기 바랍니다"},
    {"insight": "화면을 오래 들여다볼수록 마음이 더 산만해지는 흐름입니다.",
     "bridge":  "잠들기 전 짧은 여백이 다음 날의 컨디션을 결정합니다.",
     "action":  "잠들기 30분 전에는 휴대폰을 내려놓아보시기 바랍니다"},
    {"insight": "익숙한 것에서 벗어나면 기분 전환이 되는 시기입니다.",
     "bridge":  "작은 낯섦 하나가 하루에 신선한 자극을 더해줍니다.",
     "action":  "평소 안 먹어본 음식을 하나 시도해보시기 바랍니다"},
    {"insight": "지난 기억이 지금의 마음에 위로가 되어줄 수 있는 시기입니다.",
     "bridge":  "오래된 사진 한 장이 잊고 있던 감정을 다시 꺼내줍니다.",
     "action":  "오래된 사진첩에서 사진 한 장을 꺼내 보시기 바랍니다"},
]

# ── 별자리 × 띠 12쌍 매칭 (날짜에 따라 매일 다른 조합) ──
_OMNIBUS_THEMES = [
    "시작", "균형", "소통", "마음", "도전", "안정",
    "성장", "직관", "관계", "휴식", "결실", "전환",
]

def _build_connect_map(kst_dt):
    """오늘 날짜를 시드로 별자리×띠 12쌍을 순환 매칭"""
    z_names = [z['kr'] for z in ZODIACS]
    c_names = [c['kr'] for c in CHINESE]
    shift = kst_dt.timetuple().tm_yday % len(c_names)  # 1년 주기로 매칭 순환
    pairs = []
    for i, z_kr in enumerate(z_names):
        c_kr = c_names[(i + shift) % len(c_names)]
        theme = _OMNIBUS_THEMES[i % len(_OMNIBUS_THEMES)]
        pairs.append((z_kr, c_kr, theme, i))
    return pairs


def _season_backdrop(dt):
    """월에 따른 계절 배경 텍스트 반환"""
    m = dt.month
    if m in (3, 4, 5):
        return "봄밤의 이야기"
    elif m in (6, 7, 8):
        return "여름밤의 이야기"
    elif m in (9, 10, 11):
        return "가을밤의 이야기"
    else:
        return "겨울밤의 이야기"

def get_next_month_str():
    """
    마지막주 월요일 or FORCE_MONTHLY → 다음달 운세 (미리 발행, 월 1회만)
    그 외 → 이번달 (정상 흐름에서는 이 분기로 호출되지 않음)
    """
    import calendar as _c
    from datetime import date as _date
    t = now_kst()
    _last = _c.monthrange(t.year, t.month)[1]
    _last_mon = max(d for d in range(1, _last+1)
                    if _date(t.year, t.month, d).weekday() == 0)
    force = os.environ.get("FORCE_MONTHLY","false").lower() == "true"
    # 마지막주 월요일 or 강제 → 다음달 (유일한 발행 트리거)
    # 2026-11-02: 발행일을 '마지막 월요일' → '마지막 월요일 전날(일요일)'로 변경.
    #  (이달 마지막 월요일 직전 일요일, 다음 주가 오기 전에 다음달 운세를 올린다)
    if t.day in (_last_mon - 1, _last_mon) or force:
        nm = t.month % 12 + 1
        ny = t.year + (1 if t.month == 12 else 0)
        return f"{ny}년 {nm:02d}월"
    return t.strftime("%Y년 %m월")

# ─────────────────────────────────────────
# 공통 CSS
# ─────────────────────────────────────────

# ── 별자리·띠별 명언 카테고리 매핑 ──
_ZODIAC_QUOTE_CAT = {
    "양자리":     "도전",   # 추진력·시작
    "황소자리":   "인내",   # 꾸준함·안정
    "쌍둥이자리": "성장",   # 호기심·변화
    "게자리":     "관계",   # 공감·가족
    "사자자리":   "도전",   # 리더십·카리스마
    "처녀자리":   "성장",   # 분석·완성
    "천칭자리":   "관계",   # 균형·조화
    "전갈자리":   "인생",   # 통찰·깊이
    "사수자리":   "도전",   # 모험·자유
    "염소자리":   "인내",   # 목표·성실
    "물병자리":   "성장",   # 혁신·독창성
    "물고기자리": "인생",   # 감수성·직관
}

_CHINESE_QUOTE_CAT = {
    "쥐띠":    "성장",   # 적응력·창의성
    "소띠":    "인내",   # 꾸준함·신뢰
    "호랑이띠":"도전",   # 용기·추진력
    "토끼띠":  "관계",   # 세심함·조화
    "용띠":    "도전",   # 열정·카리스마
    "뱀띠":    "인생",   # 직관·통찰
    "말띠":    "도전",   # 자유·열정
    "양띠":    "관계",   # 온화함·공감
    "원숭이띠":"성장",   # 지능·유머
    "닭띠":    "인내",   # 성실·책임
    "개띠":    "관계",   # 충성·신뢰
    "돼지띠":  "인생",   # 낙천·인정
}

def pick_quote_for(name, kst_day):
    """별자리 또는 띠 이름으로 오늘 날짜 시드 기반 명언 1개 선택"""
    cat = _ZODIAC_QUOTE_CAT.get(name) or _CHINESE_QUOTE_CAT.get(name, "인생")
    pool = fortune_quotes[fortune_quotes["category"] == cat]
    if pool.empty:
        pool = fortune_quotes
    idx = kst_day % len(pool)
    row = pool.iloc[idx]
    return {
        "quote":      str(row["quote_ko"]),
        "author":     str(row["author_ko"]),
        "profession": str(row["profession"]),
        "apply":      str(row["apply"]),
        "meaning":    str(row["meaning"]),
    }

def _quote_bridge_html(q, color="#7c3aed", light="#faf5ff"):
    """명언 브릿지 HTML — 엔딩 박스 바로 위 삽입용"""
    return f'''
<div style="margin:0 0 1.6rem;padding:18px 20px;
            background:{light};border-radius:14px;
            border-left:4px solid {color}">
  <div style="font-size:11px;font-weight:700;color:{color};
              letter-spacing:0.08em;margin-bottom:10px">
    오늘 이 흐름에 어울리는 말
  </div>
  <p style="font-size:15px;line-height:2.0;color:#1f2937;
            font-weight:500;margin:0 0 8px;word-break:keep-all;">
    "{q["quote"]}"
  </p>
  <p style="font-size:12px;color:#6b7280;margin:0 0 12px">
    — {q["author"]} ({q["profession"]})
  </p>
  <p style="font-size:13px;line-height:1.9;color:#374151;
            margin:0;word-break:keep-all">
    {q["apply"]}
  </p>
</div>'''


# ── 별자리주간·띠별월간 속담 카테고리 매핑 ──
_ZODIAC_WEEKLY_PROVERB_CAT = {
    "양자리":     "도전",   # 추진력·시작
    "황소자리":   "인내",   # 꾸준함
    "쌍둥이자리": "지혜",   # 정보·소통
    "게자리":     "관계",   # 공감·가족
    "사자자리":   "도전",   # 리더십
    "처녀자리":   "지혜",   # 분석·완성
    "천칭자리":   "관계",   # 균형·조화
    "전갈자리":   "지혜",   # 통찰
    "사수자리":   "도전",   # 모험
    "염소자리":   "인내",   # 목표·성실
    "물병자리":   "지혜",   # 혁신
    "물고기자리": "관계",   # 공감·직관
}

_CHINESE_MONTHLY_PROVERB_CAT = {
    "쥐띠":    "지혜",   # 정보·적응
    "소띠":    "인내",   # 꾸준함
    "호랑이띠":"도전",   # 용기
    "토끼띠":  "관계",   # 세심함
    "용띠":    "도전",   # 열정
    "뱀띠":    "지혜",   # 통찰
    "말띠":    "도전",   # 자유·열정
    "양띠":    "관계",   # 온화함
    "원숭이띠":"지혜",   # 재치
    "닭띠":    "인내",   # 성실
    "개띠":    "관계",   # 충성·신뢰
    "돼지띠":  "금전",   # 낙천·베풀기
}

def pick_proverb_for(name, kst_day, mode='weekly'):
    """별자리(주간) 또는 띠(월간) 이름으로 속담 1개 선택 — 부정적 속담 제외"""
    if mode == 'weekly':
        cat = _ZODIAC_WEEKLY_PROVERB_CAT.get(name, "지혜")
    else:
        cat = _CHINESE_MONTHLY_PROVERB_CAT.get(name, "지혜")
    pool = proverbs[proverbs["category"] == cat]
    if pool.empty:
        pool = proverbs

    # 부정적·갈등성 속담 제외 (번호 기준)
    _NEGATIVE_PROVERB_NOS = {
        10, 12, 32, 35, 36, 37, 90, 94, 95, 109,
        116, 124, 129, 130, 138, 140, 141, 156, 158,
        165, 169, 172, 175, 176, 183, 199
    }
    filtered = pool[~pool["번호"].isin(_NEGATIVE_PROVERB_NOS)]
    if filtered.empty:
        filtered = pool  # 필터 후 비면 원본 사용

    idx = (kst_day + hash(name)) % len(filtered)
    row = filtered.iloc[idx % len(filtered)]
    return {
        "proverb": str(row["속담"]),
        "meaning": str(row["풀이"]),
    }

def _proverb_bridge_html(p, color="#7c3aed", light="#faf5ff"):
    """속담 브릿지 HTML — 엔딩 박스 바로 위 삽입용"""
    return f'''
<div style="margin:0 0 1.6rem;padding:18px 20px;
            background:{light};border-radius:14px;
            border-left:4px solid {color}">
  <div style="font-size:11px;font-weight:700;color:{color};
              letter-spacing:0.08em;margin-bottom:10px">
    이 흐름에 어울리는 속담
  </div>
  <p style="font-size:17px;line-height:1.9;color:#1f2937;
            font-weight:500;margin:0 0 8px;word-break:keep-all">
    "{p["proverb"]}"
  </p>
  <p style="font-size:13px;line-height:1.9;color:#374151;
            margin:0;word-break:keep-all">
    {p["meaning"]}
  </p>
</div>'''


# ── B. 심리적 통찰 한 문장 — 포스트 종류별 풀 분리 ──
# 일일 운세용 (오늘 표현 OK)
_INSIGHT_BRIDGE = [
    "오늘 같은 흐름에서는 직관적인 판단보다 논리적인 분석이 도움이 됩니다.",
    "오늘처럼 마음이 복잡할 때는 감정보다 사실을 먼저 점검하는 것이 좋습니다.",
    "이런 날은 빠른 결정보다 한 번 더 생각하는 여유가 도움이 됩니다.",
    "오늘 같은 기운에서는 익숙한 방식보다 새로운 시각이 필요할 수 있습니다.",
    "오늘은 혼자 판단하기보다 주변의 의견을 들어보는 것이 좋은 선택이 됩니다.",
    "이런 흐름에서는 감정을 따르기보다 차분히 우선순위를 정리하는 것이 효과적입니다.",
    "오늘 같은 날은 큰 결정을 미루고 작은 것부터 정리하는 것이 도움이 됩니다.",
]

# 주간/월간용 (이번 주/이 시기 표현 — "오늘" 없음)
_INSIGHT_BRIDGE_WEEKLY = [
    "이번 주 같은 흐름에서는 직관적인 판단보다 논리적인 분석이 도움이 됩니다.",
    "이번 주처럼 마음이 복잡할 때는 감정보다 사실을 먼저 점검하는 것이 좋습니다.",
    "이런 시기에는 빠른 결정보다 한 번 더 생각하는 여유가 도움이 됩니다.",
    "이번 주 같은 기운에서는 익숙한 방식보다 새로운 시각이 필요할 수 있습니다.",
    "이번 주에는 혼자 판단하기보다 주변의 의견을 들어보는 것이 좋은 선택이 됩니다.",
    "이런 흐름에서는 감정을 따르기보다 차분히 우선순위를 정리하는 것이 효과적입니다.",
    "이번 주에는 큰 결정을 미루고 작은 것부터 정리하는 것이 도움이 됩니다.",
]


# ── 서재 컨셉 도입 브릿지 — 명언/속담 직전 "사람 냄새" 문장 ──
_HUMAN_BRIDGE_ZODIAC = [
    "오늘 당신에게 찾아온 기운을 읽어내려 가다 보니, 고전의 한 구절이 깊은 잔상으로 남았습니다.",
    "오늘의 운세 흐름을 살피다가 문득 서재 서가에서 발견한 문장 하나가 마음을 머물게 했습니다.",
    "서랍 속에 깊이 넣어두었던 책 한 권을 꺼내어 읽다가, 오늘의 당신에게 꼭 전하고 싶은 문장을 발견했습니다.",
    "무수한 기록 속에서 오늘의 흐름과 가까운 문장을 하나 떠올려보면,",
    "오늘의 흐름을 따라가다 보니 오래된 책 한 줄이 유독 선명하게 눈에 들어왔습니다.",
    "오늘 이 운세를 정리하면서 불현듯 어느 철학자의 말이 떠올라 함께 나누고 싶어졌습니다.",
    "하루의 기운을 읽어가다 문득 손에 잡히는 책 한 권이 있었습니다. 그 안에서 당신에게 어울리는 문장을 찾았습니다.",
]

_HUMAN_BRIDGE_CHINESE = [
    "오늘 띠의 흐름을 살피다 보니, 오래전 읽었던 책 한 구절이 문득 손에 잡혀 왔습니다.",
    "오늘의 기운을 정리하면서 서재 한편에 꽂혀 있던 오래된 책이 눈에 들어왔습니다.",
    "오늘의 흐름과 가까운 문장을 하나 떠올려보면,",
    "오늘 이 띠의 에너지를 읽다가, 마음속에 오래 간직해 온 구절 하나가 떠올랐습니다.",
    "하루의 운세를 정리하고 나면 종종 어울리는 말이 생각납니다. 오늘도 그런 날이었습니다.",
    "책장을 넘기다 보니 오늘의 당신에게 조용히 건네고 싶은 문장 하나가 남았습니다.",
    "오늘 띠별 흐름을 따라가다, 마치 이 날을 위해 쓰인 듯한 구절 하나가 눈에 걸렸습니다.",
]

_HUMAN_BRIDGE_WEEKLY = [
    "한 주의 큰 흐름을 구조화하다 보니, 오래된 삶의 지혜가 담긴 옛 언어가 명확한 이정표를 제시해 주었습니다.",
    "이번 주를 정리하다 문득 오래된 속담 하나가 모든 것을 간결하게 설명해 주었습니다.",
    "한 주의 흐름을 살피다 보면 어느 순간 옛 말의 정확함에 놀랄 때가 있습니다. 이번 주가 그랬습니다.",
    "이번 주 별자리의 흐름을 읽어가다가, 도서관 서가 어딘가에서 꺼내온 듯한 오래된 문장이 떠올랐습니다.",
    "한 주를 앞두고 가장 어울리는 삶의 격언을 고르다 보니 이 속담이 가장 먼저 손에 잡혔습니다.",
    "이번 주의 방향을 잡아줄 오래된 지혜 한 줄을 서재에서 찾아보았습니다.",
    "일주일의 흐름을 정리하다 보면 결국 옛사람의 말이 가장 정확한 나침반이 되어 줍니다.",
]

_HUMAN_BRIDGE_MONTHLY = [
    "이번 달 당신의 변화를 도서관 색인처럼 체계적으로 정리해 나가던 중, 시대를 관통하는 삶의 격언이 문득 떠올랐습니다.",
    "장기적인 변화의 흐름 속에서 길을 잃지 않도록, 오래된 처세의 기록에서 지혜를 빌려와 보았습니다.",
    "한 달의 큰 흐름을 구조화하다 보니, 오래된 삶의 지혜가 담긴 옛 언어가 명확한 이정표를 제시해 주었습니다.",
    "이달의 흐름을 정리하면서 책장 한켠에서 먼지를 털며 꺼낸 속담 하나가 유독 마음에 남았습니다.",
    "한 달을 내다보다 보면 결국 오래된 말 한 줄이 가장 정확한 방향을 알려줄 때가 있습니다.",
    "이달의 에너지를 살피다 보니 어느 옛 어른의 말씀이 문득 선명하게 떠올랐습니다.",
    "월간 흐름을 구조화하던 중 시대를 가로질러 여전히 유효한 삶의 지혜 하나를 꺼내 왔습니다.",
]

def pick_human_bridge(seed_num, content_type="zodiac", category="인생"):
    """서재 컨셉 도입 브릿지 — 카테고리 매칭 CSV 기반
    content_type: zodiac / chinese / weekly / monthly
    category: 인생 / 성장 / 도전 / 인내 / 관계 (속담의 지혜·금전은 자동 변환)
    """
    # 속담 카테고리 → 브릿지 카테고리 변환
    _cat_map = {'지혜': '인생', '금전': '인생', '삶': '인생', '성공': '성장'}
    category = _cat_map.get(category, category)
    # 브릿지에 없는 카테고리면 '인생'으로
    if category not in ('인생', '성장', '도전', '인내', '관계'):
        category = '인생'

    if not library_bridge.empty and 'post_type' in library_bridge.columns:
        pool = library_bridge[
            (library_bridge['post_type'] == content_type) &
            (library_bridge['category'] == category)
        ]
        if pool.empty:
            pool = library_bridge[library_bridge['post_type'] == content_type]
        if not pool.empty:
            pool = pool.reset_index(drop=True)
            return str(pool.iloc[seed_num % len(pool)]['sentence'])
    # CSV 없으면 기존 풀 fallback
    if content_type == "zodiac":
        pool = _HUMAN_BRIDGE_ZODIAC
    elif content_type == "chinese":
        pool = _HUMAN_BRIDGE_CHINESE
    elif content_type == "weekly":
        pool = _HUMAN_BRIDGE_WEEKLY
    else:
        pool = _HUMAN_BRIDGE_MONTHLY
    return pool[seed_num % len(pool)]


# ── 배웅 인사 — 책방을 나서는 독자에게 건네는 다정한 마지막 문장 ──
_FAREWELL_DAILY = [
    "오늘 이곳 서재에서 잠시 머무셨던 시간이 당신의 하루에 작은 나침반이 되었기를 바랍니다. 당신의 발걸음이 닿는 곳마다 평온함이 함께하기를 조용히 응원하겠습니다.",
    "무수한 기록들 속에서 오늘의 문장을 고르고 당신에게 건넬 수 있어 감사한 시간이었습니다. 문을 열고 나서는 당신의 오늘 하루가 조금 더 다정하고 따뜻하기를 진심으로 바랍니다.",
    "마음이 복잡하거나 잠시 삶의 결을 가다듬고 싶을 때, 이곳의 서가는 언제나 같은 자리에서 조용히 불을 밝히고 있겠습니다. 오늘 하루도 당신만의 속도로 묵묵히 빛나시기 바랍니다.",
    "오늘 서가에서 나누었던 짧은 지혜의 조각들이 당신이 걷는 길에 작은 온기가 되어주기를 바랍니다. 당신이 마주할 매 순간의 선택을 신뢰하며, 오늘도 당신의 걸음을 조용히 응원합니다.",
    "오늘 이 한 편의 운세를 함께 읽어내려 가주셔서 감사합니다. 당신이 오늘 하루를 온전히 당신답게 보내시기를 조용히 바라겠습니다.",
    "서가의 문은 언제나 열려 있습니다. 오늘의 흐름이 당신에게 작은 힘이 되었기를 바라며, 조심히 돌아가시기 바랍니다.",
    "짧은 시간이었지만 오늘의 흐름을 함께 살펴볼 수 있어 감사했습니다. 당신의 하루 마지막이 처음보다 조금 더 가볍기를 바랍니다.",
]

_FAREWELL_WEEKLY = [
    "이번 한 주를 함께 내다볼 수 있어 감사한 시간이었습니다. 이곳의 서가는 다음 주에도 같은 자리에서 조용히 당신을 기다리고 있겠습니다.",
    "한 주의 흐름을 함께 살펴보았습니다. 이 작은 지혜의 조각들이 당신의 이번 주 발걸음에 작은 빛이 되어주기를 바랍니다.",
    "이번 주도 당신만의 속도로 나아가시기 바랍니다. 길이 흔들릴 때 이곳 서가의 문은 언제나 열려 있겠습니다.",
    "한 주의 방향을 함께 정리해 드릴 수 있어 감사했습니다. 당신의 이번 주가 오늘 이 글보다 훨씬 더 풍요롭기를 진심으로 바랍니다.",
    "이번 주를 담담하게 걸어가시기 바랍니다. 무수한 기록들 중에서 이 글이 당신의 한 주에 작은 나침반이 되었기를 바라며 배웅합니다.",
]

_FAREWELL_MONTHLY = [
    "이달의 큰 흐름을 함께 살펴볼 수 있어 감사했습니다. 이곳의 서가는 다음 달에도 같은 자리에서 조용히 불을 밝히고 있겠습니다.",
    "한 달의 흐름을 도서관 색인처럼 정리해 드릴 수 있어 감사한 시간이었습니다. 이달의 당신이 스스로를 충분히 신뢰하며 나아가시기를 바랍니다.",
    "이달의 지혜 조각들이 당신의 매일매일에 작은 온기가 되어주기를 바랍니다. 한 달을 당신만의 속도로 묵묵히 빛나시기 바랍니다.",
    "이달의 방향을 함께 짚어볼 수 있어 감사했습니다. 서가는 언제나 같은 자리에서 당신을 기다리고 있겠습니다. 조심히 돌아가시기 바랍니다.",
    "이달의 흐름을 함께 살펴보았습니다. 당신이 마주할 이달의 매 순간을 신뢰하며, 조용히 배웅을 전합니다.",
]

# 오늘의 명언 — 카테고리별 되새김 질문 (2026-10-21)
_QUOTE_QUESTIONS = {
    "인생": [
        "오늘 하루 중 가장 오래 기억하고 싶은 순간은 무엇이 될까요?",
        "지금 내 삶에서 가장 감사한 것 하나를 꼽는다면 무엇인가요?",
        "누구의 기대가 아니라 내 마음이 원하는 것은 무엇인가요?",
        "최근 한 달 사이, 나를 가장 편안하게 해 준 순간은 언제였나요?",
        "내가 지키고 싶은 삶의 기준을 한 문장으로 적는다면 무엇인가요?",
        "오늘 하루를 마치며 스스로에게 해 주고 싶은 말은 무엇인가요?",
    ],
    "성장": [
        "어제의 나보다 오늘 조금 나아진 점은 무엇인가요?",
        "요즘 새로 배우고 싶은 것이 있다면 무엇인가요?",
        "최근에 겪은 실수에서 얻은 것은 무엇인가요?",
        "지금 미루고 있는 일 중 5분만 시작할 수 있는 것은 무엇인가요?",
        "나에게 가장 큰 영향을 준 사람이나 책은 무엇인가요?",
        "1년 뒤의 내가 오늘의 나에게 고마워할 만한 선택은 무엇일까요?",
    ],
    "도전": [
        "지금 두려워서 망설이는 일이 있다면 가장 작은 첫 단계는 무엇인가요?",
        "실패해도 괜찮다면 해 보고 싶은 일은 무엇인가요?",
        "오늘 한 가지 용기를 낸다면 어떤 일이 될까요?",
        "결과가 아니라 과정을 기준으로 보면 지금 나는 잘하고 있나요?",
        "이미 해냈지만 스스로 인정해 주지 못한 일은 무엇인가요?",
        "내가 시작을 미루는 진짜 이유는 무엇인가요?",
    ],
    "인내": [
        "지금 견디고 있는 일 속에서 조금씩 쌓이고 있는 것은 무엇인가요?",
        "오늘 하루 잠시 쉬어도 괜찮다면 어떻게 쉬고 싶나요?",
        "과거에 힘들었지만 지나온 일을 떠올리면 어떤 생각이 드나요?",
        "지금 내가 놓아도 되는 걱정은 무엇인가요?",
        "나를 지치게 하는 것과 나를 지탱해 주는 것은 각각 무엇인가요?",
        "버티는 나에게 오늘 건네고 싶은 말은 무엇인가요?",
    ],
    "관계": [
        "오늘 먼저 안부를 전하고 싶은 사람이 있나요?",
        "최근에 누군가에게 고마웠던 순간은 언제였나요?",
        "내가 관계에서 지키고 싶은 선은 무엇인가요?",
        "말하지 못해 마음에 남은 이야기가 있다면 무엇인가요?",
        "나는 어떤 사람에게 편안한 사람으로 남고 싶나요?",
        "오늘 누군가의 이야기를 끝까지 들어 준다면 어떤 변화가 있을까요?",
    ],
}

# 오늘의 명언 전용 배웅 — 서재·서가 표현 없음 (2026-10-21)
_FAREWELL_QUOTE = [
    "오늘의 한 줄이 당신의 하루에 작은 나침반이 되었기를 바랍니다. 당신의 발걸음이 닿는 곳마다 평온함이 함께하기를 조용히 응원하겠습니다.",
    "오늘의 문장을 함께 읽어 주셔서 감사합니다. 문을 열고 나서는 당신의 하루가 조금 더 다정하고 따뜻하기를 진심으로 바랍니다.",
    "마음이 복잡하거나 삶의 결을 가다듬고 싶을 때 언제든 다시 들러 주시기 바랍니다. 오늘 하루도 당신만의 속도로 묵묵히 빛나시기 바랍니다.",
    "짧은 문장 하나가 하루를 바꾸기도 합니다. 오늘 읽은 한 줄이 걷는 길에 작은 온기가 되어 주기를 바랍니다.",
    "오늘의 이야기를 끝까지 읽어 주셔서 감사합니다. 당신이 오늘 하루를 온전히 당신답게 보내시기를 조용히 바라겠습니다.",
    "오늘의 한 줄이 마음 한편에 남아 필요한 순간 떠오르기를 바랍니다. 조심히, 그리고 천천히 걸어가시기 바랍니다.",
    "짧은 시간이었지만 함께 읽어 주셔서 감사했습니다. 당신의 하루 끝이 처음보다 조금 더 가벼워지기를 바랍니다.",
]

def pick_farewell_bridge(seed_num, mode='daily'):
    """책방을 나서는 독자에게 건네는 다정한 배웅 인사 — CSV 기반
    mode: daily / weekly / monthly
    """
    _bad = re.compile(r"서가|서재|도서관|책방")      # 2026-10-21: 서재 컨셉 제거 — 해당 표현이 든 문장은 쓰지 않음
    if not farewell_bridge.empty and 'mode' in farewell_bridge.columns:
        pool = farewell_bridge[farewell_bridge['mode'] == mode]
        if pool.empty:
            pool = farewell_bridge[farewell_bridge['mode'] == 'daily']
        if not pool.empty:
            pool = pool[~pool['sentence'].astype(str).str.contains(_bad)]
        if not pool.empty:
            pool = pool.reset_index(drop=True)
            return str(pool.iloc[seed_num % len(pool)]['sentence'])
    # CSV 없으면 기존 풀 fallback
    if mode == 'weekly':
        pool = _FAREWELL_WEEKLY
    elif mode == 'monthly':
        pool = _FAREWELL_MONTHLY
    else:
        pool = _FAREWELL_DAILY
    pool = [x for x in pool if not _bad.search(x)] or _FAREWELL_QUOTE
    return pool[seed_num % len(pool)]

def pick_insight_bridge(day_seed, mode='daily'):
    """심리적 통찰 한 문장 — 자체 풀 + fortune_sentences_4000.csv 결합
    mode='daily'  → '오늘' 표현 (별자리운세·띠운세)
    mode='weekly' → '이번 주' 표현 (별자리주간·띠별월간)
    """
    base_pool = _INSIGHT_BRIDGE_WEEKLY if mode == 'weekly' else _INSIGHT_BRIDGE
    pool = list(base_pool)
    # fortune_4000에서 추가 — 주간은 "오늘" 포함 문장 제외
    if not fortune_4000.empty and 'sentence' in fortune_4000.columns:
        extra_all = fortune_4000['sentence'].dropna().tolist()
        if mode == 'weekly':
            extra_all = [s for s in extra_all if '오늘' not in s]
        if extra_all:
            pool.append(extra_all[day_seed % len(extra_all)])
    return pool[day_seed % len(pool)]

def comment_prompt(post_type='general'):
    """포스트 타입별 댓글 유도 — 산문 한 줄 (박스 없음)"""
    _sentences = {
        'zodiac':   "오늘 이 흐름이 어떠셨는지, 댓글로 조용히 남겨주시면 내일도 함께 살펴보겠습니다.",
        'chinese':  "오늘 하루 이 흐름이 어떠셨는지, 댓글로 남겨주시면 함께 살펴보겠습니다.",
        'weekly':   "이번 주 흐름이 어떠셨는지, 댓글로 조용히 남겨주시면 다음 주도 함께 살펴보겠습니다.",
        'monthly':  "이달의 흐름이 어떠셨는지, 댓글로 남겨주시면 다음 달도 함께 살펴보겠습니다.",
        'quote':    "오늘 이 문장이 마음에 닿으셨다면, 댓글로 조용히 알려주시면 감사하겠습니다.",
        'omnibus':  "오늘 별과 띠의 조합이 어떻게 느껴지셨는지, 댓글로 남겨주시면 내일도 함께 살펴보겠습니다.",
        'omnibus_weekly': "이번 주 별과 띠의 조합이 어떻게 느껴지셨는지, 댓글로 남겨주시면 다음 주에도 함께 살펴보겠습니다.",
        'zodiac_combined':  "오늘 열두 별자리 이야기가 어떠셨는지, 댓글로 남겨주시면 내일도 함께 살펴보겠습니다.",
        'chinese_combined': "오늘 열두 띠 이야기가 어떠셨는지, 댓글로 남겨주시면 내일도 함께 살펴보겠습니다.",
    }
    sentence = _sentences.get(post_type, _sentences['zodiac'])
    return f'<p style="font-size:13px;color:#9ca3af;margin:1.2rem 0 0;word-break:keep-all">{sentence}</p>'

def style():
    return """<script src="https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js"></script>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Noto Sans KR',sans-serif;background:#f8f9ff;color:#333;padding:16px}
.wrap{max-width:720px;margin:auto}
.hero{background:linear-gradient(135deg,#667eea,#764ba2);color:#fff;border-radius:18px;padding:36px 24px;text-align:center;margin-bottom:22px}
.hero h2{font-size:26px;margin-bottom:8px}
.hero p{opacity:.85;font-size:15px}
.card{background:#fff;border-radius:14px;padding:22px;margin-bottom:16px;box-shadow:0 2px 12px rgba(0,0,0,.07)}
.card p{font-size:15px;line-height:1.85;color:#444}
.badge{display:inline-block;background:#f0eaff;color:#6c3483;padding:3px 10px;border-radius:20px;font-size:12px;margin-bottom:10px}
.lucky{display:flex;gap:12px;flex-wrap:wrap;margin-top:14px}
.lucky-box{flex:1;min-width:120px;background:#f8f0ff;border-radius:10px;padding:14px;text-align:center}
.lucky-box .lbl{font-size:12px;color:#888;margin-bottom:4px}
.lucky-box .val{font-size:20px;font-weight:700;color:#6c3483}
.meta{color:#aaa;font-size:12px;text-align:center;padding:20px 0}
.tag-cloud{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.tag{background:#eef2ff;color:#5c6bc0;padding:4px 10px;border-radius:20px;font-size:11px}
.week-day{background:#fff9e6;border-left:4px solid #f7b731;padding:12px 16px;border-radius:8px;margin-bottom:10px;font-size:14px;line-height:1.7}
.game-link{background:linear-gradient(135deg,#4f46e5,#7c3aed);border-radius:14px;padding:20px;text-align:center;margin-top:20px}
.game-link p{font-size:13px;color:rgba(255,255,255,.8);margin-bottom:10px}
.game-link a{display:inline-block;background:#fff;color:#4f46e5;padding:10px 28px;border-radius:10px;text-decoration:none;font-weight:700;font-size:14px}
.game-link a:hover{background:#f0eaff}
.fortune-card{background:linear-gradient(135deg,#667eea,#764ba2);border-radius:20px;padding:28px;color:#fff;margin-bottom:16px}
.fortune-card .fc-emoji{font-size:48px;text-align:center;margin-bottom:10px}
.fortune-card .fc-title{font-size:22px;font-weight:900;text-align:center;margin-bottom:4px}
.fortune-card .fc-sub{font-size:13px;opacity:.8;text-align:center;margin-bottom:6px}
.fortune-card .fc-stars{color:#fde68a;text-align:center;font-size:14px;margin-bottom:16px}
.fortune-card .fc-text{background:rgba(255,255,255,.15);border-radius:12px;padding:16px;font-size:14px;line-height:1.85;margin-bottom:14px}
.fortune-card .fc-lucky{display:flex;gap:10px}
.fortune-card .fc-lucky-box{flex:1;background:rgba(255,255,255,.2);border-radius:10px;padding:10px;text-align:center}
.fortune-card .fc-lucky-lbl{font-size:11px;opacity:.8;margin-bottom:4px}
.fortune-card .fc-lucky-val{font-size:18px;font-weight:900}
.fortune-card .fc-watermark{font-size:11px;opacity:.5;text-align:center;margin-top:12px}
.save-btn{display:block;width:100%;background:#7c3aed;color:#fff;border:none;padding:14px;border-radius:12px;font-size:15px;font-weight:700;cursor:pointer;margin-bottom:16px}
.save-btn:hover{background:#6d28d9}

.share-overlay{display:none;position:fixed;inset:0;background:rgba(0,0,0,.45);z-index:9000;align-items:flex-end}
.share-overlay.open{display:flex}
.share-sheet{background:#fff;border-radius:20px 20px 0 0;padding:20px 16px 32px;width:100%;max-width:480px;margin:0 auto;animation:slideUp .25s ease}
@keyframes slideUp{from{transform:translateY(100%)}to{transform:translateY(0)}}
.sheet-title{text-align:center;font-size:13px;color:#888;margin-bottom:18px;padding-bottom:14px;border-bottom:1px solid #f0f0f0}
.sheet-grid{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin-bottom:16px}
.sheet-item{display:flex;flex-direction:column;align-items:center;gap:6px;cursor:pointer;border:none;background:none;padding:0}
.sheet-icon{width:52px;height:52px;border-radius:16px;display:flex;align-items:center;justify-content:center}
.sheet-item span{font-size:11px;color:#444;font-weight:600}
.sheet-cancel{display:block;width:100%;background:#f3f4f6;border:none;border-radius:12px;padding:13px;font-size:15px;font-weight:700;color:#333;cursor:pointer;margin-top:4px}
.sheet-cancel:hover{background:#e5e7eb}

.fortune-lead{font-size:15px;line-height:1.7;color:#4b5563;margin:0 0 14px;font-weight:500;word-break:keep-all}
.z-traits{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 20px}
.z-trait{display:inline-flex;align-items:center;gap:4px;background:#f5f3ff;color:#5b21b6;border:1px solid #ddd6fe;border-radius:999px;padding:5px 12px;font-size:12.5px}
.z-trait b{color:#4c1d95}
.z-today{background:linear-gradient(135deg,#667eea,#764ba2);color:#fff;border-radius:20px;padding:22px 24px;margin:0 0 22px}
.z-today-label{display:inline-block;font-size:12px;font-weight:800;background:rgba(255,255,255,.22);padding:4px 12px;border-radius:999px;margin:0 0 10px}
.z-today p{font-size:15px;line-height:1.8;margin:0;word-break:keep-all}
.z-divider{display:flex;align-items:center;gap:8px;margin:6px 0 16px;color:#c4b5fd;font-size:10px}
.z-divider::before,.z-divider::after{content:"";flex:1;height:1px;background:#e9d5ff}
.z-section{border-radius:18px;padding:20px 22px;margin:0 0 14px;border:1px solid}
.z-section.love{background:#fff1f2;border-color:#fecdd3}
.z-section.money{background:#fefce8;border-color:#fde68a}
.z-section.work{background:#eff6ff;border-color:#bfdbfe}
.z-section.health{background:#f0fdf4;border-color:#bbf7d0}
.z-section h2{display:flex;align-items:center;gap:10px;font-size:16px;font-weight:800;margin:0 0 10px}
.z-section.love h2{color:#9f1239}
.z-section.money h2{color:#78350f}
.z-section.work h2{color:#1e3a8a}
.z-section.health h2{color:#166534}
.z-icon{display:inline-flex;align-items:center;justify-content:center;width:30px;height:30px;border-radius:50%;font-size:15px;flex-shrink:0}
.z-section.love .z-icon{background:#fecdd3}
.z-section.money .z-icon{background:#fde68a}
.z-section.work .z-icon{background:#bfdbfe}
.z-section.health .z-icon{background:#bbf7d0}
.z-section p{font-size:14px;line-height:1.8;color:#374151;margin:0 0 8px;word-break:keep-all}
.z-section p:last-child{margin-bottom:0}
.z-bridge{font-size:12.5px;color:#9ca3af;font-weight:600;margin-bottom:6px}
.z-quote-block{background:#faf5ff;border-left:4px solid #a78bfa;border-radius:0 16px 16px 0;padding:20px 22px;margin:8px 0 20px}
.z-quote-label{font-size:12px;font-weight:800;color:#7c3aed;margin:0 0 10px}
.z-quote-text{font-size:15px;font-style:italic;font-weight:600;color:#4c1d95;line-height:1.7;margin:0 0 6px;word-break:keep-all}
.z-quote-author{font-size:12px;color:#9d8bc7;margin:0 0 14px}

.c-today{background:linear-gradient(135deg,#f59e0b,#92400e);color:#fff;border-radius:20px;padding:22px 24px;margin:0 0 22px}
.c-today-label{display:inline-block;font-size:12px;font-weight:800;background:rgba(255,255,255,.22);padding:4px 12px;border-radius:999px;margin:0 0 10px}
.c-today p{font-size:15px;line-height:1.8;margin:0;word-break:keep-all}
.c-divider{display:flex;align-items:center;gap:8px;margin:6px 0 16px;color:#fcd34d;font-size:10px}
.c-divider::before,.c-divider::after{content:"";flex:1;height:1px;background:#fde68a}
.c-section{border-radius:18px;padding:20px 22px;margin:0 0 14px;border:1px solid}
.c-section.flow{background:#fffbeb;border-color:#fde68a}
.c-section.compat{background:#ecfdf5;border-color:#a7f3d0}
.c-section.years{background:#eff6ff;border-color:#bfdbfe}
.c-section h2{display:flex;align-items:center;gap:10px;font-size:16px;font-weight:800;margin:0 0 10px}
.c-section.flow h2{color:#92400e}
.c-section.compat h2{color:#047857}
.c-section.years h2{color:#1e3a8a}
.c-section.flow .z-icon{background:#fde68a}
.c-section.compat .z-icon{background:#a7f3d0}
.c-section.years .z-icon{background:#bfdbfe}
.c-section p{font-size:14px;line-height:1.8;color:#374151;margin:0 0 8px;word-break:keep-all}
.c-section p:last-child{margin-bottom:0}
.c-quote-block{background:#fffbeb;border-left:4px solid #f59e0b;border-radius:0 16px 16px 0;padding:20px 22px;margin:8px 0 20px}
.c-quote-label{font-size:12px;font-weight:800;color:#92400e;margin:0 0 10px}
.c-quote-text{font-size:15px;font-style:italic;font-weight:600;color:#78350f;line-height:1.7;margin:0 0 6px;word-break:keep-all}
.c-quote-author{font-size:12px;color:#9a7b4f;margin:0 0 14px}

.m-today{background:linear-gradient(135deg,#7c3aed,#4c1d95);color:#fff;border-radius:20px;padding:22px 24px;margin:0 0 22px}
.m-today-label{display:inline-block;font-size:12px;font-weight:800;background:rgba(255,255,255,.22);padding:4px 12px;border-radius:999px;margin:0 0 10px}
.m-today p{font-size:15px;line-height:1.8;margin:0 0 10px;word-break:keep-all}
.m-today p:last-child{margin-bottom:0}
.m-divider{display:flex;align-items:center;gap:8px;margin:6px 0 16px;color:#d8b4fe;font-size:10px}
.m-divider::before,.m-divider::after{content:"";flex:1;height:1px;background:#e9d5ff}
.m-section{border-radius:18px;padding:20px 22px;margin:0 0 14px;border:1px solid}
.m-section.period{background:#f5f3ff;border-color:#ddd6fe}
.m-section.trait{background:#fdf4ff;border-color:#f5d0fe}
.m-section h2{display:flex;align-items:center;gap:10px;font-size:16px;font-weight:800;margin:0 0 10px}
.m-section.period h2{color:#5b21b6}
.m-section.trait h2{color:#86198f}
.m-section.period .z-icon{background:#ddd6fe}
.m-section.trait .z-icon{background:#f5d0fe}
.m-section p{font-size:14px;line-height:1.8;color:#374151;margin:0 0 8px;word-break:keep-all}
.m-section p:last-child{margin-bottom:0}
.m-quote-block{background:#fdf4ff;border-left:4px solid #a855f7;border-radius:0 16px 16px 0;padding:20px 22px;margin:8px 0 20px}
.m-quote-label{font-size:12px;font-weight:800;color:#86198f;margin:0 0 10px}
.m-quote-text{font-size:15px;font-style:italic;font-weight:600;color:#581c87;line-height:1.7;margin:0 0 6px;word-break:keep-all}
/* 모바일: 본문 한 줄을 약 30자(띄어쓰기 포함)로 제한해 자동 줄바꿈, 가로 넘침 방지 */
@media(max-width:768px){
.wrap p,.wrap li{max-width:30em!important;word-break:keep-all;overflow-wrap:anywhere}
.wrap td,.wrap th,.wrap h1,.wrap h2,.wrap h3,.wrap span{overflow-wrap:anywhere}
.wrap table{display:block;max-width:100%;overflow-x:auto}
.wrap img,.wrap svg,.wrap iframe{max-width:100%;height:auto}
}
</style>
<script>
function saveFortuneCard(cardId, filename) {
    var el = document.getElementById(cardId);
    if (!el) { alert('카드를 찾을 수 없습니다'); return; }
    var btn = document.getElementById('savebtn-' + cardId);
    if (btn) { btn.textContent = '⏳ 저장 중...'; btn.disabled = true; }

    var isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent);
    var isAndroid = /android/i.test(navigator.userAgent);

    html2canvas(el, {scale:2, backgroundColor:'#ffffff', useCORS:true, logging:false}).then(function(canvas) {

        // ── iOS Safari: Web Share API로 사진첩 저장 ──
        if (isIOS && navigator.share && navigator.canShare) {
            canvas.toBlob(function(blob) {
                var file = new File([blob], filename + '.png', {type:'image/png'});
                if (navigator.canShare({files:[file]})) {
                    navigator.share({files:[file], title:filename})
                    .then(function() {
                        if (btn) { btn.textContent = '📸 이미지 저장'; btn.disabled = false; }
                    })
                    .catch(function(e) {
                        if (e.name !== 'AbortError') { fallbackDownload(canvas, filename); }
                        if (btn) { btn.textContent = '📸 이미지 저장'; btn.disabled = false; }
                    });
                } else {
                    fallbackDownload(canvas, filename);
                    if (btn) { btn.textContent = '📸 이미지 저장'; btn.disabled = false; }
                }
            }, 'image/png');
            return;
        }

        // ── Android / PC: Blob URL로 직접 다운로드 ──
        canvas.toBlob(function(blob) {
            var url = URL.createObjectURL(blob);
            var a = document.createElement('a');
            a.href = url;
            a.download = filename + '.png';
            document.body.appendChild(a);
            a.click();
            setTimeout(function() {
                URL.revokeObjectURL(url);
                document.body.removeChild(a);
            }, 300);
            if (btn) { btn.textContent = '📸 이미지 저장'; btn.disabled = false; }
        }, 'image/png');

    }).catch(function() {
        alert('저장 실패. 스크린샷을 이용해주시기 바랍니다.');
        if (btn) { btn.textContent = '📸 이미지 저장'; btn.disabled = false; }
    });
}

function fallbackDownload(canvas, filename) {
    canvas.toBlob(function(blob) {
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = filename + '.png';
        document.body.appendChild(a);
        a.click();
        setTimeout(function() { URL.revokeObjectURL(url); document.body.removeChild(a); }, 300);
    }, 'image/png');
}
</script>"""

def share_buttons(card_id, filename):
    """이미지 저장 버튼 + 별과 띠가 만나는 시간 배너 링크
    - 공유하기(SNS 바텀시트) 제거
    - 이미지 저장 유지
    - 별과 띠가 만나는 시간 라벨 페이지 배너 추가
    """
    OMNIBUS_URL = (
        "https://todayhoroscopelaboratory.blogspot.com/search/label/"
        "%EB%B3%84%EA%B3%BC%EB%9D%A0%EA%B0%80%EB%A7%8C%EB%82%98%EB%8A%94%EC%8B%9C%EA%B0%84"
    )
    return f"""
<button id="savebtn-{card_id}" class="save-btn" onclick="saveFortuneCard('{card_id}', '{filename}')">📸 이미지 저장</button>
<a href="{OMNIBUS_URL}" target="_blank" rel="noopener"
   style="display:flex;align-items:center;gap:12px;text-decoration:none;
          margin-top:10px;padding:16px 18px;border-radius:14px;
          background:linear-gradient(135deg,#1e1b4b,#4c1d95)">
  <span style="font-size:26px;flex-shrink:0">🌙</span>
  <div style="flex:1;min-width:0">
    <div style="font-size:13px;font-weight:700;color:#e9d5ff;
                margin-bottom:3px;word-break:keep-all">별과띠가만나는시간</div>
    <div style="font-size:12px;color:#c4b5fd;line-height:1.6;word-break:keep-all">
      내 별자리와 띠가 오늘 어떻게 연결되는지 보러 가기 →
    </div>
  </div>
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none"
       stroke="#a78bfa" stroke-width="2.5" style="flex-shrink:0">
    <path d="M9 18l6-6-6-6"/>
  </svg>
</a>"""

def site_link():
    return ""

# ─────────────────────────────────────────
# 관련 콘텐츠 링크 — 카테고리별 URL (라벨 URL 인코딩 값, create_post.py가
# 실제로 붙이는 라벨명과 정확히 일치해야 함)
# ─────────────────────────────────────────
_LABEL_URL = {
    "별자리운세":        ("⭐ 오늘의 별자리운세",   "https://todayhoroscopelaboratory.blogspot.com/search/label/%EB%B3%84%EC%9E%90%EB%A6%AC%EC%9A%B4%EC%84%B8",        "#1e3a5f,#2563eb"),
    "띠운세":            ("🐉 오늘의 띠운세",       "https://todayhoroscopelaboratory.blogspot.com/search/label/%EB%9D%A0%EC%9A%B4%EC%84%B8",                        "#7c2d12,#ea580c"),
    "별자리주간":         ("📅 별자리 주간운세",     "https://todayhoroscopelaboratory.blogspot.com/search/label/%EB%B3%84%EC%9E%90%EB%A6%AC%EC%A3%BC%EA%B0%84",       "#1e3a5f,#2563eb"),
    "띠별월간":          ("🌙 띠별 월간운세",       "https://todayhoroscopelaboratory.blogspot.com/search/label/%EC%9B%94%EA%B0%84%EC%9A%B4%EC%84%B8",               "#7c2d12,#ea580c"),
    "별과띠가만나는시간": ("✨ 별과 띠가 만나는 시간", "https://todayhoroscopelaboratory.blogspot.com/search/label/%EB%B3%84%EA%B3%BC%EB%9D%A0%EA%B0%80%EB%A7%8C%EB%82%98%EB%8A%94%EC%8B%9C%EA%B0%84", "#4c1d95,#7c3aed"),
    "오늘의명언":         ("💬 오늘의 명언",         "https://todayhoroscopelaboratory.blogspot.com/search/label/%EC%98%A4%EB%8A%98%EC%9D%98%EB%AA%85%EC%96%B8",       "#374151,#6b7280"),
    "운세상식":          ("📚 운세 상식",           "https://todayhoroscopelaboratory.blogspot.com/search/label/%EC%9A%B4%EC%84%B8%EC%83%81%EC%8B%9D",               "#5b21b6,#8b5cf6"),
    "별자리통합운세":     ("🌌 오늘의 별자리 이야기", "https://todayhoroscopelaboratory.blogspot.com/search/label/%EB%B3%84%EC%9E%90%EB%A6%AC%ED%86%B5%ED%95%A9%EC%9A%B4%EC%84%B8", "#1e3a5f,#2563eb"),
    "띠통합운세":        ("🐾 오늘의 띠 이야기",     "https://todayhoroscopelaboratory.blogspot.com/search/label/%EB%9D%A0%ED%86%B5%ED%95%A9%EC%9A%B4%EC%84%B8",       "#7c2d12,#ea580c"),
}

# create_post.py가 매일/매주/매달 발행하는 포스팅 타입 — related_content_links()가
# 이 목록에서 "자기 자신 타입"만 뺀 나머지 전부를 보여준다(운세상식은 항상 별도로 추가됨)
# ── 2026-09-27: 개별 12개씩 나가던 별자리/띠 운세를 매일 1개로 통합한 "이야기"형
#    포스트(별자리통합운세/띠통합운세)를 추가 — 기존 개별 발행은 그대로 유지하면서
#    발행량을 늘리지 않는 대안 접근 경로로 신설.
# ── 2026-10-21: 발행을 멈춘 타입(별자리운세·띠운세 개별 일간, 별자리통합운세·띠통합운세)은
#    링크에서 뺐다. 지금 실제로 발행되는 글(별자리주간·띠별월간·별과띠 주간판·오늘의명언)만
#    남기고, 운세상식은 related_content_links()가 항상 끼워 넣는다.
#    (_LABEL_URL에는 예전 항목을 남겨 둠 — 다시 발행을 켜면 이 목록에만 추가하면 된다)
_ALL_TYPES = ["별자리주간", "띠별월간", "별과띠가만나는시간", "오늘의명언"]

def related_content_links(own_type):
    """관련 콘텐츠 링크 카드 — own_type(지금 발행 중인 포스트 자신의 카테고리) 하나만
    빼고 나머지 5개 타입 전부를 버튼으로 렌더링. 운세상식은 own_type과 무관하게 항상
    끼워 넣어 새 카테고리로의 유입 경로를 확보한다.
    (2026-08-20 이전에는 타입마다 2개씩만 골라 보여주는 방식이었으나, 자기 타입만 빼고
     전부 보여주는 방식으로 변경)"""
    keys = [k for k in _ALL_TYPES if k != own_type]
    if "운세상식" not in keys:
        keys.append("운세상식")
    buttons = "".join(
        f'<a href="{_LABEL_URL[k][1]}" style="display:inline-block;background:linear-gradient(135deg,{_LABEL_URL[k][2]});'
        f'color:#fff;padding:10px 18px;border-radius:20px;font-size:12px;font-weight:700;'
        f'text-decoration:none;margin:4px">{_LABEL_URL[k][0]}</a>'
        for k in keys if k in _LABEL_URL
    )
    return f'''
  <!-- 관련 콘텐츠 링크 -->
  <div class="card" style="text-align:center;padding:16px">
    {buttons}
  </div>'''

# ─────────────────────────────────────────
# HTML 빌더
# ─────────────────────────────────────────

# ═══════════════════════════════════════════════════════════════════
# 현실 위로형 스토리텔링 데이터 풀
# 구조: 공감 → 감정 흐름 → 위로 → 마지막 한 줄 (명언 연결)
# 원칙: 구어체, AI 티 제거, 현실 디테일, 반복 패턴 금지
# ═══════════════════════════════════════════════════════════════════

# ── 공감 파트: 요즘 세상 현실 디테일 (직장·관계·돈·피로·사회 불안) ──
_EMPATHY_POOL = {
    "인생": [
        "아침이 유독 무겁게 느껴지는 날이 있습니다. 뉴스를 켜면 불안하고, 끄면 또 다른 불안이 찾아옵니다. 열심히 살고 있는데도 점점 좁아지는 느낌이 드는 것은 혼자만의 경험이 아닙니다.",
        "이렇게 살아도 되는 건지 의문이 드는 날이 있습니다. 주변은 모두 앞으로 나아가는 것처럼 보이는데 자신만 제자리인 것 같은 그 감각이 하루에 한 번씩은 찾아옵니다.",
        "마음이 허전한데 그 이유를 명확히 말하기 어려운 날이 있습니다. 크게 잘못된 것도 없고, 그렇다고 좋은 것도 없는, 모든 것이 흐릿한 날입니다.",
        "누군가에게 '요즘 어때요?'라는 말을 들으면 '그냥 그렇습니다'라고 답하는 날이 늘었습니다. 설명하기도 애매하고, 그렇다고 괜찮은 것도 아닌 상태입니다.",
        "오늘 하루가 유난히 길게 느껴지는 날이 있습니다. 별다른 이유 없이 무겁고 지치는 날입니다. 그런 날이 있다는 것을 스스로 인정하는 것이 먼저입니다.",
    ],
    "성장": [
        "잘하고 싶은 마음은 있는데 몸이 따라주지 않는 날이 있습니다. 의지의 문제가 아니라, 너무 많은 것이 쌓인 것입니다. 자신에게 가장 엄격한 것이 자기 자신인 경우가 많습니다.",
        "수입은 그대로인데 지출은 늘어나고, 제대로 하고 있는 건지 확신이 서지 않는 날들이 쌓입니다. 그 무게가 어느 순간부터 일상이 되어버린 것이 더 무겁게 느껴집니다.",
        "괜찮은 척하는 것이 습관이 되면, 어느 순간부터 자신이 진짜 괜찮은 것인지 아닌지도 알 수 없게 됩니다. 그것이 가장 어려운 상태입니다.",
        "더 잘하고 싶은데 방법을 모르겠다는 막막함이 있습니다. 노력이 부족한 것이 아니라 방향을 못 찾고 있는 것일 수 있습니다.",
        "한 걸음 앞으로 나갔다고 생각했는데 다시 원점으로 돌아온 것 같은 느낌이 드는 날이 있습니다. 성장하는 중에는 이런 시기가 반드시 옵니다.",
    ],
    "도전": [
        "열심히 준비하고 참으며 기다렸는데 기대했던 것보다 결과가 나오지 않을 때, 그 실망감은 말로 표현하기 어렵습니다. 겉으로 내보이기도 어려운 감정입니다.",
        "아무리 해도 풀리지 않는 시기가 있습니다. 특별히 잘못한 것도 없는데 세상이 냉정하게 느껴지는 그런 시기입니다. 지금 그러한 시간을 지나고 있는 분들이 적지 않을 것입니다.",
        "시작하는 것이 두려운 날이 있습니다. 잘못되면 어쩌나 하는 생각이 발을 붙잡습니다. 그 두려움은 그만큼 이 일이 중요하다는 의미이기도 합니다.",
        "한 번 실패하고 나서 다시 시작하는 것이 처음 시작보다 훨씬 어렵다는 것을 알게 되는 때가 있습니다. 그럼에도 여기까지 온 것은 쉬운 일이 아닙니다.",
        "포기하지 않고 계속하는 것이 대단하다는 말이 오히려 더 지치게 느껴지는 날이 있습니다. 그냥 쉬고 싶은데 쉬는 것조차 불안한 상태입니다.",
    ],
    "인내": [
        "직장에서 힘들어도 귀가 후에는 쉬어야 하는데, 집에 돌아와서도 머릿속은 계속 업무를 떠올립니다. 언제부터 쉬는 시간조차 불안해진 것인지 모르겠습니다.",
        "직장에서 왜 이것까지 해야 하는지 의문이 드는 순간이 최근 들어 자주 생깁니다. 해야 한다는 것을 알면서도 그 마음이 자꾸 올라오는 것은 지쳐가고 있다는 신호입니다.",
        "기다리는 것이 가장 힘든 일이 될 때가 있습니다. 언제 끝날지 모르는 상황을 견디는 것은 아무도 알아주지 않는 일 중 하나입니다.",
        "참는 것이 미덕이라고 배웠는데, 어느 순간 그 참음이 자신을 갉아먹고 있다는 것을 느끼는 날이 있습니다. 그때가 가장 조용하게 힘든 순간입니다.",
        "속도를 늦추고 싶은데 주변의 시선이 그것을 허락하지 않는 것처럼 느껴집니다. 나의 페이스대로 가고 싶다는 마음이 드는 것은 당연한 일입니다.",
    ],
    "관계": [
        "연락해야 할 사람이 있는데 계속 미루게 되는 날들이 있습니다. 보고 싶기는 하지만 먼저 연락하기가 어색해진 것입니다. 그 거리감이 언제부터 생긴 것인지 모르겠습니다.",
        "가까운 사람과 사소한 것으로 어긋나는 날이 있습니다. 큰 문제가 아닌데도 왠지 마음이 무거워지는 그런 날입니다.",
        "혼자 있고 싶은데 외롭고, 함께 있으면 지치는 날이 있습니다. 그 사이 어딘가를 찾는 것이 지금 필요한 것일 수 있습니다.",
        "잘해주고 싶은데 잘 못하고 있는 것 같은 느낌이 드는 날이 있습니다. 마음과 행동이 따로 노는 것 같아 답답한 상태입니다.",
        "소중한 관계가 조금씩 멀어지는 것을 느끼지만 어떻게 해야 할지 모르는 순간이 있습니다. 먼저 손 내밀기가 왜 이렇게 어려운 것인지 모르겠습니다.",
    ],
}

_EMOTION_POOL = {
    "인생": [
        "잘못된 것이 아닙니다. 지금 이 시기가 험한 것입니다. 세상도, 상황도, 사람 사이도 모두 함께 어수선한 시기입니다.",
        "오늘 하루가 다 풀리지 않아도 됩니다. 어떤 날은 그냥 지나가는 것만으로 충분한 날이 있습니다. 모든 날이 의미 있어야 하는 것은 아닙니다.",
        "감정을 억누르고 살다 보면 어느 순간 이유도 알 수 없이 힘들어지는 날이 옵니다. 그것은 이상한 것이 아닙니다. 오래 참아온 것이 쌓인 것입니다.",
    ],
    "성장": [
        "지치는 것은 약해서가 아닙니다. 너무 오래 강했기 때문입니다. 그 차이를 스스로는 인정할 필요가 있습니다.",
        "무언가를 잘하고 싶은 마음이 있는 한 완전히 포기한 것이 아닙니다. 그 마음이 아직 남아 있다는 것을 기억하시기 바랍니다.",
        "타인과 비교하게 되는 마음도 이해할 수 있습니다. 그러나 타인의 삶은 좋은 순간만 보이고, 자신의 삶은 전체가 보입니다. 그 차이를 인식하는 것이 중요합니다.",
    ],
    "도전": [
        "그렇게 버티고 있다는 것 자체가 이미 대단한 일입니다. 무너지지 않는 것이 얼마나 힘든 일인지는 버텨본 사람이 압니다.",
        "잘 살고 싶은 마음이 있기 때문에 지치는 것입니다. 무관심한 사람은 지치지 않습니다. 지금 이 피로감은 열심히 살고 있다는 증거입니다.",
        "기대했다가 실망하는 것이 반복되면 어느 순간 기대 자체를 하지 않게 됩니다. 그것이 자기 보호이기도 하지만, 한편으로는 안타까운 일입니다.",
    ],
    "인내": [
        "힘든 것을 힘들다고 말하지 못하는 것이 더 힘든 경우가 있습니다. 이 정도면 괜찮아야 한다는 기준을 너무 높게 설정하고 있는 것은 아닌지 한 번쯤 돌아볼 필요가 있습니다.",
        "모든 것을 혼자 해결하려 하다 보니 부담이 너무 커진 것입니다. 내려놓는 것은 포기가 아닙니다. 숨을 고르는 것입니다.",
        "지금과 같은 세상에서 불안함을 느끼는 것은 당연한 일입니다. 불안을 느끼는 것은 잘못된 것이 아닙니다. 그 불안을 안고 하루를 살아내는 것이 진정한 용기입니다.",
    ],
    "관계": [
        "가까운 사람에게 서운함이 생겼을 때, 말하자니 상처를 줄 것 같고 참자니 쌓이는 그 사이에서 혼자 감당하고 있는 경우가 많습니다.",
        "관계에서 상처받은 뒤 스스로를 닫아두는 것은 자연스러운 반응입니다. 그 마음이 이상한 것이 아닙니다.",
        "타인의 말 한마디에 마음이 크게 흔들리는 날이 있습니다. 그만큼 관계를 소중히 여기기 때문입니다.",
    ],
}

_COMFORT_POOL = {
    "인생": [
        "오늘 여기까지 왔다는 것, 그것만으로도 이미 충분히 잘한 것입니다. 큰 성공이 아니어도 됩니다. 오늘 무너지지 않은 것, 그것이 진짜 대단한 일입니다.",
        "살다 보면 그냥 통과해야 하는 시기가 있습니다. 그 시기를 잘 지나가는 것 자체가 대단한 일입니다. 지금이 그러한 시간일 수 있습니다.",
        "오늘 괜찮지 않아도 됩니다. 모든 날이 잘 흘러가야 하는 것은 아닙니다. 오늘은 그냥 지나가는 것만으로 충분한 날입니다.",
    ],
    "성장": [
        "완벽하게 잘 살지 않아도 됩니다. 조금씩, 자신의 속도대로 가는 것이 오히려 더 멀리 가는 방법입니다. 서두르지 않아도 됩니다.",
        "지금 잘 보이지 않더라도 쌓이고 있는 것이 있습니다. 눈에 보이지 않는 것들이 나중에 가장 단단한 기반이 되는 경우가 많습니다. 지금 하고 있는 것들이 헛된 것이 아닙니다.",
        "스스로에게 조금 더 너그러워도 됩니다. 타인에게는 이해할 수 있는 것들을 자신에게는 너무 엄격하게 적용하고 있는 것은 아닌지 한 번 돌아보시기 바랍니다.",
    ],
    "도전": [
        "지금 버티고 있는 이 시간이 나중에 가장 단단한 토대가 되어줄 것입니다. 지금은 보이지 않더라도 쌓이고 있습니다.",
        "힘든 시간을 지나고 있다면, 그것이 끝이 아닙니다. 끝처럼 느껴지는 그 순간이 사실은 방향이 바뀌기 직전인 경우가 많습니다.",
        "오늘 아무것도 못 한 것 같더라도, 오늘을 버텨냈습니다. 그것이 오늘의 성과입니다.",
    ],
    "인내": [
        "지치면 쉬어도 됩니다. 쉬는 것은 포기가 아닙니다. 멈추는 것이 아니라, 다시 나아가기 위해 숨을 고르는 것입니다.",
        "지금 이 자리에서 계속 살아내고 있다는 것은 쉬운 일이 아닙니다. 누군가 알아주지 않더라도, 그 무게를 아는 사람이 있습니다.",
        "오늘 하루 힘들었다면 충분히 힘들었다고 인정하시기 바랍니다. 스스로에게만큼은 솔직해도 됩니다. 그 정도면 충분히 열심히 살아낸 것입니다.",
    ],
    "관계": [
        "가까운 사람과의 거리감이 생겼다고 해서 그 관계가 끝난 것은 아닙니다. 때로는 서로 숨을 고르는 시간이 필요할 때도 있습니다.",
        "먼저 다가가는 것이 두렵다면, 작은 것부터 시작해도 됩니다. 오늘 보낸 짧은 연락 하나가 관계를 다시 이어주는 출발점이 될 수 있습니다.",
        "관계에서 상처를 받는다는 것은 그만큼 진심을 다했다는 의미입니다. 그 마음은 잃지 않아도 됩니다.",
    ],
}

# ── SEO 제목 키워드 패턴 ──
_QUOTE_TITLE_PATTERNS = [
    "{today} 오늘의 명언 — 지금 이 순간 필요한 한 마디",
    "{today} 오늘의 위로 명언 | 힘든 하루를 살아낸 분들에게",
    "오늘의 명언 {today} — 지치고 힘들 때 읽으면 좋은 글",
    "{today} 오늘 하루를 살아가는 분들을 위한 명언",
    "오늘의 명언 | {today} 마음에 새길 한 줄",
    "{today} 오늘의 명언 — 무기력한 날에 읽어보시기 바랍니다",
    "지금 지쳐 있는 분들에게 | {today} 오늘의 위로 명언",
    "{today} 오늘의 명언 · 현실 위로형 스토리텔링",
]

# ─────────────────────────────────────────
# 오늘의명언 문장 풀 확장 (2026-11-23) — 주 1회 발행이라 풀이 작으면 몇 달 만에 같은 문장이 반복되어
# '반복 콘텐츠'로 보일 수 있다. 공감 5→8, 감정 3→8, 위로 3→8 (카테고리당). 기존 문장은 그대로 두고 뒤에 이어 붙인다.
# ─────────────────────────────────────────
_EXTRA_EMPATHY = {
    "인생": [
        "달력을 넘기다가 올해도 벌써 이만큼 지났다는 사실에 잠시 멈추게 되는 날이 있습니다. 해낸 일보다 미뤄 둔 일이 먼저 떠오르는 것도 흔한 일입니다.",
        "퇴근길이나 하굣길에 창밖을 멍하니 보다가, 이 하루가 어디로 갔는지 모르겠다고 느끼는 날이 있습니다. 바쁘게 지냈는데 남은 것이 없는 듯한 기분입니다.",
        "남들의 소식을 접하다 보면 내 속도가 맞는지 자꾸 확인하게 되는 때가 있습니다. 비교하지 말자고 다짐하면서도 마음은 어느새 숫자를 세고 있습니다.",
    ],
    "성장": [
        "분명히 배우고 연습하고 있는데 어제와 오늘이 똑같아 보이는 시기가 있습니다. 눈에 보이는 변화가 없으면 노력 자체를 의심하게 되기 쉽습니다.",
        "새로운 것을 배우기 시작하면 처음의 설렘이 지나고 서툰 자신을 마주하는 순간이 옵니다. 그 어색함 때문에 그만둘까 고민해 본 분이 적지 않을 것입니다.",
        "열심히 하는 사람 옆에 있으면 자극이 되기도 하지만, 어느 날은 그 모습이 조급함으로 바뀌기도 합니다. 내 걸음이 느린 것 같아 마음이 바빠지는 날입니다.",
    ],
    "도전": [
        "하고 싶은 일이 있는데 지금이 맞는 때인지 몇 번이고 되묻게 되는 날이 있습니다. 준비가 다 된 상태에서 시작하는 사람은 생각보다 많지 않은데도 말입니다.",
        "주변에서 응원하는 말은 들리는데, 정작 결과에 책임지는 것은 나라는 생각에 마음이 무거워지는 날이 있습니다. 응원과 부담은 종종 함께 찾아옵니다.",
        "해 보겠다고 말해 놓고 막상 첫걸음 앞에서 며칠을 망설이는 일이 있습니다. 망설임이 길어지는 것은 그만큼 진지하게 고민하고 있다는 모습이기도 합니다.",
    ],
    "인내": [
        "기다리는 시간이 길어질수록 처음의 확신이 조금씩 닳아 가는 느낌이 드는 때가 있습니다. 그래도 아직 그 자리에 서 있다는 사실은 가볍지 않습니다.",
        "참는 것이 미덕이라고 배웠는데, 참을수록 마음 한쪽이 단단해지기보다 먹먹해지는 날이 있습니다. 그 느낌을 말로 꺼내기가 쉽지 않습니다.",
        "하루하루는 별일 없이 지나가는데 한 달, 한 해 단위로 보면 지쳐 있다는 걸 알게 되는 때가 있습니다. 천천히 쌓이는 피로는 알아차리기가 어렵습니다.",
    ],
    "관계": [
        "가까운 사람에게 서운했던 마음을 말할까 말까 하다가 결국 삼키고 돌아선 날이 있습니다. 관계를 지키려는 마음과 나를 지키려는 마음이 부딪히는 순간입니다.",
        "메시지 창을 열었다가 아무것도 보내지 못하고 닫은 적이 있을 것입니다. 연락이 뜸해진 사이일수록 첫 마디가 더 무겁게 느껴집니다.",
        "많은 사람 사이에 있는데도 이야기가 통하는 사람이 없다고 느끼는 날이 있습니다. 사람이 곁에 있는 것과 마음이 닿는 것은 다른 문제이기 때문입니다.",
    ],
}
_EXTRA_EMOTION = {
    "인생": [
        "지금 느끼는 막막함은 약해서 생기는 것이 아닙니다. 책임질 것이 많은 사람일수록 앞이 더 무겁게 보이기 마련입니다.",
        "아무 일도 없는데 지치는 날이 있습니다. 눈에 띄는 사건이 없어도 마음은 하루 종일 일을 하고 있었기 때문입니다.",
        "계획대로 되지 않는 하루가 쌓이면 스스로를 탓하게 됩니다. 하지만 하루의 결과가 나라는 사람 전체를 말해 주는 것은 아닙니다.",
        "요즘 웃음이 줄었다는 걸 문득 깨닫는 때가 있습니다. 그것을 알아차렸다는 것은 마음이 아직 신호를 보내고 있다는 뜻입니다.",
        "좋은 일을 기대하는 마음이 조심스러워지는 시기가 있습니다. 실망에 대비하려는 마음은 한 번쯤 다친 적이 있는 사람의 자연스러운 반응입니다.",
    ],
    "성장": [
        "성장이 더디게 느껴지는 것은 멈췄기 때문이 아니라 눈에 보이지 않는 곳에서 쌓이고 있기 때문인 경우가 많습니다. 뿌리가 먼저 자라는 시기에는 겉이 조용합니다.",
        "남과 비교하며 조급해지는 마음은 더 잘하고 싶다는 마음에서 나옵니다. 그 마음을 나쁘게만 볼 필요는 없습니다.",
        "서툴러 보이는 것이 부끄러운 날이 있습니다. 하지만 처음부터 능숙했던 사람은 없고, 서툰 시기를 지났다는 점이 나중에는 기준이 됩니다.",
        "어제의 나보다 조금만 나아도 충분하다는 말이 막상 와닿지 않는 날이 있습니다. 그런 날은 기준을 낮추는 것이 아니라 보폭을 줄이는 것이라고 생각해도 됩니다.",
        "실수를 되짚다 보면 자신감이 줄어드는 느낌이 듭니다. 그러나 실수를 알아보는 눈이 생겼다는 것은 이전보다 보는 범위가 넓어졌다는 의미이기도 합니다.",
    ],
    "도전": [
        "두려움이 크다는 것은 그 일이 나에게 의미가 있다는 신호이기도 합니다. 아무래도 괜찮은 일 앞에서는 망설일 이유가 없으니까요.",
        "결과가 기대에 못 미쳤다고 해서 시도한 시간까지 사라지는 것은 아닙니다. 해 본 사람만 아는 정보가 남습니다.",
        "다시 시작할 힘이 나지 않는 날은 쉬어도 됩니다. 쉬는 것과 포기하는 것은 다른 일입니다.",
        "작은 시도조차 버겁게 느껴지는 시기가 있습니다. 그때는 크기를 더 줄여서 오늘 할 수 있는 한 가지만 생각해도 괜찮습니다.",
        "앞서가는 사람이 보이면 마음이 급해집니다. 그러나 출발선도, 가진 시간도 모두 다르다는 점을 떠올려 볼 만합니다.",
    ],
    "인내": [
        "오래 참고 있다는 것은 그만큼 놓고 싶지 않은 무언가가 있다는 뜻입니다. 지치는 것은 약해서가 아니라 오래 들고 있었기 때문입니다.",
        "기다림이 길어지면 의미를 잃은 것처럼 느껴지기도 합니다. 하지만 시간이 걸리는 일일수록 중간 과정은 눈에 잘 보이지 않습니다.",
        "참는 일에도 쉬는 시간이 필요합니다. 잠시 숨을 고르는 것을 게으름으로 여기지 않아도 됩니다.",
        "조급한 마음은 결과가 걱정될 때 커집니다. 걱정이 크다는 것은 그만큼 진지하게 임하고 있다는 의미이기도 합니다.",
        "버티는 날과 나아가는 날이 따로 있는 것이 아니라, 버티는 날들이 모여 나아가는 길이 되기도 합니다.",
    ],
    "관계": [
        "서운함을 느낀다는 것은 그 관계를 소중히 여긴다는 뜻이기도 합니다. 마음이 없다면 서운할 일도 없습니다.",
        "모든 사람과 잘 지내지 못해도 괜찮습니다. 맞는 사람과 오래 이어지는 것만으로도 관계는 충분히 의미가 있습니다.",
        "말하지 못한 마음은 시간이 지나도 사라지지 않고 쌓입니다. 꺼내는 방식은 천천히 고민해도 됩니다.",
        "나를 이해해 주지 않는 사람 앞에서 지치는 것은 당연합니다. 이해받지 못하는 경험은 생각보다 많은 에너지를 씁니다.",
        "거리를 두고 싶은 마음이 드는 때가 있습니다. 그것은 관계를 끊겠다는 선언이 아니라 숨 쉴 공간이 필요하다는 신호일 수 있습니다.",
    ],
}
_EXTRA_COMFORT = {
    "인생": [
        "오늘 할 수 있었던 만큼만 해도 충분합니다. 내일의 몫은 내일의 내가 이어서 하면 됩니다.",
        "천천히 가는 날도 같은 길 위에 있습니다. 속도보다 방향을 놓치지 않았다는 점을 기억해 두세요.",
        "오늘 하루 수고 많으셨습니다. 잠들기 전에 한 가지만이라도 스스로를 칭찬해 보세요.",
        "답이 보이지 않을 때는 답을 찾는 대신 오늘 할 수 있는 가장 작은 일 하나만 정해 보세요. 그것만으로도 하루는 앞으로 갑니다.",
        "지금의 막막함도 시간이 지나면 지나온 풍경 중 하나가 됩니다. 오늘은 따뜻한 음식과 충분한 잠으로 자신을 돌봐 주세요.",
    ],
    "성장": [
        "오늘의 한 걸음이 작아 보여도 괜찮습니다. 작은 걸음이 모이면 어느 날 돌아보았을 때 꽤 멀리 와 있습니다.",
        "배우는 중인 자신에게 조금 더 너그러워져도 좋습니다. 서툰 시간을 지나는 중이라는 것은 자라고 있다는 뜻입니다.",
        "오늘 배운 것 한 가지만 적어 두세요. 눈에 보이는 기록은 흔들리는 날에 다시 꺼내 볼 수 있는 근거가 됩니다.",
        "쉬어 가는 것도 성장의 일부입니다. 충분히 쉰 뒤의 한 걸음은 생각보다 가볍습니다.",
        "비교는 잠시 내려놓고 어제의 나와만 견줘 보세요. 그 기준에서는 달라진 점이 하나쯤 있을 것입니다.",
    ],
    "도전": [
        "시작하기 전의 떨림은 자연스러운 것입니다. 떨리는 채로 첫 한 걸음을 내딛는 사람도 많습니다.",
        "오늘은 크게 하지 않아도 됩니다. 가장 작은 첫 단계 하나만 해 보면 다음 걸음이 한결 쉬워집니다.",
        "실패했다고 느껴지는 날에도 배운 것은 남습니다. 오늘 얻은 정보 한 가지를 적어 두는 것으로 충분합니다.",
        "결과를 기다리는 동안에는 할 수 있는 일에만 집중해 보세요. 통제할 수 없는 부분은 잠시 내려놓아도 괜찮습니다.",
        "도전하는 자신에게 오늘 한마디만 건네 보세요. '여기까지 온 것만으로도 잘하고 있다'고요.",
    ],
    "인내": [
        "오늘도 버텨낸 자신에게 고맙다고 말해 주세요. 그 한마디가 내일을 위한 작은 힘이 됩니다.",
        "기다리는 동안 몸과 마음을 돌보는 일도 일의 한 부분입니다. 오늘은 일찍 쉬어 보세요.",
        "한꺼번에 해결하려 하지 않아도 됩니다. 하루치의 무게만 들면 되는 날도 있습니다.",
        "지금은 길게 느껴져도 이 시간에는 끝이 있습니다. 그때까지 스스로를 다독이며 가면 됩니다.",
        "쉬어도 되고 멈춰도 됩니다. 다시 걷고 싶어질 때 걸으면 길은 그 자리에 있습니다.",
    ],
    "관계": [
        "오늘은 나를 가장 편하게 해 주는 사람에게 짧은 안부를 보내 보세요. 긴 말이 아니어도 충분합니다.",
        "말하기 어려운 마음은 먼저 글로 적어 보세요. 정리된 문장은 꺼내기가 한결 쉬워집니다.",
        "관계에도 속도가 있습니다. 서두르지 않고 천천히 이어 가도 좋습니다.",
        "나를 아끼는 마음이 먼저여야 남에게도 여유가 생깁니다. 오늘은 나에게 먼저 다정해져 보세요.",
        "서두르지 않아도 됩니다. 마음의 준비가 되었을 때 건네는 연락이 더 오래 이어지곤 합니다.",
    ],
}
for _pool, _extra in ((_EMPATHY_POOL, _EXTRA_EMPATHY), (_EMOTION_POOL, _EXTRA_EMOTION), (_COMFORT_POOL, _EXTRA_COMFORT)):
    for _k, _v in _extra.items():
        _pool.setdefault(_k, []).extend(x for x in _v if x not in _pool[_k])


def _rot_pick(pool, n, stride=1):
    """발행 순번(n)으로 풀을 순환 선택 — random.choice처럼 같은 문장이 연달아 나오는 일 없이,
    풀 길이만큼 발행해야 같은 문장으로 돌아온다. stride는 풀 길이와 서로소가 되게 맞춘다."""
    import math
    L = len(pool)
    stride = max(1, stride)
    while math.gcd(stride, L) != 1:
        stride += 1
    return pool[(n * stride) % L]


def _quote_post_no():
    """지금까지 발행한 명언 글 수(슬러그 순번 기준). 상태 파일이 없거나 깨져도 0으로 안전하게."""
    try:
        return max(0, int(_load_quote_state().get("next_number", 10001)) - 10001)
    except Exception:
        return 0


def _has_batchim(s):
    ch = (s or "").strip()[-1:]
    return bool(ch) and "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 != 0


def _first_sent(t):
    """문장 하나만 — 한줄요약·FAQ를 본문 문단 통째 복사가 되지 않게 짧게 쓴다."""
    t = (t or "").strip()
    if not t or t == "nan":
        return ""
    parts = _re.split(r"(?<=[.!?。])\s+", t)
    return parts[0].strip()


# ══════════════════════════════════════════════════════════════════
# 🃏 오늘의 명언 × 타로 카드 (2026-12-28)
#  명언 카테고리(인생·성장·도전·인내·관계)에 어울리는 메이저 아르카나를 코드가 고른다(같은 명언은 늘 같은 카드).
#  카드 이름은 호호플레이 타로 해설 페이지로, 하단 버튼은 '오늘의 한 장' 도구로 연결한다. 주소가 바뀌면 아래 두 줄만 고친다.
# ══════════════════════════════════════════════════════════════════
TAROT_CARDS_URL = "https://hohoplaylab.com/fortune/tarot-cards/"   # 타로 카드 78장 해설(해석 탭)
TAROT_TODAY_URL = "https://hohoplaylab.com/fortune/"               # '오늘의 한 장' 뽑기 — 정확한 주소를 알려 주시면 이 줄만 바꾸세요

# 번호: (번호, 한글 이름, 영문 이름, 키워드, 그림 설명, 명언과 이어지는 문장)
_TAROT = {
    0:  ("0",   "바보",           "The Fool",          "새로운 출발",
         "작은 짐을 멘 인물이 절벽 끝에서 하늘을 보며 첫걸음을 내딛는 모습",
         "이 명언이 가리키는 방향은 결과를 전부 계산하기 전에 먼저 한 걸음을 내딛는 가벼운 용기와 닿아 있습니다."),
    1:  ("1",   "마법사",         "The Magician",      "의지와 실행",
         "탁자 위에 네 가지 도구를 펼쳐 놓고 한 손은 하늘, 한 손은 땅을 가리키는 모습",
         "이 명언이 가리키는 방향은 이미 가진 것을 모아 실제 행동으로 옮기는 힘과 같습니다."),
    3:  ("3",   "여황제",         "The Empress",       "돌봄과 풍요",
         "풍성한 자연 속에 편안히 앉아 있는 인물의 모습",
         "이 명언이 가리키는 방향은 관계와 삶을 정성껏 가꾸고 돌보는 따뜻한 힘과 닿아 있습니다."),
    6:  ("6",   "연인",           "The Lovers",        "선택과 관계",
         "두 사람이 서로를 마주 보고 그 위에서 천사가 지켜보는 모습",
         "이 명언이 가리키는 방향은 마음이 향하는 쪽을 솔직하게 고르고 관계를 맺어 가는 일과 같습니다."),
    7:  ("7",   "전차",           "The Chariot",       "의지와 전진",
         "서로 다른 두 마리 스핑크스를 이끌고 앞으로 나아가는 전차 위의 인물",
         "이 명언이 가리키는 방향은 서로 다른 힘을 하나의 방향으로 모아 나아가는 추진력과 닿아 있습니다."),
    8:  ("8",   "힘",             "Strength",          "부드러운 용기",
         "사자를 힘으로 누르지 않고 부드럽게 어루만지는 여인의 모습",
         "이 명언이 가리키는 방향은 거친 감정을 억누르지 않고 부드럽게 다스리며 계속 나아가는 내면의 힘과 같습니다."),
    9:  ("9",   "은둔자",         "The Hermit",        "성찰과 지혜",
         "산 위에서 등불을 들고 길을 비추는 노인의 모습",
         "이 명언이 가리키는 방향은 혼자 있는 시간에 얻은 통찰을 등불 삼아 자기 길을 찾는 일과 닿아 있습니다."),
    10: ("10",  "운명의 수레바퀴", "Wheel of Fortune",  "변화와 순환",
         "하늘과 땅 사이에서 쉬지 않고 돌아가는 커다란 수레바퀴",
         "이 명언이 가리키는 방향은 오르내림이 돌고 돈다는 흐름을 받아들이고 때를 기다리는 태도와 같습니다."),
    12: ("12",  "매달린 사람",    "The Hanged Man",    "멈춤과 관점 전환",
         "거꾸로 매달려 있으면서도 평온한 얼굴을 한 인물의 모습",
         "이 명언이 가리키는 방향은 잠시 멈추고 관점을 바꿔 보며 기다리는 인내와 닿아 있습니다."),
    14: ("14",  "절제",           "Temperance",        "균형과 조율",
         "두 개의 잔 사이로 물을 옮겨 따르는 천사의 모습",
         "이 명언이 가리키는 방향은 서두르지 않고 균형을 맞춰 가는 꾸준한 조율과 같습니다."),
    17: ("17",  "별",             "The Star",          "희망과 회복",
         "밤하늘의 별 아래에서 물을 길어 땅과 연못에 붓는 인물의 모습",
         "이 명언이 가리키는 방향은 힘든 시간 뒤에도 다시 희망을 길어 올리는 회복과 닿아 있습니다."),
    19: ("19",  "태양",           "The Sun",           "기쁨과 성취",
         "커다란 태양 아래에서 말을 타고 환하게 웃는 아이의 모습",
         "이 명언이 가리키는 방향은 스스로 걸어온 길을 긍정하고 밝은 쪽으로 나아가는 마음과 같습니다."),
    21: ("21",  "세계",           "The World",         "완성과 다음 단계",
         "화환 안에서 춤추는 인물과 그 둘레의 네 존재",
         "이 명언이 가리키는 방향은 한 과정을 마무리하고 다음 단계로 이어 가는 완성의 흐름과 같습니다."),
}
_TAROT_BY_CAT = {
    "인생": [10, 21, 9, 14, 17],
    "성장": [0, 1, 17, 19, 9],
    "도전": [7, 1, 0, 8],
    "인내": [8, 12, 14, 9],
    "관계": [6, 14, 3, 19],
}
_RAINBOW = ["#ef4444", "#f97316", "#eab308", "#22c55e", "#3b82f6", "#6366f1", "#a855f7"]


def _mk(i):
    """이모티콘 대신 쓰는 무지개색 ●/◆ 아이콘."""
    return (f'<span style="color:{_RAINBOW[i % len(_RAINBOW)]};font-size:0.9em;margin-right:6px">'
            f'{"●" if i % 2 == 0 else "◆"}</span>')


def _quote_section_h2(idx, text):
    return (f'<h2 style="font-size:16px;font-weight:700;color:#4c1d95;margin:1.8rem 0 .8rem;line-height:1.6">'
            f'{_mk(idx)}{text}</h2>')


def pick_tarot_for_quote(quote_text, category):
    """명언 → 어울리는 메이저 아르카나 한 장. 같은 명언은 항상 같은 카드."""
    import zlib
    pool = _TAROT_BY_CAT.get(str(category), _TAROT_BY_CAT["인생"])
    key = pool[zlib.crc32(str(quote_text).encode("utf-8")) % len(pool)]
    return _TAROT[key]


def tarot_block_html(quote_text, category, author_ko, unsure):
    num, kr, en, kw, pic, connect = pick_tarot_for_quote(quote_text, category)
    link = (f'<a href="{TAROT_CARDS_URL}" target="_blank" rel="noopener" '
            f'style="color:#6d28d9;font-weight:800;text-decoration:underline">{num}번 {kr} ({en})</a>')
    return (
        '<div style="margin:0 0 1.2rem;padding:14px 16px;background:#faf5ff;border:1px solid #e9d5ff;border-radius:12px;'
        'font-size:14px;line-height:2.0;color:#374151;word-break:keep-all">'
        f'<p style="margin:0 0 .6rem;font-size:15px">메이저 아르카나 {link}</p>'
        f'<p style="margin:0 0 .6rem">카드의 키워드는 \'{kw}\'입니다. 그림에는 {pic}이 담겨 있습니다.</p>'
        f'<p style="margin:0 0 .6rem">{connect}</p>'
        '<p style="margin:0;font-size:12px;color:#6b7280">타로는 미래를 확정하는 도구가 아니라 생각을 정리하는 도구입니다. '
        '카드와 명언의 연결은 재미로 참고하는 해석입니다.</p></div>')


def tarot_cta_html():
    return (
        '<div style="max-width:660px;margin:1.4em auto;background:linear-gradient(135deg,#faf5ff,#f3e8ff);'
        'border:1px solid #e9d5ff;border-radius:16px;padding:16px 20px;font-family:\'Noto Serif KR\',Georgia,serif">'
        f'<p style="margin:0 0 .5em;font-size:16px;font-weight:700;color:#4c1d95">{_mk(6)}오늘의 한 장 뽑아 보기</p>'
        '<p style="margin:0 0 .9em;font-size:14px;line-height:1.9;color:#374151;word-break:keep-all">'
        '오늘의 명언에서 어울리는 카드를 봤다면, 이번에는 직접 한 장을 골라 보세요. '
        '부채꼴로 펼쳐진 카드에서 마음이 가는 한 장을 고르면 오늘의 메시지를 확인할 수 있습니다.</p>'
        f'<a href="{TAROT_TODAY_URL}" target="_blank" rel="noopener" '
        'style="display:inline-block;background:#7c3aed;color:#fff;text-decoration:none;font-size:14px;font-weight:700;'
        'padding:10px 20px;border-radius:12px">오늘의 한 장 뽑으러 가기</a>'
        f'<a href="{TAROT_CARDS_URL}" target="_blank" rel="noopener" '
        'style="display:inline-block;margin-left:8px;color:#6d28d9;font-size:13px;font-weight:700;text-decoration:underline">'
        '타로 카드 78장 해설 보기</a></div>')


def _en_study_chunks(q_en):
    """영어 명언을 의미 단위로 쪼갠다(쉼표·접속어 기준). CSV의 en_chunks 열이 있으면 그것을 우선 사용."""
    import re as _r
    t = str(q_en or "").strip()
    if not t or t == "nan":
        return []
    parts = _r.split(r"(?<=[,;:])\s+|\s+(?=(?:but|and|that|because|when|if|than|while|which|so)\b)", t)
    parts = [x.strip(" ,;:") for x in parts if x and x.strip(" ,;:")]
    return parts if len(parts) >= 2 else []


def en_study_html(quote_en, en_note, en_chunks_csv=""):
    q = str(quote_en or "").strip()
    if not q or q == "nan":
        return ""
    rows = []
    if en_chunks_csv:
        for it in [x.strip() for x in en_chunks_csv.split("|") if "=" in x]:
            a, b = it.split("=", 1)
            rows.append((a.strip(), b.strip()))
    else:
        rows = [(c, "") for c in _en_study_chunks(q)]
    chunk_html = ""
    if rows:
        lis = "".join(
            f'<li style="margin:0 0 4px"><b style="color:#4c1d95">{a}</b>' + (f' — {b}' if b else '') + '</li>'
            for a, b in rows)
        chunk_html = ('<p style="font-size:12px;font-weight:700;color:#7c3aed;margin:.8rem 0 4px">문장 쪼개어 읽기</p>'
                      f'<ul style="margin:0;padding-left:18px;font-size:14px;line-height:1.9;color:#374151">{lis}</ul>')
    voc = ""
    if en_note:
        items = [x.strip() for x in en_note.split("|") if "=" in x]
        lis = "".join(
            f'<li style="margin:0 0 4px"><b style="color:#4c1d95">{x.split("=",1)[0].strip()}</b>'
            f' — {x.split("=",1)[1].strip()}</li>' for x in items)
        if lis:
            voc = ('<p style="font-size:12px;font-weight:700;color:#7c3aed;margin:.8rem 0 4px">핵심 단어와 표현</p>'
                   f'<ul style="margin:0;padding-left:18px;font-size:14px;line-height:1.9;color:#374151">{lis}</ul>')
    return ('<div style="margin:0 0 1.2rem;padding:14px 16px;background:#faf8ff;border-left:3px solid #c4b5fd;'
            'border-radius:0 8px 8px 0;word-break:keep-all">'
            f'<p style="font-size:15px;font-weight:700;color:#1f2937;line-height:1.7;margin:0">{q}</p>'
            f'{chunk_html}{voc}</div>')


def build_quote_post(today_str):
    """실존 명언 기반 정보성 스토리텔링 포스트 — 1,000자 이상, 출처·의미·배경·적용 포함"""
    (quote, quote_en, author_ko, author_en, birth, profession, meaning, background, apply_, category,
     bio, context_txt, en_note, unsure) = pick_quote()
    if not context_txt:      # 새 컬럼이 비어 있으면 예전 배경 문장 사용
        context_txt = background

    # 제목 패턴
    kst = now_kst()
    kst_day = kst.day
    seed = kst.month * 100 + kst.day
    title = _QUOTE_TITLE_PATTERNS[seed % len(_QUOTE_TITLE_PATTERNS)].format(today=today_str)

    # ── H2 브릿지 ──
    _QUOTE_H2_BRIDGES = [
        f"오늘 {author_ko}의 한 문장이 이 하루의 시작이 되었으면 합니다.",
        f"오늘 {author_ko}의 이 말이 당신의 하루에 닿기를 바랍니다.",
        f"{author_ko}{'가' if (ord(author_ko[-1]) - 0xAC00) % 28 == 0 else '이'} 남긴 이 말이 오늘 당신에게 가장 필요한 문장일 수 있습니다.",
        f"오늘의 흐름을 살피다가, {author_ko}의 이 구절이 자연스럽게 손에 잡혔습니다.",
        f"긴 시간을 견뎌온 말이 있습니다. 오늘은 {author_ko}의 한 줄을 함께 읽어보겠습니다.",
        f"오늘 당신에게 건네고 싶은 문장이 있습니다. {author_ko}의 말입니다.",
        f"말 한 마디가 하루를 바꿀 수 있습니다. 오늘은 {author_ko}의 이 한 줄입니다.",
    ]
    h2_bridge = _QUOTE_H2_BRIDGES[seed % len(_QUOTE_H2_BRIDGES)]

    # ── 공감·위로 파트 — category별 맞춤 풀 선택 ──
    _cat = str(category) if category and str(category) in _EMPATHY_POOL else "인생"
    _pn = _quote_post_no()   # 발행 순번 — 같은 문장이 연달아/자주 반복되지 않게 순환 선택 (v9.5 23.6)
    empathy = _rot_pick(_EMPATHY_POOL[_cat], _pn, 1)
    emotion  = _rot_pick(_EMOTION_POOL[_cat], _pn, 3)
    comfort  = _rot_pick(_COMFORT_POOL[_cat], _pn, 5)

    # ── 서재 브릿지 ──
    cat = str(category) if category and str(category) != 'nan' else '인생'
    _cat_map = {'지혜':'인생','금전':'인생','삶':'인생','성공':'성장'}
    cat = _cat_map.get(cat, cat)
    if cat not in ('인생','성장','도전','인내','관계'):
        cat = '인생'
    # ── 배웅 ──
    farewell_txt = _FAREWELL_QUOTE[kst_day % len(_FAREWELL_QUOTE)]

    # ── 이미지 저장 카드 ID ──
    card_id = f"qc-{today_str.replace(' ','').replace('년','').replace('월','').replace('일','')}"

    # ── 이미지 저장 버튼 ──
    save_btn = (
        f'<button id="savebtn-{card_id}" class="save-btn"'
        f' onclick="saveFortuneCard(\'{card_id}\', \'오늘의명언_{today_str}\')">' 
        f'📸 이미지 저장</button>'
    )

    # ── SEO 키워드 ──
    kw_list = [
        "오늘의명언", "위로명언", "현실명언", today_str,
        "힘들때명언", "위로글", "성공명언", "인생명언",
        "동기부여명언", "아침명언", "명언모음", "좋은글",
        author_ko, f"{author_ko}명언",
    ]
    if category and str(category) != 'nan':
        kw_list.append(str(category))
    tag_html = "".join(f'<span class="tag">{t}</span>' for t in kw_list)

    _qs = _QUOTE_QUESTIONS.get(cat, _QUOTE_QUESTIONS["인생"])
    _q1 = _rot_pick(_qs, _pn, 1)
    _q2 = _qs[(_pn + len(_qs) // 2) % len(_qs)]
    q_html = (
        '<div style="margin:1.2rem 0 1.4rem;padding:12px 16px;background:#f9fafb;'
        'border-left:3px solid #d1d5db;border-radius:0 8px 8px 0">'
        '<p style="font-size:12px;font-weight:700;color:#6b7280;margin:0 0 6px">🪞 오늘 스스로에게 물어볼 질문</p>'
        f'<ul style="margin:0;padding-left:18px;font-size:14px;line-height:1.9;color:#374151">'
        f'<li style="margin:0 0 4px">{_q1}</li><li>{_q2}</li></ul></div>'
    )
    bio_html = (f'<p style="font-size:14px;line-height:2.0;color:#374151;margin:0">{bio}</p>' if bio else '')
    en_html = ''
    if en_note:
        _items = [x.strip() for x in en_note.split('|') if '=' in x]
        _lis = ''.join(
            f'<li style="margin:0 0 4px"><b style="color:#4c1d95">{x.split("=",1)[0].strip()}</b>'
            f' — {x.split("=",1)[1].strip()}</li>' for x in _items)
        if _lis:
            en_html = (
                '<div style="margin:1.2rem 0 1.4rem;padding:12px 16px;background:#faf8ff;'
                'border-left:3px solid #c4b5fd;border-radius:0 8px 8px 0">'
                '<p style="font-size:12px;font-weight:700;color:#7c3aed;margin:0 0 6px">🔤 오늘의 영어 표현</p>'
                f'<ul style="margin:0;padding-left:18px;font-size:14px;line-height:1.9;color:#374151">{_lis}</ul>'
                '</div>')


    # ── [v9.5] 📌 한줄요약 · 자주 묻는 질문 · 출처 안내 — CSV 값으로만 만든다(Gemini·지어낸 사실 없음) ──
    import html as _hm
    _e = lambda x: _hm.escape(str(x), quote=False)
    _n = _quote_post_no()
    _bd = birth if birth and birth != "nan" else ""
    _prof = profession if profession and profession != "nan" else ""
    _qshort = quote if len(quote) <= 24 else quote[:24].rstrip() + "…"
    _eun = "은" if _has_batchim(author_ko) else "는"
    _mean1, _apply1 = _first_sent(meaning), _first_sent(apply_)
    _subj = f"{author_ko}의 말로 전해지는" if unsure else f"{author_ko}의"

    summary_html = ""
    if _mean1:
        _sum = f"{_subj} 이 명언은 '{cat}'에 관한 한 줄입니다. {_mean1}"
        if _apply1:
            _sum += f" {_apply1}"
        summary_html = (
            '<div style="margin:0 0 1.3rem;padding:12px 16px;background:#fffbeb;border:1px solid #fcd34d;'
            'border-radius:12px;text-align:left"><div style="font-weight:800;color:#1e293b;font-size:14px;'
            f'margin-bottom:4px">📌 한줄요약</div><div style="line-height:1.8;color:#334155;font-size:14px;'
            f'word-break:keep-all">{_e(_sum)}</div></div>')

    unsure_html = ""
    if unsure:
        unsure_html = (
            '<p style="font-size:12px;color:#b45309;background:#fffbeb;border-radius:8px;padding:8px 12px;'
            'line-height:1.7;margin:0 0 1rem">※ 이 문장은 원문 출처가 확실하지 않아 \'전해지는 말\'로 소개합니다. '
            '인용할 때는 \'~의 말로 전해진다\'고 표기해 주세요.</p>')

    _q1_var = [f"“{_qshort}” 명언은 누가 한 말인가요?",
               f"“{_qshort}” 이 말을 남긴 사람은 누구인가요?",
               f"이 명언을 남긴 {author_ko}{_eun} 어떤 사람인가요?"][_n % 3]
    if unsure:
        _a1 = (f"{author_ko}의 말로 전해지지만 원문 출처가 확실하지 않은 문장입니다. 인용하거나 공유할 때는 "
               f"'{author_ko}의 말로 전해진다'고 표기하고, 원문이 필요하면 도서·연설 기록 같은 1차 자료에서 직접 확인하시기 바랍니다.")
    else:
        _a1 = (f"{author_ko}" + (f"({_bd})" if _bd else "") + "의 말로 알려진 문장입니다."
               + (f" 소개 정보는 '{_prof}'입니다." if _prof else "")
               + " 인용 표기가 필요하면 이름과 함께 원문 출처를 확인해 적는 것이 안전합니다.")
    _q2_var = [f"“{_qshort}”는 무슨 뜻인가요?",
               f"“{_qshort}”를 쉬운 말로 풀면 어떤 의미인가요?",
               "이 명언이 말하려는 핵심은 무엇인가요?"][(_n + 1) % 3]
    _a2 = (meaning or "").strip()
    if not unsure:
        _c1 = _first_sent(context_txt)
        if _c1 and _c1 not in _a2:
            _a2 += f" {_c1}"
    _q3_var = ["오늘 이 명언을 일상에 어떻게 적용할 수 있나요?",
               "이 말을 힘든 날 어떻게 떠올리면 좋을까요?",
               "이 명언을 실천으로 옮기는 가장 작은 방법은 무엇인가요?"][(_n + 2) % 3]
    _a3 = (apply_ or "").strip() + f" 오늘 스스로에게 이런 질문을 던져 보세요. {_q1}"

    _faq_items = [(_q1_var, _a1), (_q2_var, _a2), (_q3_var, _a3)]
    faq_html = ""   # [2026-12-28] 자주 묻는 질문 삭제

    # ── [2026-12-28] 영어로 읽기 · 타로 카드 · 인물 이야기 ──
    _en_chunks_csv = ""
    try:
        _kst0 = now_kst()
        _row0 = fortune_quotes.iloc[(_kst0.month * 100 + _kst0.day) % len(fortune_quotes)]
        _v0 = _row0.get("en_chunks", "")
        _en_chunks_csv = "" if str(_v0) == "nan" else str(_v0).strip()
    except Exception:
        _en_chunks_csv = ""
    en_study = en_study_html(quote_en, en_note, _en_chunks_csv)
    tarot_html = tarot_block_html(quote, category, author_ko, unsure)
    bio_p = f"<p>{bio}</p>" if bio else ""

    content = f"""{style()}
<style>
.qc-page {{
  max-width: 660px;
  margin: 0 auto;
  padding: 0 4px;
  font-family: 'Noto Serif KR', Georgia, serif;
}}
.qc-date {{
  font-size: 12px;
  letter-spacing: 0.14em;
  color: #9ca3af;
  text-align: center;
  margin-bottom: 1.0rem;
}}
.qc-title {{
  font-size: 21px;
  font-weight: 600;
  color: #1f2937;
  text-align: center;
  line-height: 1.55;
  margin-bottom: 0.3rem;
}}
.qc-sub {{
  font-size: 13px;
  text-align: center;
  color: #9ca3af;
  margin-bottom: 1.6rem;
}}
.qc-rule {{
  text-align: center;
  color: #d1d5db;
  letter-spacing: 0.5em;
  margin: 1.6rem 0;
  font-size: 13px;
}}
.qc-body {{
  font-size: 15px;
  line-height: 2.1;
  color: #374151;
  word-break: keep-all;
}}
.qc-body p {{
  margin: 0 0 1.4em 0;
}}
</style>

<div class="wrap">

  <!-- 이미지 저장 카드 전체 감싸기 -->
  <div id="{card_id}" class="qc-page">

    <!-- 헤더 -->
    <div class="qc-date">{today_str} · {category}</div>
    <h2 class="qc-title">📖 오늘의 명언</h2>
    <p class="qc-sub">{author_ko}{("의 말로 전해지는 한 줄" if unsure else (("이" if (ord(author_ko[-1]) - 0xAC00) % 28 != 0 else "가") + " 오늘 당신에게 건네는 한 줄"))}</p>
    <div class="qc-rule">&middot; &middot; &middot;</div>

    {summary_html}
    <!-- 💭 공감 -->
    <div class="qc-body">
      <p>{empathy}</p>
    </div>

    <!-- H2 브릿지 -->
    <h2 style="font-size:13px;font-weight:400;color:#9ca3af;
               margin:1.2rem 0 1.0rem;word-break:keep-all;
               line-height:1.8">{h2_bridge}</h2>

    <!-- 인물 소개 — 1번만 -->
    <div style="font-size:14px;line-height:2.0;color:#374151;
                margin:0 0 1.4rem;word-break:keep-all">
      <p style="margin:0 0 0.4rem">
        <span style="font-size:16px;font-weight:700;color:#4c1d95">{author_ko}</span>
        <span style="font-size:12px;color:#9d8bc7;margin-left:8px">{author_en} · {birth}</span>
      </p>
      <p style="font-size:13px;color:#6b7280;margin:0">{profession}</p>
    </div>

    <!-- 명언 원문 — 1번만 -->
    <div style="margin:1.4rem 0;word-break:keep-all">
      <p style="font-size:20px;font-weight:800;color:#4c1d95;
                line-height:1.9;margin:0 0 8px">
        ❝ {quote} ❞
      </p>
    </div>
    {unsure_html}

    <div class="qc-rule">&middot; &middot; &middot;</div>

    <!-- 본문 — 하나의 흐름 -->
    <div class="qc-body">
      {_quote_section_h2(0, "이 말의 뜻")}
      <p>{meaning}</p>
      {_quote_section_h2(1, "영어로 읽어 보기")}
      {en_study}
      {_quote_section_h2(2, "명언과 어울리는 타로 카드")}
      {tarot_html}
      {_quote_section_h2(3, author_ko + " 이야기")}
      {bio_p}
      <p>{context_txt}</p>
      {_quote_section_h2(4, "오늘 적용해 보기")}
      <p>{apply_}</p>
      <p>{emotion}</p>
      <p>{comfort}</p>
      {q_html}
    </div>

    <!-- 배웅 -->
    <p style="font-size:13px;color:#9ca3af;margin:0.8rem 0 1.6rem;
              line-height:1.9;word-break:keep-all">{farewell_txt}</p>

  </div>
  <!-- /이미지 저장 카드 끝 -->

  {save_btn}

  {faq_html}

  <!-- SEO 키워드 -->
  <div class="card">
    <span class="badge">🔍 관련 키워드</span>
    <div class="tag-cloud">{tag_html}</div>
  </div>

  <!-- 관련 콘텐츠 링크 -->
  {tarot_cta_html()}

  {related_content_links("오늘의명언")}

  {comment_prompt("quote")}
  {site_link()}
  <div class="meta">※ 매일 업데이트 · 실존 인물의 명언과 오늘의 이야기</div>
</div>"""

    search_description = _plain(f'"{quote}" — {author_ko}({profession}). {meaning}', 155)
    return title, content, ["오늘의명언", "위로명언", "명언", "운세", str(category)], search_description

def birth_year_fortune(en_name, year):
    """출생연도별 맞춤 운세 반환 — 띠별×연도별 고유 문장"""
    # 띠별 연도 풀 — 각 연도마다 고유 문장
    _FORTUNE_BY_YEAR = {
        # 쥐띠
        1948: "정보가 빠르게 들어오는 시기입니다. 확인한 뒤 움직이면 실수가 줄어듭니다.",
        1960: "중요한 연락이 올 수 있으니, 놓치지 않도록 신경 써보시기 바랍니다.",
        1972: "에너지는 넘치는데 여기저기 흩어지기 쉬운 흐름입니다. 하나만 골라 집중해보시기 바랍니다.",
        1984: "새로운 시도를 해보기 좋은 흐름입니다. 작은 것부터 시작해도 충분합니다.",
        1996: "주변의 조언에 한 번 더 귀 기울여볼 만합니다.",
        2008: "배움에 몰입하기 좋은 시기입니다.",
        2020: "주변의 흐름을 가만히 살펴보는 것만으로도 도움이 됩니다.",
        # 소띠
        1949: "묵묵히 해온 것들이 인정받기 시작하는 흐름입니다.",
        1961: "계획을 한 번 점검해보기 좋은 타이밍입니다.",
        1973: "지출을 한 번 정리해두면 다음 달이 달라집니다.",
        1985: "자신의 기준을 지키는 것이 무엇보다 중요합니다.",
        1997: "여러 가지 중 하나만 골라 집중해보시기 바랍니다.",
        2009: "집중력이 유독 필요한 시기입니다.",
        2021: "꾸준함이 조용히 빛을 발하고 있습니다.",
        # 호랑이띠
        1950: "오래 쌓아온 경험이 빛을 발하는 시기입니다.",
        1962: "추진력이 강해지는 흐름입니다. 중요한 일은 오전에 처리해보시기 바랍니다.",
        1974: "에너지를 한 방향으로 모으면 좋은 결과로 이어질 수 있습니다.",
        1986: "먼저 제안하는 쪽이 유리하게 흘러가는 시기입니다.",
        1998: "직감을 믿고 움직여도 좋은 흐름입니다.",
        2010: "새로운 것을 배우기에 좋은 타이밍입니다.",
        2022: "활기차게 시작해보는 것이 잘 맞는 시기입니다.",
        # 토끼띠
        1951: "여유롭게 움직이는 방식이 잘 맞는 시기입니다.",
        1963: "섬세한 배려가 관계를 한층 좋게 만들어줍니다.",
        1975: "먼저 다가가는 쪽이 더 좋은 결과로 이어질 수 있습니다.",
        1987: "여러 가지 중 가장 중요한 하나만 골라보시기 바랍니다.",
        1999: "새로운 인연이 생기기 좋은 흐름입니다.",
        2011: "주변 사람들과 함께하는 시간이 에너지를 채워줍니다.",
        2023: "조용히 집중하는 편이 잘 맞는 시기입니다.",
        # 용띠
        1952: "오래된 경험이 판단의 중요한 근거가 되어줍니다.",
        1964: "큰 그림을 보면서 세부 계획도 함께 점검해보시기 바랍니다.",
        1976: "에너지가 높아지는 흐름입니다. 중요한 일부터 먼저 처리해보시기 바랍니다.",
        1988: "아이디어를 실행으로 옮기기 좋은 흐름입니다.",
        2000: "자신의 강점을 발휘하기 좋은 시기입니다.",
        2012: "배움과 탐구에 몰두하기 좋은 시기입니다.",
        # 뱀띠
        1953: "직관이 유독 정확하게 작동하는 시기입니다. 첫 느낌을 믿어보시기 바랍니다.",
        1965: "신중하게 관찰한 뒤 움직이는 편이 맞는 흐름입니다.",
        1977: "집중력이 최고조에 달하는 시기입니다. 어려운 업무를 처리해보기 좋습니다.",
        1989: "깊이 있는 대화가 중요한 인연으로 이어질 수 있습니다.",
        2001: "꼼꼼하게 확인하는 습관이 실수를 막아줍니다.",
        2013: "집중력이 필요한 활동에 에너지를 써보시기 바랍니다.",
        # 말띠
        1942: "활동적으로 움직이는 것이 에너지를 끌어올려줍니다.",
        1954: "자유롭게 움직이는 방식이 가장 잘 맞는 시기입니다.",
        1966: "하나에 집중하면 생각보다 빠르게 결과가 나올 수 있습니다.",
        1978: "새로운 사람을 만나기 좋은 흐름입니다.",
        1990: "열정을 한 방향으로 모아보시기 바랍니다.",
        2002: "적극적으로 나서는 쪽이 좋은 결과로 이어지는 시기입니다.",
        2014: "몸을 움직이는 활동에 에너지를 쓰면 기분이 한결 나아집니다.",
        # 양띠
        1943: "오래된 인연과 따뜻한 시간을 보내기 좋은 시기입니다.",
        1955: "자신을 위한 시간을 먼저 확보해보시기 바랍니다.",
        1967: "자신의 의견을 먼저 표현해보는 연습이 필요한 시기입니다.",
        1979: "창의적인 활동에서 에너지를 얻기 좋은 흐름입니다.",
        1991: "배려하는 만큼 자신도 함께 챙겨보시기 바랍니다.",
        2003: "감수성이 유독 높아지는 시기입니다. 좋아하는 것을 마음껏 즐겨보시기 바랍니다.",
        2015: "주변의 아름다운 것들에 눈길이 가는 시기입니다.",
        # 원숭이띠
        1944: "오래 쌓아온 지혜가 빛을 발하는 시기입니다.",
        1956: "재치 있는 방식으로 문제가 풀리는 흐름입니다.",
        1968: "여러 아이디어 중 하나를 골라 완성해보시기 바랍니다.",
        1980: "새로운 것을 빠르게 습득하기 좋은 시기입니다.",
        1992: "유머로 분위기를 바꿔보는 것이 효과적인 흐름입니다.",
        2004: "호기심을 따라가보기 좋은 시기입니다.",
        2016: "새로운 것을 배우는 즐거움을 느낄 수 있는 시기입니다.",
        # 닭띠
        1945: "꼼꼼하게 마무리하는 태도가 빛을 발하는 시기입니다.",
        1957: "계획한 것을 차근차근 실행해보기 좋은 흐름입니다.",
        1969: "완벽하지 않아도 일단 진행해보는 연습이 필요합니다.",
        1981: "성실함이 인정받기 시작하는 흐름입니다.",
        1993: "분석력이 유독 빛을 발하는 시기입니다. 중요한 결정을 내려보기 좋습니다.",
        2005: "하나에 집중해서 완성하는 것이 중요한 시기입니다.",
        2017: "꼼꼼함이 실수를 막아주는 시기입니다.",
        # 개띠
        1946: "쌓아온 신뢰가 관계 안에서 자연스럽게 빛을 발하는 하루가 될 수 있습니다.",
        1958: "오래 이어온 인연에게서 뜻밖의 따뜻한 힘을 얻게 될지도 모릅니다.",
        1970: "오늘은 숨기기보다 솔직하게 말하는 편이 관계를 더 오래 이어줄 가능성이 있습니다.",
        1982: "묵묵히 짊어져온 책임이 오늘 눈에 보이는 결과로 돌아올 수 있습니다.",
        1994: "믿는 사람 앞에서는 마음을 한 겹 열어두어도 괜찮은 날입니다.",
        2006: "한결같은 태도가 주변의 신뢰를 조용히 쌓아가고 있습니다.",
        2018: "가까운 사람과 보내는 짧은 시간이 오늘 하루의 에너지를 채워줄 수 있습니다.",
        # 돼지띠
        1947: "베푼 만큼 마음이 채워지는 시기입니다. 작은 친절 하나가 생각보다 오래 남을 수 있습니다.",
        1959: "주변 분위기를 밝히는 역할을 자연스럽게 맡게 됩니다.",
        1971: "꾸준히 이어온 노력이 이제 조금씩 드러나기 시작합니다.",
        1983: "무언가를 나누는 일이 오히려 더 큰 만족으로 돌아올 수 있습니다.",
        1995: "자신의 여유를 먼저 확인한 뒤 베풀어도 늦지 않습니다.",
        2007: "주변 사람들과 따뜻한 시간을 보내기 좋은 시기입니다.",
        2019: "밝은 에너지로 주변을 이끌게 되는 흐름입니다.",
        2031: "새로운 것을 탐색해보기 좋은 시기입니다.",
    }

    year_int = int(year)
    if year_int in _FORTUNE_BY_YEAR:
        return _FORTUNE_BY_YEAR[year_int]

    # 딕셔너리에 없는 연도는 10년대별 기본 메시지
    decade = (year_int // 10) * 10
    _DECADE_MSG = {
        1940: "오랜 경험이 빛을 발하는 시기입니다.",
        1950: "꾸준히 해온 것들이 결실을 맺어가는 흐름입니다.",
        1960: "중요한 결정을 내리기 좋은 시기입니다.",
        1970: "에너지를 하나에 모아보시기 바랍니다.",
        1980: "새로운 시도를 해보기 좋은 흐름입니다.",
        1990: "주변과의 연결에서 에너지를 얻는 시기입니다.",
        2000: "자신의 강점을 발휘하기 좋은 시기입니다.",
        2010: "배움과 성장에 집중하기 좋은 시기입니다.",
        2020: "주변을 가만히 살펴보는 시기입니다.",
    }
    return _DECADE_MSG.get(decade, "하나에 집중하는 것이 가장 좋은 흐름입니다.")

def _weekly_closing_html(_we, kst_day):
    """별자리 주간 마무리 3문단 — 개별글은 각 글 끝, 통합글은 맨 끝에 한 번만"""
    return (
        '<div style="background:none;padding:0;margin:1.4rem 0 0">'
        f'<p style="font-size:15px;line-height:2.0;color:#374151;font-weight:500;margin:0 0 0.8rem;word-break:keep-all">{_we[0]}</p>'
        f'<p style="font-size:14px;line-height:1.95;color:#6d28d9;margin:0 0 1.4rem;word-break:keep-all">{_we[1]}</p>'
        f'<p style="font-size:13px;line-height:2.0;color:#9ca3af;margin:1.6rem 0 0;word-break:keep-all">{pick_farewell_bridge(kst_day, "weekly")}</p>'
        '</div>'
    )

# ── 별자리 주간운세 오프닝·엔딩 풀 ──
_W_OPENINGS = [
    "이번 주의 흐름을 점검할 시간입니다. 방향에 대한 의문이 드는 것은 자연스러운 과정입니다.",
    "새로운 한 주가 시작되었습니다. 이번 주를 어떻게 운영할지 함께 살펴보겠습니다.",
    "이번 주 별자리가 전달하는 에너지가 무엇인지 확인할 시간입니다.",
    "한 주를 온전히 살아내는 것은 쉽지 않은 일입니다. 이번 주의 흐름을 미리 파악해 두시기 바랍니다.",
    "새로운 한 주가 시작되었습니다. 이번 주는 지난주와 다른 흐름이 예상됩니다.",
]

_W_ENDINGS = [
    ("이번 주 하루하루의 축적이 결국 하나의 흐름을 만들어 냅니다.",
     "현재 올바른 방향으로 나아가고 있습니다. 이러한 감각은 혼자만 경험하는 것이 아닙니다.",
     "이번 주 가장 마음에 걸리는 한 가지에 집중하시기 바랍니다."),
    ("순탄한 주간이든 인내가 필요한 주간이든, 끝까지 완수하는 것이 중요합니다.",
     "이번 주의 흐름을 파악하였으니 보다 안정적으로 움직이실 수 있습니다.",
     "오늘 하루에만 집중하시기 바랍니다. 내일의 흐름은 내일이 결정합니다."),
    ("이번 주 별자리가 전달한 방향을 참고하여 나머지는 스스로 결정하시기 바랍니다.",
     "오늘의 방향은 이미 충분히 열려 있습니다.",
     "이번 주도 최선을 다하시기 바랍니다."),
]

# ── 별자리운세 엔딩 풀 (날짜 순환) ──
_z_endings = [
    ("오늘 여기까지 온 것만으로 이미 충분히 잘 하고 있는 것입니다.",
     "그 감각은 혼자만 경험하는 것이 아닙니다.",
     "오늘 하루 수고하셨습니다."),
    ("오늘도 잘 살아내셨습니다.",
     "좋은 흐름이든 어려운 흐름이든, 오늘을 버텨낸 것이 내일을 만듭니다.",
     "오늘 가장 마음에 걸리는 것 하나만 직면해보시기 바랍니다."),
    ("현재 올바른 방향으로 나아가고 있습니다.",
     "오늘의 방향은 이미 충분히 열려 있습니다.",
     "오늘 하루, 한 가지를 제대로 완수하시기 바랍니다."),
    ("순탄한 날이든 인내가 필요한 날이든, 끝까지 완수하는 것이 중요합니다.",
     "이번 흐름을 파악하였으니 보다 안정적으로 움직이실 수 있습니다.",
     "오늘 하루에만 집중하시기 바랍니다. 내일의 흐름은 내일이 결정합니다."),
    ("지금 하고 있는 것들이 쌓이고 있습니다.",
     "보이지 않더라도 분명히 그렇습니다.",
     "오늘 목록에서 하나를 완성하시기 바랍니다. 그것이 오늘의 진짜 시작입니다."),
    ("오늘 어제보다 조금 더 나아진 것이 있습니다.",
     "크지 않아도 됩니다. 작은 전진이 쌓여 큰 변화가 됩니다.",
     "오늘 잘 한 것 하나를 자기 전에 떠올려 보시기 바랍니다."),
    ("결과가 보이지 않는 시기에도 과정은 쌓이고 있습니다.",
     "지금 이 시기가 나중에 가장 단단한 토대가 되어줄 것입니다.",
     "오늘 하나를 완성하시기 바랍니다. 새로운 시작은 내일 해도 됩니다."),
]

# ── 띠운세 엔딩 풀 (날짜 순환) ──
_c_endings = [
    ("오늘 하루가 예상대로 흘러가지 않아도 됩니다.",
     "지금 이 감각은 혼자만 경험하는 것이 아닙니다.",
     "오늘 마음에 걸리는 것 하나만 직면해보시기 바랍니다."),
    ("오늘 여기까지 온 것만으로 이미 충분히 잘 하고 있는 것입니다.",
     "그 감각은 혼자만 경험하는 것이 아닙니다.",
     "오늘 하루 수고하셨습니다."),
    ("오늘의 작은 선택이 내일의 방향을 만들어 냅니다.",
     "지금 버티고 있는 것, 그 자체가 이미 대단한 일입니다.",
     "오늘 딱 하나만 선택하고 그것에 집중하시기 바랍니다."),
    ("가야 할 방향이 보이지 않는 날이 있습니다.",
     "그것은 약한 것이 아닙니다. 잠시 멈추고 살펴보는 것입니다.",
     "오늘 한 걸음만 내딛는 것으로도 충분합니다."),
    ("흔들리는 것이 당연한 날이 있습니다.",
     "오늘은 결과보다 방향이 더 중요한 날입니다.",
     "그 방향이 맞다면 속도는 이후에 따라옵니다."),
    ("쉬는 것도 전략입니다. 오늘은 그 전략이 맞는 날입니다.",
     "지금 하고 있는 것들이 쌓이고 있습니다.",
     "보이지 않더라도 분명히 그렇습니다."),
    ("잘 하고 있습니다. 오늘도.",
     "지금 이 시기가 전환점이 되는 날들입니다.",
     "오늘도 최선을 다하시기 바랍니다."),
]

def get_compat(en_name):
    """띠별 오늘 궁합 반환"""
    _COMPAT = {
        "rat":     {"best": ("🐲", "용띠", "오늘 용띠와 나누는 대화에서 좋은 아이디어가 나옵니다."),
                   "avoid": ("🐴", "말띠", "감정이 섞인 대화는 오늘 저녁 이후로 미루시기 바랍니다.")},
        "ox":      {"best": ("🐍", "뱀띠", "오늘 뱀띠의 조언이 실질적인 도움이 됩니다."),
                   "avoid": ("🐑", "양띠", "서로 다른 방향을 보고 있는 날입니다.")},
        "tiger":   {"best": ("🐴", "말띠", "오늘 말띠와 함께하면 에너지가 두 배가 됩니다."),
                   "avoid": ("🐵", "원숭이띠", "의견 충돌이 생기기 쉬운 날입니다.")},
        "rabbit":  {"best": ("🐑", "양띠", "오늘 양띠와의 시간이 마음을 편하게 해줍니다."),
                   "avoid": ("🐓", "닭띠", "세심함의 방향이 다른 날입니다.")},
        "dragon":  {"best": ("🐭", "쥐띠", "오늘 쥐띠의 빠른 판단이 좋은 시너지를 만듭니다."),
                   "avoid": ("🐶", "개띠", "가치관이 부딪히기 쉬운 날입니다.")},
        "snake":   {"best": ("🐮", "소띠", "오늘 소띠의 꾸준함이 뱀띠를 안정시켜 줍니다."),
                   "avoid": ("🐷", "돼지띠", "서로 다른 속도로 움직이는 날입니다.")},
        "horse":   {"best": ("🐯", "호랑이띠", "오늘 호랑이띠와 함께하면 추진력이 강해집니다."),
                   "avoid": ("🐭", "쥐띠", "방향이 엇갈리기 쉬운 날입니다.")},
        "sheep":   {"best": ("🐰", "토끼띠", "오늘 토끼띠와의 대화가 따뜻하게 이어집니다."),
                   "avoid": ("🐮", "소띠", "페이스가 맞지 않는 날입니다.")},
        "monkey":  {"best": ("🐲", "용띠", "오늘 용띠와의 협업에서 좋은 결과가 나옵니다."),
                   "avoid": ("🐯", "호랑이띠", "주도권 다툼이 생기기 쉬운 날입니다.")},
        "rooster": {"best": ("🐍", "뱀띠", "오늘 뱀띠의 직관이 닭띠의 계획을 완성시켜 줍니다."),
                   "avoid": ("🐰", "토끼띠", "감수성의 차이가 드러나는 날입니다.")},
        "dog":     {"best": ("🐴", "말띠", "오늘 말띠와 함께하면 활기가 생깁니다."),
                   "avoid": ("🐲", "용띠", "기가 센 두 띠가 부딪히기 쉬운 날입니다.")},
        "pig":     {"best": ("🐰", "토끼띠", "오늘 토끼띠와의 시간이 가장 편안합니다."),
                   "avoid": ("🐍", "뱀띠", "서로 읽기 어려운 날입니다.")},
    }
    return _COMPAT.get(en_name, {})

def zodiac_weekly_fortune(kr_name):
    """주간 운세 CSV에서 가져오기 — zodiac_weekly_1000.csv"""
    if not zodiac_weekly.empty and 'zodiac' in zodiac_weekly.columns:
        m = zodiac_weekly[zodiac_weekly['zodiac'] == kr_name]
        if not m.empty:
            kst = now_kst()
            seed = kst.month * 100 + kst.day
            idx = seed % len(m)
            text = m.iloc[idx]['fortune']
            return str(text).replace('\n\n', '<br><br>').replace('\n', '<br>')
    return sentence()


def _split_fortune_sections(fortune_text):
    """운세 원문을 문단으로 분리해 섹션별로 배분"""
    plain = fortune_text.replace('<br><br>', '\n\n').replace('<br>', '\n')
    paras = [p.strip() for p in plain.split('\n\n') if p.strip()]
    # 문단이 부족하면 단일 문장 단위로 보충
    if len(paras) < 2:
        lines = [l.strip() for l in plain.split('\n') if l.strip()]
        paras = lines
    return paras

def _zodiac_score_badge(pct):
    """점수 → 색상·레벨 반환"""
    if pct >= 80: return "#16a34a", "상승 ↑"
    if pct >= 65: return "#d97706", "보통 →"
    return "#dc2626", "주의 ⚠"

def _zodiac_score_bar(label, emoji, pct):
    color, level = _zodiac_score_badge(pct)
    filled = round(pct / 10)
    bar = '█' * filled + '░' * (10 - filled)
    return (f'<div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">'
            f'<span style="min-width:62px;font-size:12px">{emoji} {label}</span>'
            f'<span style="font-family:monospace;color:{color};font-size:13px;flex:1">{bar}</span>'
            f'<span style="font-size:12px;font-weight:700;color:{color};min-width:30px">{pct}%</span>'
            f'<span style="font-size:11px;color:{color}">{level}</span>'
            f'</div>')




_Z_TITLE_LOVE  = ["연애운과 연락 타이밍", "연애운과 관계 변화", "연애운·인간관계 흐름 분석", "연애운과 감정 흐름 정리"]
_Z_TITLE_MONEY = ["금전운과 지출 관리 포인트", "금전운과 정리할 것", "금전운·소비 습관 점검", "금전운과 판단 기준"]
_Z_TITLE_WORK  = ["직장운과 집중력 흐름", "직장운과 발언 타이밍", "직장운·업무 흐름 분석", "직장운과 협업 포인트"]
_Z_TITLE_TOTAL = ["전체 운세 흐름 분석", "하루 흐름 정리와 변화", "균형과 선택 포인트", "오늘의 흐름과 타이밍"]
_Z_TITLE_WARN  = ["조심해야 할 순간 정리", "신중함이 필요한 이유", "속도 조절 포인트", "감정 기복 대처법"]


def _zodiac_seo_title(z_kr, today_dot, total, money, health, love):
    """구글 SEO 조합형 키워드 제목 생성
    공식 D: [대상] + 오늘의 운세 | 핵심 흐름 키워드 + 행동/분석 키워드
    (예: '게자리 오늘의 운세 | 연애운과 연락 타이밍') — '상승 중'·'흐름 좋음 ↑' 같은
    약한 표현 대신 검색 조합형(long-tail) 키워드를 사용한다.
    """
    work_score = round((total + health) / 2)
    scores = {"money": money, "love": love, "work": work_score}
    top_key = max(scores, key=scores.get)
    avg = (total + money + love) / 3

    if avg <= 55:
        keyword = random.choice(_Z_TITLE_WARN)
    elif top_key == "money" and money >= 75:
        keyword = random.choice(_Z_TITLE_MONEY)
    elif top_key == "love" and love >= 75:
        keyword = random.choice(_Z_TITLE_LOVE)
    elif top_key == "work" and work_score >= 75:
        keyword = random.choice(_Z_TITLE_WORK)
    else:
        keyword = random.choice(_Z_TITLE_TOTAL)

    title_variant = f"{z_kr} {today_dot} 오늘의 운세 | {keyword}"
    return title_variant, keyword

_Z_TOTAL_INTRO_UP = [
    # 공감 → 긴장 → 행동 → 반전
    "혼자 모든 것을 짊어지는 느낌이 강했던 시기였을 수 있습니다. 오늘은 그 흐름이 조금 달라집니다. 예상치 못한 연락이나 신호가 들어온다면 흘려보내지 마시기 바랍니다. 그것이 오늘 흐름의 시작입니다.",
    "방향에 대한 의심이 있었을 수 있습니다. 오늘 그 답이 조금씩 보이기 시작합니다. 중반 이후 자신감이 흔들리는 순간이 올 수 있습니다. 그 순간에 멈추지 말고 한 발 더 나아가시기 바랍니다. 생각보다 빨리 방향이 잡힙니다.",
    "오래 미루어두었던 연락이나 말을 꺼내기 좋은 날입니다. 보내지 못했던 메시지 중 하나만 오늘 실행해보시기 바랍니다. 지금의 타이밍이 충분합니다.",
    "주변에 사람이 많아도 고립감을 느꼈을 수 있습니다. 오늘 그 감각을 채워줄 신호가 들어올 수 있습니다. 저녁까지는 감정보다 행동을 먼저 하는 것이 좋습니다. 먼저 움직이면 생각보다 가까운 곳에 답이 있습니다.",
    "최근 열심히 했는데 티가 안 나는 것 같아서 지쳤을 수 있습니다.\n\n오늘 오전, 누군가의 반응이나 작은 결과 하나가 그 피로를 가볍게 만들어줄 수 있습니다.\n\n보이지 않았던 것이 보이기 시작하는 날입니다.",
    "오늘은 흐름이 좋은 날입니다.\n\n대단한 사건이 아니라 작은 것들이 맞아 떨어지는 날입니다.\n\n결정이 필요한 일이 있다면 오늘 안에 마무리하시기 바랍니다. 내일보다 오늘이 훨씬 유리합니다.",
]
_Z_TOTAL_INTRO_WARN = [
    "최근 예민함이 높아진 상태일 수 있습니다. 오늘 그 경향이 더 두드러질 수 있는 날입니다. 오후에 사소한 말 한마디에 감정이 흔들릴 수 있습니다. 바로 반응하지 말고 잠시 자리를 피하는 것이 오늘 하루를 지키는 방법입니다.",
    "오늘 계획대로 풀리지 않는 것이 생길 수 있습니다. 해야 할 일 목록을 세 가지로 줄이고 그것만 완수하는 것을 목표로 삼으시기 바랍니다. 욕심을 줄일수록 오늘 하루가 가벼워집니다.",
    "너무 많은 것을 동시에 붙들고 있는 상태일 수 있습니다. 오늘 그 무게가 더 느껴지는 날입니다. 억지로 힘낼 필요가 없습니다. 하나를 내려놓는 것이 내일을 위한 가장 현명한 선택입니다.",
    "무언가 어긋나는 느낌이 드는 날입니다. 실제 문제보다 감각이 예민해진 상태입니다.\n\n새로 시작하기보다 기존 것을 점검하는 데 집중하시기 바랍니다.\n\n이런 날일수록 작은 확인 하나가 나중에 큰 실수를 막아줍니다.",
]

# ── 총운 지수 해석 풀 ──
_Z_TOTAL_SCORE_UP = [
    "오늘 중요한 연락이나 결정이 있다면 가급적 오전 안에 처리하시기 바랍니다. 뒤로 미룰수록 에너지가 분산됩니다.",
    "오늘 흐름이 유독 잘 열려있는 날입니다. 핵심 한 가지를 먼저 처리하면 나머지는 자연스럽게 따라옵니다.",
    "타이밍이 맞는 날입니다. 결정해야 할 것이 있다면 망설이지 마시기 바랍니다. 너무 오래 생각하면 오히려 헷갈리는 날입니다.",
]
_Z_TOTAL_SCORE_WARN = [
    "새로 시작하기보다 기존 것을 마무리하는 데 집중하는 날입니다. 억지로 밀어붙일수록 에너지만 소모됩니다. 며칠 기다리면 흐름이 달라집니다.",
    "성과를 억지로 내려 하기보다 기반을 다지는 작업에 집중하시기 바랍니다. 내일 훨씬 가벼운 상태로 시작할 수 있습니다.",
]

# ── 금전운 지수 해석 풀 ──
_Z_MONEY_SCORE_UP = [
    "오전 시간대가 금전 처리에 가장 유리하게 흘러갑니다. 환급금이나 포인트, 미뤄둔 정산이 있다면 이 시간에 챙겨두시기 바랍니다.",
    "놓쳤던 환급금이나 캐시백이 있는지 한 번 확인해볼 만합니다. 작은 금액이라도 손에 잡히는 흐름입니다.",
    "수입과 관련된 연락이 온다면 하루를 넘기지 않는 편이 좋습니다. 미뤄두면 타이밍이 어긋날 수 있습니다.",
]
_Z_MONEY_SCORE_WARN = [
    "지출 결정은 하루 정도 묵혀두시기 바랍니다. 지금 급해 보이는 것이 내일 보면 그렇지 않은 경우가 많습니다.",
    "카드 내역을 한 번 훑어보시기 바랍니다. 잊고 있던 자동결제 하나를 정리하는 것만으로도 한 달이 달라집니다.",
]

# ── 연애운 서론 풀 ──
_Z_LOVE_INTRO_UP = [
    "답장을 미루던 사람에게 먼저 짧게라도 연락해보시기 바랍니다. 그 한 줄이 생각보다 멀리 닿을 수 있는 흐름입니다. 거창한 말이 아니어도 됩니다.",
    "미루어두던 연락 하나가 오늘 흐름을 바꿀 수 있습니다. 특정 이름이 먼저 떠오른다면 흘려보내지 마시기 바랍니다.",
    "혼자 감정을 눌러왔다면 지금은 조금 풀어도 괜찮은 시기입니다. 상대방도 연락을 기다리고 있었을 수 있습니다.",
]
_Z_LOVE_INTRO_WARN = [
    "감정이 평소보다 예민해질 수 있는 시기입니다. 상대방의 말이나 행동이 크게 느껴지는 순간이 온다면, 바로 반응하지 말고 한 번 숨을 고르시기 바랍니다.",
    "중요한 감정 대화는 저녁 이후로 미루는 편이 좋습니다. 낮 동안은 말이 의도와 다르게 나가기 쉬운 흐름입니다.",
    "가까운 사람과 사소한 것으로 어긋나기 쉬운 시기입니다. 자신이 옳다는 확신보다 상대방의 상태를 먼저 생각해보시기 바랍니다.",
]

# ── 연애운 상세 조언 풀 ──
_Z_LOVE_DETAIL_UP = [
    "오후 2시에서 5시 사이, 예상 못한 연락이 올 수 있습니다. 가볍게 느껴지더라도 짧게나마 성의 있게 답해보시기 바랍니다.",
    "오래 연락이 끊겼던 사람이 갑자기 떠오른다면, 먼저 짧은 안부를 건네보시기 바랍니다. '요즘 어때요' 한 줄이 관계를 다시 잇는 계기가 될 수 있습니다.",
    "저녁 약속이나 가벼운 만남이 생긴다면 핑계를 찾지 않고 나가보시기 바랍니다. 예상치 못한 자리에서 인연이 시작될 수 있는 흐름입니다.",
    "이유 없이 안부를 묻고 싶은 사람이 있다면,\n\n먼저 연락해보시기 바랍니다.\n\n핑계가 필요 없는 시기입니다.",
    "직감이 유독 좋은 시기입니다. 예상하지 못한 쪽에서 연락이 올 수 있으니,\n\n연락이 오면 바로 확인해보시기 바랍니다.",
    "전에 하려다 멈췄던 고백이나 표현이 있다면, 가장 가벼운 방식으로 꺼내보아도 좋습니다. 거창하지 않은 짧은 말 한마디가 의외로 잘 닿는 시기입니다.",
]
_Z_LOVE_DETAIL_WARN = [
    "상대에게 서운한 것이 생기더라도, 그 자리에서 바로 꺼내지 않는 편이 좋습니다. 감정이 가라앉은 저녁 이후에 차분히 전하는 쪽이 훨씬 효과적입니다.",
    "문자나 메시지를 보내기 전에 한 번 더 읽어보시기 바랍니다. 의도와 다르게 읽힐 표현이 있는지 확인한 뒤 보내는 것이 도움이 됩니다.",
    "혼자 있는 시간을 억지로 채우려 하지 마시기 바랍니다. 연락이나 만남을 무리해서 만들기보다 잠깐 거리를 두는 편이 관계에 낫습니다.",
    "상대방이 이상하게 느껴진다면, 상대가 이상한 게 아니라 스스로의 상태가 예민해진 것일 수도 있습니다.\n\n먼저 자신의 감정부터 확인해보시기 바랍니다.",
    "상대 말투가 평소보다 조금 차갑게 느껴지는 순간이 올 수 있습니다. 진짜 의도인지, 그 사람의 컨디션 문제인지 먼저 살펴보고 반응하시기 바랍니다.",
    "눈치를 보느라 못 했던 말이 있다면 저녁에 짧게라도 꺼내보시기 바랍니다. 타이밍이 지나면 더 꺼내기 어려워지는 말들이 있습니다.",
]

# ── 연애운 시간대 가이드 풀 ──
_Z_LOVE_TIME_UP = [
    "💬 오늘의 최적 대화 시간대: 오후 3시~6시 사이가 감수성이 열리는 시간입니다. 이 시간 안에 전하고 싶은 마음을 표현해 보시기 바랍니다.",
    "💬 오늘 저녁 7시 이후에는 편안한 대화 에너지가 흐릅니다. 무거운 주제보다 가벼운 공감 대화부터 시작해 보시기 바랍니다.",
    "💬 오전 중에 연락을 주고받는다면 오늘 하루 관계 에너지가 더 길게 지속됩니다. 짧은 안부 메시지 하나가 하루를 바꿀 수 있습니다.",
]
_Z_LOVE_TIME_WARN = [
    "💬 오후 12시~3시 사이에는 감정 기복이 생기기 쉽습니다. 이 시간대에는 중요한 감정 대화를 피하고 저녁 이후로 미루는 것이 현명합니다.",
    "💬 오늘은 저녁 이후에 오히려 마음이 안정됩니다. 하루 중 가장 솔직한 대화를 나눌 수 있는 시간대이니 참고하시기 바랍니다.",
]

# ── 연애운 마무리 풀 ──
_Z_LOVE_CLOSE_UP = [
    "생각보다 당신 편은 가까이에 있을 수 있습니다. 오늘 작은 용기 하나가 내일의 관계를 바꿔놓을 수 있습니다. 💕",
    "표현하지 않은 마음은 상대에게 닿지 않습니다. 오늘 그 마음을 가장 가벼운 방식으로 한 번 꺼내보시기 바랍니다. 🌸",
    "먼저 연락한 사람이 늘 더 많이 얻습니다. 오늘 그 사람이 당신이어도 괜찮습니다. 💞",
]
_Z_LOVE_CLOSE_WARN = [
    "지금 이 관계가 흔들리는 것 같아도, 오늘 하루 잘 버텨낸 것만으로 이미 충분합니다. 관계는 한 번에 완성되는 것이 아닙니다. 🌿",
    "감정이 요동치는 날일수록 말보다 침묵이 관계를 지킵니다. 오늘의 여유가 내일의 더 깊은 연결이 됩니다. 🌙",
]

# ── 금전운 서론 풀 ──
_Z_MONEY_INTRO_UP = [
    "지출만 보이고 수입이 없는 것 같은 시기가 이어졌을 수 있습니다. 그 흐름이 바뀌는 시점입니다. 오래 미뤄둔 미수금이나 환급금, 정산 내역을 한 번 확인해보시기 바랍니다.",
    "금전과 관련된 연락이나 제안이 온다면 하루 안에 확인해보는 편이 유리합니다. 다만 급하게 결정할 필요는 없습니다. 조건을 살펴본 뒤 판단해도 늦지 않습니다.",
    "막혀있던 수입 루트가 조금씩 열리는 흐름입니다. 혼자 버텨온 시간이 결실로 이어지고 있으니, 포인트 전환이나 캐시백처럼 작은 것도 챙겨두시기 바랍니다.",
]
_Z_MONEY_INTRO_WARN = [
    "충동적으로 무언가를 사고 싶어지는 순간이 올 수 있습니다. 장바구니에 담아두고 하루 지나 다시 확인해보시기 바랍니다. 대부분은 그 사이 마음이 식습니다.",
    "금전 판단력이 흐려지기 쉬운 시기입니다. 큰 결정이나 계약은 잠시 보류해두는 편이 좋습니다. 급해 보이는 제안일수록 신중하게 들여다보시기 바랍니다.",
]

# ── 금전운 상세 조언 풀 ──
_Z_MONEY_DETAIL_UP = [
    "미뤄두었던 환급금이나 포인트 전환, 캐시백 신청을 처리해보시기 바랍니다. 10분 정도의 시간이면 꽤 챙겨지는 시기입니다.",
    "오후쯤 수입과 관련된 메시지나 연락이 올 수 있습니다. 조건을 꼼꼼히 읽어보되, 판단이 서면 굳이 미루지 않아도 괜찮습니다.",
    "부업이나 외부 수입에 대해 막연하게만 생각해왔다면, 정보를 찾아보는 것부터 시작해보시기 바랍니다. 오늘의 검색 한 번이 다음 달의 시작이 될 수 있습니다.",
]
_Z_MONEY_DETAIL_WARN = [
    "오후 3시가 넘어가면 쇼핑 앱을 열고 싶어질 수 있습니다. 지금 사고 싶은 것이 내일도 사고 싶다면, 그때 다시 판단해도 늦지 않습니다.",
    "카드 내역을 한 번 훑어보시기 바랍니다. 쓰지 않는 구독 서비스가 자동으로 빠져나가고 있을 수 있습니다. 한 달 몇 천 원도 일 년이면 꽤 됩니다.",
    "투자나 새로운 금전 계약은 이틀 정도 미뤄보시기 바랍니다. 급해 보이는 제안일수록 천천히 들여다보는 쪽이 안전합니다.",
]

# ── 금전운 시간대 가이드 풀 ──
_Z_MONEY_TIME_UP = [
    "💰 오전 10시에서 오후 1시 사이가 금전 관련 결정을 마무리하기 좋은 시간입니다. 이 시간에 세운 계획은 실행으로 잘 이어집니다.",
    "💰 오후 2시에서 4시 사이, 수익과 관련된 아이디어가 떠오르기 쉬운 시간입니다. 생각이 스치면 바로 메모해두시기 바랍니다.",
]
_Z_MONEY_TIME_WARN = [
    "💰 오후 3시 이후로는 지출 충동이 커지는 시간대입니다. 쇼핑 앱 알림을 꺼두고, 급하지 않은 결제는 다음 날로 넘겨보시기 바랍니다.",
    "💰 점심을 지나면서 금전 판단력이 흐려질 수 있습니다. 중요한 계약이나 결제는 오전 중에 처리하거나 하루 미뤄두시기 바랍니다.",
]

# ── 금전운 마무리 풀 ──
_Z_MONEY_CLOSE_UP = [
    "오늘 챙긴 작은 것들이 모여 단단한 기반이 됩니다. 흐름이 좋을 때 지출도 함께 점검해두는 것이 진짜 재테크입니다. 💛",
    "흐름이 좋을 때 필요한 건 씀씀이를 늘리는 게 아니라, 다음을 준비하는 것입니다. 그 준비 하나만 오늘 해두셔도 충분합니다. 🌟",
]
_Z_MONEY_CLOSE_WARN = [
    "신중하게 움직인 오늘 하루, 그 자체가 최고의 금전 전략입니다. 무리하지 않은 날이 나중에 유리하게 작용합니다. 💚",
    "지금은 지키는 시기입니다. 쌓는 것은 내일부터 해도 늦지 않습니다. 오늘 버텨낸 것으로 충분합니다. 🌿",
]

# ── 직장운 서론 풀 ──
_Z_WORK_INTRO_UP = [
    "오랫동안 보이지 않는 곳에서 해온 것들이 오늘 조금씩 드러나는 날입니다. 누군가의 반응이 평소와 다르게 느껴진다면 그것이 신호입니다. 오늘 한 가지 중요한 일에 집중해 보시기 바랍니다.",
    "오늘 머릿속에서 맴돌던 아이디어가 갑자기 구체화될 수 있습니다. 그 순간 메모부터 하시기 바랍니다. 회의나 미팅이 있다면 평소보다 조금 더 적극적으로 발언해 보시기 바랍니다. 오늘 당신 말에 무게가 있는 날입니다.",
    "업무 흐름이 잘 타는 날입니다. 어렵게 느껴지던 일도 오늘은 생각보다 수월하게 풀릴 수 있습니다. 미루어두었던 중요한 과제가 있다면 오늘 시작하는 것이 맞습니다.",
]
_Z_WORK_INTRO_WARN = [
    "오늘 업무 중 예상하지 못한 변수가 생길 수 있습니다. 당황하지 말고 지금 할 수 있는 것부터 처리하시기 바랍니다. 오늘 할 일 목록을 세 가지로 줄이면 훨씬 수월해집니다.",
    "집중이 잘 안 되는 날입니다. 억지로 짜내려 하기보다 오늘은 정리와 점검 위주로 움직이시기 바랍니다. 그것이 결과적으로 내일의 속도를 높여줍니다.",
]

# ── 직장운 지수 해석 풀 ──
_Z_WORK_SCORE_UP = [
    "오늘 오전이 집중력이 가장 좋은 타이밍입니다. 미루어두었던 보고서나 이메일을 오전 안에 처리하면 오후가 훨씬 가벼워집니다.",
    "회의나 발표가 오늘 잡혀있다면 좋은 상황입니다. 말이 잘 나오는 날입니다. 하려다 멈췄던 말을 오늘 꺼내보시기 바랍니다.",
    "오늘은 조금 더 직접적으로 움직여도 괜찮은 흐름입니다.",
]
_Z_WORK_SCORE_WARN = [
    "오늘은 억지로 성과 내려 하기보다 기존에 하던 것 점검하는 날로 쓰세요. 이런 날 무리하면 실수가 나와요.",
    "집중이 잘 안 되는 날입니다. 오늘 할 일 목록을 세 가지로 줄이고 그것만 완수하는 것을 목표로 삼으시기 바랍니다.",
]

# ── 직장운 상세 조언 풀 ──
_Z_WORK_DETAIL_UP = [
    "오늘 동료나 상사로부터 예상 못한 긍정적인 반응이 올 수 있습니다. 그 순간 겸손하게 받되, 다음 목표도 함께 언급해 보시기 바랍니다. 인상이 훨씬 깊어집니다.",
    "오늘 회의에서 말하려다 멈췄던 아이디어가 있다면 꺼내 보시기 바랍니다. 타이밍을 놓치지 않는 것 자체가 오늘 당신의 가장 큰 강점입니다.",
    "오늘 작은 성과가 생기면 팀과 공유하시기 바랍니다. 혼자 안고 가는 것보다 나눌 때 신뢰가 더 쌓이는 날입니다.",
]
_Z_WORK_DETAIL_WARN = [
    "이메일이나 보고서 발송 전에 한 번 더 확인하시기 바랍니다. 오늘은 작은 오타나 누락이 생기기 쉬운 날입니다. 2분 확인이 나중의 수습 30분을 아껴줍니다.",
    "동료와 의견이 엇갈리는 순간이 오면, 내 주장을 밀어붙이기 전에 '그 방식은 어떤 이유에서입니까?'를 먼저 물어보시기 바랍니다. 오늘 그 한 마디가 갈등을 만들지 않는 열쇠입니다.",
    "중요한 발표나 보고가 오늘로 잡혀 있다면 준비가 조금 더 필요하다고 느껴질 수 있습니다. 그 느낌이 맞습니다. 오늘 오전 안에 한 번 더 점검해 두세요.",
    "오늘 상사나 동료 말투가 유독 날카롭게 느껴지는 순간이 있을 수 있습니다. 그 말투가 나를 향한 건지, 그 사람 상태가 안 좋은 건지 구분하고 반응하시기 바랍니다. 불필요한 감정 소모를 줄여줍니다.",
    "눈치 보느라 못 했던 의견이 있다면 오늘은 메일로 짧게라도 남겨두세요. 말로 꺼내기 어려우면 문서가 대신해줍니다.",
]

# ── 직장운 시간대 가이드 풀 ──
_Z_WORK_TIME_UP = [
    "💼 오늘의 골든타임: 오전 9시~11시 사이가 집중력이 가장 높은 시간대입니다. 중요한 업무와 핵심 판단을 이 시간 안에 마무리하시기 바랍니다.",
    "💼 오후 2시~4시 사이에는 창의적인 아이디어가 활발히 떠오릅니다. 브레인스토밍이나 기획 작업은 이 시간대를 활용해 보시기 바랍니다.",
    "💼 오전 집중 업무, 오후 협업·소통으로 나누면 오늘 하루 생산성이 극대화됩니다. 오늘은 그 패턴이 특히 잘 맞는 날입니다.",
]
_Z_WORK_TIME_WARN = [
    "💼 오후 1시~3시 사이는 집중력이 가장 떨어지는 시간대입니다. 이 시간에는 단순 반복 업무나 정리 작업 위주로 배치하시기 바랍니다.",
    "💼 오늘 오전 업무 리스트를 미리 작성해 두면 흐트러지는 집중력을 잡을 수 있습니다. 3개 이내로 핵심 과제만 뽑아서 하루를 시작하시기 바랍니다.",
]

# ── 직장운 마무리 풀 ──
_Z_WORK_CLOSE_UP = [
    "오늘 만들어낸 작은 성과 하나가 나중에 기회의 문을 여는 열쇠가 됩니다. 오늘 하루도 수고 많으셨어요. 🌟",
    "남들 눈에 안 보이는 데서 해온 것들이 오늘 조금씩 보이기 시작합니다. 그게 쌓인 거예요. 💼",
]
_Z_WORK_CLOSE_WARN = [
    "쉽지 않은 날이었을 것입니다. 그래도 오늘 하루 버텨낸 것, 정말 잘하셨습니다. 내일은 다를 것입니다. 🌿",
    "모든 날이 빛날 수는 없습니다. 오늘 같은 날이 있어야 좋은 날의 가치가 더 크게 느껴집니다. 오늘은 충분히 쉬어가세요. 💙",
]
_Z_AVOID_ACTIONS = [
    ["멀티태스킹 강행", "피곤한 상태의 중요 대화", "감정 올라올 때 즉각 반응"],
    ["결론 없는 장시간 회의 참석", "새벽까지 무리한 야근", "억지로 흥미 만들기"],
    ["장바구니 결제 바로 누르기", "중요한 약속 충동 취소", "남 험담에 동조하기"],
    ["수면 부족 강행", "에너지 없을 때 설득 시도", "처음 만난 자리에서 큰 약속하기"],
    ["오전 중 중요 결정 미루기", "불필요한 SNS 논쟁 참여", "피로 상태에서 새 프로젝트 수락"],
    ["빈속에 중요한 대화하기", "충분한 정보 없이 팀 합류", "감정적인 메시지 전송"],
    ["혼자 모든 것 해결하려 하기", "계획 없이 큰 지출 시작", "타이밍 놓친 사과 미루기"],
    ["집중 필요한 작업 중 멀티태스킹", "무리한 약속 수락", "에너지 쏟은 후 바로 판단"],
]
_Z_CHEER = [
    "오늘 쉽지 않다는 것을 압니다. 그래도 이미 충분히 잘 해내고 있습니다. 조금씩, 천천히 나아가시기 바랍니다. ✨",
    "완벽하지 않아도 됩니다. 지금 하고 있는 것들이 쌓여서 자신만의 길이 됩니다. 그 과정을 믿으시기 바랍니다. 🌟",
    "힘든 날일수록 자신에게 너그러워져도 됩니다. 당신이 생각하는 것보다 훨씬 잘 버티고 있습니다. 오늘도 응원합니다. 💫",
    "작은 걸음이 결국 큰 변화를 만듭니다. 조급해하지 말고 지금 이 순간에 집중해 보시기 바랍니다. 🌙",
    "당신 곁에 좋은 기운이 흐르고 있습니다. 눈에 보이지 않아도 분명히 쌓이고 있으니, 오늘도 힘내시기 바랍니다. ⭐",
]

# ── 오늘의 핵심 키워드 — 연애·금전·직장 세 갈래를 하나의 주제로 묶는 장치 ──
# (word1: 관계·감정 쪽에서 드러나는 결, word2: 금전·직장 쪽에서 드러나는 결)
_Z_KEYWORD_PAIRS_UP = [
    ("연결", "정리"), ("표현", "도전"), ("시작", "집중"),
    ("신뢰", "용기"), ("소통", "정돈"),
]
_Z_KEYWORD_PAIRS_WARN = [
    ("정비", "기다림"), ("여백", "점검"), ("거리두기", "회복"),
    ("신중함", "정돈"), ("속도 조절", "점검"),
]


def build_zodiac_post(z, today_str):
    fortune_raw = zodiac_fortune(z['kr'])
    rating      = stars()
    card_id     = f"fc-{z['en']}"

    kst_now    = now_kst()
    today_dot  = kst_now.strftime("%Y년 %-m월 %-d일")
    today_sync = today_dot  # 0 없는 표기로 통일 (기존엔 %m월 %d일로 0이 붙었음)

    raw_total, raw_money, raw_health, raw_love = pick_score(z['kr'])
    total, money, health, love, calc_html = _apply_adjustments(
        raw_total, raw_money, raw_health, raw_love
    )
    _, signal_kw = _zodiac_seo_title(z['kr'], today_dot, total, money, health, love)
    title = f"{z['kr']} {today_sync} 오늘의 운세 | {signal_kw}"

    lucky_item   = pick_lucky_item(z['kr'])
    lucky_color  = pick_color()
    lucky_number = pick_number()
    color_guide  = get_color_guide(lucky_color)
    item_guide   = get_item_guide(lucky_item)

    paras = _split_fortune_sections(fortune_raw)
    def _para(idx, fallback=""):
        if not paras:
            return fallback
        # 인덱스가 범위 내면 그 문장, 초과하면 인덱스 순환(반복 방지)
        return paras[idx % len(paras)]

    real_detail_html = _get_zodiac_real_detail_html(z['kr'], lucky_color)

    # ── 운세 지수 (score_html — fortune.html 연동용) ──
    total_color, total_level = _zodiac_score_badge(total)
    money_color, money_level = _zodiac_score_badge(money)
    love_color,  love_level  = _zodiac_score_badge(love)
    work_score = round((total + health) / 2)
    work_color, work_level   = _zodiac_score_badge(work_score)

    score_html = f'''
<div style="display:none" aria-hidden="true">
<div class="card" style="background:#f8f0ff">
  <span class="badge">📊 오늘의 운세 지수 · <strong style="color:#6c3483">{signal_kw}</strong></span>
  <div style="margin-top:12px">
    {_zodiac_score_bar("종합운","🌟",total)}
    {_zodiac_score_bar("금전운","💰",money)}
    {_zodiac_score_bar("건강운","💪",health)}
    {_zodiac_score_bar("애정운","❤️",love)}
  </div>
</div>
</div>'''

    # ── 피해야 할 행동 ──
    avoid_list = random.choice(_Z_AVOID_ACTIONS)
    avoid_items_html = "".join(
        f'<div style="display:flex;align-items:center;gap:8px;padding:7px 0;' +
        f'border-bottom:1px solid #fee2e2;font-size:13px;color:#555">' +
        f'<span style="color:#dc2626;font-weight:700;flex-shrink:0">✕</span>{item}</div>'
        for item in avoid_list
    )

    # ── 별과띠가만나는시간 방식 — 하나의 흐르는 스토리 ──
    # 재료 준비
    kst_day = kst_now.day
    _Z_EMPATHY_LOCAL = {
        "양자리":     "시작하고 싶습니다. 그런데 손이 가지 않습니다. 에너지가 너무 커서 어디서 시작해야 할지 방향을 못 정한 것입니다.",
        "황소자리":   "계속 하고 있습니다. 그런데 이 방향이 맞는지 모르겠습니다. 그 의심이 오늘 더 크게 느껴지는 날입니다.",
        "쌍둥이자리": "이것도 하고 싶고, 저것도 하고 싶습니다. 결국 오늘도 아무것도 완성하지 못할 것 같은 날입니다.",
        "게자리":     "말하고 싶은 것이 있습니다. 그런데 말해봐야 달라질 것이 없을 것 같습니다. 그래서 오늘도 참고 있습니다.",
        "사자자리":   "열심히 하고 있습니다. 아무도 모르는 것 같습니다. 그게 오늘 유독 크게 느껴지는 날입니다.",
        "처녀자리":   "완벽하게 하고 싶습니다. 그래서 시작을 못 하고 있습니다. 오늘도 그 패턴이 반복되고 있습니다.",
        "천칭자리":   "마음에 걸리는 것이 있습니다. 말하기가 어렵습니다. 오늘 그 무게가 특히 크게 느껴지는 날입니다.",
        "전갈자리":   "다 보입니다. 상대방이 무슨 생각을 하는지, 무엇을 원하는지. 그게 오늘은 오히려 피곤한 날입니다.",
        "사수자리":   "바꾸고 싶습니다. 그런데 어디서 시작해야 할지 모르겠습니다. 그 막막함이 오늘 더 크게 느껴지는 날입니다.",
        "염소자리":   "계속 하고 있습니다. 결과가 안 보입니다. 오늘은 그 기다림이 특히 길게 느껴지는 날입니다.",
        "물병자리":   "맞추자니 답답합니다. 벗어나자니 두렵습니다. 그 사이에서 오늘 하루를 보내고 있습니다.",
        "물고기자리": "남을 챙겼습니다. 오늘도, 어제도, 그제도. 그런데 정작 자신은 언제 챙겼는지 기억이 나지 않습니다.",
    }
    empathy = _Z_EMPATHY_LOCAL.get(z['kr'], "")

    # 별자리 특성 정보
    z_info     = ZODIAC_INFO.get(z['kr'], {})
    z_tip      = z_info.get("tip", "")
    z_compat   = z_info.get("compatible", "")
    z_elem     = z_info.get("element", "")
    z_ruler    = z_info.get("ruler", "")

    # 흐름 레벨
    def _flow(score):
        if score >= 80: return "오늘 흐름이 잘 열려 있는 날입니다."
        if score >= 65: return "안정적인 흐름의 날입니다."
        if score >= 50: return "잔잔하게 지나가는 날입니다."
        return "신중하게 움직이는 것이 좋은 날입니다."

    # 인과 연결 브릿지 (총운→연애→금전→직장)
    # ※ "오늘"은 서두(총운 문단)에서 이미 제시했으므로 브릿지 문장에서는 반복하지 않음
    _love_bridges = [
        "그 흐름이 관계에서 가장 먼저 나타납니다.",
        f"{z['kr']}의 에너지는 사람과의 연결에서 가장 먼저 드러납니다.",
        "그리고 그 에너지는 관계 쪽에서 구체적으로 작동합니다.",
        "이 흐름이 연애와 관계에서 어떻게 나타나는지 살펴보면,",
        f"같은 흐름이 {z['kr']}의 관계에도 영향을 줍니다.",
    ]
    _money_bridges = [
        "그 흐름은 금전에서도 같은 방향으로 이어집니다.",
        "이 에너지가 돈과 재물 쪽에서는 이렇게 나타납니다.",
        "관계의 흐름이 정리되면 금전 방향도 같은 곳을 가리킵니다.",
        "그리고 돈과 재물 흐름도 이 방향과 연결되어 있습니다.",
        "이 에너지는 금전 쪽에서도 비슷하게 작동합니다.",
    ]
    _work_bridges = [
        "마지막으로 일과 직장에서 이 흐름이 마무리됩니다.",
        "그 에너지가 일에서 어떻게 완성되는지가 마지막 방향입니다.",
        f"{z['kr']}의 직장 흐름도 같은 맥락에서 봐야 합니다.",
        "그리고 일과 업무에서 이 흐름이 이렇게 완성됩니다.",
        "하루의 에너지는 일에서 가장 잘 발휘됩니다.",
    ]

    lb = _love_bridges[kst_day % len(_love_bridges)]
    mb = _money_bridges[(kst_day+1) % len(_money_bridges)]
    wb = _work_bridges[(kst_day+2) % len(_work_bridges)]

    # 연애·금전·직장 세부 문장
    love_is_up  = love  >= 70
    money_is_up = money >= 70
    work_is_up  = work_score >= 70

    love_intro  = random.choice(_Z_LOVE_INTRO_UP   if love_is_up  else _Z_LOVE_INTRO_WARN)
    love_detail = random.choice(_Z_LOVE_DETAIL_UP  if love_is_up  else _Z_LOVE_DETAIL_WARN)
    love_close  = random.choice(_Z_LOVE_CLOSE_UP   if love_is_up  else _Z_LOVE_CLOSE_WARN)

    money_intro  = random.choice(_Z_MONEY_INTRO_UP  if money_is_up else _Z_MONEY_INTRO_WARN)
    money_detail = random.choice(_Z_MONEY_DETAIL_UP if money_is_up else _Z_MONEY_DETAIL_WARN)
    money_close  = random.choice(_Z_MONEY_CLOSE_UP  if money_is_up else _Z_MONEY_CLOSE_WARN)

    work_intro  = random.choice(_Z_WORK_INTRO_UP   if work_is_up  else _Z_WORK_INTRO_WARN)
    work_detail = random.choice(_Z_WORK_DETAIL_UP  if work_is_up  else _Z_WORK_DETAIL_WARN)
    work_close  = random.choice(_Z_WORK_CLOSE_UP   if work_is_up  else _Z_WORK_CLOSE_WARN)

    # 행동 제안 (별과띠가만나는시간 goal_prose 방식)
    _actions = [
        f"오늘 {z['kr']}에게 필요한 것은 딱 하나입니다. {z_tip}" if z_tip else f"오늘 하나만 선택하고 그것에 집중하시기 바랍니다.",
        f"오늘 {z['kr']}의 흐름에서 가장 중요한 것은 시작입니다. 복잡하게 생각하지 않아도 됩니다.",
        f"오늘은 이것 하나만 실천해보시기 바랍니다. 나머지는 내일 이어도 됩니다.",
        f"오늘의 방향이 이 흐름에 있습니다. 지금 가장 자연스럽게 오는 것을 따라가시기 바랍니다.",
    ]
    action = _actions[kst_day % len(_actions)]

    # 오늘의 핵심 키워드 — 연애·금전·직장 세 갈래를 하나의 주제로 묶는 문장
    _kw_pool   = _Z_KEYWORD_PAIRS_UP if total >= 65 else _Z_KEYWORD_PAIRS_WARN
    kw_pair    = _kw_pool[kst_day % len(_kw_pool)]
    keyword_line = f"오늘의 핵심 키워드는 '{kw_pair[0]}{_gwa(kw_pair[0])} {kw_pair[1]}'입니다."
    keyword_tie  = f"연애에서는 {kw_pair[0]}{_euro(kw_pair[0])}, 금전과 일에서는 {kw_pair[1]}{_euro(kw_pair[1])} 같은 흐름이 이어지고 있습니다."

    # ③ 고유성 강화 — grow_fortune.yml이 매달 확장하는 zodiac_fortune_1000.csv에서
    # 타입별(총운/애정운/금전운/직장운) 문장을 하나씩 추가로 뽑아온다 (API 비용 없음)
    _z_total_extra = zodiac_fortune_by_type(z['kr'], '총운',   kst_day)
    _z_love_extra  = zodiac_fortune_by_type(z['kr'], '애정운', kst_day)
    _z_money_extra = zodiac_fortune_by_type(z['kr'], '금전운', kst_day)
    _z_work_extra  = zodiac_fortune_by_type(z['kr'], '직장운', kst_day)

    # 오늘 하나만 (엔딩 박스)
    _ze = _z_endings[kst_now.day % len(_z_endings)]
    # 별자리별 명언 — 오늘 날짜 시드 기반
    _zq  = pick_quote_for(z['kr'], kst_day)
    _zq_html = _quote_bridge_html(_zq, color="#7c3aed", light="#faf5ff")

    # ── 하나의 흐르는 스토리 HTML (별과띠가만나는시간 방식) ──
    story_html = f'''
<div style="font-family:'Noto Serif KR',Georgia,serif;max-width:660px;margin:0 auto">

  <div class="z-today">
    <span class="z-today-label">💭 오늘의 핵심 메시지</span>
    <p>{empathy}</p>
  </div>

  <!-- fortune.html 파서 연동용 히든 마커 -->
  <div style="display:none" aria-hidden="true">오늘의 흐름</div>

  <!-- ① 3줄 핵심 요약 (SEO 개선안 ①) -->
  <div class="z-summary" style="background:#f5f3ff;border:1px solid #ddd6fe;border-radius:14px;padding:16px 20px;margin:0 0 20px;font-size:14px;line-height:1.85;color:#4c1d95;word-break:keep-all">
    <strong style="font-size:12px;letter-spacing:.3px">📌 {z['kr']} {today_dot} 한눈에 보기</strong>
    <p style="margin:8px 0 0">· 오늘의 총운 &nbsp;{total}점 · {_flow(total)}</p>
    <p style="margin:4px 0 0">· 핵심 키워드 &nbsp;{kw_pair[0]}{_gwa(kw_pair[0])} {kw_pair[1]}</p>
    <p style="margin:4px 0 0">· 실천 포인트 &nbsp;{action}</p>
  </div>

  <div style="font-family:'Noto Serif KR',Georgia,serif">

    <!-- ② 총운에도 h2 소제목 부여 (SEO 개선안 ②) — 기존 미사용 CSS(.z-section.health) 재활용 -->
    <div class="z-section health">
      <h2><span class="z-icon">🌟</span> {z['kr']} 오늘의 총운</h2>
      <p>{random.choice(_Z_TOTAL_INTRO_UP if total >= 65 else _Z_TOTAL_INTRO_WARN)}</p>
      <p style="font-size:13px;font-weight:700;color:#7c3aed;margin-bottom:0">{keyword_line}</p>
      <!-- ③ 고유성 강화: 매일 실제로 바뀌는 계산값을 그대로 노출 (SEO 개선안 ③, API 비용 없음) -->
      <p style="font-size:12px;color:#6d28d9;margin:6px 0 0">오늘 지수 — 애정 {love}점 · 금전 {money}점 · 업무 {work_score}점 (100점 만점)</p>
      {f'<p style="font-size:13px;color:#4c1d95;margin-top:8px">{_z_total_extra}</p>' if _z_total_extra else ''}
    </div>

    <div class="z-divider">✦</div>

    <div class="z-section love">
      <h2><span class="z-icon">💑</span> {z['kr']} 애정운 · 관계</h2>
      <p class="z-bridge">{lb}</p>
      <p>{love_intro}<br>{love_detail}</p>
      {f'<p style="font-size:13px;color:#9f1239">{_z_love_extra}</p>' if _z_love_extra else ''}
    </div>

    <div class="z-section money">
      <h2><span class="z-icon">💰</span> {z['kr']} 금전운</h2>
      <p class="z-bridge">{mb}</p>
      <p>{money_intro}<br>{money_detail}</p>
      {f'<p style="font-size:13px;color:#78350f">{_z_money_extra}</p>' if _z_money_extra else ''}
    </div>

    <div class="z-section work">
      <h2><span class="z-icon">💼</span> {z['kr']} 업무운</h2>
      <p class="z-bridge">{wb}</p>
      <p>{work_intro}<br>{work_detail}</p>
      {f'<p style="font-size:13px;color:#1e3a8a">{_z_work_extra}</p>' if _z_work_extra else ''}
    </div>

    <p style="margin:1.2em 0;font-size:13px;color:#6b7280;word-break:keep-all">{keyword_tie}</p>

    <p style="margin:0 0 1.4em 0;font-size:14px;line-height:1.9;color:#374151;word-break:keep-all">{pick_insight_bridge(kst_day)}</p>

  </div>

  <div class="z-quote-block">
    <p style="font-size:13px;color:#9d8bc7;margin:0 0 1rem;word-break:keep-all">{pick_human_bridge(kst_day, "zodiac", _zq.get("category","인생"))}</p>
    <h3 class="z-quote-label">📖 오늘 이 흐름에 어울리는 말</h3>
    <p class="z-quote-text">"{_zq["quote"]}"</p>
    <p class="z-quote-author">— {_zq["author"]} ({_zq["profession"]})</p>
    <p style="font-size:13px;line-height:1.9;color:#374151;margin:0 0 1rem;word-break:keep-all">{_zq["apply"]}</p>
    <p style="font-size:13px;line-height:1.9;color:#5b21b6;margin:0;word-break:keep-all">{_zq["meaning"]}</p>
  </div>

  <div style="background:none;padding:0;margin:1.4rem 0 0">
    <p style="font-size:15px;line-height:2.0;color:#374151;font-weight:500;margin:0 0 0.8rem;word-break:keep-all">{_ze[0]}</p>
    <p style="font-size:14px;line-height:1.95;color:#6d28d9;margin:0 0 1.4rem;word-break:keep-all">{_ze[1]}</p>
    <p style="font-size:13px;line-height:2.0;color:#9ca3af;margin:1.6rem 0 0;word-break:keep-all">{pick_farewell_bridge(kst_day, "daily")}</p>
  </div>

</div>'''

    # SEO 키워드
    kw_list = [
        z['kr'], f"{z['kr']} 오늘운세", f"{z['kr']} 운세",
        f"{z['kr']} 오늘의운세", f"{z['kr']} {today_dot}",
        f"{z['kr']} 별자리운세", f"{z['kr']} 금전운", f"{z['kr']} 연애운",
        f"{z['kr']} 직장운", f"{z['date']} 별자리",
        "오늘의운세", "별자리운세", "무료운세", "별자리오늘",
        f"{z['kr']} 특징", f"{z['kr']} 성격", f"{z['kr']} 궁합",
        f"{z['kr']} 조언",
    ]
    kw_list += pick_seo_keywords(z['kr'], kst_day)
    if z_compat:
        for comp in z_compat.replace(" ","").split(","):
            kw_list.append(f"{z['kr']} {comp} 궁합")
    tag_html = "".join(f'<span class="tag">{t}</span>' for t in kw_list)

    content = f"""{style()}
<div class="wrap">
  <div class="hero">
    <h2>{z['emoji']} {z['kr']} 오늘의 운세</h2>
    <p>{today_sync} · {z['date']}</p>
    <div style="margin-top:10px;display:inline-block;background:rgba(255,255,255,0.2);
                padding:4px 14px;border-radius:20px;font-size:13px;font-weight:700">
      {signal_kw}
    </div>
  </div>

  {post_img('zodiac', f"{z['kr']} 오늘의 운세")}

  <!-- 별자리 고유 정보 (프로필로 첫머리에 배치) -->
  {zodiac_info_card(z['kr'], z['emoji'])}

  <!-- 하나의 흐르는 스토리 -->
  {story_html}


  <!-- 운세 지수 바 (fortune.html 연동용) -->
  {score_html}

  <!-- SEO 키워드 -->
  <div class="card"><span class="badge">🔍 관련 키워드</span>
    <div class="tag-cloud">{tag_html}</div>
  </div>

  <!-- 관련 콘텐츠 링크 -->
  {related_content_links("별자리운세")}

  {site_link()}
  {comment_prompt("zodiac")}
  <div class="meta"><p>{z['kr']} ({z['date']})</p><p>※ 재미로 보는 운세 콘텐츠입니다</p></div>
</div>"""
    search_description = _plain(
        f"{z['kr']} {today_dot} 오늘의 운세 — {signal_kw}. "
        f"애정 {love}점·금전 {money}점·업무 {work_score}점. {action}", 155
    )
    try:
        _yyyy, _mm, _dd = kst_now.strftime("%Y"), kst_now.strftime("%m"), kst_now.strftime("%d")
        _slug = f"02{_ZODIAC_CODE.get(z['kr'], '00')}-{_yyyy}-{_mm}-{_dd}"
        _FORTUNE_FEED["star"][z['kr']] = {
            "text": search_description,
            "full": _plain_paragraphs(story_html),
            "message": _extract_fortune_message(story_html),
            "sections": _extract_fortune_sections(story_html),
            "quote": _extract_fortune_quote(story_html),
            "luckyItem": lucky_item,
            "luckyColor": lucky_color,
            "url": f"https://www.dailyhoroblog.com/{_yyyy}/{_mm}/{_slug}.html",
        }
    except Exception:
        pass
    return title, content, ["별자리운세", z['kr'], "운세", "오늘운세", "noindex-daily"], search_description


_C_TITLE_MONEY  = ["금전운과 지출 관리 포인트", "금전운과 정리할 것", "금전운·소비 습관 점검", "금전운과 판단 기준"]
_C_TITLE_LOVE   = ["애정운과 관계 변화", "애정운·인간관계 흐름 분석", "애정운과 소통 포인트", "애정운과 감정 흐름 정리"]
_C_TITLE_HEALTH = ["컨디션과 회복 타이밍", "건강 흐름과 에너지 관리", "몸과 마음의 신호 점검", "컨디션 관리 포인트"]
_C_TITLE_TOTAL  = ["전체 운세 흐름 정리", "금전·건강·관계 흐름 분석", "하루 흐름과 균형 포인트", "오늘의 흐름과 타이밍"]
_C_TITLE_WARN   = ["조심해야 할 순간 정리", "신중함이 필요한 이유", "속도 조절 포인트", "감정 기복 대처법"]

def _chinese_seo_title_keyword(total, money, health, love):
    """띠운세 제목용 SEO 조합형 키워드 — 공식 D 구조 적용
    (예: '개띠 오늘의 운세 | 금전운과 지출 관리 포인트') — '흐름 좋음 ↑'·'주의 ▼' 같은
    기호·약한 표현 대신 검색 조합형(long-tail) 키워드를 사용한다.
    """
    scores = {"money": money, "love": love, "health": health}
    top_key = max(scores, key=scores.get)
    avg = (total + money + love) / 3

    if avg <= 55:
        return random.choice(_C_TITLE_WARN)
    if top_key == "money" and money >= 75:
        return random.choice(_C_TITLE_MONEY)
    if top_key == "love" and love >= 75:
        return random.choice(_C_TITLE_LOVE)
    if top_key == "health" and health >= 75:
        return random.choice(_C_TITLE_HEALTH)
    return random.choice(_C_TITLE_TOTAL)


def build_chinese_post(c, today_str):
    fortune = chinese_fortune(c['en'])

    kst_now  = now_kst()
    today_sync = kst_now.strftime("%Y년 %-m월 %-d일")  # 0 없는 표기 ("9월 26일")
    kst_day  = kst_now.day

    # peak_tip, low_tip — 시간대 제외하고 내용(tip)만 활용
    _cz_row = chinese_zodiac[chinese_zodiac['animal_zodiac'] == c['en']]
    _peak_tip = ''
    _low_tip  = ''
    if not _cz_row.empty:
        _sample = _cz_row.sample(1, random_state=kst_now.day + 7)
        if 'peak_tip' in _cz_row.columns:
            _peak_tip = _to_formal(str(_sample['peak_tip'].iloc[0]))
        if 'low_tip' in _cz_row.columns:
            _low_tip  = _to_formal(str(_sample['low_tip'].iloc[0]))
    rating  = stars()
    card_id = f"fc-{c['en']}"

    raw_total, raw_money, raw_health, raw_love = pick_score(c['kr'])
    total, money, health, love, calc_html = _apply_adjustments(
        raw_total, raw_money, raw_health, raw_love
    )

    signal = _chinese_seo_title_keyword(total, money, health, love)
    title  = f"{c['kr']} {today_sync} 오늘의 운세 | 띠운세 {signal}"

    # 출생연도별 운세
    # (사람용: 산문 / 기계용: fortune.html parseFortune_Chinese 신규조 — display:flex 행)

    # 띠별 행동 팁 풀 — 날짜 시드로 순환
    _YEAR_ACTION_TIPS = {
        'rat':      ["오전에는 정보를 그러모으는 데 집중하고, 결론은 조금 더 기다려보시기 바랍니다.",
                     "빠른 판단보다 한 번 더 살피는 쪽이 지금은 더 나은 선택일 수 있습니다.",
                     "메모 한 줄이 나중에 생각보다 큰 차이를 만들어줄지도 모릅니다.",
                     "중요한 결정이라면 오후까지 미뤄두고 충분히 따져보시기 바랍니다.",
                     "여러 선택지가 있다면 가장 안전한 쪽부터 건드려보는 것도 방법입니다.",
                     "작게 시작하는 쪽이 의외로 더 빠르게 진전을 만들어줍니다.",
                     "문득 떠오른 사람에게 먼저 연락해보는 것, 관계를 살리는 방법이 될 수 있습니다."],
        'ox':       ["속도보다는 정확성을 먼저 챙기시기 바랍니다.",
                     "계획을 세우고 하나씩 처리하면 에너지가 덜 흩어집니다.",
                     "꾸준함이야말로 지금 가장 강한 무기입니다.",
                     "무리하지 않고 자신의 속도를 지키는 것이 좋겠습니다.",
                     "작은 진전도 충분히 의미 있는 전진입니다.",
                     "기초를 다지는 시간이 나중에 큰 성과로 이어질 수 있습니다.",
                     "오후에는 서두르지 말고 한 발씩 신중하게 나아가시기 바랍니다."],
        'tiger':    ["에너지가 강한 만큼 방향부터 먼저 정해두시기 바랍니다.",
                     "먼저 나서는 쪽이 지금은 더 유리한 흐름입니다.",
                     "결단이 필요한 순간이라면 망설이지 않아도 좋습니다.",
                     "열정을 한 곳에 모으면 성과로 이어질 가능성이 큽니다.",
                     "직접 확인하고 직접 처리하는 편이 마음이 편할 것입니다.",
                     "앞장서는 태도가 신뢰를 높이는 방법이 될 수 있습니다.",
                     "잠시라도 즉각적인 행동이 오늘 기회를 만들어줄 수 있습니다."],
        'rabbit':   ["세심한 배려가 관계를 한층 더 깊게 만들어줄 수 있습니다.",
                     "상대의 말을 끝까지 들어주는 것만으로 충분할 때가 있습니다.",
                     "작은 친절 하나가 오래 기억에 남는 법입니다.",
                     "갈등이 있다면 미루기보다 직접 대화로 풀어보시기 바랍니다.",
                     "먼저 다가가는 쪽이 관계를 회복하는 더 빠른 길일 수 있습니다.",
                     "주변을 살피는 마음은 결국 자신에게도 돌아옵니다.",
                     "온화한 태도가 오늘은 가장 강한 설득력이 될 수 있습니다."],
        'dragon':   ["카리스마를 앞세우기보다 팀을 이끄는 방향으로 풀어보시기 바랍니다.",
                     "큰 그림을 그리는 동시에 디테일도 놓치지 않아야 합니다.",
                     "자신감 있게 나아가되, 주변의 의견도 한 번 들어보시기 바랍니다.",
                     "결단력이 강점으로 작용하는 시기이니 미루지 않아도 됩니다.",
                     "중심을 잡고 이끄는 역할이 지금은 자연스럽게 어울립니다.",
                     "먼저 움직이면 주변이 따라오는 흐름이 만들어질 수 있습니다.",
                     "열정을 구체적인 계획으로 옮겨보는 것, 오늘 해볼 만한 일입니다."],
        'snake':    ["직감을 믿되 사실도 함께 확인해두시기 바랍니다.",
                     "깊이 생각하고 천천히 말하는 쪽이 더 효과적일 수 있습니다.",
                     "불필요한 정보는 걸러내고 핵심에만 집중해보시기 바랍니다.",
                     "신중하게 관찰하는 태도, 지금 가장 큰 강점이 될 수 있습니다.",
                     "느리게 가더라도 확실하게 마무리 짓는 편이 낫습니다.",
                     "말 한마디를 아끼는 쪽이 오히려 신뢰를 더 쌓아줍니다.",
                     "문득 떠오른 통찰을 행동으로 옮겨보기 좋은 시기입니다."],
        'horse':    ["에너지를 여러 곳에 나누지 말고 하나에 모아보시기 바랍니다.",
                     "자유로운 방식이 지금은 더 좋은 결과를 만들어줄 수 있습니다.",
                     "속도감을 살리되 중간에 한 번 방향을 점검해보시기 바랍니다.",
                     "열정이 강한 만큼 무리하지 않도록 스스로 살펴보시기 바랍니다.",
                     "새로운 시도가 오늘은 좋은 자극이 되어줄 수 있습니다.",
                     "움직이면서 답을 찾아가는 방식도 나쁘지 않습니다.",
                     "직접 경험해보는 것이 가장 빠른 배움이 될 수 있습니다."],
        'sheep':    ["부드러운 방식이 오늘은 가장 강한 설득이 될 수 있습니다.",
                     "주변의 감정을 살피는 마음이 관계를 더 좋게 만들어줍니다.",
                     "먼저 베푸는 것이 결국 더 큰 것으로 돌아올 수 있습니다.",
                     "온화한 태도로 다가가면 어려운 상황도 풀릴 여지가 있습니다.",
                     "혼자보다는 협력하는 쪽이 훨씬 큰 성과로 이어질 수 있습니다.",
                     "타인의 입장에서 한 번 생각해보면 답이 보일 수도 있습니다.",
                     "따뜻한 말 한마디가 관계의 전환점이 되어줄 수 있습니다."],
        'monkey':   ["창의적으로 접근하면 막혔던 일이 풀릴 가능성이 있습니다.",
                     "유머와 재치가 분위기를 바꾸는 힘이 되어줄 수 있습니다.",
                     "여러 방법을 시도해보기 좋은 날입니다.",
                     "빠른 판단력이 강점이니 믿고 실행해보시기 바랍니다.",
                     "새로운 각도에서 문제를 바라보면 해결책이 보일 수 있습니다.",
                     "떠오른 아이디어는 잠시라도 바로 기록해두시기 바랍니다.",
                     "적응력이 지금 가장 큰 무기가 되어줄 수 있습니다."],
        'rooster':  ["꼼꼼하게 확인하는 습관이 실수를 줄여줄 수 있습니다.",
                     "계획대로 하나씩 처리하는 편이 지금은 최선일 수 있습니다.",
                     "정확한 정보를 바탕으로 판단해보시기 바랍니다.",
                     "디테일을 놓치지 않는 태도가 성과로 이어질 수 있습니다.",
                     "준비한 만큼 결과가 따라오는 시기입니다.",
                     "체계적으로 움직이면 에너지 낭비를 줄일 수 있습니다.",
                     "작은 것 하나도 놓치지 않는 꼼꼼함이 오늘은 빛을 발할 수 있습니다."],
        'dog':      ["기다리기보다 먼저 손을 내밀면 예상보다 따뜻한 답을 받을 수도 있습니다.",
                     "의리를 지키는 순간들이 쌓여 나중에 더 큰 신뢰로 돌아옵니다.",
                     "숨김없는 한마디가 관계를 뜻밖에 더 단단하게 만들어줄 수 있습니다.",
                     "누군가를 지키는 역할이 오늘은 자연스럽게 당신 몫으로 돌아올 수 있습니다.",
                     "혼자 버티기보다 곁에 사람을 두는 쪽이 오늘은 훨씬 든든합니다.",
                     "꾸미지 않은 진심이 오늘은 그 어떤 말보다 강한 설득력이 됩니다.",
                     "팀을 위해 먼저 움직여보는 것, 오늘은 그것도 나쁘지 않은 선택입니다."],
        'pig':      ["베푸는 마음이 주변을 따뜻하게 만들어줄 수 있습니다.",
                     "여유를 갖고 즐기는 쪽이 오히려 더 좋은 결과로 이어질 수 있습니다.",
                     "낙천적인 시각이 어려운 상황을 조금 가볍게 만들어줍니다.",
                     "솔직하게 마음을 표현하면 관계가 한층 깊어질 수 있습니다.",
                     "소소한 행복을 발견하는 것만으로 하루가 풍요로워질 수 있습니다.",
                     "지갑을 열기 전, 한 번쯤 더 생각해보시기 바랍니다.",
                     "주변의 소중함을 새삼 느끼게 되는 시기일 수 있습니다."],
    }

    action_pool = _YEAR_ACTION_TIPS.get(c['en'], ["오늘 하루를 차분히 정리하시기 바랍니다."] * 7)
    year_section_html = "".join(
        f'<div style="display:flex;gap:8px;font-size:13px;color:#374151;padding:4px 0">'
        f'<b style="flex-shrink:0">{yr}년생</b>'
        f'<div>{birth_year_fortune(c["en"], yr)} {action_pool[(kst_day + idx) % len(action_pool)]}</div>'
        f'</div>'
        for idx, yr in enumerate(c['years'])
    )

    # 궁합
    compat = get_compat(c['en'])
    best_compat  = compat.get('best',  (''  , '', '오늘 주변 사람 중 말이 잘 통하는 사람을 찾아보시기 바랍니다.'))
    avoid_compat = compat.get('avoid', ('', '', '감정적으로 걸리는 대화는 오늘 저녁 이후로 미루시기 바랍니다.'))

    # score_html (fortune.html 연동)
    score_html = f'''<div style="display:none" aria-hidden="true">
<div class="card" style="background:#fff8ee">
  <span class="badge">📊 오늘의 운세 지수</span>
  <div style="margin-top:12px">
    {_zodiac_score_bar("종합운","🌟",total)}
    {_zodiac_score_bar("금전운","💰",money)}
    {_zodiac_score_bar("건강운","💪",health)}
    {_zodiac_score_bar("애정운","❤️",love)}
  </div>
</div></div>'''

    # ── 별과띠가만나는시간 방식 — 하나의 흐르는 스토리 ──

    # 공감층 (띠별 고유 감각)
    _C_EMPATHY_LOCAL = {
        "쥐띠":   "정보는 충분합니다. 그런데 실행이 안 됩니다. 오늘도 그 패턴이 반복되고 있습니다.",
        "소띠":   "묵묵히 하고 있습니다. 결과가 없습니다. 오늘은 그 기다림이 특히 무겁게 느껴지는 날입니다.",
        "호랑이띠": "힘은 있습니다. 그런데 어디로 써야 할지 모르겠습니다. 오늘 그 에너지가 방향 없이 맴돌고 있습니다.",
        "토끼띠": "여러 가지를 동시에 진행하다 완성에 이르지 못한 느낌이 드는 날입니다.",
        "용띠":   "에너지는 넘치지만 어디에 써야 할지 모르는 날입니다.",
        "뱀띠":   "흐름이 보이지만 확신을 갖기 어려운 날입니다.",
        "말띠":   "전하고 싶은 말이 있으나 적절한 타이밍을 찾지 못하고 있는 날입니다.",
        "양띠":   "타인을 배려하는 데 집중하다 스스로가 뒷전이 된 날들이 쌓인 상태입니다.",
        "원숭이띠": "성과를 보여주고 싶지만 타이밍을 잡지 못하고 있는 날입니다.",
        "닭띠":   "아직 준비가 덜 됐습니다. 오늘도 그렇게 생각합니다. 어제도 그렇게 생각했습니다.",
        "개띠":   "하고 싶은 말이 있습니다. 오래됐습니다. 그런데 아직도 꺼내지 못하고 있습니다.",
        "돼지띠": "모든 것이 느껴집니다. 너무 많이. 오늘은 그 예민함이 오히려 버거운 날입니다.",
    }
    empathy = _C_EMPATHY_LOCAL.get(c['kr'], "")

    # 공감층 → 오늘의 흐름으로 넘어가는 연결 문장 (끊김 방지)
    _C_EMPATHY_BRIDGE = {
        "쥐띠":   "오늘은 그 정보를 실제 행동으로 옮겨보기에 알맞은 흐름입니다.",
        "소띠":   "오늘은 그 기다림의 무게를 잠시 내려놓고 흐름을 다시 살펴보기에 좋은 날입니다.",
        "호랑이띠": "오늘은 그 힘을 어디에 쏟을지 방향을 찾아보기에 어울리는 흐름입니다.",
        "토끼띠": "오늘은 그중 하나를 골라 매듭짓기에 좋은 흐름입니다.",
        "용띠":   "오늘은 그 에너지가 향할 곳을 천천히 정해보기에 알맞은 흐름입니다.",
        "뱀띠":   "오늘은 그 흐름을 조금 더 지켜보며 확신을 채워가기에 좋은 날입니다.",
        "말띠":   "오늘은 그 말을 꺼낼 타이밍을 조심스럽게 가늠해보기에 어울리는 흐름입니다.",
        "양띠":   "오늘은 그 마음의 순서를 한 번쯤 바꿔보기에 좋은 흐름입니다.",
        "원숭이띠": "오늘은 그 타이밍을 스스로 만들어보기에 알맞은 흐름입니다.",
        "닭띠":   "오늘은 그 생각을 잠시 내려놓고 일단 시작해보기에 좋은 흐름입니다.",
        "개띠":   "오늘은 마음속에 오래 담아둔 생각을 천천히 꺼내보기에 어울리는 흐름입니다.",
        "돼지띠": "오늘은 그 예민함을 잠시 내려놓고 나를 먼저 다독여보기에 좋은 흐름입니다.",
    }
    empathy_bridge = _C_EMPATHY_BRIDGE.get(c['kr'], "오늘은 그 마음을 찬찬히 들여다보기에 좋은 흐름입니다.")

    def _flow(score):
        if score >= 80: return "오늘 흐름이 잘 열려 있는 날입니다."
        if score >= 65: return "안정적인 흐름의 날입니다."
        if score >= 50: return "잔잔하게 지나가는 날입니다."
        return "신중하게 움직이는 것이 좋은 날입니다."

    # 인과 브릿지 (오늘 흐름 → 출생연도 → 궁합)
    _to_year_bridges = [
        "그 흐름이 출생연도에 따라 조금씩 다르게 나타납니다.",
        f"오늘 {c['kr']}의 에너지는 태어난 해에 따라 다른 방식으로 작동합니다.",
        "같은 띠라도 출생연도별로 오늘 흐름의 강도가 달라집니다.",
        "그 에너지가 출생연도와 만나면 이렇게 구체화됩니다.",
        "오늘의 흐름을 출생연도별로 더 자세히 살펴보겠습니다.",
    ]
    _to_compat_bridges = [
        "오늘 누구와 함께하느냐도 이 흐름에 영향을 줍니다.",
        f"그리고 오늘 {c['kr']}에게 잘 맞는 띠와 거리를 둬야 할 띠가 있습니다.",
        "오늘의 에너지는 주변 사람에 따라 더 강해지거나 약해집니다.",
        "그 흐름에서 궁합이 오늘을 결정하는 변수가 됩니다.",
        "오늘 함께하는 사람이 이 흐름을 좌우합니다.",
    ]

    tyb = _to_year_bridges[kst_day % len(_to_year_bridges)]
    tcb = _to_compat_bridges[(kst_day+1) % len(_to_compat_bridges)]

    # 행동 제안
    _c_actions = [
        "오늘 하루 이것 하나만 실천하시기 바랍니다.",
        "지금 가장 먼저 떠오른 것을 오늘의 방향으로 삼으시기 바랍니다.",
        "복잡하게 생각하지 않아도 됩니다. 오늘은 하나면 충분합니다.",
        "오늘의 방향이 이 흐름 안에 있습니다.",
        "오늘 가장 자연스럽게 오는 것을 따라가시기 바랍니다.",
    ]
    action = _c_actions[kst_day % len(_c_actions)]

    # ③ 고유성 강화 — grow_chinese_fortune.yml(신규)이 매달 확장하는
    # chinese_fortune_1000.csv에서 총운 문장을 추가로 뽑아온다 (API 비용 없음)
    _c_total_extra = chinese_fortune_by_type(c['kr'], '총운', kst_day)

    # 엔딩
    _ce = _c_endings[kst_now.day % len(_c_endings)]
    # 띠별 명언 — 오늘 날짜 시드 기반
    _cq  = pick_quote_for(c['kr'], kst_day)
    _cq_html = _quote_bridge_html(_cq, color="#92400e", light="#fffbeb")

    # 하나의 흐르는 스토리 (별과띠가만나는시간 방식)
    story_html = f'''
<div style="font-family:'Noto Serif KR',Georgia,serif;max-width:660px;margin:0 auto">

  <div class="c-today">
    <span class="c-today-label">💭 오늘의 핵심 메시지</span>
    <p>{empathy} {empathy_bridge}</p>
  </div>

  <!-- ① 3줄 핵심 요약 (SEO 개선안 ①) -->
  <div class="c-summary" style="background:#fff7ed;border:1px solid #fed7aa;border-radius:14px;padding:16px 20px;margin:0 0 20px;font-size:14px;line-height:1.85;color:#7c2d12;word-break:keep-all">
    <strong style="font-size:12px;letter-spacing:.3px">📌 {c['kr']} {today_sync} 한눈에 보기</strong>
    <p style="margin:8px 0 0">· 오늘의 총운 &nbsp;{total}점 · {_flow(total)}</p>
    <p style="margin:4px 0 0">· 오늘의 시그널 &nbsp;{signal}</p>
    <p style="margin:4px 0 0">· 실천 포인트 &nbsp;{action}</p>
  </div>

  <!-- fortune.html 파서 연동용 히든 마커 -->
  <div style="display:none" aria-hidden="true">
    <div class="fc-text">{fortune}</div>
    <div style="font-size:11px;font-weight:700">📅 출생연도별 오늘 운세</div>
    {year_section_html}
  </div>

  <div class="c-divider">✦</div>

  <div class="c-section flow">
    <h2><span class="z-icon">🌊</span> {c['kr']} 오늘의 운세 흐름</h2>
    <p>{fortune} {_peak_tip}</p>
    <p style="color:#92400e">{_low_tip}</p>
    <!-- ③ 고유성 강화: 매일 실제로 바뀌는 계산값을 그대로 노출 (SEO 개선안 ③, API 비용 없음) -->
    <p style="font-size:12px;color:#92400e;margin:6px 0 0">오늘 지수 — 애정 {love}점 · 금전 {money}점 · 건강 {health}점 (100점 만점)</p>
    {f'<p style="font-size:13px;color:#78350f;margin-top:8px">{_c_total_extra}</p>' if _c_total_extra else ''}
  </div>

  <div class="c-section compat">
    <h2><span class="z-icon">🤝</span> {c['kr']} 오늘의 궁합</h2>
    <p class="z-bridge">{tcb}</p>
    <p>
      오늘 특히 잘 맞는 띠는 <span style="font-weight:700;color:#065f46">{best_compat[1]} {best_compat[0]}</span>입니다.
      {best_compat[2]} 반대로 <span style="font-weight:700;color:#991b1b">{avoid_compat[1]} {avoid_compat[0]}</span>와는
      {avoid_compat[2]}
    </p>
  </div>

  <p style="margin:0 0 1.4em 0;font-size:14px;line-height:1.9;color:#374151;word-break:keep-all">{pick_insight_bridge(kst_day+1)}</p>

  <div class="c-quote-block">
    <p style="font-size:13px;color:#9a7b4f;margin:0 0 1rem;word-break:keep-all">{pick_human_bridge(kst_day, "chinese", _cq.get("category","인생"))}</p>
    <h3 class="c-quote-label">📖 오늘 이 흐름에 어울리는 말</h3>
    <p class="c-quote-text">"{_cq["quote"]}"</p>
    <p class="c-quote-author">— {_cq["author"]} ({_cq["profession"]})</p>
    <p style="font-size:13px;line-height:1.9;color:#374151;margin:0 0 1rem;word-break:keep-all">{_cq["apply"]}</p>
    <p style="font-size:13px;line-height:1.9;color:#78350f;margin:0;word-break:keep-all">{_cq["meaning"]}</p>
  </div>

  <div class="c-section years">
    <h2><span class="z-icon">🎂</span> {c['kr']} 출생연도별 오늘 운세</h2>
    <p class="z-bridge">{tyb}</p>
    {year_section_html}
  </div>

  <div style="background:none;padding:0;margin:1.4rem 0 0">
    <p style="font-size:15px;line-height:2.0;color:#374151;font-weight:500;margin:0 0 0.8rem;word-break:keep-all">{_ce[0]}</p>
    <p style="font-size:14px;line-height:1.95;color:#92400e;margin:0 0 1.4rem;word-break:keep-all">{_ce[1]}</p>
    <p style="font-size:13px;line-height:2.0;color:#9ca3af;margin:1.6rem 0 0;word-break:keep-all">{pick_farewell_bridge(kst_day, "daily")}</p>
  </div>

</div>'''

    # SEO 키워드
    kw_list = [
        c['kr'], f"{c['kr']} 오늘운세", f"{c['kr']} 운세",
        f"{c['kr']} 오늘의운세", f"{c['kr']} {today_sync}",
        f"{c['kr']} 띠운세", f"띠별운세", "오늘운세", "무료운세",
        f"{c['kr']} 출생연도", f"{c['kr']} 궁합",
    ]
    for yr in c['years']:
        kw_list.append(f"{yr}년생 오늘운세")
    kw_list += pick_seo_keywords(c['kr'], kst_day)
    tag_html = "".join(f'<span class="tag">{t}</span>' for t in kw_list)

    content = f"""{style()}
<div class="wrap">
  <div class="hero" style="background:linear-gradient(135deg,#f59e0b,#92400e)">
    <h2>{c['emoji']} {c['kr']} 오늘의 운세</h2>
    <p>{today_sync} · {', '.join(map(str, c['years']))}</p>
    <div style="margin-top:10px;display:inline-block;background:rgba(255,255,255,0.2);
                padding:4px 14px;border-radius:20px;font-size:13px;font-weight:700">
      {signal}
    </div>
  </div>

  {post_img('chinese', f"{c['kr']} 오늘의 운세")}

  <!-- 하나의 흐르는 스토리 -->
  {story_html}

  <!-- score_html (fortune.html 연동) -->
  {score_html}

  <!-- SEO 키워드 -->
  <div class="card"><span class="badge">🔍 관련 키워드</span>
    <div class="tag-cloud">{tag_html}</div>
  </div>

  <!-- 관련 콘텐츠 링크 -->
  {related_content_links("띠운세")}

  {comment_prompt("chinese")}
  <div class="meta"><p>{c['kr']} 출생연도: {', '.join(map(str, c['years']))}</p>
    <p>※ 재미로 보는 운세 콘텐츠입니다</p></div>
{site_link()}
</div>"""
    search_description = _plain(
        f"{c['kr']} {today_sync} 오늘의 운세 — {signal}. "
        f"애정 {love}점·금전 {money}점·건강 {health}점. {action}", 155
    )
    try:
        _yyyy, _mm, _dd = kst_now.strftime("%Y"), kst_now.strftime("%m"), kst_now.strftime("%d")
        _slug = f"01{_ANIMAL_CODE.get(c['kr'], '00')}-{_yyyy}-{_mm}-{_dd}"
        _FORTUNE_FEED["zodiac"][c['kr'].replace('띠', '')] = {
            "text": search_description,
            "full": _plain_paragraphs(story_html),
            "message": _extract_fortune_message(story_html),
            "sections": _extract_fortune_sections(story_html),
            "quote": _extract_fortune_quote(story_html),
            "url": f"https://www.dailyhoroblog.com/{_yyyy}/{_mm}/{_slug}.html",
        }
    except Exception:
        pass
    return title, content, ["띠운세", c['kr'], "운세", "오늘운세", "noindex-daily"], search_description


_W_TITLE_LOVE   = ["이번 주 관계 흐름과 연락 타이밍", "이번 주 관계 변화와 소통 포인트", "이번 주 관계·소통 흐름 분석"]
_W_TITLE_MONEY  = ["이번 주 금전 관리 포인트", "이번 주 지출 정리와 계획", "이번 주 금전·소비 흐름 분석"]
_W_TITLE_HEALTH = ["이번 주 컨디션 관리법", "이번 주 휴식과 회복 포인트", "이번 주 건강 흐름과 루틴 정비"]
_W_TITLE_TOTAL  = ["이번 주 전체 흐름 정리", "이번 주 관계·일·돈 흐름 분석", "이번 주 균형과 계획 포인트"]
_W_TITLE_WARN   = ["이번 주 조심해야 할 점 정리", "이번 주 신중함이 필요한 이유", "이번 주 속도 조절 포인트"]

def _zodiac_weekly_title_keyword(total, money, health, love):
    """주간운세 제목용 SEO 조합형 키워드 — 공식 D 구조를 '이번 주' 프레임으로 적용"""
    scores = {"money": money, "love": love, "health": health}
    top_key = max(scores, key=scores.get)
    avg = (total + money + love) / 3

    if avg <= 55:
        return random.choice(_W_TITLE_WARN)
    if top_key == "money" and money >= 70:
        return random.choice(_W_TITLE_MONEY)
    if top_key == "love" and love >= 70:
        return random.choice(_W_TITLE_LOVE)
    if top_key == "health" and health >= 70:
        return random.choice(_W_TITLE_HEALTH)
    return random.choice(_W_TITLE_TOTAL)


# ─────────────────────────────────────────
# 하늘의 움직임(천문 근거) 블록 — 2026-11-02 추가
#  "왜 이번 주/이번 달에 이런 흐름인가"를 보여 주기 위해, 절기·달의 위상·수성 역행·행성의 별자리 이동을
#  천체력(ephem) 계산으로 구해 글에 싣는다. 날짜·위치는 계산값(한국 시간 기준)이고, 풀이 문장은 점성술·전통 해석이다.
#  ephem이 없으면 pip로 설치를 시도하고, 그래도 안 되면 블록만 조용히 생략한다(글 발행은 영향 없음).
# ─────────────────────────────────────────
_EPHEM = None   # None=미확인, False=사용 불가, 모듈=사용 가능

def _sky_lib():
    global _EPHEM
    if _EPHEM is not None:
        return _EPHEM
    try:
        import ephem as _e
        _EPHEM = _e
        return _EPHEM
    except Exception:
        pass
    try:
        import subprocess, sys
        for extra in ([], ["--break-system-packages"]):
            r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "ephem"] + extra,
                               capture_output=True, timeout=180)
            if r.returncode == 0:
                break
        import ephem as _e
        _EPHEM = _e
    except Exception as ex:
        print(f"⚠️ 천문 계산 라이브러리(ephem)를 사용할 수 없어 '하늘의 움직임' 블록을 생략합니다: {ex}")
        _EPHEM = False
    return _EPHEM


_SKY_SIGNS = ["양자리", "황소자리", "쌍둥이자리", "게자리", "사자자리", "처녀자리",
              "천칭자리", "전갈자리", "사수자리", "염소자리", "물병자리", "물고기자리"]
_SKY_ELEMENT = {  # 별자리 → 원소
    "양자리": "불", "사자자리": "불", "사수자리": "불",
    "황소자리": "흙", "처녀자리": "흙", "염소자리": "흙",
    "쌍둥이자리": "공기", "천칭자리": "공기", "물병자리": "공기",
    "게자리": "물", "전갈자리": "물", "물고기자리": "물",
}
_SKY_TERMS = {  # 태양 황경 → (절기, 뜻)
    315: ("입춘", "봄이 시작되는 절기"), 330: ("우수", "눈이 비로 바뀌고 얼음이 녹기 시작하는 절기"),
    345: ("경칩", "겨울잠 자던 동물이 깨어난다고 하는 절기"), 0: ("춘분", "낮과 밤의 길이가 거의 같아지는 절기"),
    15: ("청명", "하늘이 맑고 따뜻해지는 절기"), 30: ("곡우", "봄비가 내려 곡식을 키운다는 절기"),
    45: ("입하", "여름이 시작되는 절기"), 60: ("소만", "만물이 점점 자라 가득 찬다는 절기"),
    75: ("망종", "보리를 거두고 모를 심던 시기의 절기"), 90: ("하지", "북반구에서 낮이 가장 긴 절기"),
    105: ("소서", "본격적인 더위가 시작되는 절기"), 120: ("대서", "한여름 더위가 가장 심하다는 절기"),
    135: ("입추", "가을이 시작되는 절기"), 150: ("처서", "더위가 물러가고 일교차가 커지는 절기"),
    165: ("백로", "풀잎에 이슬이 맺히기 시작하는 절기"), 180: ("추분", "낮과 밤의 길이가 거의 같아지는 절기"),
    195: ("한로", "찬 이슬이 맺히는 절기"), 210: ("상강", "서리가 내리기 시작하는 절기"),
    225: ("입동", "겨울이 시작되는 절기"), 240: ("소설", "첫눈이 내릴 무렵이라는 절기"),
    255: ("대설", "눈이 많이 내리는 시기라는 절기"), 270: ("동지", "북반구에서 밤이 가장 긴 절기"),
    285: ("소한", "본격적인 추위가 시작되는 절기"), 300: ("대한", "겨울 추위가 가장 심하다는 절기"),
}
_SKY_PLANET_KR = {"Mercury": "수성", "Venus": "금성", "Mars": "화성", "Jupiter": "목성", "Saturn": "토성"}
_SKY_PLANET_MEAN = {"수성": "소통·이동·계약", "금성": "관계·취향·소비", "화성": "행동력·추진력",
                    "목성": "확장·기회", "토성": "책임·구조"}
_SKY_ELEM_FLAVOR = {
    "불": "솔직하고 적극적인", "흙": "현실적이고 안정을 따지는",
    "공기": "가볍고 대화 중심인", "물": "감성적이고 깊이 헤아리는",
}
_SKY_MOON_NAMES = {"new": "신월(삭)", "first": "상현달", "full": "보름달(만월)", "last": "하현달"}
_SKY_MOON_MEAN = {
    "new":   ["점성술에서는 신월을 새 계획을 세우고 마음을 정리하기 좋은 시점으로 해석합니다.",
              "전통적으로 달이 새로 시작되는 시점이라, 목표를 적어 보기에 알맞은 때로 여겼습니다."],
    "first": ["달이 차오르며 추진력이 붙는 시기로 해석합니다. 미뤄 둔 일을 실행으로 옮기기 좋다고 봅니다.",
              "점성술에서는 상현을 결정과 행동에 힘이 실리는 때로 봅니다."],
    "full":  ["점성술에서는 보름달 무렵 감정과 관계가 선명해지고, 그동안의 일이 결과로 드러난다고 해석합니다.",
              "보름달은 마음이 들뜨기 쉬운 때로 전해져, 큰 결정은 하루 이틀 두고 보는 편이 좋다고 봅니다."],
    "last":  ["점성술에서는 하현을 정리하고 내려놓기 좋은 시기로 해석합니다.",
              "달이 줄어드는 때라 불필요한 것을 덜어내기에 알맞다고 봅니다."],
}


def _sky_deg(x):
    import math
    return math.degrees(x) % 360


def _sky_ecl_lon(body_cls, dt_utc):
    e = _sky_lib()
    b = body_cls()
    b.compute(dt_utc, epoch=dt_utc)
    return _sky_deg(e.Ecliptic(b).lon)


def _sky_kst_noon_utc(d):
    from datetime import datetime as _dt
    return _dt(d.year, d.month, d.day, 3, 0, 0)     # 정오 KST = 03:00 UTC


def _sky_utc_to_kst_date(dt_utc):
    from datetime import timedelta as _td
    return (dt_utc + _td(hours=9)).date()


def sky_events(start, end):
    """start~end(포함, KST 날짜)에 일어나는 천문 이벤트와 기간 초의 상태를 계산해 돌려준다."""
    from datetime import datetime as _dt, timedelta as _td
    e = _sky_lib()
    if not e:
        return None
    ev = {"terms": [], "moon": [], "sun_sign": [], "stations": [], "ingress": [], "retro_start": [], "retro_end": [],
          "moon_sign_start": None}
    t0 = _dt(start.year, start.month, start.day) - _td(hours=9)          # 시작일 00:00 KST (UTC)
    t1 = _dt(end.year, end.month, end.day) + _td(hours=15)               # 종료일 24:00 KST (UTC)

    # 절기 · 태양의 별자리 이동 (1시간 간격 스캔)
    t = t0
    prev = _sky_ecl_lon(e.Sun, t)
    while t < t1:
        nxt = t + _td(hours=1)
        cur = _sky_ecl_lon(e.Sun, nxt)
        for deg in range(0, 360, 15):
            if ((prev - deg + 180) % 360 - 180) < 0 <= ((cur - deg + 180) % 360 - 180):
                d = _sky_utc_to_kst_date(nxt)
                name, mean = _SKY_TERMS[deg]
                ev["terms"].append((d, name, mean))
                if deg % 30 == 0:
                    ev["sun_sign"].append((d, _SKY_SIGNS[(deg // 30) % 12]))
        prev, t = cur, nxt

    # 달의 위상 (+ 그때 달이 머무는 별자리)
    for key, fn in (("new", e.next_new_moon), ("first", e.next_first_quarter_moon),
                    ("full", e.next_full_moon), ("last", e.next_last_quarter_moon)):
        d = e.Date(t0 - _td(days=1))
        while True:
            d = fn(d)
            dt = d.datetime()
            if dt >= t1:
                break
            if dt >= t0:
                sign = _SKY_SIGNS[int(_sky_ecl_lon(e.Moon, dt) // 30) % 12]
                ev["moon"].append((_sky_utc_to_kst_date(dt), key, sign))
            d = e.Date(d + 0.5)
    ev["moon"].sort()

    # 기간 초 달의 별자리
    ev["moon_sign_start"] = _SKY_SIGNS[int(_sky_ecl_lon(e.Moon, _sky_kst_noon_utc(start)) // 30) % 12]

    # 행성: 별자리 이동(입성) · 방향 전환(station) · 기간 초/말 역행 여부 (하루 단위)
    day = start
    prev_sign, prev_dir = {}, {}
    for name in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        cls = getattr(e, name)
        l0 = _sky_ecl_lon(cls, _sky_kst_noon_utc(start))
        l1 = _sky_ecl_lon(cls, _sky_kst_noon_utc(start) + _td(days=1))
        prev_sign[name] = int(l0 // 30)
        prev_dir[name] = (((l1 - l0) + 180) % 360 - 180) < 0       # True=역행
        if prev_dir[name]:
            ev["retro_start"].append(_SKY_PLANET_KR[name])
    d = start
    while d <= end:
        noon = _sky_kst_noon_utc(d)
        for name in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
            cls = getattr(e, name)
            a = _sky_ecl_lon(cls, noon)
            b = _sky_ecl_lon(cls, noon + _td(days=1))
            retro = (((b - a) + 180) % 360 - 180) < 0
            sign_i = int(a // 30)
            if d > start:
                if sign_i != prev_sign[name] and name in ("Mercury", "Venus", "Mars"):
                    ev["ingress"].append((d, _SKY_PLANET_KR[name], _SKY_SIGNS[sign_i]))
                if retro != prev_dir[name] and name in ("Mercury", "Venus", "Mars"):
                    ev["stations"].append((d, _SKY_PLANET_KR[name], "역행 시작" if retro else "순행 복귀"))
            prev_sign[name], prev_dir[name] = sign_i, retro
        d += _td(days=1)
    for name in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
        if prev_dir[name]:
            ev["retro_end"].append(_SKY_PLANET_KR[name])
    return ev


def _sky_md(d):
    return f"{d.month}월 {d.day}일"


def sky_basis_html(start, end, scope="week"):
    """'이번 주(이번 달) 하늘의 움직임' 근거 블록(HTML). 실패하면 빈 문자열."""
    try:
        ev = sky_events(start, end)
        if not ev:
            return ""
        seed = start.toordinal()
        pick = lambda lst, k=0: lst[(seed + k) % len(lst)]
        items = []   # (정렬용 날짜, html)

        for d, name, mean in ev["terms"]:
            items.append((d, f"<b>{_sky_md(d)} · {name}</b> — {mean}입니다. 계절의 마디가 바뀌는 시기라 생활 리듬을 가다듬기 좋은 때로 여겨 왔습니다."))
        for d, sign in ev["sun_sign"]:
            items.append((d, f"<b>{_sky_md(d)} · 태양이 {sign}로 이동</b> — 이날부터 {sign}의 계절이 시작됩니다(생일 기준 별자리 경계는 해마다 하루 안팎 달라집니다)."))
        for k, (d, key, sign) in enumerate(ev["moon"]):
            el = _SKY_ELEMENT[sign]
            items.append((d, f"<b>{_sky_md(d)} · {_SKY_MOON_NAMES[key]} · {sign}</b> — {pick(_SKY_MOON_MEAN[key], k)} "
                             f"달이 {sign}에 머무는 만큼 {sign} 분들이 이 분위기를 더 민감하게 느낄 수 있다고 봅니다."))
        for d, pl, sign in ev["ingress"]:
            el = _SKY_ELEMENT[sign]
            items.append((d, f"<b>{_sky_md(d)} · {pl}이 {sign}로 이동</b> — {pl}은 {_SKY_PLANET_MEAN[pl]}을(를) 상징합니다. "
                             f"이날부터 {_SKY_ELEM_FLAVOR[el]} 색이 더해진다고 해석합니다."))
        for d, pl, what in ev["stations"]:
            if pl == "수성" and what == "역행 시작":
                txt = ("수성은 소통·이동·계약을 상징합니다. 지구에서 보기에 수성이 뒤로 걷는 듯한 겉보기 현상이며, 점성술에서는 이 기간에 "
                       "연락 오해, 일정 변경, 서류 실수가 잦아진다고 봅니다. 중요한 계약이나 결제는 한 번 더 확인하는 편이 좋다고 전해집니다.")
            elif pl == "수성":
                txt = "수성이 다시 앞으로 나아가는 시점입니다. 점성술에서는 이때부터 엇갈렸던 소통과 일정이 풀리기 시작한다고 해석합니다."
            else:
                _mv = "뒤로 걷기 시작하는" if what == "역행 시작" else "다시 앞으로 나아가는"
                txt = f"{pl}이 {_mv} 시점입니다. 점성술에서는 {_SKY_PLANET_MEAN[pl]} 영역의 방향이 바뀌는 때로 봅니다."
            items.append((d, f"<b>{_sky_md(d)} · {pl} {what}</b> — {txt}"))
        items.sort(key=lambda x: x[0])

        lines = [h for _, h in items]

        # 기간 전체에 걸친 상태(역행 중인 행성)
        retro = [p for p in ev["retro_start"] if p in ("수성", "화성", "금성", "목성", "토성")]
        retro_lines = []
        for p in retro:
            if p == "수성":
                if not any(w == "역행 시작" and pl == "수성" for _, pl, w in ev["stations"]):
                    retro_lines.append("<b>수성 역행 구간</b> — 기간 초에 이미 수성이 역행 중입니다. 점성술에서는 소통·이동·계약과 관련된 일을 "
                                       "서두르기보다 확인하며 진행하는 시기로 해석합니다.")
            else:
                retro_lines.append(f"<b>{p} 역행 중</b> — 지구에서 보기에 {p}이 뒤로 가는 구간입니다. 점성술에서는 "
                                   f"{_SKY_PLANET_MEAN[p]} 영역을 되짚고 재정비하는 흐름으로 해석합니다.")
        lines = retro_lines + lines

        if scope == "week":
            ms = ev["moon_sign_start"]
            lines.append(f"<b>주초(월요일) 달의 위치</b> — 달은 {ms}에 있습니다. 달은 약 2.5일마다 별자리를 옮기며, "
                         f"그날의 감정 분위기에 색을 더한다고 해석합니다.")
            title = "이번 주 하늘은 이렇게 움직입니다"
            sub = f"{_sky_md(start)} ~ {_sky_md(end)}"
        else:
            title = "이번 달 하늘은 이렇게 움직입니다"
            sub = f"{_sky_md(start)} ~ {_sky_md(end)}"
            lines = lines[:12]

        if not lines:
            return ""
        li = "".join(f'<li style="margin:0 0 .7em 0">{x}</li>' for x in lines)
        return (
            '<div style="max-width:660px;margin:0 auto 2em;padding:18px 18px 8px;background:#faf8ff;'
            'border:1px solid #ddd6fe;border-radius:14px">'
            f'<h2 style="font-size:16px;color:#4c1d95;margin:0 0 4px">🔭 {title}</h2>'
            f'<p style="font-size:12px;color:#7c3aed;margin:0 0 12px">{sub} · 한국 시간 기준</p>'
            f'<ul style="margin:0 0 .6em 1.1em;padding:0;font-size:14px;line-height:1.85;color:#374151;word-break:keep-all">{li}</ul>'
            '<p style="font-size:12px;line-height:1.7;color:#6b7280;margin:.4em 0 .8em;word-break:keep-all">'
            '※ 날짜와 천체의 위치는 천체력(ephem) 계산값입니다. 풀이는 점성술과 전통 해석이며 결과를 보장하지 않습니다. '
            + ('아래 열두 띠 이야기는 각 띠의 전통적 성향을 바탕으로 한 참고용 성향 분석이고, 이 하늘의 분위기를 배경으로 읽도록 정리했습니다. '
               '일·관계·생활 조언은 일정 관리, 소통, 정리 같은 실행 중심의 일반적인 제안입니다.' if scope == "month" else
               '아래 별자리별 이야기는 참고용 성향 분석이며, 이 하늘의 분위기를 배경으로 읽어 보시기 바랍니다.')
            + '</p>'
            '</div>'
        )
    except Exception as ex:
        print(f"⚠️ 하늘의 움직임 블록 생성 실패(생략하고 계속): {ex}")
        return ""


# ─────────────────────────────────────────
# 실행 가이드 블록 — 2026-11-02 추가
#  운세 문장만 있는 글이 아니라 독자가 바로 쓸 수 있는 행동 조언(해야 할 일 / 피할 일)을 덧붙인다.
#  - 별자리 주간: 별자리별 '이번 주 할 일 3가지' + '피해야 할 선택'
#  - 띠별 월간:  띠별 '일·사업 / 인간관계 / 건강·생활' 실행 조언 + '이번 달 해야 할 3가지 / 피할 3가지'
#  내용은 의학·투자·법률 조언이 아니라 일정·소통·정리 같은 생활 습관 조언으로 제한한다.
# ─────────────────────────────────────────
_WK_ACTION = {
    "양자리":    (["미뤄 둔 일 중 하나를 오늘 시작하기", "연락하고 싶은 사람에게 먼저 말 걸기", "산책이나 운동으로 남는 에너지 쓰기"],
                  "답을 서두르며 충동적으로 결제하거나 약속을 잡는 선택"),
    "황소자리":  (["하던 일의 마무리 시간 확보하기", "이번 주 지출 내역 한 번 점검하기", "식사 시간을 규칙적으로 지키기"],
                  "익숙하다는 이유로 필요한 변화를 계속 거절하는 선택"),
    "쌍둥이자리": (["할 일을 두 가지로 줄여 적기", "메시지와 메일을 시간을 정해 몰아서 답하기", "화면 없이 쉬는 30분 갖기"],
                  "충분히 비교하지 않고 말로만 듣고 결정하는 선택"),
    "게자리":    (["가까운 사람에게 안부 전하기", "따뜻한 식사와 충분한 수면 챙기기", "이번 주 지출 계획을 미리 적어 두기"],
                  "기분에 휩쓸려 소비하거나 감정적으로 답장하는 선택"),
    "사자자리":  (["내가 맡은 일의 성과 정리하기", "동료에게 칭찬 한마디 건네기", "체력을 안배해 일정 짜기"],
                  "인정받고 싶어 무리하게 나서거나 비용을 과하게 쓰는 선택"),
    "처녀자리":  (["우선순위 세 가지만 정해 처리하기", "작은 불편 하나만 골라 해결하기", "수면 시간을 먼저 확보하기"],
                  "완벽하지 않다는 이유로 시작이나 제출을 미루는 선택"),
    "천칭자리":  (["결정할 일 하나에 기한 정하기", "의견이 갈리면 선택지를 두 개로 좁히기", "균형 잡힌 식사와 휴식 챙기기"],
                  "갈등을 피하려고 중요한 결정을 계속 미루는 선택"),
    "전갈자리":  (["속마음 한 가지를 정리해 차분히 말하기", "집중할 프로젝트 하나 정하기", "감정이 올라올 때 잠시 걷기"],
                  "의심이나 서운함을 말하지 않고 쌓아 두는 선택"),
    "사수자리":  (["배우고 싶거나 가 보고 싶은 것 하나 알아보기", "약속과 일정을 달력에 정리하기", "가벼운 운동으로 몸 풀기"],
                  "계획 없이 일을 벌이거나 약속을 가볍게 여기는 선택"),
    "염소자리":  (["이번 주 목표를 세 가지로 줄이기", "일정 사이에 휴식 시간 넣기", "주변에 도움을 한 번 요청하기"],
                  "혼자 모든 책임을 지고 쉬지 않는 선택"),
    "물병자리":  (["떠오른 아이디어를 메모해 두기", "친구나 동료와 의견 나누기", "실행 가능한 작은 단계 하나 정하기"],
                  "혼자만의 생각으로 결론짓고 주변과 소통을 끊는 선택"),
    "물고기자리": (["감정을 글로 적어 정리하기", "일정에 여유 시간 넣기", "하루 한 번 마감과 비용을 현실적으로 점검하기"],
                  "상대에게 맞추다 내 의견과 일정을 놓치는 선택"),
}

_MO_ACTION = {
    "쥐띠":    {"work": "새 협업 제안이나 조건 협상이 들어오면 구두로 끝내지 말고 이메일이나 문서로 기록을 남기세요. 정보에 밝은 쥐띠의 강점이 계약 전 조건 정리에서 가장 크게 쓰입니다.",
                "rel": "인맥이 힘이 되는 시기이지만 아는 사람이 많을수록 약속이 겹치기 쉽습니다. 답장이 늦어질 사람에게는 먼저 일정을 알려 두세요.",
                "life": "머리를 쓰는 시간이 길어져 밤늦게까지 정보를 찾기 쉽습니다. 일정표에 휴식 시간을 먼저 적고, 잠자리에서 화면을 보는 시간을 정해 두세요.",
                "do": ["협업·계약 조건을 문서로 정리하기", "한 달 일정을 주 단위로 나눠 적기", "연락이 뜸했던 사람 두 명에게 안부 보내기"],
                "avoid": ["확인되지 않은 정보를 근거로 결정하기", "여러 약속을 한꺼번에 잡기", "조건 확인을 건너뛰고 결과를 서두르기"]},
    "소띠":    {"work": "꾸준히 쌓은 성과를 숫자나 기록으로 정리해 두면 평가나 제안 자리에서 힘이 됩니다. 새 방식을 무조건 거절하기보다 한 가지만 시험해 보세요.",
                "rel": "고집으로 보일 수 있는 말투를 부드럽게 다듬는 달입니다. 의견이 다를 때는 결론보다 이유를 먼저 설명하면 갈등이 줄어듭니다.",
                "life": "일정에 파묻혀 운동과 식사 시간이 밀리기 쉽습니다. 걷기나 스트레칭처럼 부담 없는 루틴을 주 3회로 고정해 보세요.",
                "do": ["이달 성과를 기록으로 정리하기", "새로운 방식 한 가지 가볍게 시험하기", "주 3회 운동 시간 고정하기"],
                "avoid": ["의견 충돌을 결론부터 던지며 끝내기", "혼자 모든 일을 떠안기", "익숙하다는 이유로 점검 건너뛰기"]},
    "호랑이띠": {"work": "추진력이 좋은 달이지만 속도를 낼수록 세부 조건을 놓치기 쉽습니다. 제안서나 계약서는 제출 전에 다른 사람에게 한 번 더 읽어 달라고 부탁하세요.",
                "rel": "직설적인 표현이 의도와 다르게 받아들여질 수 있습니다. 중요한 말은 바로 보내지 말고 한 시간 뒤에 다시 읽어 본 뒤 전하세요.",
                "life": "열정이 앞서 과로로 이어지기 쉽습니다. 하루 중 한 번은 일을 멈추는 시간을 정해 두세요.",
                "do": ["제출 전 문서를 다른 사람에게 검토받기", "중요한 대화는 메모로 정리한 뒤 하기", "하루 한 번 의도적으로 쉬는 시간 만들기"],
                "avoid": ["감정이 오른 상태에서 결정 통보하기", "검토 없이 일정부터 확정하기", "의견이 다른 사람을 바로 반박하기"]},
    "토끼띠":  {"work": "세심함이 빛나는 달입니다. 오탈자와 수치 확인처럼 꼼꼼함이 필요한 마무리 작업에 시간을 쓰면 인정받기 쉽습니다. 부담스러운 요청은 가능한 범위를 먼저 말하세요.",
                "rel": "갈등을 피하려고 속마음을 삼키면 나중에 쌓입니다. 불편한 점은 짧고 부드럽게 한 번 말해 두는 편이 낫습니다.",
                "life": "신경 쓸 일이 많아 마음이 예민해질 수 있습니다. 혼자 쉬는 시간을 일정에 미리 넣어 두세요.",
                "do": ["마무리 단계 점검 시간 확보하기", "불편한 점 한 가지는 부드럽게 말하기", "혼자 쉬는 시간을 일정에 넣기"],
                "avoid": ["거절하지 못하고 요청을 모두 받기", "불편함을 참다가 한꺼번에 터뜨리기", "결정을 계속 미루기"]},
    "용띠":    {"work": "존재감이 커지는 달이라 맡는 일이 늘기 쉽습니다. 욕심내기 전에 일정과 인력을 먼저 따져 보고, 큰 제안일수록 단계를 나눠 진행하세요.",
                "rel": "자신감이 지나치면 상대는 압박으로 느낄 수 있습니다. 말하는 시간만큼 듣는 시간을 두세요.",
                "life": "바쁜 일정에 식사와 수면이 불규칙해지기 쉽습니다. 일정표에 이동과 식사 시간까지 함께 적어 두세요.",
                "do": ["큰 계획을 단계별로 나누기", "회의에서 듣는 시간 먼저 갖기", "이동·식사 시간까지 일정에 적기"],
                "avoid": ["여력 이상으로 일 맡기", "혼자 결정하고 통보하기", "체면 때문에 도움 요청 미루기"]},
    "뱀띠":    {"work": "신중한 판단이 강점인 달입니다. 다만 확인만 반복하다 시기를 놓칠 수 있으니 결정 기한을 먼저 정해 두세요. 중요한 계약은 조항별로 체크하세요.",
                "rel": "의심이 들 때는 추측으로 단정하기 전에 직접 물어보세요. 오해가 풀리는 데 큰 도움이 됩니다.",
                "life": "생각이 많아 잠이 얕아지기 쉽습니다. 자기 전에 걱정거리를 종이에 적고 내려놓는 습관을 시도해 보세요.",
                "do": ["결정 기한 먼저 정하기", "계약 조항을 항목별로 체크하기", "걱정거리를 종이에 적어 정리하기"],
                "avoid": ["확인 없이 상대 의도 추측하기", "결정을 끝없이 미루기", "혼자 끙끙대며 도움 요청 안 하기"]},
    "말띠":    {"work": "활동 반경이 넓어지는 달입니다. 이동과 미팅이 늘어나는 만큼 일정 사이에 여유 시간을 두세요. 새 일을 시작하기 전에 마무리할 일부터 정리하는 편이 좋습니다.",
                "rel": "자유로운 성향이 상대에게는 연락 소홀로 보일 수 있습니다. 바쁠 때는 짧게라도 근황을 남겨 두세요.",
                "life": "속도를 내다 무리하기 쉬운 달입니다. 이동이 잦다면 식사와 휴식 시간을 일정에 넣어 두세요.",
                "do": ["일정 사이 여유 시간 두기", "마무리할 일 먼저 정리하기", "바쁠 때도 짧은 근황 남기기"],
                "avoid": ["한꺼번에 여러 일 벌이기", "약속을 구두로만 잡기", "피곤한데 일정을 더 채우기"]},
    "양띠":    {"work": "협력이 잘 맞는 달입니다. 팀 안에서 조율 역할을 맡게 되기 쉬운데, 내 일정도 함께 지켜야 합니다. 할 수 있는 범위를 분명히 말하세요.",
                "rel": "상대를 배려하다 내 의견을 놓치기 쉽습니다. 선택지를 두 개 정하고 그중 하나를 먼저 제안해 보세요.",
                "life": "남의 일을 챙기다 내 일상이 밀리기 쉽습니다. 하루 중 나만을 위한 30분을 확보하세요.",
                "do": ["내가 맡을 수 있는 범위 분명히 말하기", "선택지 두 개 정하고 먼저 제안하기", "나만을 위한 30분 확보하기"],
                "avoid": ["부탁을 모두 수락하기", "결정을 남에게 계속 미루기", "속마음을 말하지 않고 맞추기만 하기"]},
    "원숭이띠": {"work": "아이디어와 순발력이 좋은 달입니다. 떠오른 생각은 바로 벌이기 전에 메모하고 우선순위를 정하세요. 마감 일정은 달력에 먼저 고정해 두는 편이 안전합니다.",
                "rel": "재치 있는 농담이 상대에 따라 가볍게 들릴 수 있습니다. 진지한 대화에서는 한 박자 느리게 답하세요.",
                "life": "여러 일을 오가다 집중력이 흩어지기 쉽습니다. 한 번에 한 가지만 하는 시간을 하루 한 번 만들어 보세요.",
                "do": ["아이디어를 메모하고 우선순위 매기기", "마감 일정을 달력에 고정하기", "집중 시간을 하루 한 번 만들기"],
                "avoid": ["새 일을 마무리 전에 또 시작하기", "진지한 대화를 농담으로 넘기기", "마감을 임박해서 챙기기"]},
    "닭띠":    {"work": "정확함이 강점인 달입니다. 세부 점검에 시간을 쓰되 완벽을 기하다 제출이 늦어지지 않도록 기준선을 미리 정하세요. 후배나 동료에게 피드백할 때는 수정 지시보다 근거를 함께 전하세요.",
                "rel": "지적이 정확해도 말투에 따라 상처가 될 수 있습니다. 개선점 하나에 칭찬 하나를 곁들여 보세요.",
                "life": "규칙적인 생활이 컨디션을 지켜 줍니다. 기상과 식사 시간을 일정하게 유지해 보세요.",
                "do": ["완료 기준선 미리 정하기", "피드백에 근거 함께 전하기", "기상·식사 시간 일정하게 유지하기"],
                "avoid": ["작은 흠에 매달려 제출 늦추기", "지적만 하고 칭찬 생략하기", "남의 방식을 모두 고치려 하기"]},
    "개띠":    {"work": "신뢰가 자산이 되는 달입니다. 약속한 기한을 지키고, 지키기 어려우면 미리 알리세요. 책임을 혼자 지려 하지 말고 업무를 나눌 사람을 정해 두세요.",
                "rel": "의리 때문에 부담스러운 부탁도 받아주기 쉽습니다. 가능한 범위를 먼저 정하고 이야기하세요.",
                "life": "걱정이 많아지면 몸이 먼저 지칩니다. 걱정되는 일을 '할 수 있는 일'과 '할 수 없는 일'로 나눠 적어 보세요.",
                "do": ["기한을 지키기 어려우면 미리 알리기", "업무를 나눌 사람 정하기", "걱정을 할 수 있는 일과 없는 일로 나누기"],
                "avoid": ["의리 때문에 무리한 부탁 수락하기", "책임을 혼자 떠안기", "확인되지 않은 소문에 마음 쓰기"]},
    "돼지띠":  {"work": "여유와 낙천성이 도움이 되는 달입니다. 다만 느긋하다 보면 마감을 놓칠 수 있으니 중간 점검일을 정해 두세요. 비용이 걸린 결정은 항목별로 적어 비교하세요.",
                "rel": "베푸는 만큼 기대가 생기기 쉽습니다. 도움을 줄 때는 어디까지 할지 미리 정해 두면 서운함이 줄어듭니다.",
                "life": "모임과 식사 자리가 늘어 생활 리듬이 흐트러지기 쉽습니다. 한 주에 하루는 일정 없는 날로 지켜 보세요.",
                "do": ["중간 점검일 정하기", "비용 결정은 항목별로 적어 비교하기", "주 1일 일정 없는 날 지키기"],
                "avoid": ["마감 직전까지 미루기", "기분에 따라 지출 결정하기", "도움을 주고 보답을 기대하며 서운해하기"]},
}


def _wk_action_html(z_kr):
    """별자리 주간 — 이번 주 할 일 3가지 + 피해야 할 선택."""
    d = _WK_ACTION.get(z_kr)
    if not d:
        return ""
    todo, avoid = d
    li = "".join(f"<li>{x}</li>" for x in todo)
    return (
        f'<div class="z-section work">'
        f'<h2><span class="z-icon">✅</span> {z_kr} 이번 주 할 일 3가지</h2>'
        f'<ul style="margin:0 0 .8em 1.1em;padding:0;font-size:14px;line-height:1.9;color:#374151;word-break:keep-all">{li}</ul>'
        f'<p style="margin:0;font-size:14px;line-height:1.9;color:#374151;word-break:keep-all">'
        f'🚫 <b>피해야 할 선택</b> — {avoid}</p>'
        f'</div>'
    )


def _mo_action_html(c_kr):
    """띠별 월간 — 일·사업 / 인간관계 / 건강·생활 실행 조언 + 해야 할 3가지 / 피할 3가지."""
    d = _MO_ACTION.get(c_kr)
    if not d:
        return ""
    do_li = "".join(f"<li>{x}</li>" for x in d["do"])
    av_li = "".join(f"<li>{x}</li>" for x in d["avoid"])
    ps = 'style="margin:0 0 .9em 0;font-size:14px;line-height:1.9;color:#374151;word-break:keep-all"'
    ul = 'style="margin:0 0 .8em 1.1em;padding:0;font-size:14px;line-height:1.9;color:#374151;word-break:keep-all"'
    return (
        f'<div class="z-section work">'
        f'<h2><span class="z-icon">🧭</span> {c_kr} 이달의 실행 가이드</h2>'
        f'<p {ps}>💼 <b>일·사업</b> — {d["work"]}</p>'
        f'<p {ps}>🤝 <b>인간관계</b> — {d["rel"]}</p>'
        f'<p {ps}>🌿 <b>건강·생활</b> — {d["life"]}</p>'
        f'<p {ps}><b>✅ 이번 달 해야 할 3가지</b></p><ul {ul}>{do_li}</ul>'
        f'<p {ps}><b>🚫 이번 달 피할 3가지</b></p><ul {ul}>{av_li}</ul>'
        f'</div>'
    )



# ══════════════════════════════════════════════════════════════════
# TOP5 공통: 별자리 주간 / 띠별 월간 (2026-11)
# ══════════════════════════════════════════════════════════════════
_T5_MEDAL = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
_T5_SERIF = "font-family:'Noto Serif KR',Georgia,serif;max-width:660px;margin:0 auto"


def _t5_box(title, inner, bg="#f5f3ff", bd="#ddd6fe", fg="#4c1d95"):
    return (f'<div style="{_T5_SERIF};margin-bottom:1.6em;background:{bg};border:1px solid {bd};border-radius:14px;padding:16px 18px">'
            f'<p style="margin:0 0 .6em;font-size:14px;font-weight:700;color:{fg}">{title}</p>{inner}</div>')


def _t5_p(txt, extra=""):
    return (f'<p style="margin:0 0 .7em;font-size:14px;line-height:1.95;color:#374151;word-break:keep-all;{extra}">{txt}</p>')


def _zodiac_week_rank(mon_date, sun_date, week_seed):
    """별자리 12개를 '이번 주 하늘' 기준으로 점수화한다.
    달: 같은 별자리에 머문 날 +2 / 같은 원소 별자리에 머문 날 +1 (7일, 정오 기준)
    금성: 같은 별자리 +2.5 / 같은 원소 +1.5, 목성: 같은 별자리 +2 / 같은 원소 +1 (주 중간 기준)
    태양이 그 별자리에 있으면 +1. 동점은 주차 시드로 가른다.
    반환: [(별자리, 점수, 근거문장)] 점수 내림차순. 천문 계산이 안 되면 None."""
    try:
        e = _sky_lib()
        if not e:
            return None
        from datetime import timedelta as _td
        moon_days = []
        for k in range(7):
            d = mon_date + _td(days=k)
            moon_days.append(_SKY_SIGNS[int(_sky_ecl_lon(e.Moon, _sky_kst_noon_utc(d)) // 30) % 12])
        mid = _sky_kst_noon_utc(mon_date + _td(days=3))
        ven = _SKY_SIGNS[int(_sky_ecl_lon(e.Venus, mid) // 30) % 12]
        jup = _SKY_SIGNS[int(_sky_ecl_lon(e.Jupiter, mid) // 30) % 12]
        sun = _SKY_SIGNS[int(_sky_ecl_lon(e.Sun, mid) // 30) % 12]
        out = []
        for i, sg in enumerate(_SKY_SIGNS):
            el = _SKY_ELEMENT[sg]
            own = sum(1 for m in moon_days if m == sg)
            same = sum(1 for m in moon_days if m != sg and _SKY_ELEMENT[m] == el)
            sc = own * 2 + same * 1
            parts = []
            if own:
                parts.append(f"달이 {sg}에 {own}일 머묾")
            if same:
                parts.append(f"달이 같은 {el} 원소 별자리에 {same}일 머묾")
            if ven == sg:
                sc += 2.5; parts.append(f"금성이 {sg}에 있음")
            elif _SKY_ELEMENT[ven] == el:
                sc += 1.5; parts.append(f"금성이 같은 {el} 원소({ven})에 있음")
            if jup == sg:
                sc += 2; parts.append(f"목성이 {sg}에 있음")
            elif _SKY_ELEMENT[jup] == el:
                sc += 1; parts.append(f"목성이 같은 {el} 원소({jup})에 있음")
            if sun == sg:
                sc += 1; parts.append("태양이 머무는 계절")
            sc += ((i + week_seed) % 12) * 0.01
            out.append((sg, sc, " · ".join(parts) if parts else "하늘의 큰 자극이 적은 조용한 주간"))
        out.sort(key=lambda x: -x[1])
        return out
    except Exception as _ex:
        print(f"⚠️ 별자리 순위 하늘 계산 실패: {_ex}")
        return None


_BR_NAMES = ["자(子)", "축(丑)", "인(寅)", "묘(卯)", "진(辰)", "사(巳)", "오(午)", "미(未)", "신(申)", "유(酉)", "술(戌)", "해(亥)"]
_BR_EL = ["물", "흙", "나무", "나무", "흙", "불", "불", "흙", "쇠", "쇠", "흙", "물"]
_BR_EN = ["rat", "ox", "tiger", "rabbit", "dragon", "snake", "horse", "sheep", "monkey", "rooster", "dog", "pig"]
_BR_GEN = {"나무": "불", "불": "흙", "흙": "쇠", "쇠": "물", "물": "나무"}   # 상생
_BR_HAP6 = [(0, 1), (2, 11), (3, 10), (4, 9), (5, 8), (6, 7)]
_BR_HAP3 = [{8, 0, 4}, {2, 6, 10}, {5, 9, 1}, {11, 3, 7}]


def _animal_month_rank(month_str, month_seed):
    """12띠를 그 달의 월지(양력 월 기준 근사)와의 관계로 점수화한다.
    육합 +3 / 삼합 +2 / 같은 띠 +1 / 월지가 그 띠의 오행을 생(生)해 줌 +1 / 충 -1."""
    m = re.match(r"\s*(\d{4})년\s*(\d{1,2})월", month_str)
    mo = int(m.group(2)) if m else 1
    bi = mo % 12
    out = []
    for i in range(12):
        sc, why = 0.0, []
        if (i, bi) in _BR_HAP6 or (bi, i) in _BR_HAP6:
            sc += 3; why.append(f"{_BR_NAMES[bi]}월과 육합(六合)")
        elif i != bi and any(i in g and bi in g for g in _BR_HAP3):
            sc += 2; why.append(f"{_BR_NAMES[bi]}월과 삼합(三合)")
        if i == bi:
            sc += 1; why.append(f"{_BR_NAMES[bi]}월 — 본인의 달")
        if (i - bi) % 12 == 6:
            sc -= 1; why.append(f"{_BR_NAMES[bi]}월과 충(冲) — 변화가 큰 달")
        if _BR_GEN.get(_BR_EL[bi]) == _BR_EL[i] and _BR_EL[bi] != _BR_EL[i]:
            sc += 1; why.append(f"월의 기운({_BR_EL[bi]})이 {_BR_EL[i]} 기운을 도움(상생)")
        sc += ((i + month_seed) % 12) * 0.01
        out.append((i, sc, " · ".join(why) if why else "월지와 직접 맞닿는 관계가 적은 평온한 달"))
    out.sort(key=lambda x: -x[1])
    return out, bi


def _t5_assemble(kind, ranked, stories, compact, period, subject, accent="#7c3aed"):
    """kind: 'week'|'month'. ranked: [(name, emoji, score, basis)] 순위순. stories: name->상세 HTML.
    compact: name->(핵심한줄, 해야 할 일, 피할 일). 반환: (intro_html, sections_html)."""
    unit = "이번 주" if kind == "week" else "이달"
    n = len(ranked)
    top = ranked[:5]
    rest = ranked[5:]
    anchor = lambda i: (f"t5-{i+1}")
    # 1) 한줄요약 + 목차
    first = top[0][0]
    summ = _t5_box("📌 한 줄 요약",
                   _t5_p(f"{period} {subject} TOP5의 1위는 <b>{first}</b>입니다. 2위 {top[1][0]}, 3위 {top[2][0]}, "
                         f"4위 {top[3][0]}, 5위 {top[4][0]} 순이며, 6~12위는 '한 박자 쉬어 가는 흐름'으로 짧게 정리했습니다.", "margin:0"))
    toc_links = [f'<a href="#{anchor(i)}">{_T5_MEDAL[i]} {nm}</a>' for i, (nm, *_r) in enumerate(top)]
    toc_links += [f'<a href="#t5-rest">6~12위 간단 정리</a>', '<a href="#t5-table">12개 전체 순위표</a>',
                  '<a href="#t5-sum">한 번에 정리</a>']
    toc = _t5_box("📚 목차", f'<p style="margin:0;font-size:13px;line-height:2.3;word-break:keep-all">{" · ".join(toc_links)}</p>')
    # 2) 순위 기준 안내
    if kind == "week":
        how = ("순위는 이번 주(월~일) 달의 위치와 금성·목성의 자리를 바탕으로, 각 별자리와 같은 별자리·같은 원소에 하늘의 기운이 "
               "얼마나 모이는지 점수로 계산한 <b>재미용 지표</b>입니다. 아래 &lsquo;하늘 근거&rsquo;에 어떤 점수가 붙었는지 적어 두었습니다.")
    else:
        how = ("순위는 이달의 월지(月支)와 각 띠의 관계(육합·삼합·상생·충)를 점수로 계산한 <b>재미용 지표</b>입니다. "
               "절기 기준 월지는 월초 며칠 차이가 있을 수 있어 양력 월 기준으로 근사했고, 각 띠 아래에 &lsquo;월지 근거&rsquo;를 적어 두었습니다.")
    how_box = _t5_box("🔎 순위는 이렇게 정했습니다", _t5_p(how, "margin:0"), "#f9fafb", "#e5e7eb", "#374151")
    intro = (f'<p style="{_T5_SERIF};margin-bottom:1.2em;font-size:15px;line-height:2.0;color:#374151;word-break:keep-all">'
             f'{period}의 {subject}를 <b>TOP5</b>로 먼저 보여드립니다. 1~5위는 자세히, 6~12위는 핵심만 짧게 정리했고, '
             f'맨 아래 전체 순위표에서 본인의 {"별자리" if kind=="week" else "띠"}를 바로 찾을 수 있습니다.</p>'
             f'{summ}{toc}{how_box}')
    # 3) TOP5 상세
    secs = []
    for i, (nm, em, sc, basis) in enumerate(top):
        secs.append(
            f'<h2 id="{anchor(i)}" style="{_T5_SERIF};margin-top:1.8em;margin-bottom:.4em;font-size:20px;color:#4c1d95">'
            f'{_T5_MEDAL[i]} {i+1}위 · {em + " " if em else ""}{nm}</h2>'
            f'<p style="{_T5_SERIF};margin-bottom:1em;font-size:12.5px;color:#7c3aed;word-break:keep-all">'
            f'{"🔭 하늘 근거" if kind=="week" else "🀄 월지 근거"} — {basis}</p>'
            f'{stories[nm]}<div class="z-divider">✦</div>')
    # 4) 6~12위 간단
    cards = []
    for j, (nm, em, sc, basis) in enumerate(rest):
        rk = 6 + j
        hl, do1, av1 = compact[nm]
        hl = re.sub(r'^\s*\S*\s*'+re.escape(nm)+r'(은|는|이|가)?\s*', '', hl).strip() or hl
        cards.append(
            f'<div id="t5-r{rk}" style="margin:0 0 1em;padding:12px 14px;border:1px solid #ede9fe;border-radius:12px">'
            f'<p style="margin:0 0 .4em;font-size:14.5px;font-weight:700;color:#4c1d95">{rk}위 · {em + " " if em else ""}{nm}</p>'
            f'{_t5_p(hl, "margin:0 0 .4em")}'
            f'{_t5_p("✅ <b>해 보면 좋은 일</b> — " + do1, "margin:0 0 .3em;font-size:13.5px")}'
            f'{_t5_p("🚫 <b>피하면 좋은 일</b> — " + av1, "margin:0;font-size:13.5px")}'
            f'</div>')
    rest_html = (f'<h2 id="t5-rest" style="{_T5_SERIF};margin-top:1.8em;margin-bottom:.4em;font-size:19px;color:#4c1d95">'
                 f'🍃 6~12위 — 한 박자 쉬어 가는 흐름</h2>'
                 f'{_t5_p("순위가 낮다고 운이 나쁜 것은 아닙니다. 하늘의 자극이 덜 모인 만큼 서두르지 않고 리듬을 고르기 좋은 흐름이라는 뜻으로, 핵심만 짧게 적었습니다.")}'
                 + "".join(cards))
    # 5) 전체 순위표
    rows = []
    for i, (nm, em, sc, basis) in enumerate(ranked):
        tgt = f"#{anchor(i)}" if i < 5 else f"#t5-r{i+1}"
        mk = _T5_MEDAL[i] if i < 5 else str(i + 1)
        short = basis.split(" · ")[0]
        rows.append(f'<tr style="border-bottom:1px solid #f3f4f6"><td style="padding:6px 4px">{mk}</td>'
                    f'<td style="padding:6px 4px;white-space:nowrap"><a href="{tgt}">{em + " " if em else ""}{nm}</a></td>'
                    f'<td style="padding:6px 4px;font-size:12px;color:#6b7280;text-align:left;word-break:keep-all">{short}</td></tr>')
    table = (f'<h2 id="t5-table" style="{_T5_SERIF};margin-top:1.8em;margin-bottom:.5em;font-size:19px;color:#4c1d95">'
             f'📋 12개 전체 순위표</h2>'
             f'<table style="width:100%;max-width:660px;margin:0 auto 1.6em;border-collapse:collapse;font-size:13px;text-align:center">'
             f'<thead><tr style="color:{accent};border-bottom:1px solid #ddd6fe"><th>순위</th><th>{"별자리" if kind=="week" else "띠"}</th>'
             f'<th>{"하늘 근거" if kind=="week" else "월지 근거"}(대표)</th></tr></thead><tbody>{"".join(rows)}</tbody></table>')
    # 6) 한 번에 정리
    _cl = lambda nm: re.sub(r'^\s*\S*\s*'+re.escape(nm)+r'(은|는|이|가)?\s*', '', compact[nm][0]).strip() or compact[nm][0]
    li = "".join(f'<li style="margin-bottom:.4em">{_T5_MEDAL[i]} <b>{nm}</b> — {_cl(nm)}</li>' for i, (nm, *_r) in enumerate(top))
    sumbox = (f'<div id="t5-sum">' + _t5_box("✅ 한 번에 정리 — TOP5",
              f'<ul style="margin:0 0 .6em 1.1em;padding:0;font-size:14px;line-height:1.9;color:#374151;word-break:keep-all">{li}</ul>'
              + _t5_p(f"6~12위도 {unit} 해 보면 좋은 일 한 가지씩만 챙기면 충분합니다. 순위는 재미로 보는 참고 지표이니 부담 없이 활용해 보시기 바랍니다.", "margin:0")) + '</div>')
    # 7) FAQ — [2026-12-28] 자주 묻는 질문 삭제
    faq = ""
    return intro, "\n".join(secs) + rest_html + table + sumbox + faq




# ══════════════════════════════════════════════════════════════════
# 🧭 오늘의 기운 맞춤 나들이 — 블로그 글 끝(FAQ 뒤) 링크 카드 (2026-11-24)
#  도구 본체는 호호플레이(hohoplaylab.com)의 festival/today-outing.html. 주소가 바뀌면 아래 한 줄만 고친다.
# ══════════════════════════════════════════════════════════════════
OUTING_URL = "https://hohoplaylab.com/festival/today-outing.html"
_OUTING_TEXT = {
    "week": [
        "이번 주 별자리 흐름을 읽었다면, 오늘 하루는 어디서 보낼까요? 생년월일을 넣으면 오늘운세와 간단 사주를 보여 주고, 오늘의 기운에 맞는 나들이 장소 3곳과 일정표를 PDF로 만들어 드립니다.",
        "별자리 흐름을 확인한 뒤에는 몸을 움직여 볼 차례입니다. 간단 사주로 오늘 부족한 기운을 살피고, 그 기운을 채워 줄 가볼 만한 곳과 하루 일정표를 받아 보세요.",
    ],
    "month": [
        "이달의 띠 흐름을 읽은 뒤, 오늘의 기운에 맞는 나들이를 골라 보세요. 생년월일만 넣으면 오늘운세와 간단 사주, 어울리는 장소 3곳, 하루 일정표까지 한 번에 확인할 수 있습니다.",
        "한 달의 흐름을 봤다면 오늘 하루의 기운도 가볍게 살펴보세요. 부족한 기운을 채워 줄 나들이 장소를 추천받고, 일정표는 PDF로 저장해 가족과 나눌 수 있습니다.",
    ],
    "omni": [
        "이번 주 어울리는 조합을 봤다면, 오늘은 직접 나가 볼 차례입니다. 생년월일 하나로 오늘의 기운에 맞는 나들이 코스와 일정표를 확인해 보세요.",
        "별과 띠의 궁합을 읽은 다음에는 오늘의 기운으로 하루를 계획해 보세요. 간단 사주와 오늘운세를 보고, 가볼 만한 곳 3곳을 일정표로 받아 보실 수 있습니다.",
    ],
}


def outing_card_html(kind, seed=0):
    """FAQ 뒤에 붙는 '오늘의 기운 맞춤 나들이' 링크 카드. 글 종류별·주차별로 설명 문구가 달라진다."""
    try:
        pool = _OUTING_TEXT.get(kind) or _OUTING_TEXT["week"]
        txt = pool[int(seed) % len(pool)]
        return (
            '<div style="font-family:\'Noto Serif KR\',Georgia,serif;max-width:660px;margin:1.6em auto;'
            'background:linear-gradient(135deg,#f5f3ff,#ede9fe);border:1px solid #ddd6fe;border-radius:16px;padding:18px 20px">'
            '<p style="margin:0 0 .5em;font-size:16px;font-weight:700;color:#4c1d95">🧭 오늘의 기운 맞춤 나들이</p>'
            f'<p style="margin:0 0 .9em;font-size:14px;line-height:1.9;color:#374151;word-break:keep-all">{txt}</p>'
            f'<a href="{OUTING_URL}" target="_blank" rel="noopener" '
            'style="display:inline-block;background:#7c3aed;color:#fff;text-decoration:none;font-size:14px;font-weight:700;'
            'padding:10px 20px;border-radius:12px">🧭 나들이 추천 받으러 가기</a>'
            '<p style="margin:.8em 0 0;font-size:12px;color:#6b7280">재미와 참고를 위한 도구이며, 입력한 정보는 저장되지 않습니다.</p>'
            '</div>'
        )
    except Exception:
        return ""


def build_zodiac_weekly_post(today_str, combine=False):
    """별자리별 주간운세 12개 — 관계·일·돈·건강 4영역 구성
    combine=True (2026-10-21~): 12개를 한 편의 통합 포스트 1개로 합쳐 [그 1개짜리 리스트]를 반환한다."""
    # ── 기준 날짜: today_str(=발행 기준일, FORCE_DATE 반영)을 우선 사용 ──
    # 이전에는 now_kst()를 다시 호출해 today_str을 무시했기 때문에,
    # FORCE_DATE/FORCE_WEEKLY로 수동 재실행하거나 실행 시각이 자정 경계를
    # 넘길 경우 주차/날짜 범위가 실제 발행 기준일과 어긋날 수 있었다.
    try:
        ref_date = datetime.strptime(today_str, "%Y년 %m월 %d일").date()
    except (ValueError, TypeError):
        ref_date = now_kst().date()
    # 2026-11-02: 별자리 주간운세는 토요일에 '다가오는 한 주(다음 월~일)' 기준으로 발행한다.
    #  토·일에 실행되면 다음 주 월요일을 기준일로 삼고, 월~금 실행(FORCE_DATE 수동 포함)은 기존처럼 그 주 기준.
    if ref_date.weekday() >= 5:
        ref_date = ref_date + timedelta(days=7 - ref_date.weekday())
    dow        = ref_date.weekday()
    mon_date   = ref_date - timedelta(days=dow)
    sun_date   = mon_date + timedelta(days=6)
    month_str  = f"{mon_date.month}월"
    week_num   = (mon_date.day - 1) // 7 + 1
    week_label = f"{month_str} {week_num}주차"
    week_range = f"{mon_date.month}/{mon_date.day} ~ {sun_date.month}/{sun_date.day}"

    # 별자리별 4영역 주간 내용 풀
    _W_AREAS = {
        "양자리": {
            "관계": "관계에서 먼저 움직이는 쪽이 유리한 한 주입니다. 양자리 특유의 직접적인 방식이 오히려 상대방에게 신뢰를 줍니다. 연락하고 싶었던 사람이 있다면 지금이 맞는 타이밍입니다.",
            "일":   "새로운 프로젝트나 아이디어를 시작하기 좋은 흐름입니다. 단, 여러 가지를 동시에 벌이려는 충동은 조심하시기 바랍니다. 하나에 집중하는 것이 이번 주의 핵심 전략입니다.",
            "돈":   "충동적인 지출이 생기기 쉬운 흐름입니다. 구매 전 하루만 더 생각하는 습관이 이번 주 지갑을 지켜줍니다.",
            "건강": "에너지가 넘치는 만큼 과도하게 쓰지 않도록 주의하시기 바랍니다. 80%만 쓰고 20%는 남겨두는 것이 이번 주 건강 포인트입니다.",
        },
        "황소자리": {
            "관계": "오래된 인연에게서 따뜻한 에너지를 얻는 흐름입니다. 새로운 만남보다 기존 관계를 더 깊게 다지는 쪽이 이번 주에는 맞습니다.",
            "일":   "꾸준히 해온 것들이 인정받기 시작하는 흐름입니다. 새로 벌이기보다 하던 일을 완성하는 데 집중하시기 바랍니다.",
            "돈":   "안정적인 금전 흐름이 이어집니다. 장기 저축 목표를 점검하거나 불필요한 지출을 정리하기 좋은 한 주입니다.",
            "건강": "규칙적인 루틴이 가장 중요한 한 주입니다. 흐트러진 생활 패턴이 있다면 지금 다시 정비하시기 바랍니다.",
        },
        "쌍둥이자리": {
            "관계": "대화에서 좋은 연결이 만들어지는 흐름입니다. 쌍둥이자리 특유의 언어 감각이 관계에서 가장 빛나는 한 주입니다.",
            "일":   "정보 수집과 소통이 중요한 업무에서 탁월한 결과가 나오는 흐름입니다. 단, 집중력이 분산되지 않도록 할 일 목록은 두 가지로 줄이시기 바랍니다.",
            "돈":   "다양한 금전 정보가 들어오는 흐름입니다. 비교하고 검토한 뒤 결정하는 것이 이번 주의 현명한 소비 방식입니다.",
            "건강": "정신적 피로가 쌓이기 쉬운 한 주입니다. 하루 30분이라도 디지털 기기에서 벗어나는 시간을 확보하시기 바랍니다.",
        },
        "게자리": {
            "관계": "공감 능력이 가장 높아지는 한 주입니다. 주변 사람들의 마음을 읽고 배려하는 태도가 관계를 더 깊게 만들어 줍니다. 단, 타인의 감정을 너무 많이 흡수하지 않도록 주의하시기 바랍니다.",
            "일":   "꼼꼼하게 챙기는 업무에서 좋은 결과가 나오는 흐름입니다. 팀 분위기를 살피는 것도 이번 주 중요한 역할입니다.",
            "돈":   "감정적인 소비를 조심하시기 바랍니다. 기분에 따른 지출보다 계획된 소비가 이번 주에는 맞습니다.",
            "건강": "감정이 소화기에 영향을 주기 쉬운 한 주입니다. 따뜻한 음식과 충분한 수면이 이번 주 건강 포인트입니다.",
        },
        "사자자리": {
            "관계": "존재감이 빛나는 한 주입니다. 주변 사람들에게 진심 어린 격려를 전하는 것이 관계에서 가장 강한 카드가 됩니다.",
            "일":   "발표나 제안에서 탁월한 결과가 기대됩니다. 사자자리 특유의 카리스마가 업무에서 가장 빛나는 한 주입니다.",
            "돈":   "큰 지출 결정은 다음 주로 미루시기 바랍니다. 다만 자신에게 투자하는 지출이라면 이번 주도 가치 있습니다.",
            "건강": "에너지를 폭발적으로 쓰는 패턴을 조심하시기 바랍니다. 번아웃이 오기 전에 미리 충전하는 것이 이번 주의 핵심입니다.",
        },
        "처녀자리": {
            "관계": "말보다 행동으로 마음을 전하는 편이 효과적인 한 주입니다. 작은 것을 챙겨주는 세심한 배려가 관계를 빛나게 합니다.",
            "일":   "꼼꼼함이 중요한 실수를 막아주는 한 주입니다. 단, 완벽을 추구하다 진행이 늦어지지 않도록 80% 완성도에서 넘어가는 연습이 필요합니다.",
            "돈":   "가계부 점검과 불필요한 자동결제 정리에 좋은 타이밍입니다. 처녀자리 특유의 꼼꼼한 금전 감각이 이번 주 빛을 발합니다.",
            "건강": "소화기 건강에 신경 쓰시기 바라는 한 주입니다. 규칙적인 식사와 충분한 수분 섭취가 이번 주 건강 포인트입니다.",
        },
        "천칭자리": {
            "관계": "균형 잡힌 관계가 더욱 단단해지는 흐름입니다. 갈등이 있다면 이번 주가 중재하기 좋은 타이밍입니다. 자신의 의견도 분명히 표현하시기 바랍니다.",
            "일":   "결정을 더 이상 미루지 않는 것이 중요한 한 주입니다. 기한을 정하고 그 안에서 결정하는 연습이 핵심입니다.",
            "돈":   "수입과 지출의 균형을 점검하기 좋은 흐름입니다. 파트너와 금전 계획을 함께 이야기하기 좋은 한 주이기도 합니다.",
            "건강": "몸의 균형을 맞추는 것이 중요한 한 주입니다. 요가나 필라테스처럼 균형을 잡는 운동이 특히 잘 맞습니다.",
        },
        "전갈자리": {
            "관계": "깊은 연결이 강화되는 흐름입니다. 신뢰하는 사람에게는 마음을 조금 열어보시기 바랍니다. 솔직한 대화가 이번 주 관계를 더 단단하게 만들어 줍니다.",
            "일":   "집중력이 최고조에 이르는 한 주입니다. 어려운 업무나 분석이 필요한 과제를 처리하기 좋은 흐름입니다.",
            "돈":   "직관적인 금전 판단이 정확하게 맞아떨어지는 흐름입니다. 다만 숨겨진 비용이 있는지 이번 주 꼼꼼히 확인하시기 바랍니다.",
            "건강": "감정을 억누르면 몸으로 나오기 쉬운 한 주입니다. 강도 높은 운동으로 감정을 건강하게 발산하시기 바랍니다.",
        },
        "사수자리": {
            "관계": "새로운 만남이나 인연이 시작되기 좋은 흐름입니다. 자유로운 방식으로 다가가는 것이 관계에서 가장 자연스러운 한 주입니다.",
            "일":   "마무리가 중요한 한 주입니다. 새로 시작하기보다 하던 일을 완성하는 데 집중하시기 바랍니다. 사수자리 특유의 큰 그림이 팀에게 방향을 제시해 줍니다.",
            "돈":   "큰 수입과 큰 지출이 동시에 생기기 쉬운 흐름입니다. 작은 지출들을 이번 주 꼼꼼하게 관리하시기 바랍니다.",
            "건강": "야외 활동이 가장 좋은 충전 방법이 되는 한 주입니다. 실내보다 바깥에서 움직이는 시간을 늘려보시기 바랍니다.",
        },
        "염소자리": {
            "관계": "신뢰를 바탕으로 한 관계가 빛을 발하는 흐름입니다. 말보다 행동으로 신뢰를 보여주는 것이 이번 주에는 가장 강한 카드입니다.",
            "일":   "목표를 향해 한 걸음씩 나아가는 한 주입니다. 빠른 결과를 기대하기보다, 지금 하고 있는 것들이 차곡차곡 쌓이고 있다는 걸 믿으시기 바랍니다.",
            "돈":   "장기 금전 계획을 실행하기 좋은 흐름입니다. 안전한 금융 상품을 검토하거나 저축 목표를 점검하기 좋은 한 주입니다.",
            "건강": "관절이나 무릎 건강에 이번 주 조금 더 신경 쓰시기 바랍니다. 무리하게 일하다 몸에 탈이 나는 패턴을 조심하시기 바랍니다.",
        },
        "물병자리": {
            "관계": "공통된 가치관에서 관계가 깊어지는 흐름입니다. 지적인 교류가 이번 주 가장 좋은 연결 방식이 되어줍니다.",
            "일":   "독창적인 아이디어가 인정받는 흐름입니다. 남들이 생각하지 못한 방식으로 접근하는 것이 이번 주의 가장 강한 전략입니다.",
            "돈":   "새로운 수입원 아이디어가 구체화되는 흐름입니다. 기술이나 혁신과 관련된 금전 기회에 이번 주 주목해보시기 바랍니다.",
            "건강": "뇌와 신경계 건강에 이번 주 조금 더 신경 쓰시기 바랍니다. 디지털 기기에서 벗어나는 시간을 의도적으로 만들어보시기 바랍니다.",
        },
        "물고기자리": {
            "관계": "깊은 공감이 중요한 연결을 만드는 흐름입니다. 누군가의 아픔을 진심으로 이해해주는 태도가 이번 주 가장 강한 관계의 힘이 됩니다.",
            "일":   "창의적인 작업에서 탁월한 결과가 나오는 흐름입니다. 직관을 믿고 감성적인 접근을 이번 주 시도해보시기 바랍니다.",
            "돈":   "타인을 위한 지출이 많아지지 않도록 주의하시기 바랍니다. 자신의 여유를 먼저 확인한 뒤 베푸는 것이 이번 주에는 맞습니다.",
            "건강": "감정이 신체에 영향을 주기 쉬운 한 주입니다. 충분한 수면과 물 가까이에서 보내는 시간이 이번 주 건강 포인트입니다.",
        },
    }

    results = []
    _stories = []   # combine=True 일 때 별자리별 본문을 모아 둔다
    _cmp = {}   # TOP5 간단 정리용 (이름 → (핵심 한 줄, 할 일, 피할 일))
    for z in ZODIACS:
        fortune  = zodiac_weekly_fortune(z['kr'])
        rating   = stars()
        card_id  = f"zwfc-{z['en']}"

        raw_total, raw_money, raw_health, raw_love = pick_score(z['kr'])
        total = raw_total
        signal = _zodiac_weekly_title_keyword(raw_total, raw_money, raw_health, raw_love)

        z_info   = ZODIAC_INFO.get(z['kr'], {})
        z_tip    = z_info.get("tip", "")
        # 주간운세 — "오늘" 표현을 "이번 주" 표현으로 치환
        if z_tip:
            z_tip = (z_tip
                .replace("오늘 ", "이번 주 ")
                .replace("오늘은 ", "이번 주에는 ")
                .replace("오늘도 ", "이번 주도 ")
                .replace("하루 한 번", "하루하루")
                .replace("하루에", "한 주에")
            )
        z_compat = z_info.get("compatible", "")

        def _w_flow(score):
            if score >= 80: return "이번 주 흐름이 잘 열려 있는 주간입니다."
            if score >= 65: return "안정적인 흐름의 주간입니다."
            if score >= 50: return "잔잔하게 흘러가는 주간입니다."
            return "신중하게 움직여야 하는 주간입니다."

        _we  = _W_ENDINGS[ref_date.day % len(_W_ENDINGS)]
        # 별자리별 속담 — 기준 날짜(ref_date) 시드 기반
        _wq  = pick_proverb_for(z['kr'], ref_date.day, mode='weekly')
        _wq_html = _proverb_bridge_html(_wq, color="#7c3aed", light="#faf5ff")
        kst_day = ref_date.day

        # 공감층
        _W_EMPATHY_LOCAL = {
            "양자리":     "이번 주 시작은 의욕 있게 했는데 어느 순간 힘이 빠지는 패턴이 반복되고 있습니다.",
            "황소자리":   "이번 주 변화가 생길 것 같아 불안한 감각이 있습니다.",
            "쌍둥이자리": "이번 주 너무 많은 것에 동시에 관심이 가서 정작 중요한 것을 놓칠 것 같습니다.",
            "게자리":     "이번 주 감정 기복이 평소보다 조금 더 크게 느껴지는 시기입니다.",
            "사자자리":   "이번 주 열심히 하고 있는데 주변의 반응이 기대에 미치지 못하는 상황입니다.",
            "처녀자리":   "이번 주 완벽하게 준비하려다 오히려 시작이 늦어지고 있습니다.",
            "천칭자리":   "이번 주 결정해야 할 것이 있는데 어느 쪽이 맞는지 계속 고민 중입니다.",
            "전갈자리":   "이번 주 주변을 너무 많이 분석하다 정작 자신의 에너지가 소진되고 있습니다.",
            "사수자리":   "이번 주 새로운 것을 시작하고 싶은 충동이 강한데 마무리할 것들이 쌓여 있습니다.",
            "염소자리":   "이번 주 꾸준히 하고 있는데 결과가 아직 보이지 않아 지치는 시기입니다.",
            "물병자리":   "이번 주 자신만의 방식이 맞는지 의심이 드는 순간이 있습니다.",
            "물고기자리": "이번 주 타인의 감정에 너무 많이 영향을 받아 자신의 중심을 잃을 것 같습니다.",
        }
        empathy = _W_EMPATHY_LOCAL.get(z['kr'], "")

        # 이번 주 4영역 내용
        areas = _W_AREAS.get(z['kr'], {})
        area_rel    = areas.get("관계", "이번 주 관계에서 먼저 움직이는 것이 유리합니다.")
        area_work   = areas.get("일",   "이번 주 집중력이 높아지는 흐름입니다.")
        area_money  = areas.get("돈",   "이번 주 계획된 소비가 맞는 방향입니다.")
        area_health = areas.get("건강", "이번 주 충분한 휴식이 필요합니다.")

        # 브릿지
        _bridges = [
            f"그 감각이 이번 주 {z['kr']}의 흐름에서 비롯된 것입니다.",
            f"이번 주 {z['kr']}의 에너지가 그 방향을 만들어내고 있습니다.",
            f"그 이유가 이번 주 흐름 안에 있습니다.",
            f"이번 주 별자리 흐름이 그 감각의 원인입니다.",
        ]
        tfb = _bridges[kst_day % len(_bridges)]

        compat_tip_html_w = (
            f'<h3 style="margin:0 0 1.4em 0;font-size:14px;font-weight:600;color:#374151">이번 주 잘 맞는 별자리는 {z_compat}입니다.</h3>'
        ) if z_compat else ''

        kw_list = [
            z['kr'], f"{z['kr']} 주간운세", f"{z['kr']} 이번주운세",
            f"{z['kr']} {week_label}", "별자리 주간운세",
            f"{z['kr']} {month_str}", "주간운세", "별자리운세",
            f"{z['kr']} 특징", f"{z['kr']} 성격", f"{z['kr']} 궁합",
            f"{z['kr']} 관계운", f"{z['kr']} 금전운", f"{z['kr']} 건강운",
            # ── 날짜 다양성 강화: 주차 라벨 하나뿐이던 것을 실제 날짜 범위·연도까지 확장 ──
            f"{z['kr']} {week_range}", f"{z['kr']} {mon_date.year}년 {week_label}",
            f"{mon_date.year}년 {month_str} 별자리 주간운세", f"{week_range} 주간운세",
        ]
        kw_list += pick_seo_keywords(z['kr'], kst_day)
        tag_html = "".join(f'<span class="tag">{t}</span>' for t in kw_list)
        title = f"{z['kr']} {week_label} 주간운세 {week_range} | {signal}"

        story_html = f'''
<div style="font-family:'Noto Serif KR',Georgia,serif;max-width:660px;margin:0 auto">

  <p class="fortune-lead">{(z['emoji'] + ' ') if z.get('emoji') else ''}{z['kr']} — {z_info.get("trait","")}</p>
  <div class="z-traits">
    <span class="z-trait">🌿 <b>{z_info.get("element","")}</b></span>
    <span class="z-trait">🪐 <b>{z_info.get("ruling","")}</b></span>
    <span class="z-trait">✅ {z_info.get("strength","")}</span>
    <span class="z-trait">⚠️ {z_info.get("weakness","")}</span>
  </div>

  <div class="z-today">
    <span class="z-today-label">💭 이번 주 핵심 메시지</span>
    <p>{empathy}</p>
  </div>

  <div style="font-family:'Noto Serif KR',Georgia,serif">

    <p style="margin:0 0 0.5em 0;font-size:13px;font-weight:600;color:#a78bfa">{tfb}</p>
    <p style="margin:0 0 1.4em 0;font-size:15px;line-height:2.0;color:#374151;word-break:keep-all">{fortune}</p>

    <div class="z-divider">✦</div>

    <div class="z-section love">
      <h2><span class="z-icon">❤️</span> {z['kr']} 이번 주 관계</h2>
      <p>{area_rel}</p>
    </div>

    <div class="z-section work">
      <h2><span class="z-icon">💼</span> {z['kr']} 이번 주 일</h2>
      <p>{area_work}</p>
    </div>

    <div class="z-section money">
      <h2><span class="z-icon">💰</span> {z['kr']} 이번 주 돈</h2>
      <p>{area_money}</p>
    </div>

    <div class="z-section health">
      <h2><span class="z-icon">💪</span> {z['kr']} 이번 주 건강</h2>
      <p>{area_health}</p>
    </div>

    <p class="z-bridge" style="margin-top:8px">이번 주 {z['kr']}{_iga(z['kr'])} 집중해야 할 것입니다.</p>
    <p style="margin:0 0 1.4em 0;font-size:14px;line-height:1.9;color:#374151;word-break:keep-all">{z_tip if z_tip else "이번 주 에너지를 잘 활용하려면 방향을 먼저 정하는 것이 중요합니다."}</p>
    {_wk_action_html(z['kr'])}
    {compat_tip_html_w}

    {'' if combine else '<p style="margin:0 0 1.4em 0;font-size:14px;line-height:1.9;color:#374151;word-break:keep-all">' + pick_insight_bridge(kst_day+2, mode='weekly') + '</p>'}

  </div>

  {'' if combine else _weekly_closing_html(_we, kst_day)}

</div>'''

        if combine:
            _stories.append((z, story_html))
            _wk_todo, _wk_av = _WK_ACTION.get(z['kr'], (['한 가지 일에 먼저 집중하기'], '서두르며 결정하는 선택'))
            _cmp[z['kr']] = (_plain(str(empathy), 70), _wk_todo[0], _wk_av)
            continue

        content_html = f"""{style()}
<div class="wrap">
  <div class="hero">
    <h2>📅 {z['emoji']} {z['kr']} 주간운세</h2>
    <p>{week_range} · {z['date']}</p>
    <div style="margin-top:8px;display:inline-block;background:rgba(255,255,255,0.2);
                padding:3px 12px;border-radius:20px;font-size:12px">{signal}</div>
  </div>

  {post_img('weekly', f"{z['kr']} 주간운세")}

  {story_html}

  <div class="card"><span class="badge">🔍 관련 키워드</span>
    <div class="tag-cloud">{tag_html}</div>
  </div>

  <!-- 관련 콘텐츠 링크 -->
  {related_content_links("별자리주간")}

  {site_link()}
  {comment_prompt("weekly")}
  <div class="meta">※ 재미로 보는 운세 콘텐츠입니다 · 매주 업데이트</div>
</div>"""

        search_description = _plain(
            f"{z['kr']} {week_range} 주간운세 — {signal}. {_wq['proverb']} {_wq['meaning']}", 155
        )
        results.append((title, content_html, ["별자리주간", z['kr'], "주간운세"], search_description))

    if combine:
        toc = " · ".join(
            f'<a href="#wz-{i+1}">{(zz["emoji"] + " ") if zz.get("emoji") else ""}{zz["kr"]}</a>' for i, (zz, _) in enumerate(_stories)
        )
        sections = "\n".join(
            f'<div id="wz-{i+1}" style="margin:0 0 2.4em 0">{sh}</div>\n<div class="z-divider">✦</div>'
            for i, (zz, sh) in enumerate(_stories)
        )
        intro = (
            f'<p style="font-family:\'Noto Serif KR\',Georgia,serif;max-width:660px;margin:0 auto 1.2em;'
            f'font-size:15px;line-height:2.0;color:#374151;word-break:keep-all">'
            f'{week_range}, {week_label}의 열두 별자리 흐름을 한 편에 모았습니다. '
            f'별자리마다 이번 주의 핵심 메시지와 관계·일·돈·건강 네 영역을 나누어 정리했으니, '
            f'아래 목차에서 본인의 별자리로 이동하여 읽어보시기 바랍니다.</p>'
            f'<p style="max-width:660px;margin:0 auto 2em;font-size:13px;line-height:2.2;color:#7c3aed;word-break:keep-all">{toc}</p>'
        )
        _wseed = mon_date.toordinal() // 7
        _rk = _zodiac_week_rank(mon_date, sun_date, _wseed)
        if _rk:
            _emo = {zz['kr']: (zz.get('emoji') or '') for zz, _ in _stories}
            _smap = {zz['kr']: sh for zz, sh in _stories}
            _ranked = [(nm, _emo.get(nm, ''), sc, why) for nm, sc, why in _rk]
            intro, sections = _t5_assemble("week", _ranked, _smap, _cmp, f"{week_range} {week_label}", "별자리 주간운세")
            _w_top1 = _ranked[0][0]
        else:
            _w_top1 = None
        _body_text = re.sub(r"<[^>]+>", "", intro + sections)
        _body_len  = len(re.sub(r"\s", "", _body_text))
        print(f"📏 별자리 주간운세 통합 본문 길이: 공백 제외 {_body_len:,}자" +
              ("" if _body_len >= 3000 else "  ⚠️ 3,000자 미만"))
        all_tags = [f"{zz['kr']} 주간운세" for zz, _ in _stories] + [
            "별자리 주간운세", f"{week_label} 주간운세", f"{week_range} 주간운세",
            f"{mon_date.year}년 {month_str} 별자리 주간운세", "12별자리 주간운세", "이번주 별자리운세"]
        tag_html_all = "".join(f'<span class="tag">{t}</span>' for t in all_tags)
        title_c = (f"별자리 {week_label} 주간운세 {week_range} TOP5 — 이번 주 1위는 {_w_top1}" if _w_top1 else f"별자리 {week_label} 주간운세 {week_range} | 12별자리 한눈에 보기")
        sky_html = sky_basis_html(mon_date, sun_date, "week")   # 이번 주 하늘의 움직임(근거)
        # TOP5 형식에서는 FAQ 뒤에 마무리 문구를 붙이지 않는다(순위 구성이 실패해 기존 형식으로 돌아간 경우만 유지)
        _w_closing = "" if _w_top1 else (
            f'<div style="font-family:\'Noto Serif KR\',Georgia,serif;max-width:660px;margin:0 auto 1.4em">'
            f'<p style="margin:0 0 1.4em 0;font-size:14px;line-height:1.9;color:#374151;word-break:keep-all">{pick_insight_bridge(kst_day+2, mode="weekly")}</p>'
            f'{_weekly_closing_html(_W_ENDINGS[ref_date.day % len(_W_ENDINGS)], kst_day)}</div>')
        content_c = f"""{style()}
<div class="wrap">
  <div class="hero">
    <h2>📅 12별자리 주간운세</h2>
    <p>{week_range} · {week_label}</p>
  </div>

  {post_img('weekly', "별자리 주간운세")}

  {intro}

  {sky_html}

  {sections}

  {_w_closing}

  {outing_card_html('week', mon_date.toordinal() // 7)}

  <div class="card"><span class="badge">🔍 관련 키워드</span>
    <div class="tag-cloud">{tag_html_all}</div>
  </div>

  <!-- 관련 콘텐츠 링크 -->
  {related_content_links("별자리주간")}

  {site_link()}
  {comment_prompt("weekly")}
  <div class="meta">※ 재미로 보는 운세 콘텐츠입니다 · 매주 업데이트</div>
</div>"""
        desc_c = _plain(f"{week_range} 별자리 주간운세 TOP5 — 이번 주 하늘의 움직임으로 순위를 매기고, 1~5위는 관계·일·돈·건강까지 자세히, 6~12위는 핵심만 정리했습니다.", 155)
        return [(title_c, content_c, ["별자리주간", "주간운세"], desc_c)]
    return results



def _build_monthly_card(card_id, month_str, emoji, kr, headline, upper, mid, lower, proverb):
    u  = upper[:40] + ("..." if len(upper)  > 40 else "")
    m  = mid[:40]   + ("..." if len(mid)    > 40 else "")
    lo = lower[:40] + ("..." if len(lower)  > 40 else "")
    hl = headline.replace("\n", " ").strip()
    wrap  = 'style="max-width:660px;margin:0 auto;padding:28px 24px;border-radius:20px;'
    wrap += "background:linear-gradient(160deg,#f5f0ff 0%,#ede9fe 100%);"
    wrap += "font-family:'Noto Serif KR',Georgia,serif\""
    html  = '<div id="' + card_id + '" ' + wrap + '>'
    html += '<div style="font-size:11px;letter-spacing:.16em;color:#9d8bc7;text-align:center;margin-bottom:12px">' + month_str + ' · 달빛서재</div>'
    html += '<div style="text-align:center;font-size:32px;margin-bottom:4px">' + emoji + '</div>'
    html += '<div style="text-align:center;font-size:18px;font-weight:700;color:#4c1d95;margin-bottom:16px">' + kr + ' 월간운세</div>'
    html += '<div style="font-size:13px;line-height:2.0;color:#374151;word-break:keep-all;margin-bottom:14px">' + hl + '</div>'
    html += '<div style="border-top:1px solid #ddd6fe;padding-top:14px;margin-bottom:14px;font-size:12px;line-height:1.95;color:#6b7280;word-break:keep-all">'
    html += '<div style="margin-bottom:5px"><strong style="color:#7c3aed">상순</strong> ' + u  + '</div>'
    html += '<div style="margin-bottom:5px"><strong style="color:#7c3aed">중순</strong> ' + m  + '</div>'
    html += '<div><strong style="color:#7c3aed">하순</strong> '                              + lo + '</div></div>'
    html += '<div style="background:rgba(124,58,237,.08);border-radius:10px;padding:12px;margin-bottom:14px;font-size:13px;color:#4c1d95;text-align:center;word-break:keep-all">❝ ' + proverb + ' ❞</div>'
    html += '<div style="font-size:11px;color:#9ca3af;text-align:center;letter-spacing:.1em">todayhoroscopelaboratory.blogspot.com</div>'
    html += '</div>'
    fname = kr + '_' + month_str.replace(' ', '') + '월간운세'
    btn   = '<button id="savebtn-' + card_id + '" class="save-btn" onclick="saveFortuneCard(\'' + card_id + '\', \'' + fname + '\')">📥 이미지로 저장</button>'
    return html, btn

def build_chinese_monthly_post(today_str, combine=False):
    """띠별 월간운세 12개 — 별과띠가만나는시간 방식 스토리텔링
    combine=True (2026-10-21~): 12개를 한 편의 통합 포스트 1개로 합쳐 [그 1개짜리 리스트]를 반환한다."""
    month_str = get_next_month_str()
    results   = []
    _stories  = []   # combine=True 일 때 띠별 본문을 모아 둔다
    _cmp_m    = {}   # TOP5 간단 정리용
    _summ     = []   # combine=True 일 때 (띠, 핵심 메시지, 행운 키워드) — 한눈에 보기 표용

    v2_df    = csv("chinese_monthly_v2.csv")
    m1000_df = csv("chinese_monthly_1000.csv")  # ← 추가 fortune 풀 (다양성 확보)

    # 범용 문장 판별: 이름을 지운 문장이 4개 이상의 띠에 공통으로 들어 있으면 범용 문장
    _KR_NAMES = [cc['kr'] for cc in CHINESE_ZODIACS]
    def _m1000_norm(t):
        t = str(t)
        for _n in _KR_NAMES:
            t = t.replace(_n, '')
        return t.strip()
    _m1000_generic = set()
    try:
        if (not m1000_df.empty) and 'animal_zodiac' in m1000_df.columns:
            _tmp = m1000_df.assign(_n=m1000_df['fortune'].map(_m1000_norm))
            _cnt = _tmp.groupby('_n')['animal_zodiac'].nunique()
            _m1000_generic = set(_cnt[_cnt >= 4].index)
    except Exception:
        _m1000_generic = set()

    def _m1000_fortune(en_name, month_seed):
        """chinese_monthly_1000.csv에서 띠별 fortune 1개 — 월 기준 시드(일간 운세와 분리)"""
        if m1000_df.empty or 'animal_zodiac' not in m1000_df.columns:
            return ""
        m = m1000_df[m1000_df['animal_zodiac'] == en_name]
        if m.empty:
            return ""
        # (2026-10-21) 여러 띠가 같이 쓰는 범용 문장(원래 8개 템플릿)은 띠 성격과 어긋날 수 있어,
        #  그 띠 전용 문장이 3개 이상 있으면 범용 문장을 제외하고 고른다.
        try:
            _g = m[~m['fortune'].map(_m1000_norm).isin(_m1000_generic)]
            if len(_g) >= 3:
                m = _g
        except Exception:
            pass
        idx = month_seed % len(m)
        return str(m.iloc[idx]['fortune'])

    def _v2_row(en_name):
        if v2_df.empty:
            return None
        m = v2_df[v2_df['animal_zodiac'] == en_name]
        return m.sample(1).iloc[0] if not m.empty else None

    # ── 띠별 고유 특성 정보 ──
    _CHINESE_INFO = {
        "rat":     {"kr":"쥐띠",    "trait":"빠른 판단력과 정보 수집 능력이 뛰어난 타입", "strength":"민첩함·창의성·적응력", "weakness":"과도한 걱정·우유부단", "monthly_tip":"쥐띠에게 이달은 정보가 곧 기회인 시기입니다. 빠르게 움직이되 검증을 먼저 하는 것이 핵심입니다."},
        "ox":      {"kr":"소띠",    "trait":"꾸준하고 성실하며 한번 시작한 것은 끝까지 완수하는 타입", "strength":"인내·신뢰감·실행력", "weakness":"변화 거부·고집", "monthly_tip":"소띠에게는 꾸준함이 이달 가장 강한 무기입니다. 새로 시작하는 것보다 지속하는 쪽이 더 좋은 결과를 만들어 냅니다."},
        "tiger":   {"kr":"호랑이띠","trait":"용감하고 카리스마가 강하며 리더십이 자연스럽게 나오는 타입", "strength":"추진력·용기·리더십", "weakness":"충동적·기다림 어려움", "monthly_tip":"호랑이띠는 이달 에너지가 넘치는 시기를 맞습니다. 그 에너지를 한 방향으로 집중하는 것이 가장 중요한 전략입니다."},
        "rabbit":  {"kr":"토끼띠",  "trait":"섬세하고 눈치가 빠르며 조화를 추구하는 타입", "strength":"공감능력·세심함·사교성", "weakness":"우유부단·회피 경향", "monthly_tip":"토끼띠는 관계에서 가장 빛나는 한 달을 보냅니다. 먼저 다가가는 것이 이달 더 좋은 연결을 만들어 줍니다."},
        "dragon":  {"kr":"용띠",    "trait":"카리스마가 강하고 이상이 높으며 큰 그림을 보는 타입", "strength":"열정·창의성·카리스마", "weakness":"완벽주의·고집", "monthly_tip":"이달 용띠는 큰 아이디어를 실행으로 옮기기 좋은 시기입니다. 단, 세부 계획도 함께 챙기시기 바랍니다."},
        "snake":   {"kr":"뱀띠",    "trait":"직관이 예리하고 신중하며 깊게 생각하는 타입", "strength":"통찰력·신중함·집중력", "weakness":"의심·감정 표현 어려움", "monthly_tip":"뱀띠는 직관이 가장 정확하게 작동하는 한 달을 보냅니다. 충분히 관찰한 뒤 움직이는 것이 맞는 방식입니다."},
        "horse":   {"kr":"말띠",    "trait":"자유를 사랑하고 활동적이며 변화를 즐기는 타입", "strength":"열정·적응력·사교성", "weakness":"끈기 부족·집중 분산", "monthly_tip":"말띠는 활동적인 에너지가 올라오는 시기를 이달 맞이합니다. 하나에 집중하는 것이 가장 좋은 결과를 만들어 냅니다."},
        "sheep":   {"kr":"양띠",    "trait":"온화하고 배려심이 깊으며 예술적 감수성이 풍부한 타입", "strength":"공감능력·창의성·온화함", "weakness":"자기주장 약함·의존적", "monthly_tip":"이달 양띠는 자신의 의견을 먼저 표현하는 연습이 필요한 시기입니다. 배려만큼 자기 자신도 챙기시기 바랍니다."},
        "monkey":  {"kr":"원숭이띠","trait":"재치 있고 영리하며 새로운 것을 빠르게 습득하는 타입", "strength":"지능·유머·적응력", "weakness":"집중력 분산·변덕", "monthly_tip":"원숭이띠는 아이디어가 풍부한 한 달을 보냅니다. 그 아이디어를 하나 선택해서 완성하는 것이 이달 핵심입니다."},
        "rooster": {"kr":"닭띠",    "trait":"성실하고 꼼꼼하며 완벽을 추구하는 타입", "strength":"성실함·책임감·분석력", "weakness":"완벽주의·비판적", "monthly_tip":"닭띠는 꼼꼼함이 빛나는 시기를 이달 맞이합니다. 완벽하지 않아도 진행하는 연습이 더 좋은 결과를 만들어 냅니다."},
        "dog":     {"kr":"개띠",    "trait":"충성스럽고 정직하며 신뢰를 중시하는 타입", "strength":"충성심·정직함·책임감", "weakness":"걱정 많음·융통성 부족", "monthly_tip":"개띠는 신뢰를 쌓는 행동이 이달 가장 빛나는 시기를 맞습니다. 말보다 행동으로 보여주는 것이 가장 강한 전략입니다."},
        "pig":     {"kr":"돼지띠",  "trait":"낙천적이고 인정이 많으며 베푸는 것을 좋아하는 타입", "strength":"낙천성·인정·성실함", "weakness":"순진함·지나친 관대함", "monthly_tip":"이달 돼지띠는 나눔이 돌아오는 흐름입니다. 베푸는 것도 좋지만 자신의 여유를 먼저 확인하시기 바랍니다."},
    }

    for c in CHINESE_ZODIACS:
        card_id   = f"cmc-{c['en']}"
        v2        = _v2_row(c['en'])
        info      = _CHINESE_INFO.get(c['en'], {})
        kst_now   = now_kst()
        kst_day   = kst_now.day

        # v2 데이터 추출
        def _strip_emoji(t):
            """텍스트 앞 이모지·특수기호 제거"""
            import re as _re3
            return _re3.sub(
                r'^[\U00010000-\U0010ffff\U00002600-\U000027BF\U0001F300-\U0001FAFF'
                r'\u2000-\u206F\u2E00-\u2E7F\s#*0-9\u20E3\uFE0F\u200D]+',
                '', str(t)
            ).strip()

        def _fix_frag(t):
            """CSV의 명사형 끝맺음("…시기.", "…타이밍.", "…가능성.")을 문장으로 마무리"""
            t = re.sub(r'(시기|타이밍|때)\.(?=\s|$)', r'\1입니다.', str(t))
            t = re.sub(r'가능성\.(?=\s|$)', '가능성이 있습니다.', t)
            t = re.sub(r'충동\.(?=\s|$)', '충동이 생기는 시기입니다.', t)
            return t

        headline  = str(v2['headline'])  if v2 is not None and 'headline'  in v2.index else f"이달 {c['kr']}에게 중요한 변화가 시작됩니다."
        upper     = _fix_frag(_strip_emoji(v2['upper']))    if v2 is not None and 'upper'     in v2.index else ""
        mid       = _fix_frag(_strip_emoji(v2['mid']))      if v2 is not None and 'mid'       in v2.index else ""
        lower     = _fix_frag(_strip_emoji(v2['lower']))    if v2 is not None and 'lower'     in v2.index else ""
        lucky_kw  = (
            f"{v2['lucky_color']} · {v2['lucky_number']} · {v2['lucky_place']}"
            if v2 is not None and 'lucky_color' in v2.index else ""
        )
        avoid_kw  = str(v2['avoid'])     if v2 is not None and 'avoid'     in v2.index else ""
        sympathy  = str(v2['sympathy'])  if v2 is not None and 'sympathy'  in v2.index else ""

        monthly_tip = info.get("monthly_tip", "")
        trait       = info.get("trait", "")

        # 공감층 — 이달 띠별 감각
        # ── 달빛서재 입장 문장 풀 (50개) ──
        # ── 달빛서재 입장/책발견/계산대 문장 — library_entrance.csv ──
        _month_seed = kst_now.year * 12 + kst_now.month
        _ANIMAL_IDX = {'rat':0,'ox':1,'tiger':2,'rabbit':3,'dragon':4,'snake':5,
                       'horse':6,'sheep':7,'goat':7,'monkey':8,'rooster':9,'dog':10,'pig':11}
        _aid = _ANIMAL_IDX.get(c['en'], 0)

        # (2026-10-21) 달빛서재 입장/책 발견/계산대 장면 제거 — 별자리주간·별과띠 주간판과 같은 구성으로 통일

        # 인과 브릿지
        _to_period_bridges = [
            f"그 흐름이 이달 상순·중순·하순에 걸쳐 이렇게 전개됩니다.",
            f"이달 {c['kr']}의 에너지가 기간별로 다르게 작동합니다.",
            f"그 원인이 이달 흐름 안에 있습니다. 기간별로 살펴보겠습니다.",
            f"이달을 세 구간으로 나누면 그 흐름이 더 명확하게 보입니다.",
            f"그 감각이 이달 어떻게 전개되는지 살펴보겠습니다.",
        ]
        _to_tip_bridges_m = [
            f"그 흐름을 알고 나면 이달을 다르게 쓸 수 있습니다.",
            f"이달 {c['kr']}에게 가장 중요한 방향이 있습니다.",
            f"이달 이 흐름을 가장 잘 활용하는 방법입니다.",
            f"그리고 이달 {c['kr']}의 고유한 강점이 작동합니다.",
            f"이달의 핵심 방향입니다.",
        ]
        tpb = _to_period_bridges[(kst_day + _aid) % len(_to_period_bridges)]
        tmb = _to_tip_bridges_m[(kst_day + 1 + _aid) % len(_to_tip_bridges_m)]

        # 추가 fortune (chinese_monthly_1000.csv) — 월 기준 시드 (일간운세 day 시드와 분리)
        _month_seed = kst_now.year * 12 + kst_now.month  # 월이 바뀌면 값이 바뀌는 시드
        extra_fortune = _m1000_fortune(c['en'], _month_seed)

        # peak_tip / low_tip — 시간대 제외, 내용만 활용 (월 시드)
        _cz_row_m = chinese_zodiac[chinese_zodiac['animal_zodiac'] == c['en']]
        _m_peak_tip = ''
        _m_low_tip  = ''
        if not _cz_row_m.empty:
            _sample_m = _cz_row_m.sample(1, random_state=_month_seed % 100)
            def _yo(t):
                t = re.sub(r'져요(?=[.!?\s]|$)', '집니다', t)
                t = re.sub(r'려요(?=[.!?\s]|$)', '립니다', t)
                t = re.sub(r'져요', '집니다', t)
                return t
            if 'peak_tip' in _cz_row_m.columns:
                _m_peak_tip = _yo(_to_formal(str(_sample_m['peak_tip'].iloc[0])))
            if 'low_tip' in _cz_row_m.columns:
                _m_low_tip  = _yo(_to_formal(str(_sample_m['low_tip'].iloc[0])))

        _TRAIT_CLOSERS = [
            "이달은 그 성향이 가장 자연스럽게 빛나는 시기입니다.",
            "이달에는 이 기질이 평소보다 또렷하게 드러납니다.",
            "이달의 흐름 속에서 이 성향이 가장 큰 힘이 됩니다.",
            "이달은 이 타고난 성향을 믿고 따라가기 좋은 시기입니다.",
        ]

        # trait → extra_fortune 자연스러운 연결 어미 (월 시드로 순환)
        _EXTRA_LINKS = [
            "여기에 더해, 이달의 흐름을 짚어보면 이렇습니다.",
            "이런 성향이 이달에는 이렇게 이어집니다.",
            "이달의 흐름에서도 이 특성이 드러납니다.",
            "이런 기질이 이달 흐름과 만나면 다음과 같습니다.",
        ]
        extra_link = _EXTRA_LINKS[_month_seed % len(_EXTRA_LINKS)]

        # 기간별 HTML
        period_items = []
        if upper: period_items.append(("상순", upper, "#3b82f6"))
        if mid:   period_items.append(("중순", mid,   "#7c3aed"))
        if lower: period_items.append(("하순", lower, "#16a34a"))
        def _clean_period(label, txt):
            """'하순에는 하순에 …' 같은 접두 중복 제거 + CSV 안의 줄바꿈 정리"""
            t = re.sub(r'\s+', ' ', str(txt)).strip()
            t = re.sub(r'^' + label + r'(에서는|에는|에서|엔|에)\s*', '', t)
            return t
        period_html = "</p><p>".join(
            f'<strong style="color:{col}">{label}</strong>에는 {_clean_period(label, txt)}'
            for label, txt, col in period_items
        )

        # lucky / avoid — 인라인 텍스트 (박스 없이)
        lucky_html   = f'<p style="margin:0 0 1.4em 0">이달의 행운 키워드는 <strong>{lucky_kw}</strong>입니다.</p>' if lucky_kw else ''
        avoid_html_m = f'<p style="margin:0 0 1.4em 0">반대로 이달 조심해야 할 것은 {avoid_kw}입니다.</p>' if avoid_kw else ''

        # 이달 엔딩
        _me_pool = [
            ("이달을 잘 살아내는 것으로 충분합니다.",
             f"이달 {c['kr']}의 에너지를 믿으시기 바랍니다.",
             monthly_tip if monthly_tip else "이달 하나만 선택하고 그것에 집중하시기 바랍니다."),
            (f"이달 {c['kr']}에게 필요한 것은 방향입니다.",
             "방향이 맞으면 속도는 자연스럽게 따라옵니다.",
             monthly_tip if monthly_tip else "이달 이것 하나만 실천하시기 바랍니다."),
            ("이달 쌓이고 있는 것들이 있습니다.",
             "눈에 보이지 않더라도 분명히 진행 중입니다.",
             monthly_tip if monthly_tip else "이달 가장 중요한 한 가지에 집중하시기 바랍니다."),
        ]
        _me = _me_pool[kst_day % len(_me_pool)]
        # 띠별 속담 — 날짜 시드 기반
        _mq  = pick_proverb_for(c['kr'], kst_day, mode='monthly')
        _mq_html = _proverb_bridge_html(_mq, color="#5b21b6", light="#fdf4ff")

        # SEO
        kw_list = [
            c['kr'], f"{c['kr']} 월간운세", f"{c['kr']} {month_str}",
            f"{c['kr']} 이달운세", "띠별월간", "월간운세", "무료운세",
            f"{c['kr']} 특징", f"{c['kr']} 이달",
        ]
        kw_list += pick_seo_keywords(c['kr'], kst_day)
        tag_html = "".join(f'<span class="tag">{t}</span>' for t in kw_list)

        # 제목용 SEO 조합형 키워드 — 공식 D 구조 ('이달' 프레임)
        # 월간 포스트는 지수(total/money 등)를 계산하지 않으므로 월+띠 인덱스 시드로 순환
        _M_TITLE_KEYWORDS = [
            "금전운과 지출 관리 포인트", "애정운과 관계 변화", "직장·인간관계 흐름 정리",
            "컨디션과 회복 타이밍", "전체 운세 흐름 분석", "이달의 균형과 선택 포인트",
            "금전·관계 흐름 분석", "조심해야 할 점 정리",
        ]
        _title_kw = _M_TITLE_KEYWORDS[(_month_seed + _aid) % len(_M_TITLE_KEYWORDS)]
        title = f"{c['kr']} {month_str} 월간운세 | {_title_kw}"

        # 별자리주간과 같은 구성: 특징 칩 → 핵심 메시지 → 이달의 흐름 → 이달의 특성 → 조심할 점 → 속담
        _hl = headline.replace(chr(10), ' ').strip()
        _sy = sympathy.replace(chr(10), ' ').strip()
        _chip_lucky = f'<span class="z-trait">🍀 <b>{lucky_kw}</b></span>' if lucky_kw else ''
        _avoid_box = ''
        if avoid_kw or _m_low_tip:
            _avoid_box = f'''
  <div class="z-section money">
    <h2><span class="z-icon">⚠️</span> {c['kr']} 이달 조심할 점</h2>
    {avoid_html_m}
    <p style="color:#6b7280;font-size:13px">{_m_low_tip}</p>
  </div>'''
        # 단독(비통합) 발행일 때만 개별 마무리를 붙인다. 통합 글은 맨 끝에 한 번만 마무리한다.
        _tail = "" if combine else f'''
  <p style="margin:1.6em 0 0.6em 0;font-size:15px;font-weight:500;color:#374151">"{_me[0]}"</p>
  <p style="margin:0 0 1.6em 0;font-size:14px;color:#6d28d9">{_me[1]}</p>'''

        story_html = f'''
<div style="font-family:'Noto Serif KR',Georgia,serif;max-width:660px;margin:0 auto">

  <p class="fortune-lead">{c['emoji']} {c['kr']} — {trait}</p>
  <div class="z-traits">
    <span class="z-trait">✅ {info.get("strength","")}</span>
    <span class="z-trait">⚠️ {info.get("weakness","")}</span>
    {_chip_lucky}
  </div>

  <div class="z-today">
    <span class="z-today-label">💭 이달 핵심 메시지</span>
    <p>{_hl}</p>
  </div>
  {f'<p style="margin:0 0 1.4em 0;font-size:14px;line-height:1.9;color:#6b7280;word-break:keep-all">{_sy}</p>' if _sy else ''}

  <div class="z-divider">✦</div>

  <div class="z-section work">
    <h2><span class="z-icon">🌙</span> {c['kr']} 이달의 흐름</h2>
    <p class="z-bridge">{tpb}</p>
    <p>{period_html}</p>
  </div>

  <div class="z-section health">
    <h2><span class="z-icon">🀄</span> {c['kr']} 이달의 특성</h2>
    <p class="z-bridge">{tmb}</p>
    <p>{c['kr']}{"는" if (ord(c["kr"][-1])-0xAC00)%28==0 else "은"} 본래 {trait}입니다. {_TRAIT_CLOSERS[(_month_seed + _aid) % len(_TRAIT_CLOSERS)]}</p>
    {f'<p>{extra_link} {extra_fortune}</p>' if extra_fortune else ''}
    <p>{_m_peak_tip}</p>
  </div>
  {_avoid_box}

  {_mo_action_html(c['kr'])}

  <p style="margin:1.4em 0 0;font-size:14px;line-height:1.9;color:#374151;word-break:keep-all">{info.get("monthly_tip","")}</p>
  {_tail}

</div>'''


        if combine:
            _stories.append((c, story_html))
            _mh = re.search(r'["“]([^"”]{2,30})["”]', _hl)
            _summ.append((c, _mh.group(1) if _mh else _hl, lucky_kw))
            _ma = _MO_ACTION.get(c['kr'], {})
            _cmp_m[c['kr']] = (_plain(_hl, 70), (_ma.get('do') or ['한 달 일정을 주 단위로 나눠 적기'])[0], (_ma.get('avoid') or ['서두르며 결정하기'])[0])
            continue

        # ── 이미지 저장 카드 (띠별 월간 전용) ──
        _proverb_card = str(_mq.get('proverb', _mq.get('속담', '')))
        image_card_m, save_btn_m = _build_monthly_card(
            card_id, month_str, c['emoji'], c['kr'],
            headline, upper, mid, lower, _proverb_card
        )
        content_html = f"""{style()}
<div class="wrap">
  <div class="hero" style="background:linear-gradient(135deg,#7c3aed,#4c1d95)">
    <h2>🌙 {c['emoji']} {c['kr']} 월간운세</h2>
    <p>{month_str}</p>
    <div style="margin-top:8px;display:inline-block;background:rgba(255,255,255,0.2);
                padding:3px 12px;border-radius:20px;font-size:12px">{headline[:25]}</div>
  </div>

  {post_img('monthly', f"{c['kr']} 월간운세")}

  {story_html}


  {image_card_m}

  {save_btn_m}

  <div class="card"><span class="badge">🔍 관련 키워드</span>
    <div class="tag-cloud">{tag_html}</div>
  </div>

  <!-- 관련 콘텐츠 링크 -->
  {related_content_links("띠별월간")}

  {site_link()}
  {comment_prompt("monthly")}
  <div class="meta">※ 재미로 보는 운세 콘텐츠입니다 · 매월 업데이트</div>
</div>"""

        _desc_meaning = str(_mq.get('풀이', _mq.get('meaning', '')))
        search_description = _plain(
            f"{c['kr']} {month_str} 월간운세 — {headline}. {_proverb_card} {_desc_meaning}", 155
        )
        results.append((title, content_html, ["띠별월간", c['kr'], "월간운세"], search_description))

    if combine:
        toc = " · ".join(
            f'<a href="#mc-{i+1}">{cc["emoji"]} {cc["kr"]}</a>' for i, (cc, _) in enumerate(_stories)
        )
        sections = "\n".join(
            f'<h2 id="mc-{i+1}" style="font-family:\'Noto Serif KR\',Georgia,serif;max-width:660px;'
            f'margin:1.6em auto 0.6em;font-size:20px;color:#4c1d95">{cc["emoji"]} {cc["kr"]} {month_str} 월간운세</h2>\n'
            f'{sh}\n<div class="z-divider">✦</div>'
            for i, (cc, sh) in enumerate(_stories)
        )
        _rows = "".join(
            f'<tr style="border-bottom:1px solid #f3f4f6"><td style="padding:6px 4px;white-space:nowrap">'
            f'<a href="#mc-{i+1}">{cc["emoji"]} {cc["kr"]}</a></td>'
            f'<td style="padding:6px 4px;text-align:left;word-break:keep-all">{hl}</td>'
            f'<td style="padding:6px 4px;font-size:12px;color:#6b7280;word-break:keep-all">{lk}</td></tr>'
            for i, (cc, hl, lk) in enumerate(_summ)
        )
        table_html = (
            '<table style="width:100%;max-width:660px;margin:0 auto 1.4em;border-collapse:collapse;'
            'font-size:13px;text-align:center">'
            '<thead><tr style="color:#7c3aed;border-bottom:1px solid #ddd6fe">'
            '<th>띠</th><th>이달 핵심 메시지</th><th>행운 키워드</th></tr></thead>'
            f'<tbody>{_rows}</tbody></table>'
        )
        intro = (
            f'<p style="font-family:\'Noto Serif KR\',Georgia,serif;max-width:660px;margin:0 auto 1.2em;'
            f'font-size:15px;line-height:2.0;color:#374151;word-break:keep-all">'
            f'{month_str}의 열두 띠 흐름을 한 편에 모았습니다. 띠마다 핵심 메시지와 상순·중순·하순의 흐름, '
            f'타고난 특성과 조심할 점을 나누어 정리했으니, 아래 표나 목차에서 본인의 띠로 이동하여 읽어보시기 바랍니다.</p>'
            f'<h2 style="font-family:\'Noto Serif KR\',Georgia,serif;max-width:660px;margin:0 auto .6em;'
            f'font-size:15px;color:#4c1d95">한눈에 보는 {month_str} 열두 띠</h2>'
            f'{table_html}'
            f'<p style="max-width:660px;margin:0 auto 2em;font-size:13px;line-height:2.2;color:#7c3aed;word-break:keep-all">{toc}</p>'
        )
        _mseed = kst_now.year * 12 + kst_now.month
        try:
            _mrk, _bi = _animal_month_rank(month_str, _mseed)
            _by_en = {cc['en']: (cc, sh) for cc, sh in _stories}
            _ranked_m, _smap_m, _cmap_m = [], {}, {}
            for i, sc, why in _mrk:
                cc, sh = _by_en[_BR_EN[i]]
                _ranked_m.append((cc['kr'], cc['emoji'], sc, why))
                _smap_m[cc['kr']] = sh
            intro, sections = _t5_assemble("month", _ranked_m, _smap_m, _cmp_m, month_str, "띠별 월간운세")
            _m_top1 = _ranked_m[0][0]
        except Exception as _ex:
            print(f"⚠️ 띠 TOP5 구성 실패, 기존 형식 사용: {_ex}")
            _m_top1 = None
        quote_clean = _plain(str(pick_quote()[0]), 120)
        closing = (
            f'<p style="font-family:\'Noto Serif KR\',Georgia,serif;max-width:660px;margin:1.4em auto 0;'
            f'font-size:14px;line-height:1.95;color:#6d28d9;word-break:keep-all">'
            f'이달을 잘 살아내는 것으로 충분합니다. 열두 띠의 흐름을 함께 살펴보았습니다. 자신의 띠가 건네는 방향을 기억하며 한 달을 천천히 걸어가시기 바랍니다.</p>'
        )
        if _m_top1:
            closing = ""   # TOP5 형식: FAQ 뒤 마무리 문구 없음
        _body_text = re.sub(r"<[^>]+>", "", intro + sections + closing)
        _body_len  = len(re.sub(r"\s", "", _body_text))
        print(f"📏 띠별 월간운세 통합 본문 길이: 공백 제외 {_body_len:,}자" +
              ("" if _body_len >= 3000 else "  ⚠️ 3,000자 미만"))
        all_tags = [f"{cc['kr']} 월간운세" for cc, _ in _stories] + [
            "띠별 월간운세", f"{month_str} 월간운세", f"{month_str} 띠별운세", "12띠 월간운세", "이달의 띠별운세"]
        tag_html_all = "".join(f'<span class="tag">{t}</span>' for t in all_tags)
        title_c = (f"띠별 {month_str} 월간운세 TOP5 — 이달 1위는 {_m_top1}" if _m_top1 else f"띠별 {month_str} 월간운세 | 12띠 한눈에 보기")
        try:
            import calendar as _calm
            _mm = re.match(r"(\d{4})년\s*(\d{1,2})월", month_str)
            _my, _mo = int(_mm.group(1)), int(_mm.group(2))
            sky_html = sky_basis_html(date(_my, _mo, 1), date(_my, _mo, _calm.monthrange(_my, _mo)[1]), "month")
        except Exception as _ex:
            print(f"⚠️ 월간 하늘 블록 생략: {_ex}")
            sky_html = ""
        content_c = f"""{style()}
<div class="wrap">
  <div class="hero" style="background:linear-gradient(135deg,#7c3aed,#4c1d95)">
    <h2>🌙 12띠 월간운세</h2>
    <p>{month_str}</p>
  </div>

  {post_img('monthly', "띠별 월간운세")}

  {intro}

  {sky_html}

  {sections}

  {closing}

  {outing_card_html('month', kst_now.month)}

  <div class="card"><span class="badge">🔍 관련 키워드</span>
    <div class="tag-cloud">{tag_html_all}</div>
  </div>

  <!-- 관련 콘텐츠 링크 -->
  {related_content_links("띠별월간")}

  {site_link()}
  {comment_prompt("monthly")}
  <div class="meta">※ 재미로 보는 운세 콘텐츠입니다 · 매월 업데이트</div>
</div>"""
        desc_c = _plain(f"{month_str} 띠별 월간운세 TOP5 — 이달 월지와의 관계로 순위를 매기고, 1~5위는 상순·중순·하순과 실행 가이드까지 자세히, 6~12위는 핵심만 정리했습니다.", 155)
        return [(title_c, content_c, ["띠별월간", "월간운세"], desc_c)]
    return results



# ── 별자리×띠 스페셜 조언 데이터베이스 (2+4 방식): 144쌍 — (이유, 실천 조언) ──
_OMNIBUS_SPECIAL_ADVICE = {
    # 양자리
    ("양자리","쥐띠"):    ("양자리의 추진력과 쥐띠의 정보력이 같은 방향을 가리키고 있습니다. 빠르게 판단하고 빠르게 실행하는 두 에너지가 오늘 완벽하게 맞물립니다.", "이 두 에너지가 만난다면 가장 먼저 떠오른 아이디어를 바로 실행해보시기 바랍니다."),
    ("양자리","소띠"):    ("오늘따라 양자리의 시작 에너지가 소띠의 완성 에너지를 만납니다. 시작은 양자리가, 마무리는 소띠가 담당하는 찰떡같은 조합입니다.", "지금이라면 양자리인 분은 먼저 제안하고, 소띠인 분은 그것을 구체화하는 역할을 나눠보시기 바랍니다."),
    ("양자리","호랑이띠"):("이 조합에서는 두 화성 에너지가 만나는 날입니다. 양자리와 호랑이띠 모두 앞으로 나아가는 힘이 강한 조합입니다.", "이 두 에너지가 만난다면 서로의 추진력을 인정하고 방향만 맞추면 강력한 시너지가 생깁니다."),
    ("양자리","토끼띠"):  ("이런 날엔 양자리의 직접적인 에너지가 토끼띠의 세심함을 만납니다. 속도와 배려가 균형을 이루는 날입니다.", "이 조합이라면 양자리인 분은 속도를 조금 늦추고, 토끼띠인 분의 섬세한 조언에 귀 기울여보시기 바랍니다."),
    ("양자리","용띠"):    ("지금 이 흐름에서는 두 강한 에너지가 같은 방향을 바라보는 날입니다. 양자리의 시작력과 용띠의 카리스마가 오늘 극대화됩니다.", "한번 이렇게 해보면 좋습니다. 이 조합이 함께 움직인다면 누구도 막을 수 없는 흐름을 만들 수 있습니다."),
    ("양자리","뱀띠"):    ("가만히 보면, 양자리의 빠른 실행과 뱀띠의 깊은 직관이 만납니다. 빠르게 가되 방향을 틀리지 않는 조합입니다.", "이럴 때는 결정 전에 뱀띠의 직관적 판단을 먼저 확인하시기 바랍니다."),
    ("양자리","말띠"):    ("흥미롭게도 가장 강한 행동 에너지가 모이는 날입니다. 양자리와 말띠 모두 멈추는 것이 가장 어려운 타입입니다.", "이 두 에너지가 만난다면 함께 움직이되 중간에 한 번 방향을 점검하시기 바랍니다."),
    ("양자리","양띠"):    ("돌아보면, 양자리의 추진력이 양띠의 따뜻함을 만납니다. 관계에서 좋은 에너지가 흐르는 조합입니다.", "이런 흐름이라면 먼저 다가가는 것이 좋은 결과를 만듭니다. 양자리인 분이 먼저 연락하시기 바랍니다."),
    ("양자리","원숭이띠"):("양자리의 즉흥성과 원숭이띠의 재치가 만나는 날입니다. 예상치 못한 방식으로 문제가 풀리는 조합입니다.", "가능하다면 고민을 오래 하지 말고 첫 번째로 떠오른 방법을 바로 시도해보시기 바랍니다."),
    ("양자리","닭띠"):    ("오늘따라 양자리의 속도에 닭띠의 꼼꼼함이 더해지는 날입니다. 빠르고 정확한 서로를 완성하는 조합입니다.", "지금이라면 중요한 업무가 있다면 양자리가 추진하고 닭띠가 검토하는 방식으로 진행하시기 바랍니다."),
    ("양자리","개띠"):    ("이 조합에서는 양자리의 열정과 개띠의 신뢰가 만납니다. 함께라면 어떤 어려운 일도 헤쳐나갈 수 있는 조합입니다.", "서로에 대한 믿음을 바탕으로 한 발씩 내딛어보시기 바랍니다."),
    ("양자리","돼지띠"):  ("이런 날엔 양자리의 에너지가 돼지띠의 낙천성을 만납니다. 어떤 일이든 긍정적으로 시작할 수 있는 날입니다.", "이 조합이라면 함께 새로운 것을 시작하기 가장 좋은 조합입니다. 오늘 바로 실행하시기 바랍니다."),
    # 황소자리
    ("황소자리","쥐띠"):  ("지금 이 흐름에서는 황소자리의 안정성과 쥐띠의 정보력이 결합하는 날입니다. 신중하게 정보를 모아 확실한 결정을 내리는 궁합이 좋은 조합입니다.", "한번 이렇게 해보면 좋습니다. 큰 결정이 있다면 쥐띠의 정보와 황소자리의 판단을 결합해보시기 바랍니다."),
    ("황소자리","소띠"):  ("가만히 보면, 두 꾸준한 에너지가 만납니다. 둘 다 느리지만 확실하게 가는 타입이라 오늘 함께하면 흔들리지 않는 기반을 만들 수 있습니다.", "이럴 때는 장기적인 계획을 함께 세우기 가장 좋은 조합입니다."),
    ("황소자리","호랑이띠"):("흥미롭게도 황소자리의 안정과 호랑이띠의 추진력이 만납니다. 서로 다른 속도를 존중하면 강력한 시너지가 생기는 날입니다.", "오늘이라면 서로의 방식을 인정하면서 함께 움직이면 예상보다 빠른 결과가 나옵니다."),
    ("황소자리","토끼띠"):("돌아보면, 두 금성 에너지가 만나는 날입니다. 황소자리와 토끼띠 모두 아름다움과 조화를 추구하는 타입입니다.", "이런 흐름이라면 함께 좋은 것을 즐기는 시간을 만들어보시기 바랍니다."),
    ("황소자리","용띠"):  ("황소자리의 꾸준함이 용띠의 큰 그림을 실현하는 기반이 되는 날입니다.", "가능하다면 용띠의 아이디어를 황소자리가 현실적으로 구체화하는 역할을 해보시기 바랍니다."),
    ("황소자리","뱀띠"):  ("오늘따라 황소자리와 뱀띠, 두 신중한 에너지가 만납니다. 서두르지 않고 정확하게 가는 잘 맞아떨어지는 조합입니다.", "지금이라면 성급하게 결론을 내리지 말고 충분히 검토한 후 움직이시기 바랍니다."),
    ("황소자리","말띠"):  ("이 조합에서는 황소자리의 안정과 말띠의 변화 에너지가 만납니다. 서로 배울 것이 많은 조합입니다.", "황소자리는 새로운 관점을 열어두고, 말띠는 인내심을 발휘하면 좋은 결과가 나옵니다."),
    ("황소자리","양띠"):  ("이런 날엔 두 온화한 에너지가 만나는 날입니다. 서로를 배려하는 따뜻한 흐름이 이어집니다.", "이 조합이라면 함께하는 시간이 두 사람 모두에게 에너지를 충전시켜주는 날입니다."),
    ("황소자리","원숭이띠"):("지금 이 흐름에서는 황소자리의 꾸준함과 원숭이띠의 재치가 만납니다. 황소자리가 기반을 잡고 원숭이띠가 아이디어를 더하는 조합입니다.", "한번 이렇게 해보면 좋습니다. 원숭이띠의 창의적 제안을 황소자리가 현실적으로 검토하는 방식으로 진행하시기 바랍니다."),
    ("황소자리","닭띠"):  ("가만히 보면, 두 꼼꼼한 에너지가 만납니다. 황소자리와 닭띠 모두 정확함을 추구하는 타입이라 오늘 함께하면 실수가 없는 날입니다.", "이럴 때는 중요한 문서나 계획을 함께 검토하기 가장 좋은 조합입니다."),
    ("황소자리","개띠"):  ("흥미롭게도 황소자리의 신뢰와 개띠의 충성심이 만납니다. 오래된 관계가 더 깊어지는 날입니다.", "오늘이라면 오래 알아온 사람과 함께 시간을 보내면 특별한 에너지가 생깁니다."),
    ("황소자리","돼지띠"):("돌아보면, 황소자리의 안정과 돼지띠의 낙천성이 만납니다. 편안하고 즐거운 에너지가 흐르는 날입니다.", "이런 흐름이라면 함께 좋아하는 것을 즐기는 시간이 두 사람 모두에게 최고의 충전이 됩니다."),
    # 쌍둥이자리
    ("쌍둥이자리","쥐띠"):("두 빠른 정보 에너지가 만납니다. 쌍둥이자리의 소통 능력과 쥐띠의 정보 수집력이 시너지를 만드는 날입니다.", "가능하다면 중요한 정보를 교환하거나 대화를 나누기 가장 좋은 조합입니다."),
    ("쌍둥이자리","소띠"):("오늘따라 쌍둥이자리의 아이디어와 소띠의 실행력이 만납니다. 생각을 현실로 만드는 이상적인 조합입니다.", "지금이라면 쌍둥이자리의 아이디어 중 하나를 골라 소띠와 함께 실행해보시기 바랍니다."),
    ("쌍둥이자리","호랑이띠"):("이 조합에서는 쌍둥이자리의 말과 호랑이띠의 행동이 만나는 날입니다. 말이 바로 행동으로 연결되는 탄탄한 조합입니다.", "함께 결정하고 바로 실행하시기 바랍니다. 망설이면 이 에너지가 분산됩니다."),
    ("쌍둥이자리","토끼띠"):("이런 날엔 두 소통 에너지가 만납니다. 쌍둥이자리와 토끼띠 모두 말이 잘 통하는 타입이라 오늘 대화가 깊어지는 날입니다.", "이 조합이라면 솔직한 대화를 나누기 가장 좋은 조합입니다."),
    ("쌍둥이자리","용띠"):("지금 이 흐름에서는 쌍둥이자리의 창의성과 용띠의 카리스마가 만납니다. 아이디어가 큰 영향력을 발휘하는 날입니다.", "한번 이렇게 해보면 좋습니다. 쌍둥이자리의 아이디어를 용띠가 실현하는 방식으로 협력하시기 바랍니다."),
    ("쌍둥이자리","뱀띠"):("가만히 보면, 쌍둥이자리의 빠른 말과 뱀띠의 깊은 통찰이 만납니다. 표면과 깊이가 동시에 작동하는 조합입니다.", "이럴 때는 뱀띠의 직관이 쌍둥이자리의 아이디어를 더 깊게 만들어줍니다."),
    ("쌍둥이자리","말띠"):("흥미롭게도 두 자유로운 에너지가 만나는 날입니다. 쌍둥이자리와 말띠 모두 활동적이고 소통을 좋아하는 타입입니다.", "오늘이라면 함께 새로운 것을 탐색하거나 이야기를 나누는 시간이 최고의 에너지를 만들어냅니다."),
    ("쌍둥이자리","양띠"):("돌아보면, 쌍둥이자리의 말과 양띠의 감성이 만납니다. 표현이 마음에 닿는 날입니다.", "이런 흐름이라면 하고 싶었던 말을 솔직하게 전하기 좋은 날입니다."),
    ("쌍둥이자리","원숭이띠"):("두 재치 있는 에너지가 만납니다. 쌍둥이자리와 원숭이띠가 함께하면 어떤 문제도 유머로 풀어낼 수 있습니다.", "가능하다면 함께 있으면 분위기가 밝아지는 조합입니다."),
    ("쌍둥이자리","닭띠"):("오늘따라 쌍둥이자리의 창의성과 닭띠의 꼼꼼함이 만납니다. 아이디어가 실수 없이 완성되는 날입니다.", "지금이라면 쌍둥이자리가 아이디어를 내고 닭띠가 검토하는 방식으로 진행하시기 바랍니다."),
    ("쌍둥이자리","개띠"):("이 조합에서는 쌍둥이자리의 소통과 개띠의 신뢰가 만납니다. 말이 믿음으로 연결되는 날입니다.", "솔직한 대화가 관계를 더 단단하게 만들어줍니다."),
    ("쌍둥이자리","돼지띠"):("이런 날엔 쌍둥이자리의 재치와 돼지띠의 낙천성이 만납니다. 함께 있으면 즐거운 에너지가 넘치는 날입니다.", "이 조합이라면 함께 가벼운 것을 즐기면 두 사람 모두 에너지가 올라갑니다."),
    # 게자리
    ("게자리","쥐띠"):   ("지금 이 흐름에서는 게자리의 감성과 쥐띠의 논리가 만납니다. 마음과 머리가 함께 작동하는 균형 잡힌 조합입니다.", "한번 이렇게 해보면 좋습니다. 중요한 결정 앞에서 감정과 이성을 모두 활용하시기 바랍니다."),
    ("게자리","소띠"):   ("가만히 보면, 두 가정적인 에너지가 만납니다. 안정과 따뜻함이 극대화되는 날입니다.", "이럴 때는 가까운 사람들과 함께하는 시간이 두 사람 모두에게 최고의 에너지를 만들어냅니다."),
    ("게자리","호랑이띠"):("흥미롭게도 게자리의 감성이 호랑이띠의 추진력을 부드럽게 만드는 날입니다.", "오늘이라면 호랑이띠인 분이 게자리인 분의 마음을 먼저 확인하고 움직이면 더 좋은 결과가 나옵니다."),
    ("게자리","토끼띠"): ("돌아보면, 두 섬세한 에너지가 만납니다. 서로의 마음을 가장 잘 이해하는 조합입니다.", "이런 흐름이라면 말하지 않아도 통하는 대화가 이어질 것입니다."),
    ("게자리","용띠"):   ("게자리의 깊은 감성이 용띠의 큰 에너지를 부드럽게 감싸는 날입니다.", "가능하다면 용띠인 분이 게자리인 분의 배려에서 힘을 얻을 수 있습니다."),
    ("게자리","뱀띠"):   ("오늘따라 게자리의 직관과 뱀띠의 통찰이 만납니다. 두 사람 모두 보이지 않는 것을 감지하는 능력이 있습니다.", "지금이라면 서로의 직관을 나누면 예상치 못한 답이 나옵니다."),
    ("게자리","말띠"):   ("이 조합에서는 게자리의 안정과 말띠의 자유가 만납니다. 서로 다른 에너지가 균형을 이루는 날입니다.", "게자리는 말띠에게 안정감을, 말띠는 게자리에게 새로운 자극을 주는 날입니다."),
    ("게자리","양띠"):   ("이런 날엔 두 공감 에너지가 만납니다. 서로의 감정을 가장 잘 이해하는 찰떡같은 조합입니다.", "이 조합이라면 힘든 것이 있다면 서로 털어놓기 특히 잘 맞는 시기입니다."),
    ("게자리","원숭이띠"):("지금 이 흐름에서는 게자리의 감성과 원숭이띠의 재치가 만납니다. 진지함과 유머가 균형을 이루는 날입니다.", "한번 이렇게 해보면 좋습니다. 원숭이띠의 유머가 게자리의 무거운 마음을 가볍게 해줄 것입니다."),
    ("게자리","닭띠"):   ("가만히 보면, 게자리의 배려와 닭띠의 성실함이 만납니다. 서로를 위해 최선을 다하는 조합입니다.", "이럴 때는 상대방을 위해 작은 것 하나를 챙겨보시기 바랍니다."),
    ("게자리","개띠"):   ("흥미롭게도 게자리의 따뜻함과 개띠의 충성심이 만납니다. 서로에 대한 신뢰가 더욱 깊어지는 날입니다.", "오늘이라면 오래된 인연에게 마음을 표현하기 좋은 흐름이 만들어지는 때입니다."),
    ("게자리","돼지띠"): ("돌아보면, 두 따뜻한 에너지가 만납니다. 게자리와 돼지띠가 함께하면 주변 모든 사람이 편안해지는 날입니다.", "이런 흐름이라면 함께 있는 것만으로도 서로에게 큰 위로가 되는 날입니다."),
    # 사자자리
    ("사자자리","쥐띠"):  ("사자자리의 존재감과 쥐띠의 정보력이 만납니다. 무대 위에서 빛나면서도 정확한 판단을 내리는 날입니다.", "가능하다면 사자자리가 앞에 서고 쥐띠가 정보를 지원하는 방식으로 함께 움직이시기 바랍니다."),
    ("사자자리","소띠"):  ("오늘따라 사자자리의 화려함과 소띠의 꾸준함이 만납니다. 빛나면서도 흔들리지 않는 조합입니다.", "지금이라면 사자자리의 아이디어를 소띠가 현실적으로 구체화하면 기대 이상의 결과로 이어집니다."),
    ("사자자리","호랑이띠"):("이 조합에서는 두 강한 카리스마가 만나는 날입니다. 서로의 영역을 인정하면 최고의 시너지가 생깁니다.", "서로의 강점을 인정하고 각자의 역할을 명확히 하면 함께 빛날 수 있습니다."),
    ("사자자리","토끼띠"):("이런 날엔 사자자리의 카리스마가 토끼띠의 세심함을 만납니다. 강함과 부드러움이 균형을 이루는 날입니다.", "이 조합이라면 사자자리인 분은 토끼띠인 분의 배려에서 힘을 얻을 수 있습니다."),
    ("사자자리","용띠"):  ("지금 이 흐름에서는 두 최강 에너지가 만나는 날입니다. 함께라면 무엇이든 가능한 조합입니다.", "한번 이렇게 해보면 좋습니다. 함께 큰 목표를 향해 움직이기 기대해볼 만한 시기입니다."),
    ("사자자리","뱀띠"):  ("가만히 보면, 사자자리의 화려함과 뱀띠의 통찰이 만납니다. 보이는 것과 보이지 않는 것 모두를 다루는 날입니다.", "이럴 때는 뱀띠의 직관이 사자자리의 결정을 더 날카롭게 만들어줍니다."),
    ("사자자리","말띠"):  ("흥미롭게도 두 활동적인 에너지가 만납니다. 사자자리와 말띠 모두 앞으로 나아가는 힘이 강한 날입니다.", "오늘이라면 함께 움직이면 누구도 막을 수 없는 에너지가 만들어집니다."),
    ("사자자리","양띠"):  ("돌아보면, 사자자리의 존재감과 양띠의 따뜻함이 만납니다. 강함과 부드러움이 조화를 이루는 날입니다.", "이런 흐름이라면 사자자리인 분은 진심 어린 격려를, 양띠인 분은 그 격려에 힘을 얻는 날입니다."),
    ("사자자리","원숭이띠"):("사자자리의 카리스마와 원숭이띠의 재치가 만납니다. 무대 위에서 빛나면서도 웃음이 끊이지 않는 날입니다.", "가능하다면 함께 있으면 분위기를 압도하는 에너지가 만들어집니다."),
    ("사자자리","닭띠"):  ("오늘따라 사자자리의 화려함과 닭띠의 꼼꼼함이 만납니다. 빛나면서도 실수가 없는 서로를 완성하는 조합입니다.", "지금이라면 닭띠가 꼼꼼하게 준비한 것 위에서 사자자리가 빛나는 방식으로 진행하시기 바랍니다."),
    ("사자자리","개띠"):  ("이 조합에서는 사자자리의 리더십과 개띠의 충성심이 만납니다. 이끄는 자와 따르는 자가 완벽하게 맞는 날입니다.", "사자자리인 분이 방향을 제시하고 개띠인 분이 함께 움직이면 만족스러운 결과로 이어집니다."),
    ("사자자리","돼지띠"):("이런 날엔 사자자리의 존재감과 돼지띠의 낙천성이 만납니다. 빛나면서도 즐거운 에너지가 넘치는 날입니다.", "이 조합이라면 함께 있으면 주변 모두가 행복해지는 조합입니다."),
    # 처녀자리
    ("처녀자리","쥐띠"):  ("지금 이 흐름에서는 두 분석적인 에너지가 만납니다. 처녀자리의 꼼꼼함과 쥐띠의 정보력이 결합하면 어떤 문제도 해결할 수 있습니다.", "한번 이렇게 해보면 좋습니다. 복잡한 문제를 함께 분석하기 가장 좋은 조합입니다."),
    ("처녀자리","소띠"):  ("가만히 보면, 두 성실한 에너지가 만납니다. 처녀자리와 소띠 모두 꾸준히 하는 것을 최고의 가치로 여기는 타입입니다.", "이럴 때는 함께 오래 걸리는 일을 시작하기 적기라 할 수 있습니다."),
    ("처녀자리","호랑이띠"):("흥미롭게도 처녀자리의 꼼꼼함이 호랑이띠의 추진력을 정확하게 만드는 날입니다.", "오늘이라면 처녀자리가 계획을 세우고 호랑이띠가 실행하는 방식으로 진행하시기 바랍니다."),
    ("처녀자리","토끼띠"):("돌아보면, 두 세심한 에너지가 만납니다. 처녀자리와 토끼띠 모두 디테일에 강한 타입이라 함께하면 완벽에 가까운 결과가 나옵니다.", "이런 흐름이라면 중요한 것을 함께 점검하기 가장 좋은 조합입니다."),
    ("처녀자리","용띠"):  ("처녀자리의 세밀함이 용띠의 큰 그림을 완성하는 날입니다.", "가능하다면 용띠의 비전을 처녀자리가 구체적으로 설계하면 생각보다 좋은 결과를 만듭니다."),
    ("처녀자리","뱀띠"):  ("오늘따라 두 신중한 에너지가 만납니다. 처녀자리와 뱀띠 모두 깊이 생각하고 정확하게 움직이는 타입입니다.", "지금이라면 서두르지 말고 충분히 검토한 후 움직이시기 바랍니다."),
    ("처녀자리","말띠"):  ("이 조합에서는 처녀자리의 꼼꼼함이 말띠의 속도를 정확하게 만드는 날입니다.", "말띠인 분은 처녀자리인 분의 세심한 조언에 귀 기울이면 실수를 줄일 수 있습니다."),
    ("처녀자리","양띠"):  ("이런 날엔 처녀자리의 배려와 양띠의 감성이 만납니다. 세심하게 챙기는 따뜻한 에너지가 흐르는 날입니다.", "이 조합이라면 상대방을 위한 작은 배려가 큰 감동을 만드는 날입니다."),
    ("처녀자리","원숭이띠"):("지금 이 흐름에서는 처녀자리의 꼼꼼함과 원숭이띠의 창의성이 만납니다. 아이디어가 실수 없이 실현되는 날입니다.", "한번 이렇게 해보면 좋습니다. 원숭이띠의 아이디어를 처녀자리가 꼼꼼하게 검토하면 완벽한 결과가 나옵니다."),
    ("처녀자리","닭띠"):  ("가만히 보면, 두 완벽주의 에너지가 만납니다. 처녀자리와 닭띠 모두 정확함을 추구하는 타입이라 함께하면 실수가 없는 날입니다.", "이럴 때는 80%에서 멈추는 연습을 함께 해보시기 바랍니다. 완성이 완벽보다 중요합니다."),
    ("처녀자리","개띠"):  ("흥미롭게도 처녀자리의 성실함과 개띠의 충성심이 만납니다. 서로를 신뢰하며 함께하는 에너지가 빛나는 날입니다.", "오늘이라면 서로의 노력을 진심으로 인정해주시기 바랍니다."),
    ("처녀자리","돼지띠"):("돌아보면, 처녀자리의 꼼꼼함이 돼지띠의 따뜻함을 만납니다. 세심하게 챙기면서도 즐거운 에너지가 흐르는 날입니다.", "이런 흐름이라면 처녀자리인 분이 계획하고 돼지띠인 분이 분위기를 밝히는 방식으로 진행하시기 바랍니다."),
    # 천칭자리
    ("천칭자리","쥐띠"):  ("천칭자리의 균형 감각과 쥐띠의 정보력이 만납니다. 공정하고 정확한 판단을 내리는 최고의 날입니다.", "가능하다면 중요한 결정 앞에서 두 사람이 함께 검토하면 가장 좋은 답이 나옵니다."),
    ("천칭자리","소띠"):  ("오늘따라 천칭자리의 조화와 소띠의 안정이 만납니다. 평화롭고 따뜻한 에너지가 흐르는 날입니다.", "지금이라면 오래 유지해온 것들이 더욱 단단해지는 날입니다."),
    ("천칭자리","호랑이띠"):("이 조합에서는 천칭자리의 조화와 호랑이띠의 추진력이 만납니다. 부드럽게 이끄는 든든한 조합입니다.", "천칭자리가 방향을 제시하고 호랑이띠가 실행하면 좋은 결과가 따라옵니다."),
    ("천칭자리","토끼띠"):("이런 날엔 두 금성 에너지가 만나는 날입니다. 천칭자리와 토끼띠 모두 아름다움과 조화를 추구하는 타입이라 함께하면 최고의 분위기가 만들어집니다.", "이 조합이라면 함께 좋은 것을 즐기는 시간을 만들어보시기 바랍니다."),
    ("천칭자리","용띠"):  ("지금 이 흐름에서는 천칭자리의 균형과 용띠의 큰 그림이 만납니다. 공정하면서도 웅장한 에너지가 흐르는 날입니다.", "한번 이렇게 해보면 좋습니다. 용띠의 큰 아이디어를 천칭자리가 균형 있게 조율하면 기대 이상의 결과로 이어집니다."),
    ("천칭자리","뱀띠"):  ("가만히 보면, 천칭자리의 균형과 뱀띠의 직관이 만납니다. 공정하면서도 예리한 판단이 나오는 날입니다.", "이럴 때는 뱀띠의 직관과 천칭자리의 균형 감각을 결합하면 최선의 결정이 나옵니다."),
    ("천칭자리","말띠"):  ("흥미롭게도 천칭자리의 조화와 말띠의 자유가 만납니다. 균형을 유지하면서도 자유롭게 움직이는 날입니다.", "오늘이라면 서로의 다른 속도를 인정하면 좋은 관계가 유지됩니다."),
    ("천칭자리","양띠"):  ("돌아보면, 두 조화로운 에너지가 만납니다. 천칭자리와 양띠가 함께하면 주변 분위기가 편안해지는 날입니다.", "이런 흐름이라면 함께 있으면 서로에게 편안한 에너지를 주는 날입니다."),
    ("천칭자리","원숭이띠"):("천칭자리의 균형과 원숭이띠의 재치가 만납니다. 공정하면서도 즐거운 에너지가 흐르는 날입니다.", "가능하다면 중요한 결정을 유머 있게 풀어가면 좋은 결과가 나옵니다."),
    ("천칭자리","닭띠"):  ("오늘따라 천칭자리의 공정함과 닭띠의 꼼꼼함이 만납니다. 실수 없이 균형 잡힌 결과가 나오는 날입니다.", "지금이라면 함께 중요한 것을 점검하기 가장 좋은 조합입니다."),
    ("천칭자리","개띠"):  ("이 조합에서는 천칭자리의 공정함과 개띠의 정직함이 만납니다. 진실하고 균형 잡힌 에너지가 흐르는 날입니다.", "솔직한 대화가 관계를 더 건강하게 만드는 날입니다."),
    ("천칭자리","돼지띠"):("이런 날엔 천칭자리의 조화와 돼지띠의 낙천성이 만납니다. 균형 잡히면서도 즐거운 에너지가 흐르는 날입니다.", "이 조합이라면 함께 좋은 것을 나누는 시간이 두 사람 모두에게 최고의 에너지를 만들어냅니다."),
    # 전갈자리
    ("전갈자리","쥐띠"):  ("지금 이 흐름에서는 전갈자리의 통찰과 쥐띠의 정보력이 만납니다. 보이지 않는 것까지 파악하는 최강의 분석 조합입니다.", "한번 이렇게 해보면 좋습니다. 함께 중요한 정보를 분석하면 다른 사람이 보지 못한 것을 발견할 수 있습니다."),
    ("전갈자리","소띠"):  ("가만히 보면, 전갈자리의 깊이와 소띠의 꾸준함이 만납니다. 깊게 파고들면서도 끝까지 가는 조합입니다.", "이럴 때는 오래 걸리는 중요한 일에 함께 집중하기 유독 잘 맞는 흐름입니다."),
    ("전갈자리","호랑이띠"):("흥미롭게도 두 강렬한 에너지가 만나는 날입니다. 전갈자리의 깊이와 호랑이띠의 추진력이 결합하면 어떤 목표도 달성할 수 있습니다.", "오늘이라면 서로의 강점을 인정하고 함께 움직이면 강력한 시너지가 생깁니다."),
    ("전갈자리","토끼띠"):("돌아보면, 전갈자리의 깊이와 토끼띠의 섬세함이 만납니다. 깊고 세심한 에너지가 흐르는 날입니다.", "이런 흐름이라면 전갈자리인 분이 마음을 조금 열면 토끼띠인 분과 깊은 연결이 생깁니다."),
    ("전갈자리","용띠"):  ("두 강력한 에너지가 같은 방향을 향하는 날입니다. 전갈자리의 통찰과 용띠의 카리스마가 결합하면 누구도 막을 수 없습니다.", "가능하다면 큰 목표를 향해 함께 움직이기 특히 잘 맞는 시기입니다."),
    ("전갈자리","뱀띠"):  ("오늘따라 두 직관적인 에너지가 만나는 날입니다. 전갈자리와 뱀띠 모두 말하지 않아도 통하는 타입입니다.", "지금이라면 말 없이도 서로를 이해하는 깊은 연결이 생기는 날입니다."),
    ("전갈자리","말띠"):  ("이 조합에서는 전갈자리의 깊이와 말띠의 자유가 만납니다. 서로 다른 에너지가 균형을 이루는 날입니다.", "전갈자리인 분은 조금 가볍게, 말띠인 분은 조금 깊게 접근하면 좋은 균형이 생깁니다."),
    ("전갈자리","양띠"):  ("이런 날엔 전갈자리의 강렬함과 양띠의 따뜻함이 만납니다. 강함과 부드러움이 균형을 이루는 날입니다.", "이 조합이라면 전갈자리인 분이 양띠인 분의 따뜻함에서 힘을 얻을 수 있습니다."),
    ("전갈자리","원숭이띠"):("지금 이 흐름에서는 전갈자리의 통찰과 원숭이띠의 재치가 만납니다. 깊으면서도 유머 있는 조합입니다.", "한번 이렇게 해보면 좋습니다. 원숭이띠의 유머가 전갈자리의 긴장을 풀어주는 날입니다."),
    ("전갈자리","닭띠"):  ("가만히 보면, 전갈자리의 통찰과 닭띠의 꼼꼼함이 만납니다. 깊이 보면서도 정확하게 마무리하는 궁합이 좋은 조합입니다.", "이럴 때는 중요한 프로젝트를 함께 마무리하기 좋은 흐름이 만들어지는 때입니다."),
    ("전갈자리","개띠"):  ("흥미롭게도 전갈자리의 깊이와 개띠의 충성심이 만납니다. 깊고 신뢰할 수 있는 관계가 빛나는 날입니다.", "오늘이라면 서로에 대한 신뢰를 확인하는 사건이 생길 수 있습니다."),
    ("전갈자리","돼지띠"):("돌아보면, 전갈자리의 깊이와 돼지띠의 따뜻함이 만납니다. 강렬함과 온화함이 균형을 이루는 날입니다.", "이런 흐름이라면 전갈자리인 분이 돼지띠인 분의 따뜻한 에너지에서 위로를 얻을 수 있습니다."),
    # 사수자리
    ("사수자리","쥐띠"):  ("사수자리의 큰 그림과 쥐띠의 정보력이 만납니다. 방향은 사수자리가, 정보는 쥐띠가 담당하는 잘 맞아떨어지는 조합입니다.", "가능하다면 함께 새로운 가능성을 탐색하기 기대해볼 만한 시기입니다."),
    ("사수자리","소띠"):  ("오늘따라 사수자리의 모험심과 소띠의 꾸준함이 만납니다. 크게 꿈꾸면서도 착실하게 실현하는 조합입니다.", "지금이라면 사수자리의 큰 목표를 소띠가 단계적으로 실현하는 계획을 세워보시기 바랍니다."),
    ("사수자리","호랑이띠"):("이 조합에서는 두 자유로운 에너지가 만나는 날입니다. 사수자리와 호랑이띠 모두 앞으로 나아가는 힘이 강한 이상적인 조합입니다.", "함께 새로운 것을 시작하면 그 어떤 날보다 강력한 에너지가 만들어집니다."),
    ("사수자리","토끼띠"):("이런 날엔 사수자리의 자유와 토끼띠의 섬세함이 만납니다. 큰 방향과 세심한 배려가 균형을 이루는 날입니다.", "이 조합이라면 사수자리인 분이 토끼띠인 분의 세심한 조언을 받아들이면 더 좋은 결과가 나옵니다."),
    ("사수자리","용띠"):  ("지금 이 흐름에서는 두 큰 에너지가 만나는 날입니다. 사수자리의 낙관성과 용띠의 카리스마가 결합하면 불가능한 것이 없습니다.", "한번 이렇게 해보면 좋습니다. 함께 큰 꿈을 향해 첫 발을 내딛어보시기 바랍니다."),
    ("사수자리","뱀띠"):  ("가만히 보면, 사수자리의 직접적인 에너지와 뱀띠의 깊은 직관이 만납니다. 빠르게 가되 방향을 틀리지 않는 날입니다.", "이럴 때는 뱀띠의 직관적 경고에 귀 기울이면 사수자리가 더 빠르게 목표에 도달할 수 있습니다."),
    ("사수자리","말띠"):  ("흥미롭게도 두 자유로운 에너지가 만납니다. 사수자리와 말띠가 함께하면 어디든 갈 수 있는 날입니다.", "오늘이라면 함께 새로운 곳을 탐험하거나 새로운 경험을 해보시기 바랍니다."),
    ("사수자리","양띠"):  ("돌아보면, 사수자리의 낙관성과 양띠의 따뜻함이 만납니다. 긍정적이고 따뜻한 에너지가 넘치는 날입니다.", "이런 흐름이라면 함께 있으면 모든 것이 가능하다는 느낌이 드는 조합입니다."),
    ("사수자리","원숭이띠"):("두 유머 있는 에너지가 만납니다. 사수자리와 원숭이띠가 함께하면 웃음이 끊이지 않는 날입니다.", "가능하다면 함께 있으면 어떤 어려운 상황도 가볍게 넘길 수 있습니다."),
    ("사수자리","닭띠"):  ("오늘따라 사수자리의 큰 그림과 닭띠의 꼼꼼함이 만납니다. 비전이 정확하게 실현되는 날입니다.", "지금이라면 사수자리가 방향을 제시하고 닭띠가 세부 계획을 세우면 만족스러운 결과로 이어집니다."),
    ("사수자리","개띠"):  ("이 조합에서는 사수자리의 자유와 개띠의 충성심이 만납니다. 자유롭게 움직이면서도 서로를 믿는 조합입니다.", "서로에 대한 믿음을 바탕으로 각자의 방향으로 움직여도 결국 같은 곳에 만나는 날입니다."),
    ("사수자리","돼지띠"):("이런 날엔 사수자리의 낙관성과 돼지띠의 낙천성이 만납니다. 두 긍정 에너지가 결합하면 어떤 상황도 좋게 바뀝니다.", "이 조합이라면 함께 있으면 주변 모두가 행복해지는 찰떡같은 조합입니다."),
    # 염소자리
    ("염소자리","쥐띠"):  ("지금 이 흐름에서는 염소자리의 목표 지향성과 쥐띠의 정보력이 만납니다. 정확한 정보를 바탕으로 목표를 향해 나아가는 서로를 완성하는 조합입니다.", "한번 이렇게 해보면 좋습니다. 쥐띠의 정보를 활용해서 염소자리의 목표를 더 빠르게 달성하는 방법을 찾아보시기 바랍니다."),
    ("염소자리","소띠"):  ("가만히 보면, 두 성실한 에너지가 만납니다. 염소자리와 소띠 모두 꾸준히 해야 이루는 것이 최고의 성취임을 아는 타입입니다.", "이럴 때는 장기적인 목표를 함께 점검하기 적기라 할 수 있습니다."),
    ("염소자리","호랑이띠"):("흥미롭게도 염소자리의 꾸준함과 호랑이띠의 추진력이 만납니다. 안정적으로 빠르게 가는 궁합이 좋은 조합입니다.", "오늘이라면 호랑이띠가 시작하고 염소자리가 마무리하는 방식으로 진행하시기 바랍니다."),
    ("염소자리","토끼띠"):("돌아보면, 염소자리의 성실함과 토끼띠의 세심함이 만납니다. 정확하고 배려 있는 에너지가 흐르는 날입니다.", "이런 흐름이라면 함께 중요한 것을 꼼꼼하게 챙기기 가장 좋은 조합입니다."),
    ("염소자리","용띠"):  ("염소자리의 인내와 용띠의 카리스마가 만납니다. 큰 그림을 착실하게 실현하는 잘 맞아떨어지는 조합입니다.", "가능하다면 용띠의 큰 아이디어를 염소자리가 단계적으로 실현하는 계획을 세워보시기 바랍니다."),
    ("염소자리","뱀띠"):  ("오늘따라 두 신중한 에너지가 만납니다. 염소자리와 뱀띠 모두 깊이 생각하고 정확하게 움직이는 타입이라 함께하면 실수가 없습니다.", "지금이라면 중요한 결정을 함께 검토하기 유독 잘 맞는 흐름입니다."),
    ("염소자리","말띠"):  ("이 조합에서는 염소자리의 안정과 말띠의 활동성이 만납니다. 안정적인 기반 위에서 자유롭게 움직이는 조합입니다.", "말띠인 분이 염소자리인 분의 안정적인 조언에 귀 기울이면 더 좋은 결과가 나옵니다."),
    ("염소자리","양띠"):  ("이런 날엔 염소자리의 목표 지향성과 양띠의 따뜻함이 만납니다. 성실하면서도 따뜻한 에너지가 흐르는 날입니다.", "이 조합이라면 서로의 다른 방식을 인정하면 좋은 균형이 생깁니다."),
    ("염소자리","원숭이띠"):("지금 이 흐름에서는 염소자리의 꾸준함과 원숭이띠의 창의성이 만납니다. 아이디어가 현실적으로 실현되는 이상적인 조합입니다.", "한번 이렇게 해보면 좋습니다. 원숭이띠의 창의적 아이디어를 염소자리가 현실적으로 구체화하면 생각보다 좋은 결과를 만듭니다."),
    ("염소자리","닭띠"):  ("가만히 보면, 두 꼼꼼한 에너지가 만납니다. 염소자리와 닭띠가 함께하면 실수 없이 목표를 달성하는 날입니다.", "이럴 때는 함께 중요한 것을 완성하기 가장 좋은 조합입니다."),
    ("염소자리","개띠"):  ("흥미롭게도 염소자리의 책임감과 개띠의 충성심이 만납니다. 서로를 믿고 함께 나아가는 찰떡같은 조합입니다.", "오늘이라면 오래 함께 해온 목표를 다시 점검하기 좋은 날입니다."),
    ("염소자리","돼지띠"):("돌아보면, 염소자리의 성실함과 돼지띠의 낙천성이 만납니다. 열심히 하면서도 즐길 수 있는 에너지가 흐르는 날입니다.", "이런 흐름이라면 염소자리인 분이 돼지띠인 분의 낙천적 에너지에서 힘을 얻을 수 있습니다."),
    # 물병자리
    ("물병자리","쥐띠"):  ("두 빠른 두뇌 에너지가 만납니다. 물병자리의 혁신성과 쥐띠의 정보력이 결합하면 최고의 아이디어가 나옵니다.", "가능하다면 함께 브레인스토밍하기 특히 잘 맞는 시기입니다."),
    ("물병자리","소띠"):  ("오늘따라 물병자리의 혁신성과 소띠의 실행력이 만납니다. 새로운 아이디어가 현실이 되는 날입니다.", "지금이라면 물병자리의 혁신적 아이디어를 소띠가 착실하게 실현하면 좋은 결과가 따라옵니다."),
    ("물병자리","호랑이띠"):("이 조합에서는 물병자리의 독창성과 호랑이띠의 추진력이 만납니다. 혁신적이면서도 강력하게 실행하는 조합입니다.", "새로운 방식으로 빠르게 움직이면 누구도 따라오지 못하는 결과가 나옵니다."),
    ("물병자리","토끼띠"):("이런 날엔 물병자리의 독창성과 토끼띠의 세심함이 만납니다. 혁신적이면서도 배려 있는 에너지가 흐르는 날입니다.", "이 조합이라면 물병자리의 아이디어를 토끼띠가 사람들이 받아들일 수 있게 부드럽게 전달하는 역할을 해보시기 바랍니다."),
    ("물병자리","용띠"):  ("지금 이 흐름에서는 두 강력한 혁신 에너지가 만납니다. 물병자리의 독창성과 용띠의 카리스마가 결합하면 세상을 바꾸는 힘이 생깁니다.", "한번 이렇게 해보면 좋습니다. 함께 큰 변화를 만들어가기 좋은 흐름이 만들어지는 때입니다."),
    ("물병자리","뱀띠"):  ("가만히 보면, 물병자리의 혁신성과 뱀띠의 깊은 통찰이 만납니다. 미래를 내다보는 서로를 완성하는 조합입니다.", "이럴 때는 함께 장기적인 방향을 설계하기 기대해볼 만한 시기입니다."),
    ("물병자리","말띠"):  ("흥미롭게도 두 자유로운 에너지가 만납니다. 물병자리와 말띠 모두 틀에 박히는 것을 싫어하는 타입이라 함께하면 새로운 가능성이 열립니다.", "오늘이라면 기존 방식에서 벗어나 새로운 것을 시도하기 적기라 할 수 있습니다."),
    ("물병자리","양띠"):  ("돌아보면, 물병자리의 혁신성과 양띠의 감성이 만납니다. 새로운 것이 따뜻하게 전달되는 날입니다.", "이런 흐름이라면 물병자리의 아이디어를 양띠의 감성으로 표현하면 더 많은 사람의 마음에 닿습니다."),
    ("물병자리","원숭이띠"):("두 창의적인 에너지가 만납니다. 물병자리와 원숭이띠가 함께하면 아무도 생각하지 못한 해결책이 나오는 날입니다.", "가능하다면 자유롭게 아이디어를 나누면 기대 이상의 결과로 이어집니다."),
    ("물병자리","닭띠"):  ("오늘따라 물병자리의 혁신성과 닭띠의 꼼꼼함이 만납니다. 새로운 아이디어가 정확하게 실현되는 날입니다.", "지금이라면 물병자리가 아이디어를 내고 닭띠가 꼼꼼하게 검토하면 완벽한 결과가 나옵니다."),
    ("물병자리","개띠"):  ("이 조합에서는 물병자리의 독창성과 개띠의 충성심이 만납니다. 혁신적이면서도 신뢰할 수 있는 에너지가 흐르는 날입니다.", "물병자리의 새로운 시도를 개띠가 끝까지 함께 지지해주는 날입니다."),
    ("물병자리","돼지띠"):("이런 날엔 물병자리의 독창성과 돼지띠의 낙천성이 만납니다. 혁신적이면서도 즐거운 에너지가 넘치는 날입니다.", "이 조합이라면 새로운 것을 시도하되 즐기면서 하면 최고의 결과가 나오는 날입니다."),
    # 물고기자리
    ("물고기자리","쥐띠"): ("지금 이 흐름에서는 물고기자리의 직관과 쥐띠의 정보력이 만납니다. 감각과 논리가 함께 작동하는 최고의 판단이 나오는 날입니다.", "한번 이렇게 해보면 좋습니다. 중요한 결정 앞에서 물고기자리의 직관과 쥐띠의 정보를 결합하면 최선의 답이 나옵니다."),
    ("물고기자리","소띠"): ("가만히 보면, 물고기자리의 감성과 소띠의 꾸준함이 만납니다. 깊은 감성이 착실하게 실현되는 날입니다.", "이럴 때는 물고기자리인 분의 감성적 아이디어를 소띠인 분이 현실로 만들어주는 역할을 해보시기 바랍니다."),
    ("물고기자리","호랑이띠"):("흥미롭게도 물고기자리의 감성과 호랑이띠의 추진력이 만납니다. 마음이 행동으로 연결되는 강력한 날입니다.", "오늘이라면 물고기자리가 방향을 감지하고 호랑이띠가 실행하면 만족스러운 결과로 이어집니다."),
    ("물고기자리","토끼띠"):("돌아보면, 두 섬세한 감성 에너지가 만납니다. 물고기자리와 토끼띠가 함께하면 말하지 않아도 통하는 날입니다.", "이런 흐름이라면 서로의 마음을 가장 잘 이해하는 조합입니다. 깊은 대화를 나눠보시기 바랍니다."),
    ("물고기자리","용띠"): ("물고기자리의 깊은 감성이 용띠의 큰 에너지를 인간적으로 만드는 날입니다.", "가능하다면 물고기자리인 분이 용띠인 분에게 감성적인 관점을 더해주면 더 좋은 결과가 나옵니다."),
    ("물고기자리","뱀띠"): ("오늘따라 두 직관적인 에너지가 만납니다. 물고기자리와 뱀띠 모두 보이지 않는 것을 감지하는 능력이 있어 말 없이도 통하는 날입니다.", "지금이라면 서로의 직관을 나누면 예상치 못한 깊은 통찰이 나옵니다."),
    ("물고기자리","말띠"): ("이 조합에서는 물고기자리의 감성과 말띠의 활동성이 만납니다. 내면과 외면이 균형을 이루는 날입니다.", "말띠인 분이 물고기자리인 분의 직관적 감각에서 방향을 찾으면 더 빠르게 목표에 도달합니다."),
    ("물고기자리","양띠"): ("이런 날엔 두 공감 에너지가 만나는 날입니다. 물고기자리와 양띠가 함께하면 주변 모든 사람이 위로받는 날입니다.", "이 조합이라면 힘든 사람 곁에 함께 있어주기 가장 좋은 조합입니다."),
    ("물고기자리","원숭이띠"):("지금 이 흐름에서는 물고기자리의 감성과 원숭이띠의 재치가 만납니다. 진지함과 유머가 균형을 이루는 날입니다.", "한번 이렇게 해보면 좋습니다. 원숭이띠의 유머가 물고기자리의 무거운 감정을 가볍게 해주는 날입니다."),
    ("물고기자리","닭띠"): ("가만히 보면, 물고기자리의 직관과 닭띠의 꼼꼼함이 만납니다. 감각과 정확함이 결합하는 궁합이 좋은 조합입니다.", "이럴 때는 물고기자리의 직관적 아이디어를 닭띠가 꼼꼼하게 구체화하면 완벽한 결과가 나옵니다."),
    ("물고기자리","개띠"): ("흥미롭게도 물고기자리의 공감과 개띠의 충성심이 만납니다. 서로를 진심으로 아끼는 에너지가 빛나는 날입니다.", "오늘이라면 오래된 소중한 인연에게 마음을 전하기 유독 잘 맞는 흐름입니다."),
    ("물고기자리","돼지띠"):("돌아보면, 두 따뜻한 에너지가 만나는 날입니다. 물고기자리와 돼지띠가 함께하면 세상에서 가장 따뜻한 공간이 만들어집니다.", "이런 흐름이라면 함께 있는 것만으로도 서로에게 큰 위로와 힘이 되는 날입니다."),
}


def build_omnibus_post(today_str: str) -> tuple:
    """
    '별과 띠가 만나는 시간' — 오늘 발행된 별자리·띠 운세 원문을 실시간 조합
    - 별자리 12개 + 띠 12개 → 그날 실제 운세 문장 추출 → 브릿지로 연결
    - 날짜가 달라지면 내용이 자동으로 달라짐 (CSV 데이터 기반)
    라벨: 별과띠가만나는시간
    """

    # ── 별자리×띠 스페셜 조언 데이터베이스 (2+4 방식) ──
    # 2: 오늘따라 잘 어울리는 이유
    # 4: 오늘 이 조합의 실천 조언
    _SPECIAL_ADVICE = _OMNIBUS_SPECIAL_ADVICE   # 2026-10-21: 모듈 레벨로 이동(주간판에서도 사용)

    kst_dt  = now_kst()
    season  = _season_backdrop(kst_dt)
    opening = random.choice(_OMNIBUS_OPENINGS)
    closing = random.choice(_OMNIBUS_CLOSINGS)

    # 공통 엔딩 — 날짜(일)로 순환, 매일 다른 조합
    _day_idx   = kst_dt.day % len(_COMMON_ENDINGS)
    _ending    = _COMMON_ENDINGS[_day_idx]
    ending_insight = _ending["insight"]
    ending_bridge  = _ending["bridge"]
    ending_action  = _ending["action"]

    title = (
        f"🌙 별과띠가만나는시간 {today_str} "
        f"— 오늘 당신의 별자리와 띠가 전하는 이야기"
    )

    # ── 오늘 실시간 데이터 수집 ──────────────────────────────────
    # 띠 궁합 테이블 (chinese_post 와 동일)
    _CHINESE_COMPAT = {
        '쥐띠':    {'best':'용띠',   'avoid':'말띠'},
        '소띠':    {'best':'닭띠',   'avoid':'양띠'},
        '호랑이띠':{'best':'말띠',   'avoid':'원숭이띠'},
        '토끼띠':  {'best':'양띠',   'avoid':'닭띠'},
        '용띠':    {'best':'쥐띠',   'avoid':'개띠'},
        '뱀띠':    {'best':'닭띠',   'avoid':'돼지띠'},
        '말띠':    {'best':'호랑이띠','avoid':'쥐띠'},
        '양띠':    {'best':'토끼띠', 'avoid':'소띠'},
        '원숭이띠':{'best':'쥐띠',   'avoid':'호랑이띠'},
        '닭띠':    {'best':'소띠',   'avoid':'토끼띠'},
        '개띠':    {'best':'호랑이띠','avoid':'용띠'},
        '돼지띠':  {'best':'토끼띠', 'avoid':'뱀띠'},
    }

    # 요일 기반 최고 시간대 레이블
    dow = kst_dt.weekday()
    _TIME_LABELS = {
        0: "오전 시간대",   # 월: 오전 강세
        1: "저녁 시간대",   # 화: 저녁 좋음
        2: "오전 시간대",   # 수: 오전 강세
        3: "저녁 시간대",   # 목: 저녁 최고
        4: "오후~저녁",     # 금: 오후 이후
        5: "저녁 시간대",   # 토: 저녁 강세
        6: "오전 시간대",   # 일: 오전 무난
    }
    best_time_label = _TIME_LABELS[dow]

    # 별자리별 데이터 수집
    z_data = {}
    for z in ZODIACS:
        raw          = zodiac_fortune(z['kr'])
        z_item       = pick_lucky_item(z['kr'])
        z_color      = pick_color()
        z_lucky_num  = pick_number()
        z_compatible = ZODIAC_INFO.get(z['kr'], {}).get('compatible', '').split(',')[0].strip()
        _, z_signal  = _zodiac_seo_title(z['kr'], kst_dt.strftime("%Y년 %-m월 %-d일"),
                                          *pick_score(z['kr']))
        # 📱 연락 시간대 데이터
        _z_ct_row = zodiac_kr[zodiac_kr['zodiac'] == z['kr']]
        _z_contact_time   = _z_ct_row['contact_time'].iloc[0]   if not _z_ct_row.empty and 'contact_time'   in _z_ct_row.columns else ''
        _z_contact_reason = _z_ct_row['contact_reason'].iloc[0] if not _z_ct_row.empty and 'contact_reason' in _z_ct_row.columns else ''
        z_data[z['kr']] = {
            'core':           _extract_core_sentence(raw),
            'item':           z_item,
            'color':          z_color,
            'lucky_num':      z_lucky_num,
            'compatible':     z_compatible,
            'signal':         z_signal,
            'contact_time':   str(_z_contact_time),
            'contact_reason': str(_z_contact_reason),
        }

    # 띠별 데이터 수집
    c_data = {}
    for c in CHINESE:
        raw    = chinese_fortune(c['en'])
        compat = _CHINESE_COMPAT.get(c['kr'], {})
        # ⏰ 시간대 흐름 데이터
        _c_row = chinese_zodiac[chinese_zodiac['animal_zodiac'] == c['en']]
        _peak_time = _c_row['peak_time'].iloc[0] if not _c_row.empty and 'peak_time' in _c_row.columns else ''
        _peak_tip  = _c_row['peak_tip'].iloc[0]  if not _c_row.empty and 'peak_tip'  in _c_row.columns else ''
        _low_time  = _c_row['low_time'].iloc[0]  if not _c_row.empty and 'low_time'  in _c_row.columns else ''
        _low_tip   = _c_row['low_tip'].iloc[0]   if not _c_row.empty and 'low_tip'   in _c_row.columns else ''
        c_data[c['kr']] = {
            'core':      _extract_core_sentence(raw),
            'best':      compat.get('best',  ''),
            'avoid':     compat.get('avoid', ''),
            'peak_time': str(_peak_time),
            'peak_tip':  str(_peak_tip),
            'low_time':  str(_low_time),
            'low_tip':   str(_low_tip),
        }

    # ── 12쌍 문단 생성 (모든 실시간 데이터 → 브릿지로 전달) ──
    paragraphs = []
    for idx, (z_kr, c_kr, theme, _) in enumerate(_build_connect_map(kst_dt)):
        zd = z_data.get(z_kr, {})
        cd = c_data.get(c_kr, {})
        para = _omnibus_bridge(
            z_kr            = z_kr,
            z_core          = zd.get('core', ''),
            c_kr            = c_kr,
            c_core          = cd.get('core', ''),
            z_contact_time   = zd.get('contact_time', ''),
            z_contact_reason = zd.get('contact_reason', ''),
            c_peak_time      = cd.get('peak_time', ''),
            c_peak_tip       = cd.get('peak_tip', ''),
            c_low_time       = cd.get('low_time', ''),
            c_low_tip        = cd.get('low_tip', ''),
            theme       = theme,
            idx         = idx,
            z_item      = zd.get('item', ''),
            z_color     = zd.get('color', ''),
            z_lucky_num = zd.get('lucky_num', ''),
            z_compatible= zd.get('compatible', ''),
            c_best      = cd.get('best', ''),
            c_avoid     = cd.get('avoid', ''),
            best_time_label = best_time_label,
            avoid_action= random.choice(_Z_AVOID_ACTIONS)[0],
            z_signal    = zd.get('signal', theme),
        )
        # ── 스페셜 조언 (2+4) ──
        special = _SPECIAL_ADVICE.get((z_kr, c_kr))
        if special:
            reason, action = special
            special_html = (
                f'<h3 style="font-size:13px;font-weight:700;color:#7c3aed;'
                f'margin:0.8em 0 0.3em;word-break:keep-all">'
                f'✦ {z_kr} × {c_kr} 오늘의 조합</h3>'
                f'<p style="font-size:13px;line-height:1.9;color:#374151;'
                f'margin:0 0 1.2em;word-break:keep-all">'
                f'{reason} {action}</p>'
            )
        else:
            special_html = ''

        paragraphs.append(
            f'<p style="margin:0 0 1.2em 0;text-indent:0">'
            f'{para}</p>'
            f'{special_html}'
        )

    # 6조합씩 2장으로 분할
    paras_1 = paragraphs[0:6]   # 양자리·황소자리·쌍둥이자리·게자리·사자자리·처녀자리
    paras_2 = paragraphs[6:12]  # 천칭자리·전갈자리·사수자리·염소자리·물병자리·물고기자리

    # 각 파트 첫 문단 드롭캡
    for paras in [paras_1, paras_2]:
        paras[0] = paras[0].replace(
            '<p style="margin:0 0 1.9em 0;text-indent:0">',
            '<p style="margin:0 0 1.9em 0;text-indent:0" class="drop-cap-p">',
            1
        )

    story_1 = "\n".join(paras_1)
    story_2 = "\n".join(paras_2)

    # 각 파트 별자리 이름
    z_names = [z['kr'] for z in ZODIACS]
    part_names = [
        "·".join(z_names[0:6]),   # 양자리~처녀자리
        "·".join(z_names[6:12]),  # 천칭자리~물고기자리
    ]
    part_labels = ["첫 번째 이야기", "마지막 이야기"]

    date_slug = today_str.replace(' ','').replace('년','').replace('월','').replace('일','')
    card_ids = [f"omnibus-{i+1}-{date_slug}" for i in range(2)]


    # ── 오늘의 명언 ──
    quote_text = pick_quote()[0]
    quote_clean = _plain(str(quote_text), 120)

    # ── SEO 키워드 태그 ──
    kw_tags = (
        ["별과띠가만나는시간", "오늘운세", "별자리운세", "띠운세", today_str,
         "별자리와띠", "운세에세이", "오늘의운세", "무료운세", "운세2026"]
        + [z['kr'] for z in ZODIACS]
        + [c['kr'] for c in CHINESE]
    )
    tag_html = "".join(f'<span class="tag">{t}</span>' for t in kw_tags)

    def _novel_card(card_id, part_label, part_name, story_html,
                    show_opening=False, show_ending=False):
        opening_html = f'<p class="novel-opening">{opening}</p>' if show_opening else ''
        ending_html = f"""
    <div style="margin:2.8rem 0 0 0">
      <p style="
        font-size:12px;font-weight:700;color:#7c3aed;
        letter-spacing:0.12em;margin:0 0 0.8rem 0;
      ">🌙 오늘 별과 띠가 함께 전하는 말</p>
      <p style="
        font-size:15.5px;line-height:2.05;color:#374151;
        margin:0 0 1.1rem 0;word-break:keep-all;font-weight:500;
      ">{ending_insight}</p>
      <p style="
        font-size:14px;line-height:1.95;color:#6d28d9;
        margin:0 0 1.6rem 0;word-break:keep-all;
      ">{ending_bridge}</p>
      <p style="
        font-size:11px;color:#9ca3af;
        letter-spacing:0.14em;margin:0 0 0.5rem 0;font-weight:600;
      ">오늘 단 하나만 한다면</p>
      <p style="
        font-size:17px;font-weight:800;color:#4c1d95;
        word-break:keep-all;line-height:1.6;margin:0 0 1.6rem 0;
      ">❝ {ending_action} ❞</p>
    </div>
    <div class="novel-footer">{closing}</div>
""" if show_ending else ''

        save_btn_html = (
            f'<button id="savebtn-{card_id}" class="save-btn"'
            f' onclick="saveFortuneCard(\'{card_id}\','
            f' \'별과띠가만나는시간_{part_label}_{today_str}\')">📸 이미지 저장</button>'
        ) if (show_ending or show_opening) else ''

        return f"""
  <div class="novel-page" id="{card_id}">
    <div class="novel-date">{today_str} · {season}</div>
    <h2 class="novel-title">🌙 별과띠가만나는시간</h2>
    <p class="novel-subtitle">오늘 하늘이 당신에게 건네는 이야기</p>
    <h2 class="novel-part">{part_label} · {part_name}</h2>
    <div class="novel-rule">&middot; &middot; &middot;</div>
    {opening_html}
    <div style="font-size:14.5px;line-height:1.95;color:#374151;word-break:keep-all;background:none">
{story_html}
    </div>
    <div class="novel-rule">&middot; &middot; &middot;</div>
    {ending_html}
  </div>
  {save_btn_html}
  <div style="margin:24px 0 8px 0"></div>
"""

    content_html = f"""{style()}
<style>
.novel-page {{
  max-width: 100%;
  margin: 0 auto;
  padding: 0 4px;
  font-family: 'Noto Serif KR', Georgia, serif;
}}
.novel-date {{
  font-size: 11px;
  letter-spacing: 0.12em;
  color: #9ca3af;
  text-align: center;
  margin-bottom: 0.6rem;
}}
.novel-title {{
  font-size: 19px;
  font-weight: 600;
  color: #1f2937;
  text-align: center;
  line-height: 1.45;
  margin-bottom: 0.2rem;
}}
.novel-subtitle {{
  font-size: 12px;
  text-align: center;
  color: #9ca3af;
  margin-bottom: 1.2rem;
}}
.novel-part {{
  font-size: 10px;
  text-align: center;
  color: #c4b5fd;
  letter-spacing: 0.1em;
  margin-top: 0;
  margin-bottom: 0.7rem;
  font-weight: 600;
}}
.novel-rule {{
  text-align: center;
  color: #d1d5db;
  letter-spacing: 0.4em;
  margin: 1.1rem 0;
  font-size: 12px;
}}
.novel-body {{
  font-size: 14.5px;
  line-height: 1.95;
  color: #374151;
  word-break: keep-all;
}}
.novel-opening {{
  font-size: 14px;
  line-height: 1.85;
  color: #6b7280;
  margin-bottom: 1rem;
  font-style: italic;
  padding: 0 2px;
  word-break: keep-all;
}}
.novel-footer {{
  margin-top: 1.2rem;
  padding-top: 1.2rem;
  border-top: 1px solid #f3f4f6;
  font-size: 13px;
  color: #9ca3af;
  text-align: center;
  line-height: 1.9;
  font-style: italic;
}}
</style>

<div class="wrap">

{_novel_card(card_ids[0], part_labels[0], part_names[0], story_1, show_opening=True)}
{_novel_card(card_ids[1], part_labels[1], part_names[1], story_2, show_ending=True)}

  <!-- 오늘의 한 마디 -->
  <div class="card" style="margin-top:12px">
    <span class="badge">💬 오늘의 한 마디</span>
    <p style="font-size:14px;line-height:1.85;color:#6b7280;margin-top:8px">{quote_clean}</p>
  </div>

  <!-- SEO 키워드 -->
  <div class="card">
    <span class="badge">🔍 관련 키워드</span>
    <div class="tag-cloud">{tag_html}</div>
  </div>

  <!-- 관련 콘텐츠 링크 -->
  {related_content_links("별과띠가만나는시간")}

  {comment_prompt("omnibus")}
  {site_link()}
  <div class="meta">※ 재미로 보는 운세 콘텐츠입니다 · 매일 업데이트</div>
</div>"""
    labels = ["별과띠가만나는시간", "별자리운세", "띠운세", "운세", "오늘운세"]
    search_description = _plain(f"{today_str} 별과 띠가 만나는 시간 — {quote_clean}", 155)
    return title, content_html, labels, search_description


# ═══════════════════════════════════════════════════════════════════
# 별과띠가만나는시간 — 주간판 (2026-10-21 신설, 매주 일요일 발행)
# ───────────────────────────────────────────────────────────────────
# 일요일에 올려 "다음 주(월~일)"를 미리 보는 글이다. 하루치 운세 문장을 끼워 넣던
# 일간판(build_omnibus_post, 현재 미사용)과 달리 입력을 모두 주간 데이터로 바꾸고,
# 궁합·요일별 흐름은 규칙(계산식)으로 만든다.
#   · 짝짓기 : 해당 주의 월요일 날짜로 계산 — 12주 연속이면 별자리×띠 144조합이 한 번씩 모두 등장
#   · 본문   : zodiac_weekly_1000.csv(별자리 주간) + chinese_weekly_1000.csv(띠 주간)
#   · 궁합   : 별자리 4원소 × 띠 4기운 관계 + 주별 변동값으로 점수·해석 계산
#   · 흐름   : 주 단위 시드로 월~일 에너지 곡선을 계산해 가장 좋은 요일/쉬어갈 요일 제시
#   · 조합풀이: _OMNIBUS_SPECIAL_ADVICE(144쌍)의 '오늘' 표현을 '이번 주'로 변환해 재사용
# ═══════════════════════════════════════════════════════════════════

_OW_ZODIAC_ELEMENT = {
    "양자리": "불", "사자자리": "불", "사수자리": "불",
    "황소자리": "흙", "처녀자리": "흙", "염소자리": "흙",
    "쌍둥이자리": "공기", "천칭자리": "공기", "물병자리": "공기",
    "게자리": "물", "전갈자리": "물", "물고기자리": "물",
}
# 띠 → 4기운 (삼합 기준: 인오술=불, 해묘미=공기(木), 사유축=흙(金), 신자진=물)
_OW_ANIMAL_ELEMENT = {
    "호랑이띠": "불", "말띠": "불", "개띠": "불",
    "토끼띠": "공기", "돼지띠": "공기", "양띠": "공기",
    "뱀띠": "흙", "닭띠": "흙", "소띠": "흙",
    "쥐띠": "물", "용띠": "물", "원숭이띠": "물",
}
_OW_DAYS = ["월", "화", "수", "목", "금", "토", "일"]

# (관계 이름, 기본 점수, 설명 문장 3종)
_OW_RELATION = {
    "same": ("같은 결", 90, [
        "두 기운이 같은 결이어서 말이 짧아도 뜻이 통하는 한 주입니다.",
        "같은 방향을 바라보는 기운이라 서로의 속도를 설명하지 않아도 되는 조합입니다.",
        "닮은 기운이 만나 편안함이 큰 주입니다. 다만 같은 약점도 함께 커질 수 있습니다.",
    ]),
    "boost": ("서로 북돋우는 조합", 82, [
        "한쪽의 기운이 다른 쪽을 자연스럽게 북돋워 주는 관계입니다.",
        "서로 다른 결이지만 맞물릴 때 힘이 커지는 조합이라 협력이 잘 풀립니다.",
        "한쪽이 먼저 길을 열면 다른 쪽이 뒤에서 힘을 보태는 식으로 흐름이 이어지는 주입니다.",
    ]),
    "balance": ("속도가 달라도 보완되는 조합", 72, [
        "속도와 방식이 달라 처음엔 어긋나 보여도, 역할을 나누면 서로의 빈틈을 메워줍니다.",
        "결이 다른 만큼 배울 점이 많은 조합입니다. 상대의 방식을 한 번 따라 해보시기 바랍니다.",
        "서로 부족한 부분을 채워주는 관계라 조율만 되면 의외의 성과가 나옵니다.",
    ]),
    "tension": ("조율이 필요한 조합", 62, [
        "결이 크게 달라 의견이 부딪히기 쉬운 주입니다. 결론을 서두르지 않는 쪽이 이깁니다.",
        "서로 반대에 가까운 기운이라 한 박자씩 양보할 때 오히려 가장 많이 배우게 됩니다.",
        "생각의 속도가 엇갈리기 쉬우니, 중요한 이야기는 컨디션이 좋은 날로 미루어 보시기 바랍니다.",
    ]),
}
_OW_PAIR_REL = {
    frozenset(["불", "공기"]): "boost", frozenset(["물", "흙"]): "boost",
    frozenset(["불", "흙"]): "balance", frozenset(["공기", "물"]): "balance",
    frozenset(["불", "물"]): "tension", frozenset(["흙", "공기"]): "tension",
}

_OW_OPENINGS = [
    "한 주를 시작하기 전, 별과 띠가 먼저 이번 주의 흐름을 살짝 알려줍니다.",
    "이번 주 하늘은 열두 개의 별자리와 열두 개의 띠에게 서로 다른 이야기를 건넵니다.",
    "일요일 밤, 다가오는 한 주를 별과 띠의 열두 가지 만남으로 미리 읽어봅니다.",
    "새로운 한 주가 열리기 전에 별자리와 띠가 어떤 짝을 이루는지 함께 살펴보겠습니다.",
    "이번 주는 어떤 별이 어떤 띠와 만날까요. 열두 가지 만남을 차례로 펼쳐봅니다.",
]
_OW_CLOSINGS = [
    "이번 한 주도, 당신의 별과 띠가 함께합니다.",
    "다음 주에는 또 다른 만남이 펼쳐집니다. 편안한 한 주 보내시기 바랍니다.",
    "별과 띠가 전하는 이번 주의 이야기는 여기까지입니다.",
    "이번 주의 이야기가 작은 힌트가 되었기를 바랍니다.",
    "다가오는 한 주를, 별과 띠가 조용히 응원합니다.",
]
_OW_ENDINGS = [
    {"insight": "이번 주는 서두르기보다 흐름을 따라가며 속도를 맞추는 쪽이 더 좋은 결과를 만듭니다.",
     "bridge":  "별자리든 띠든, 한 주를 채우는 것은 결국 매일의 작은 선택입니다.",
     "action":  "월요일 아침, 이번 주 가장 중요한 일 한 가지를 먼저 정해보시기 바랍니다"},
    {"insight": "작은 변화 하나가 이번 주 전체의 분위기를 바꿀 수 있는 흐름입니다.",
     "bridge":  "운세는 방향을 알려줄 뿐, 걸음을 옮기는 것은 언제나 당신입니다.",
     "action":  "이번 주에는 평소와 다른 길로 한 번 걸어보시기 바랍니다"},
    {"insight": "이번 주는 먼저 다가가는 사람에게 예상보다 좋은 반응이 돌아옵니다.",
     "bridge":  "사람과의 연결이 한 주의 행운에 가장 큰 영향을 줍니다.",
     "action":  "한동안 연락하지 못한 사람에게 안부를 전해보시기 바랍니다"},
    {"insight": "무리하지 않고 컨디션을 살피는 것이 이번 주의 핵심입니다.",
     "bridge":  "몸과 마음의 신호에 귀를 기울이면 한 주가 훨씬 편안해집니다.",
     "action":  "이번 주에는 하루만이라도 일찍 잠자리에 들어보시기 바랍니다"},
    {"insight": "미뤄둔 일을 하나씩 마무리하기에 좋은 한 주가 이어집니다.",
     "bridge":  "작은 마무리 하나가 마음의 무게를 가볍게 해줍니다.",
     "action":  "미뤄둔 일 중 가장 작은 것부터 이번 주 안에 끝내보시기 바랍니다"},
    {"insight": "돈과 관련된 결정은 한 번 더 생각해 본 뒤 내리는 것이 좋은 주입니다.",
     "bridge":  "신중함이 한 주의 운을 지켜주는 방패가 됩니다.",
     "action":  "이번 주 지출 계획을 한 번 점검해보시기 바랍니다"},
    {"insight": "이번 주는 직감이 평소보다 또렷하게 작동하는 흐름입니다.",
     "bridge":  "머리로 따지기보다 마음이 먼저 말하는 답에 귀 기울여보시기 바랍니다.",
     "action":  "고민하던 일 한 가지는 첫 느낌대로 결정해보시기 바랍니다"},
    {"insight": "몸을 움직이는 것만으로도 막혔던 생각이 풀리는 한 주입니다.",
     "bridge":  "걷는 동안 떠오르는 생각이 이번 주의 답이 될 수 있습니다.",
     "action":  "이번 주 안에 짧게라도 산책 시간을 세 번 만들어보시기 바랍니다"},
]


def _ow_particle(word, a, b):
    """받침 있으면 a, 없으면 b (예: 은/는)"""
    ch = word[-1]
    if not ('가' <= ch <= '힣'):
        return b
    return a if (ord(ch) - 0xAC00) % 28 else b


_OW_REASON_OPEN = ("이 조합에서는 ", "이런 날엔 ", "이런 날엔, ", "지금 이 흐름에서는 ", "가만히 보면, ",
                   "돌아보면, ", "흥미롭게도 ", "오늘따라 ", "이런 흐름에서는 ")
_OW_ACTION_COND = ("이 조합이라면 ", "이런 흐름이라면 ", "이럴 때는 ", "가능하다면 ", "오늘이라면 ",
                   "지금이라면 ", "이 두 에너지가 만난다면 ")


def _ow_weekly_text(t, kind=None):
    """일간 문구(조합 풀이 DB)를 주간 문구로 변환.
    kind='reason' : 문장 앞의 하루 기준 군더더기("이런 날엔/오늘따라/가만히 보면," 등)를 떼고 '날'을 '한 주'로 바꾼다.
    kind='action' : "한번 이렇게 해보면 좋습니다." 같은 상투구를 빼고, 조건 연결어("이 조합이라면/오늘이라면" 등)를
                    "이번 주에는"으로 통일한다.
    kind=None     : 예전 방식(단순 치환)."""
    if not t:
        return t
    t = str(t).strip()
    if kind == 'reason':
        changed = True
        while changed:
            changed = False
            for o in _OW_REASON_OPEN:
                if t.startswith(o):
                    t = t[len(o):]
                    changed = True
    elif kind == 'action':
        t = t.replace("한번 이렇게 해보면 좋습니다. ", "")
        for o in _OW_ACTION_COND:
            if t.startswith(o):
                t = "이번 주에는 " + t[len(o):]
                break
    if kind:
        t = re.sub(r'(?<!한 )날입니다', '한 주입니다', t)
        t = re.sub(r'(\S+한) 날입니다', r'\1 주입니다', t)
        t = t.replace("날보다", "주보다")
        # 한 주입니다가 한 문단에 둘 이상이면 두 번째부터 어미를 바꿔 반복을 줄인다
        _first = t.find("한 주입니다")
        if _first >= 0:
            t = t[:_first + 6] + t[_first + 6:].replace("한 주입니다", "때입니다")
    for a, b in (
        ("오늘따라 ", "이번 주에는 "), ("오늘이라면", "이번 주라면"), ("지금이라면", "이번 주라면"),
        ("이런 날엔", "이런 주엔"), ("날입니다", "주입니다"), ("오늘 ", "이번 주 "), ("오늘", "이번 주"),
        ("지금 이 흐름에서는", "이번 주 흐름에서는"), ("내일", "다음 주"), ("하루", "한 주"),
    ):
        t = t.replace(a, b)
    return t.strip()


def _ow_pair_scores(z_kr, c_kr, week_seed, z_idx, c_idx):
    """별자리×띠 궁합 점수/관계 + 월~일 에너지 곡선을 계산해서 반환"""
    zel = _OW_ZODIAC_ELEMENT.get(z_kr, "불")
    cel = _OW_ANIMAL_ELEMENT.get(c_kr, "불")
    rel = "same" if zel == cel else _OW_PAIR_REL[frozenset([zel, cel])]
    rel_name, base, sentences = _OW_RELATION[rel]
    rng = random.Random(f"ow-{week_seed}-{z_idx}-{c_idx}")
    jitter = rng.randint(-4, 4)                      # 주마다 조금씩 달라지는 변동폭
    score = max(55, min(99, base + jitter))
    # 월~일 에너지 곡선: 점수를 중심으로 요일별 변동 (인접 요일끼리 완만하게)
    curve, prev = [], score
    for _ in range(7):
        raw = score + rng.randint(-20, 20)
        prev = max(30, min(100, int(prev * 0.3 + raw * 0.7)))   # 앞 요일과 조금만 이어지게 완화
        curve.append(prev)
    return {
        "zel": zel, "cel": cel, "rel": rel, "rel_name": rel_name, "score": score,
        "sentence": sentences[(week_seed + z_idx) % len(sentences)],
        "curve": curve,
        "best": max(range(7), key=lambda i: curve[i]),
        "low":  min(range(7), key=lambda i: curve[i]),
    }


def build_omnibus_weekly_post(today_str: str) -> tuple:
    """'별과띠가만나는시간' 주간판 — 일요일에 발행해 다음 주(월~일) 별자리×띠 12쌍을 미리 읽는 글"""
    # ── 기준 주: 발행일 다음 월요일부터 7일 ──
    try:
        ref_date = datetime.strptime(today_str, "%Y년 %m월 %d일").date()
    except (ValueError, TypeError):
        ref_date = now_kst().date()
    days_to_mon = (7 - ref_date.weekday()) % 7 or 7
    mon_date   = ref_date + timedelta(days=days_to_mon)
    sun_date   = mon_date + timedelta(days=6)
    week_range = f"{mon_date.month}/{mon_date.day} ~ {sun_date.month}/{sun_date.day}"
    week_label = f"{mon_date.month}월 {(mon_date.day - 1) // 7 + 1}주차"
    week_seed  = mon_date.toordinal() // 7           # 주마다 1씩 증가하는 시드

    opening = _OW_OPENINGS[week_seed % len(_OW_OPENINGS)]
    closing = _OW_CLOSINGS[week_seed % len(_OW_CLOSINGS)]
    ending  = _OW_ENDINGS[week_seed % len(_OW_ENDINGS)]
    season  = _season_backdrop(datetime.combine(mon_date, datetime.min.time()))
    sky_html = sky_basis_html(mon_date, sun_date, "week")   # 다음 주 하늘의 움직임(근거)

    z_names = [z['kr'] for z in ZODIACS]
    c_names = [c['kr'] for c in CHINESE]
    c_en    = {c['kr']: c['en'] for c in CHINESE}
    c_emoji = {c['kr']: c.get('emoji', '') for c in CHINESE}
    z_emoji = {z['kr']: z.get('emoji', '') for z in ZODIACS}
    shift   = week_seed % len(c_names)               # 12주 주기로 짝 순환 (144조합 전부 등장)

    _used = set()   # 같은 글 안에서 같은 문장이 두 번 나오지 않게 기록

    def _z_lines(z_kr):
        """별자리 주간 CSV에서 해당 별자리 문장 1개를 골라 (도입, 관계) 두 문단 반환"""
        if zodiac_weekly.empty or 'zodiac' not in zodiac_weekly.columns:
            return "", ""
        sub = zodiac_weekly[zodiac_weekly['zodiac'] == z_kr]
        if sub.empty:
            return "", ""
        raw = str(sub.iloc[week_seed % len(sub)]['fortune'])
        paras = [p.strip() for p in re.split(r'\n\s*\n', raw) if p.strip()]
        first = paras[0] if paras else ""
        rel   = paras[1] if len(paras) > 1 else ""
        return _to_formal(first), _to_formal(rel)

    # 범용 문장(이름만 바꾼 채 4개 이상의 띠가 공유하는 원래 8개 템플릿)은 띠 성격과 어긋날 수 있어
    # 그 띠 전용 문장이 3개 이상이면 제외한다.
    def _cw_norm(t):
        t = str(t)
        for _n in c_names:
            t = t.replace(_n, '')
        return t.strip()
    _cw_generic = set()
    try:
        if (not chinese_weekly.empty) and 'animal_zodiac' in chinese_weekly.columns:
            _cwt = chinese_weekly.assign(_n=chinese_weekly['fortune'].map(_cw_norm))
            _cwc = _cwt.groupby('_n')['animal_zodiac'].nunique()
            _cw_generic = set(_cwc[_cwc >= 4].index)
    except Exception:
        _cw_generic = set()

    def _c_lines(c_kr):
        """띠 주간 CSV에서 해당 띠 문장 2개(서로 다른 것)를 골라 반환"""
        if chinese_weekly.empty or 'animal_zodiac' not in chinese_weekly.columns:
            return []
        sub = chinese_weekly[chinese_weekly['animal_zodiac'] == c_en[c_kr]]
        try:
            _spec = sub[~sub['fortune'].map(_cw_norm).isin(_cw_generic)]
            if len(_spec) >= 3:
                sub = _spec
        except Exception:
            pass
        pool = [_to_formal(str(x)) for x in sub['fortune'].tolist()]
        if not pool:
            return []
        norm = lambda t: t.replace(c_kr, "X")        # 띠 이름만 다른 같은 문장은 같은 것으로 취급
        out, start = [], (week_seed * 2) % len(pool)
        order = [pool[(start + step * 7) % len(pool)] for step in range(len(pool))]
        for t in order:                               # 1차: 이 글에서 아직 안 쓴 문장 우선
            if norm(t) in _used or t in out:
                continue
            out.append(t)
            if len(out) == 2:
                break
        if len(out) < 2:                              # 2차: 문장 종류가 바닥나면 중복 허용(같은 띠 안에서는 제외)
            for t in order:
                if t not in out and norm(t) not in [norm(o) for o in out]:
                    out.append(t)
                    if len(out) == 2:
                        break
        _used.update(norm(o) for o in out)
        return out

    # ── [2026-11-23 TOP5 개편] 12개 조합의 조화 지수를 계산해 상위 5개만 이야기로 풀고, 나머지는 순위표로 보여 준다 ──
    #   · 순위마다 띠 → 별자리 → 두 기운(조합) 이야기 1개씩, '가장 좋은 요일'과 요일 그래프는 뺀다
    #   · 5개를 훑은 뒤 '✅ 한 번에 정리'(SEO 프롬프트 v9.5 19.5)로 총정리, 예전 맺음말 블록(ending·closing)은 숨긴다
    #   · 한줄요약·목차·FAQ는 코드가 값으로만 만든다(Gemini·지어낸 사실 없음)
    MEDALS = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
    pairs = []
    for i, z_kr in enumerate(z_names):
        c_idx = (i + shift) % len(c_names)
        c_kr  = c_names[c_idx]
        pairs.append({"i": i, "z": z_kr, "c": c_kr, "sc": _ow_pair_scores(z_kr, c_kr, week_seed, i, c_idx)})
    ranked = sorted(pairs, key=lambda p: (-p["sc"]["score"], (p["i"] + week_seed) % 12))   # 동점은 주마다 순서가 바뀌게
    for rk, p in enumerate(ranked, 1):
        p["rank"] = rk
    top5 = ranked[:5]

    sections = []
    for p in top5:
        z_kr, c_kr, sc, rk = p["z"], p["c"], p["sc"], p["rank"]
        z_first, _z_rel = _z_lines(z_kr)
        c_two = _c_lines(c_kr)
        adv = _OMNIBUS_SPECIAL_ADVICE.get((z_kr, c_kr))
        adv_txt = (_ow_weekly_text(adv[0], 'reason') + " " + _ow_weekly_text(adv[1], 'action')) if adv else ""
        zp = _ow_particle(z_kr, "은", "는")
        cp = _ow_particle(c_kr, "은", "는")
        c_line = f'<p style="margin:0 0 .8em"><span style="font-size:12px;color:#b45309;font-weight:700">🐾 띠 이야기</span><br><b style="color:#b45309">{c_kr}</b> {c_two[0] if c_two else ""}</p>'
        z_line = f'<p style="margin:0 0 .8em"><span style="font-size:12px;color:#7c3aed;font-weight:700">⭐ 별자리 이야기</span><br><b style="color:#7c3aed">{z_kr}</b> {z_first}</p>' if z_first else ''
        both   = (f'<p style="margin:0 0 .4em"><span style="font-size:12px;color:#4c1d95;font-weight:700">🌙 두 기운 이야기</span><br>'
                  f'{z_kr}{zp} {sc["zel"]}의 별자리, {c_kr}{cp} {sc["cel"]}의 기운을 가진 띠입니다. {sc["sentence"]}'
                  f'{(" " + adv_txt) if adv_txt else ""}</p>')
        sections.append(f"""
    <div id="ow-top{rk}" style="margin:0 0 2em 0">
      <h2 style="font-size:17px;color:#4c1d95;margin:0 0 .3em;font-weight:700">{MEDALS[rk-1]} {rk}위 · {z_emoji.get(z_kr,'')} {z_kr} × {c_emoji.get(c_kr,'')} {c_kr}</h2>
      <p style="font-size:12px;color:#9ca3af;margin:0 0 .9em">이번 주 조화 지수 {sc["score"]}점 · {sc["rel_name"]}</p>
      {c_line}
      {z_line}
      {both}
    </div>
    <div class="novel-rule">&middot; &middot; &middot;</div>""")

    t1 = top5[0]
    title = (f"🌙 별과띠가만나는시간 {week_label} {week_range} TOP5 — "
             f"이번 주 1위는 {t1['z']} × {t1['c']}")
    kw_tags = (["별과띠가만나는시간", "별과띠 TOP5", "이번주 TOP5", "주간운세", "별자리와띠", "이번주운세", week_label, week_range,
                f"{mon_date.year}년 {mon_date.month}월 주간운세", "별자리 띠 궁합", "별자리 띠 조합",
                "무료운세", f"운세{mon_date.year}"] + z_names + c_names)
    tag_html = "".join(f'<span class="tag">{t}</span>' for t in kw_tags)

    # ── 한줄요약(📌) ──
    top_names = ", ".join(f"{p['z']} × {p['c']}" for p in top5)
    summary_txt = (f"{week_range} 별자리×띠 조합 12개 중 조화 지수 1위는 {t1['z']} × {t1['c']}({t1['sc']['score']}점)입니다. "
                   f"TOP5는 {top_names}이며, 나머지 순위는 아래 표에서 확인할 수 있습니다.")
    summary_box = (
        '<div style="margin:0 0 1.2em;padding:12px 16px;background:#fffbeb;border:1px solid #fcd34d;border-radius:12px">'
        '<div style="font-weight:800;color:#1e293b;font-size:14px;margin-bottom:4px">📌 한줄요약</div>'
        f'<div style="line-height:1.8;color:#334155;font-size:14px">{summary_txt}</div></div>')

    # ── 목차(📚) ──
    toc_items = [(f"ow-top{p['rank']}", f"{p['rank']}위 {p['z']} × {p['c']}") for p in top5]
    toc_items += [("ow-table", "12개 조합 전체 순위표"), ("ow-sum", "한 번에 정리")]
    toc_box = (
        '<div style="margin:0 0 1.6em;padding:12px 16px;background:#eef2ff;border:1px solid #c7d2fe;border-radius:12px">'
        '<div style="font-weight:800;color:#312e81;font-size:14px;margin-bottom:4px">📚 목차</div>'
        '<ol style="margin:0;padding-left:22px;line-height:1.9;font-size:14px">' +
        "".join(f'<li><a href="#{a}" style="color:#4f46e5;text-decoration:none">{t}</a></li>' for a, t in toc_items) +
        '</ol></div>')

    # ── 전체 순위표 ──
    rows = []
    for p in ranked:
        hi = ' style="background:#faf5ff"' if p["rank"] <= 5 else ''
        rows.append(f'<tr{hi}><td>{p["rank"]}</td><td>{p["z"]} × {p["c"]}</td><td><b>{p["sc"]["score"]}점</b></td><td>{p["sc"]["rel_name"]}</td></tr>')
    table_html = (
        '<table style="width:100%;border-collapse:collapse;font-size:13px;text-align:center;margin:0 0 1em">'
        '<thead><tr style="color:#7c3aed;border-bottom:1px solid #ddd6fe">'
        '<th>순위</th><th>이번 주 조합</th><th>조화 지수</th><th>관계</th></tr></thead>'
        '<tbody>' + "".join(rows) + '</tbody></table>'
    )
    method_html = (
        '<p style="font-size:12px;color:#9ca3af;line-height:1.9;margin:0 0 1.6em;word-break:keep-all">'
        '※ 조화 지수는 한 사람 안의 두 기운, 즉 별자리의 4원소(불·흙·공기·물)와 띠의 기운(삼합 기준)이 얼마나 어우러지는지를 '
        '그 주의 변동값과 합산해 계산한 재미용 지표입니다. 두 사람 사이의 궁합이 아니라 내 별자리와 내 띠의 조합을 읽는 방식이며, '
        '조합은 매주 바뀌고 열두 주가 지나면 모든 조합이 한 번씩 순위에 오릅니다.</p>'
    )

    # ── ✅ 한 번에 정리 — 5개 총정리 ──
    from collections import Counter as _Counter
    rel_c  = _Counter(p["sc"]["rel_name"] for p in top5).most_common(1)[0]
    zel_c  = _Counter(p["sc"]["zel"] for p in top5)
    cel_c  = _Counter(p["sc"]["cel"] for p in top5)
    _fmt   = lambda c: " · ".join(f"{k} {v}개" for k, v in c.most_common())
    sum_lis = "".join(
        f'<li style="margin:0 0 4px">{MEDALS[p["rank"]-1]} <b>{p["z"]} × {p["c"]}</b> · {p["sc"]["score"]}점 — {p["sc"]["rel_name"]}</li>'
        for p in top5)
    sum_box = (
        '<div id="ow-sum" style="margin:1.4em 0 1.8em;padding:14px 16px;background:#f0f9ff;border:1px solid #bae6fd;border-radius:12px">'
        '<div style="font-weight:800;color:#0c4a6e;font-size:15px;margin-bottom:6px">✅ 한 번에 정리 — 이번 주 TOP5</div>'
        f'<ul style="margin:0 0 8px;padding-left:18px;line-height:1.8;color:#334155;font-size:14px;list-style:none">{sum_lis}</ul>'
        f'<p style="margin:0 0 4px;line-height:1.8;color:#334155;font-size:14px">TOP5 {"모두" if rel_c[1] == 5 else f"중 {rel_c[1]}개가"} \'{rel_c[0]}\' 관계였고, '
        f'별자리 원소는 {_fmt(zel_c)}, 띠 기운은 {_fmt(cel_c)}로 모였습니다.</p>'
        f'<p style="margin:0;line-height:1.8;color:#334155;font-size:14px;font-weight:700">결국 {week_range}의 조화 지수 1위는 '
        f'{t1["z"]} × {t1["c"]}({t1["sc"]["score"]}점)이고, 5위는 {top5[4]["sc"]["score"]}점입니다.</p></div>')

    # ── FAQ — [2026-12-28] 자주 묻는 질문 삭제 ──
    faq_html = ""

    content_html = f"""{style()}
<style>
.novel-page {{ max-width:100%; margin:0 auto; padding:0 4px; font-family:'Noto Serif KR',Georgia,serif; }}
.novel-date {{ font-size:11px; letter-spacing:.12em; color:#9ca3af; text-align:center; margin-bottom:.6rem; }}
.novel-title {{ font-size:19px; font-weight:600; color:#1f2937; text-align:center; line-height:1.45; margin-bottom:.2rem; }}
.novel-subtitle {{ font-size:12px; text-align:center; color:#9ca3af; margin-bottom:1.2rem; }}
.novel-rule {{ text-align:center; color:#d1d5db; letter-spacing:.4em; margin:1.1rem 0; font-size:12px; }}
.novel-opening {{ font-size:14px; line-height:1.85; color:#6b7280; margin-bottom:1rem; font-style:italic; padding:0 2px; word-break:keep-all; }}
.ow-body p {{ word-break:keep-all; }}
</style>

<div class="wrap">
  <div class="novel-page">
    <div class="novel-date">{week_range} · {week_label} · {season}</div>
    <h2 class="novel-title">🌙 별과띠가만나는시간 · 이번 주 TOP5</h2>
    <p class="novel-subtitle">이번 주 내 별자리와 내 띠, 두 기운이 가장 잘 어우러지는 조합</p>
    <div class="novel-rule">&middot; &middot; &middot;</div>
    <p class="novel-opening">{opening}</p>

    <div class="ow-body" style="font-size:14.5px;line-height:1.95;color:#374151;word-break:keep-all">
    {summary_box}
    {sky_html}
    {toc_box}
    {"".join(sections)}
    {sum_box}
    <h2 id="ow-table" style="font-size:15px;color:#4c1d95;margin:0 0 .6em">12개 조합 전체 순위표</h2>
    {table_html}
    {method_html}
    {faq_html}
    </div>
  </div>

  {outing_card_html('omni', week_seed)}

  <div class="card">
    <span class="badge">🔍 관련 키워드</span>
    <div class="tag-cloud">{tag_html}</div>
  </div>

  <!-- 관련 콘텐츠 링크 -->
  {related_content_links("별과띠가만나는시간")}

  {comment_prompt("omnibus_weekly")}
  {site_link()}
  <div class="meta">※ 재미로 보는 운세 콘텐츠입니다 · 매주 일요일 업데이트</div>
</div>"""
    labels = ["별과띠가만나는시간", "주간운세", "운세"]
    body_len = len(re.sub(r"\s", "", re.sub(r"<[^>]+>", "", "".join(sections) + table_html)))
    print(f"📏 별과띠가만나는시간 주간판(TOP5) 본문 길이: 공백 제외 {body_len:,}자" +
          ("" if body_len >= 1500 else "  ⚠️ 1,500자 미만"))
    search_description = _plain(
        f"{week_range} 별과 띠가 만나는 시간 — 별자리×띠 조합 12개 중 이번 주 조화 지수 TOP5와 전체 순위표를 정리했습니다.", 155)
    return title, content_html, labels, search_description

# ═══════════════════════════════════════════════════════════════════
# 별자리 통합운세 / 띠 통합운세 — "이야기"형 통합 포스트 (2026-09-27 신설)
# ───────────────────────────────────────────────────────────────────
# 배경: 지금까지 별자리 12개 + 띠 12개가 매일 각각 별도 포스트로 발행되어
# 하루 발행량이 과도했음(애드센스 "가치가 별로 없는 콘텐츠" 반려의 원인 중 하나로 추정).
# 기존 개별 포스트(build_zodiac_post/build_chinese_post, 검색 유입·URL)는 그대로 살려두고,
# "열두 별자리/열두 띠를 한 번에 훑어보고 싶은" 독자를 위한 통합본을 카테고리당 1개씩
# 추가로 발행한다 — main()의 예전 플레이스홀더(⑥ 운세SNS — 별자리 통합 1개 / ⑦ 운세SNS
# — 띠 통합 1개)를 실제로 구현한 것.
# 별과띠가만나는시간(build_omnibus_post)과 달리 별자리×띠 교차 조합은 다루지 않고,
# 카테고리 하나만 다루는 "열두 챕터"짜리 짧은 이야기 형식이다.
# ═══════════════════════════════════════════════════════════════════

_ZODIAC_STORY_OPENINGS = [
    "오늘 하늘에는 열두 개의 별이 각자 다른 목소리로 이야기를 건넵니다.",
    "별자리 열두 개가 오늘 하루, 저마다의 속도로 이야기를 시작합니다.",
    "오늘 밤, 열두 별자리가 들려주는 짧은 이야기를 한 자리에 모았습니다.",
    "하루를 열기 전, 별들이 먼저 오늘의 흐름을 살짝 알려줍니다.",
    "오늘은 어떤 별이 당신의 이야기와 닮아 있을까요. 열두 편의 이야기를 펼쳐봅니다.",
]

_ZODIAC_STORY_CLOSINGS = [
    "오늘 하루도, 당신의 별이 함께합니다.",
    "내일은 또 다른 별의 이야기가 펼쳐집니다. 오늘도 좋은 하루가 되시기 바랍니다.",
    "열두 별이 전하는 이야기는 여기까지입니다. 편안한 하루를 보내시기 바랍니다.",
    "오늘의 이야기가 작은 힌트가 되었기를 바랍니다.",
    "당신의 오늘을, 별이 조용히 응원합니다.",
]

_CHINESE_STORY_OPENINGS = [
    "오늘 오솔길에는 열두 띠가 저마다 다른 걸음으로 하루를 시작합니다.",
    "열두 띠가 오늘 하루, 각자의 속도로 이야기를 펼쳐놓습니다.",
    "오늘 밤, 열두 띠가 들려주는 짧은 이야기를 한 자리에 모았습니다.",
    "하루를 열기 전, 열두 띠가 먼저 오늘의 흐름을 살짝 알려줍니다.",
    "오늘은 어떤 띠의 이야기가 당신과 닮아 있을까요. 열두 편의 이야기를 펼쳐봅니다.",
]

_CHINESE_STORY_CLOSINGS = [
    "오늘 하루도, 당신의 띠가 함께합니다.",
    "내일은 또 다른 띠의 이야기가 펼쳐집니다. 오늘도 좋은 하루가 되시기 바랍니다.",
    "열두 띠가 전하는 이야기는 여기까지입니다. 편안한 하루를 보내시기 바랍니다.",
    "오늘의 이야기가 작은 힌트가 되었기를 바랍니다.",
    "당신의 오늘을, 열두 띠가 조용히 응원합니다.",
]

_STORY_CONNECTORS = [
    "이어서,", "그다음 이야기는,", "한편,", "같은 시각,", "조금 다른 결로,",
    "또 다른 하늘 아래에서는,", "시선을 옮기면,", "바로 옆 이야기에서는,",
    "이번에는,", "그리고 지금,", "다음 장에서는,", "잠시 후,",
]

_STORY_CSS = """<style>
.novel-page{max-width:100%;margin:0 auto;padding:0 4px;font-family:'Noto Serif KR',Georgia,serif}
.novel-date{font-size:11px;letter-spacing:0.12em;color:#9ca3af;text-align:center;margin-bottom:0.6rem}
.novel-title{font-size:19px;font-weight:600;color:#1f2937;text-align:center;line-height:1.45;margin-bottom:0.2rem}
.novel-subtitle{font-size:12px;text-align:center;color:#9ca3af;margin-bottom:1.2rem}
.novel-part{font-size:10px;text-align:center;color:#c4b5fd;letter-spacing:0.1em;margin-top:0;margin-bottom:0.7rem;font-weight:600}
.novel-rule{text-align:center;color:#d1d5db;letter-spacing:0.4em;margin:1.1rem 0;font-size:12px}
.novel-opening{font-size:14px;line-height:1.85;color:#6b7280;margin-bottom:1rem;font-style:italic;padding:0 2px;word-break:keep-all}
.novel-footer{margin-top:1.2rem;padding-top:1.2rem;border-top:1px solid #f3f4f6;font-size:13px;color:#9ca3af;text-align:center;line-height:1.9;font-style:italic}
</style>"""


def _story_card(card_id, icon_title, subtitle, part_label, part_name, today_str, season,
                 story_html, opening='', ending_insight='', ending_bridge='', ending_action='',
                 closing='', save_slug='', show_opening=False, show_ending=False):
    """별자리/띠 통합운세 공용 '한 장(novel-page)' 렌더러 — build_omnibus_post의
    내부 클로저 _novel_card와 동일한 마크업을 카테고리 단일형으로 일반화한 버전."""
    opening_html = f'<p class="novel-opening">{opening}</p>' if show_opening else ''
    ending_html = f"""
    <div style="margin:2.8rem 0 0 0">
      <p style="font-size:12px;font-weight:700;color:#7c3aed;letter-spacing:0.12em;margin:0 0 0.8rem 0;">{icon_title}</p>
      <p style="font-size:15.5px;line-height:2.05;color:#374151;margin:0 0 1.1rem 0;word-break:keep-all;font-weight:500;">{ending_insight}</p>
      <p style="font-size:14px;line-height:1.95;color:#6d28d9;margin:0 0 1.6rem 0;word-break:keep-all;">{ending_bridge}</p>
      <p style="font-size:11px;color:#9ca3af;letter-spacing:0.14em;margin:0 0 0.5rem 0;font-weight:600;">오늘 단 하나만 한다면</p>
      <p style="font-size:17px;font-weight:800;color:#4c1d95;word-break:keep-all;line-height:1.6;margin:0 0 1.6rem 0;">❝ {ending_action} ❞</p>
    </div>
    <div class="novel-footer">{closing}</div>
""" if show_ending else ''
    save_btn_html = (
        f'<button id="savebtn-{card_id}" class="save-btn"'
        f' onclick="saveFortuneCard(\'{card_id}\', \'{save_slug}_{part_label}_{today_str}\')">📸 이미지 저장</button>'
    ) if (show_ending or show_opening) else ''

    return f"""
  <div class="novel-page" id="{card_id}">
    <div class="novel-date">{today_str} · {season}</div>
    <h2 class="novel-title">{icon_title}</h2>
    <p class="novel-subtitle">{subtitle}</p>
    <h2 class="novel-part">{part_label} · {part_name}</h2>
    <div class="novel-rule">&middot; &middot; &middot;</div>
    {opening_html}
    <div style="font-size:14.5px;line-height:1.95;color:#374151;word-break:keep-all;background:none">
{story_html}
    </div>
    <div class="novel-rule">&middot; &middot; &middot;</div>
    {ending_html}
  </div>
  {save_btn_html}
  <div style="margin:24px 0 8px 0"></div>
"""


def build_zodiac_combined_post(today_str):
    """
    "오늘의 별자리 이야기" — 열두 별자리 운세를 하루 1개, 스토리텔링 형식으로 통합.
    기존 build_zodiac_post(개별 12개)는 그대로 유지 — 이 함수는 추가 발행분이다.
    라벨: 별자리통합운세
    """
    kst_dt  = now_kst()
    season  = _season_backdrop(kst_dt)
    opening = random.choice(_ZODIAC_STORY_OPENINGS)
    closing = random.choice(_ZODIAC_STORY_CLOSINGS)

    _day_idx = kst_dt.day % len(_COMMON_ENDINGS)
    _ending  = _COMMON_ENDINGS[_day_idx]

    title = f"🌌 오늘의 별자리 이야기 {today_str} — 열두 별자리가 전하는 하루"

    paragraphs = []
    for i, z in enumerate(ZODIACS):
        raw       = zodiac_fortune(z['kr'])
        core      = _extract_core_sentence(raw)
        item      = pick_lucky_item(z['kr'])
        color     = pick_color()
        number    = pick_number()
        connector = _STORY_CONNECTORS[(kst_dt.day + i) % len(_STORY_CONNECTORS)]
        para = (
            f'{connector} <b>{z["kr"]}</b>입니다. {core} '
            f'오늘의 행운의 아이템은 {item}, 행운의 색은 {color}, 행운의 숫자는 {number}입니다.'
        )
        paragraphs.append(f'<p style="margin:0 0 1.2em 0;text-indent:0">{para}</p>')

    paras_1, paras_2 = paragraphs[0:6], paragraphs[6:12]
    for paras in (paras_1, paras_2):
        paras[0] = paras[0].replace(
            '<p style="margin:0 0 1.2em 0;text-indent:0">',
            '<p style="margin:0 0 1.2em 0;text-indent:0" class="drop-cap-p">', 1
        )
    story_1, story_2 = "\n".join(paras_1), "\n".join(paras_2)

    z_names     = [z['kr'] for z in ZODIACS]
    part_names  = ["·".join(z_names[0:6]), "·".join(z_names[6:12])]
    part_labels = ["첫 번째 이야기", "마지막 이야기"]

    date_slug = today_str.replace(' ','').replace('년','').replace('월','').replace('일','')
    card_ids  = [f"zodiaccombo-{i+1}-{date_slug}" for i in range(2)]

    quote_clean = _plain(str(pick_quote()[0]), 120)
    kw_tags = (
        ["오늘의별자리이야기", "별자리운세", "오늘운세", today_str,
         "별자리통합운세", "열두별자리", "무료운세", "운세2026"] + z_names
    )
    tag_html = "".join(f'<span class="tag">{t}</span>' for t in kw_tags)

    content_html = f"""{style()}
{_STORY_CSS}

<div class="wrap">

{_story_card(card_ids[0], "🌌 오늘의 별자리 이야기", "열두 별자리가 전하는 하루",
             part_labels[0], part_names[0], today_str, season, story_1,
             opening=opening, save_slug="오늘의별자리이야기", show_opening=True)}
{_story_card(card_ids[1], "🌌 오늘 열두 별자리가 전하는 말", "열두 별자리가 전하는 하루",
             part_labels[1], part_names[1], today_str, season, story_2,
             ending_insight=_ending["insight"], ending_bridge=_ending["bridge"],
             ending_action=_ending["action"], closing=closing,
             save_slug="오늘의별자리이야기", show_ending=True)}

  <div class="card" style="margin-top:12px">
    <span class="badge">💬 오늘의 한 마디</span>
    <p style="font-size:14px;line-height:1.85;color:#6b7280;margin-top:8px">{quote_clean}</p>
  </div>

  <div class="card">
    <span class="badge">🔍 관련 키워드</span>
    <div class="tag-cloud">{tag_html}</div>
  </div>

  {related_content_links("별자리통합운세")}

  {comment_prompt("zodiac_combined")}
  {site_link()}
  <div class="meta">※ 재미로 보는 운세 콘텐츠입니다 · 매일 업데이트</div>
</div>"""
    labels = ["별자리통합운세", "별자리운세", "운세", "오늘운세"]
    search_description = _plain(f"{today_str} 열두 별자리가 전하는 오늘의 이야기 — {quote_clean}", 155)
    return title, content_html, labels, search_description


def build_chinese_combined_post(today_str):
    """
    "오늘의 띠 이야기" — 열두 띠 운세를 하루 1개, 스토리텔링 형식으로 통합.
    기존 build_chinese_post(개별 12개)는 그대로 유지 — 이 함수는 추가 발행분이다.
    라벨: 띠통합운세
    """
    kst_dt  = now_kst()
    season  = _season_backdrop(kst_dt)
    opening = random.choice(_CHINESE_STORY_OPENINGS)
    closing = random.choice(_CHINESE_STORY_CLOSINGS)

    _day_idx = kst_dt.day % len(_COMMON_ENDINGS)
    _ending  = _COMMON_ENDINGS[_day_idx]

    title = f"🐾 오늘의 띠 이야기 {today_str} — 열두 띠가 전하는 하루"

    paragraphs = []
    for i, c in enumerate(CHINESE):
        raw       = chinese_fortune(c['en'])
        core      = _extract_core_sentence(raw)
        compat    = get_compat(c['en'])
        best_kr   = compat.get('best', ('', '', ''))[1]
        connector = _STORY_CONNECTORS[(kst_dt.day + i) % len(_STORY_CONNECTORS)]
        compat_txt = f' 오늘은 {best_kr}와(과)의 궁합이 특히 좋습니다.' if best_kr else ''
        para = f'{connector} <b>{c["kr"]}</b>입니다. {core}{compat_txt}'
        paragraphs.append(f'<p style="margin:0 0 1.2em 0;text-indent:0">{para}</p>')

    paras_1, paras_2 = paragraphs[0:6], paragraphs[6:12]
    for paras in (paras_1, paras_2):
        paras[0] = paras[0].replace(
            '<p style="margin:0 0 1.2em 0;text-indent:0">',
            '<p style="margin:0 0 1.2em 0;text-indent:0" class="drop-cap-p">', 1
        )
    story_1, story_2 = "\n".join(paras_1), "\n".join(paras_2)

    c_names     = [c['kr'] for c in CHINESE]
    part_names  = ["·".join(c_names[0:6]), "·".join(c_names[6:12])]
    part_labels = ["첫 번째 이야기", "마지막 이야기"]

    date_slug = today_str.replace(' ','').replace('년','').replace('월','').replace('일','')
    card_ids  = [f"chinesecombo-{i+1}-{date_slug}" for i in range(2)]

    quote_clean = _plain(str(pick_quote()[0]), 120)
    kw_tags = (
        ["오늘의띠이야기", "띠운세", "오늘운세", today_str,
         "띠통합운세", "열두띠", "무료운세", "운세2026"] + c_names
    )
    tag_html = "".join(f'<span class="tag">{t}</span>' for t in kw_tags)

    content_html = f"""{style()}
{_STORY_CSS}

<div class="wrap">

{_story_card(card_ids[0], "🐾 오늘의 띠 이야기", "열두 띠가 전하는 하루",
             part_labels[0], part_names[0], today_str, season, story_1,
             opening=opening, save_slug="오늘의띠이야기", show_opening=True)}
{_story_card(card_ids[1], "🐾 오늘 열두 띠가 전하는 말", "열두 띠가 전하는 하루",
             part_labels[1], part_names[1], today_str, season, story_2,
             ending_insight=_ending["insight"], ending_bridge=_ending["bridge"],
             ending_action=_ending["action"], closing=closing,
             save_slug="오늘의띠이야기", show_ending=True)}

  <div class="card" style="margin-top:12px">
    <span class="badge">💬 오늘의 한 마디</span>
    <p style="font-size:14px;line-height:1.85;color:#6b7280;margin-top:8px">{quote_clean}</p>
  </div>

  <div class="card">
    <span class="badge">🔍 관련 키워드</span>
    <div class="tag-cloud">{tag_html}</div>
  </div>

  {related_content_links("띠통합운세")}

  {comment_prompt("chinese_combined")}
  {site_link()}
  <div class="meta">※ 재미로 보는 운세 콘텐츠입니다 · 매일 업데이트</div>
</div>"""
    labels = ["띠통합운세", "띠운세", "운세", "오늘운세"]
    search_description = _plain(f"{today_str} 열두 띠가 전하는 오늘의 이야기 — {quote_clean}", 155)
    return title, content_html, labels, search_description


# ─────────────────────────────────────────
# Blogger API 인증 설정
# ─────────────────────────────────────────
BLOG_ID       = os.environ.get("BLOG_ID","")
REFRESH_TOKEN = os.environ.get("BLOGGER_REFRESH_TOKEN","")
CLIENT_ID     = os.environ.get("GOOGLE_CLIENT_ID","")
CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET","")

# ─────────────────────────────────────────
# 🔍 fortune.html 파서 연동 검증
#    create_post.py가 생성하는 HTML에
#    fortune.html 파서가 찾는 마커가 모두 존재하는지 확인
#    포스팅 전에 자동 호출됨 — 마커 누락 시 업로드 중단
# ─────────────────────────────────────────

# 포스트 타입별 필수 마커 정의
#   key   : 포스트 타입 식별 문자열 (title에서 판별)
#   markers: fortune.html 파서가 반드시 찾아야 하는 HTML 마커 목록
_PARSER_CONTRACT = {
    "zodiac_daily": {
        "desc": "별자리 오늘운세",
        "title_hint": "오늘의 운세",          # 별자리 타입 판별
        "markers": [
            "오늘의 흐름",                    # parseFortune_Zodiac 신구조
            "fc-text",                        # parseFortune_Zodiac 구구조 폴백
            "오늘의 운세 지수",               # parseFortune_Score
        ],
        "require_any": [["오늘의 흐름", "fc-text"]],  # 둘 중 하나만 있어도 OK
    },
    "chinese_daily": {
        "desc": "띠 오늘운세",
        "title_hint": "오늘의 띠운세",
        "markers": [
            "출생연도별 오늘 운세",            # parseFortune_Chinese 신구조
            "오늘의 운세 지수",               # parseFortune_Score
        ],
        "require_any": [],
    },
    "zodiac_weekly": {
        "desc": "별자리 주간운세",
        "title_hint": "주간 운세",
        "markers": [
            "fc-text",                        # parseFortune_Weekly
        ],
        "require_any": [],
    },
    "chinese_monthly": {
        "desc": "띠 월간운세",
        "title_hint": "월간 운세",
        "markers": [
            "fc-text",                        # parseFortune_Monthly
        ],
        "require_any": [],
    },
}

def _detect_post_type(title: str) -> str | None:
    """제목으로 포스트 타입 판별"""
    if "주간 운세" in title or "주간운세" in title:
        return "zodiac_weekly"
    if "월간 운세" in title or "월간운세" in title:
        return "chinese_monthly"
    if "오늘의 띠운세" in title or "띠운세" in title:
        return "chinese_daily"
    if "오늘의 운세" in title:
        return "zodiac_daily"
    return None

def validate_post_markers(title: str, content: str) -> bool:
    """
    fortune.html 파서 연동 마커 검증.
    반환값: True(통과) / False(마커 누락 — 업로드 금지)
    """
    post_type = _detect_post_type(title)
    if post_type is None:
        # 명언 등 파서 비대상 포스트는 검증 생략
        return True

    contract = _PARSER_CONTRACT[post_type]
    errors = []

    for marker in contract["markers"]:
        # require_any 에 속한 마커는 개별 필수 검사 건너뜀
        in_any_group = any(marker in grp for grp in contract["require_any"])
        if in_any_group:
            continue
        if marker not in content:
            errors.append(f"  ✗ 필수 마커 누락: '{marker}'")

    # require_any 그룹: 그룹 내 최소 1개 이상 존재해야 함
    for grp in contract["require_any"]:
        if not any(m in content for m in grp):
            errors.append(f"  ✗ 다음 중 하나 이상 필요: {grp}")

    if errors:
        print(f"\n🚨 [마커 검증 실패] {contract['desc']} — '{title[:40]}'")
        for e in errors:
            print(e)
        print("  → fortune.html 파서 연동 불가. 업로드를 건너뜁니다.\n")
        return False

    return True


def get_access_token():
    resp = requests.post("https://oauth2.googleapis.com/token", data={
        "grant_type":    "refresh_token",
        "refresh_token": REFRESH_TOKEN,
        "client_id":     CLIENT_ID,
        "client_secret": CLIENT_SECRET,
    })
    if resp.status_code == 200:
        print("🔑 Access Token 자동 갱신 완료")
        return resp.json().get("access_token","")
    else:
        print(f"❌ Token 갱신 실패: {resp.text[:120]}")
        return os.environ.get("BLOGGER_TOKEN","")

ACCESS_TOKEN = get_access_token() if REFRESH_TOKEN else os.environ.get("BLOGGER_TOKEN","")

_EXISTING_TITLES = set()

def fetch_existing_titles(max_results=80):
    """최근 게시글 제목을 가져와 중복 발행 방지에 사용 (워크플로우가 중복 실행되어도 안전)"""
    if not BLOG_ID or not ACCESS_TOKEN:
        return set()
    try:
        url = f"https://www.googleapis.com/blogger/v3/blogs/{BLOG_ID}/posts/"
        resp = requests.get(url,
            headers={"Authorization": f"Bearer {ACCESS_TOKEN}"},
            params={"maxResults": max_results, "fetchBodies": "false", "fields": "items(title)"}
        )
        if resp.status_code == 200:
            items = resp.json().get("items", [])
            return {item["title"] for item in items if "title" in item}
        else:
            print(f"⚠️ 기존 게시글 조회 실패 ({resp.status_code}) — 중복 체크 없이 진행합니다.")
            return set()
    except Exception as e:
        print(f"⚠️ 기존 게시글 조회 중 오류: {e} — 중복 체크 없이 진행합니다.")
        return set()


# ── 숫자 전용 URL 슬러그 매핑 (기존 영어 단어 슬러그 방식 폐기, 2026-08-19 전환) ──
# 한글 제목 그대로 insert하면 Blogger가 슬러그를 못 만들고 숫자 코드로 떨어지기 때문에,
# 슬러그용 임시 제목(숫자만으로 구성)으로 먼저 발행한 뒤 한글 제목으로 고치는
# 2단계 방식(post_blogger)은 그대로 유지하고, 임시 제목의 내용만 영어 단어 → 숫자로 바꿨다.
# (Blogger API는 url 필드를 직접 지정해도 무시하고 title 기반으로 슬러그를 만듦 — 공식 문서에
#  명시되어 있지 않은 동작이라, 이 우회 방식이 현재로선 유일하게 확인된 방법)
#
# 규칙:
#   · 띠운세/별자리운세/별자리주간/띠별월간/별과띠가만나는시간
#       {타입코드 2자리}{항목코드 2자리}{YYYY}{MM}{DD}   예) 020120260819 (총 12자리 고정, 하이픈 없음)
#       (항목코드는 ZODIACS/CHINESE 리스트 순서상 1~12번째, 별과띠가만나는시간은 항목이 없어 00 고정)
#   · 오늘의명언
#       1로 시작하는 순차번호(10001~) — data/quote_state.json에 다음 번호를 기록해 관리.
#       운세상식(create_knowledge.py)은 2로 시작(20001~)이라 앞자리가 겹치지 않는다.
_ZODIAC_CODE = {z['kr']: f"{i+1:02d}" for i, z in enumerate(ZODIACS)}
_ANIMAL_CODE = {c['kr']: f"{i+1:02d}" for i, c in enumerate(CHINESE)}

_LABEL_TYPE_CODE = {
    "띠운세":            "01",
    "별자리운세":         "02",
    "별자리주간":         "03",
    "띠별월간":          "04",
    "별과띠가만나는시간": "05",
    "별자리통합운세":     "06",
    "띠통합운세":        "07",
}

QUOTE_STATE_PATH = os.path.join(DATA, "quote_state.json")

# 한글 제목 PATCH가 재시도 끝에도 실패한 포스트들 — (post_id, 실제 제목, idx) 기록.
# main() 끝에서 한 번 더 여유를 두고 복구를 시도한다.
_FAILED_TITLE_PATCHES = []

def _load_quote_state():
    """오늘의명언 슬러그 순차번호 상태 로드 — 파일이 없으면 1로 시작하는 10001부터."""
    if os.path.exists(QUOTE_STATE_PATH):
        with open(QUOTE_STATE_PATH, "r", encoding="utf-8") as f:
            state = json.load(f)
    else:
        state = {}
    state.setdefault("next_number", 10001)
    return state

def _save_quote_state(state):
    os.makedirs(os.path.dirname(QUOTE_STATE_PATH), exist_ok=True)
    with open(QUOTE_STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def _build_slug_title(labels):
    """라벨 조합으로 숫자 전용 URL 슬러그를 만든다. 어떤 라벨 조합인지 인식 못 하면
    None을 반환 — 이 경우 post_blogger는 기존처럼 한글 제목으로 바로 발행한다."""
    if "오늘의명언" in labels:
        return str(_load_quote_state()["next_number"])

    type_code = None
    item_code = None
    for l in labels:
        if l in _LABEL_TYPE_CODE and type_code is None:
            type_code = _LABEL_TYPE_CODE[l]
        if l in _ZODIAC_CODE and item_code is None:
            item_code = _ZODIAC_CODE[l]
        if l in _ANIMAL_CODE and item_code is None:
            item_code = _ANIMAL_CODE[l]

    if not type_code:
        return None

    item_code = item_code or "00"  # 별과띠가만나는시간처럼 세부 항목이 없는 타입
    date_part = now_kst().strftime("%Y-%m-%d")
    return f"{type_code}{item_code}-{date_part}"


# 수동 테스트용: DRAFT_ONLY=true 이면 공개하지 않고 Blogger '초안'으로만 저장한다.
#  - 중복 제목 검사를 건너뜀(같은 글을 몇 번이고 미리보기 가능)
#  - 숫자 슬러그 2단계 발행/명언 순차번호(quote_state.json)는 건드리지 않음
DRAFT_ONLY = os.environ.get("DRAFT_ONLY", "false").lower() == "true"


def post_blogger(title, content, labels, description, idx, total):
    # ── 중복 발행 방지: 같은 제목이 이미 발행되어 있으면 건너뜀 (초안 모드는 제외) ──
    if title in _EXISTING_TITLES and not DRAFT_ONLY:
        print(f"[{idx:02d}/{total}] ⏭️  이미 발행됨, 건너뜀 — {title[:45]}")
        return True

    # ── fortune.html 파서 연동 마커 검증 ──
    if not validate_post_markers(title, content):
        return False  # 마커 누락 포스트는 업로드 자체를 막음

    if not BLOG_ID or not ACCESS_TOKEN:
        print(f"[{idx:02d}/{total}] (테스트) {title[:50]}")
        _EXISTING_TITLES.add(title)
        return True

    url = f"https://www.googleapis.com/blogger/v3/blogs/{BLOG_ID}/posts/"

    # ── 초안 모드: 공개하지 않고 초안으로만 저장 ──
    if DRAFT_ONLY:
        for attempt in range(1, 4):
            resp = requests.post(url,
                headers={"Authorization":f"Bearer {ACCESS_TOKEN}","Content-Type":"application/json"},
                params={"isDraft": "true"},
                json={"title":title,"content":content,"labels":labels,"searchDescription":description}
            )
            if resp.status_code == 200:
                print(f"[{idx:02d}/{total}] 📝 초안 저장 완료 (비공개) — {title[:45]}")
                time.sleep(3)
                return True
            elif resp.status_code == 429:
                wait = 60 * attempt
                print(f"[{idx:02d}/{total}] ⏳ 429 쿼터 초과 — {wait}초 대기 후 재시도 ({attempt}/3)...")
                time.sleep(wait)
            else:
                print(f"[{idx:02d}/{total}] ❌ 초안 저장 실패 {resp.status_code}: {resp.text[:120]}")
                return False
        return False

    # 영어 슬러그 확보 시도 — 성공하면 [영어 제목으로 생성 → 한글 제목으로 수정] 2단계로 발행.
    # 실패(라벨 조합 인식 안 됨)하면 기존처럼 한글 제목으로 바로 발행.
    slug_title   = _build_slug_title(labels)
    insert_title = slug_title or title

    post_id = None
    for attempt in range(1, 4):  # 최대 3회 재시도
        resp = requests.post(url,
            headers={"Authorization":f"Bearer {ACCESS_TOKEN}","Content-Type":"application/json"},
            json={"title":insert_title,"content":content,"labels":labels,"searchDescription":description}
        )
        if resp.status_code == 200:
            post_id = resp.json().get("id")
            break
        elif resp.status_code == 429:
            wait = 60 * attempt  # 1분, 2분, 3분
            print(f"[{idx:02d}/{total}] ⏳ 429 쿼터 초과 — {wait}초 대기 후 재시도 ({attempt}/3)...")
            time.sleep(wait)
        else:
            print(f"[{idx:02d}/{total}] ❌ {title[:45]}  →  {resp.status_code}")
            print(f"        오류: {resp.text[:120]}")
            time.sleep(3)
            return False

    if post_id is None:
        print(f"[{idx:02d}/{total}] ❌ {title[:45]}  →  3회 재시도 후 실패")
        return False

    # 오늘의명언은 슬러그가 순차번호라, 발행이 실제로 성공한 뒤에만 다음 번호로 갱신해야
    # 실패한 시도 때문에 번호가 헛되이 건너뛰는 일이 없다. (URL은 이미 insert 시점에
    # 확정됐으므로 아래 한글 제목 PATCH 성공 여부와는 무관하게 여기서 처리)
    if slug_title and "오늘의명언" in labels:
        try:
            q_state = _load_quote_state()
            q_state["next_number"] = int(slug_title) + 1
            _save_quote_state(q_state)
        except Exception as e:
            print(f"[{idx:02d}/{total}] ⚠️ 명언 슬러그 번호 저장 실패: {e} "
                  f"— data/quote_state.json을 확인해 다음 번호가 겹치지 않는지 점검 필요")

    # 영어 제목으로 만들었다면, 실제 한글 제목으로 수정 — URL(슬러그)은 그대로 유지됨
    # (2026-09-11: 재시도 없이 1회만 시도하다 순간 실패로 제목이 숫자로 남는 사례 발견 →
    #  POST와 동일하게 최대 2회까지 재시도하도록 보강)
    # (2026-09-28: 429가 아닌 다른 실패(순간적인 5xx 등)는 재시도 없이 바로 포기하던
    #  구멍 발견 — "0500-2026-09-28"처럼 숫자 슬러그가 화면 제목으로 남는 사례 재발.
    #  → 상태코드 종류 상관없이 4회까지, 대기시간도 점점 늘려가며 재시도하도록 보강.
    #  그래도 끝내 실패하면 _FAILED_TITLE_PATCHES에 기록해 main() 끝에서 한 번 더 복구 시도.)
    if slug_title:
        patch_backoffs = [10, 20, 40, 60]
        patch_ok = False
        for patch_attempt in range(1, 5):
            try:
                patch_resp = requests.patch(f"{url}{post_id}",
                    headers={"Authorization":f"Bearer {ACCESS_TOKEN}","Content-Type":"application/json"},
                    json={"title": title}
                )
                if patch_resp.status_code == 200:
                    patch_ok = True
                    break
                elif patch_attempt < 4:
                    wait = patch_backoffs[patch_attempt - 1]
                    print(f"[{idx:02d}/{total}] ⏳ 제목 수정 실패({patch_resp.status_code}) "
                          f"— {wait}초 대기 후 재시도 ({patch_attempt}/4)")
                    time.sleep(wait)
                    continue
                else:
                    print(f"[{idx:02d}/{total}] ⚠️ 한글 제목으로 수정 실패({patch_resp.status_code}, 4회 재시도 후) "
                          f"— URL은 정상이나 화면 제목이 숫자 슬러그로 남음, 복구 재시도 예약")
            except Exception as e:
                if patch_attempt < 4:
                    wait = patch_backoffs[patch_attempt - 1]
                    print(f"[{idx:02d}/{total}] ⚠️ 제목 수정 요청 중 오류, {wait}초 후 재시도: {e}")
                    time.sleep(wait)
                    continue
                print(f"[{idx:02d}/{total}] ⚠️ 제목 수정 요청 중 오류(4회 재시도 후에도 실패): {e} "
                      f"— URL은 정상이나 화면 제목이 숫자 슬러그로 남음, 복구 재시도 예약")

        if not patch_ok:
            _FAILED_TITLE_PATCHES.append((post_id, title, idx))

    print(f"[{idx:02d}/{total}] ✅ {title[:45]}  →  200")
    _EXISTING_TITLES.add(title)
    time.sleep(3)   # 분당 쿼터 보호: 3초 간격
    return True


# ─────────────────────────────────────────
# 메인
# ─────────────────────────────────────────

# ─────────────────────────────────────────
# ⑥⑦ 운세SNS — 별자리/띠 통합 1개씩 (스토리텔링형)
#     실제 구현: build_zodiac_combined_post() / build_chinese_combined_post()
#     (2026-09-27 신설, main() 안 ⑥⑦ 자리에서 호출)
# ─────────────────────────────────────────

# ─────────────────────────────────────────
# 오늘의 띠운세/별자리운세 요약 피드 (샵콜 등 외부 서비스 연동용)
#   build_zodiac_post()/build_chinese_post()가 실제 발행 문구를 만들 때
#   같은 값(행운의 아이템/색, 요약문, 실제 게시글 URL)을 여기에도 채워두고,
#   main() 끝에서 data/fortune_feed.json으로 저장한다.
#   raw.githubusercontent.com/hohoplay/hohoplay.github.io/main/data/fortune_feed.json
#   로 CORS 문제 없이 외부에서 바로 fetch 가능 (이미지 URL과 같은 방식).
#   실패해도 기존 포스팅 로직에는 영향 없음(전부 try/except로 무시).
# ─────────────────────────────────────────
_FORTUNE_FEED = {"date": "", "zodiac": {}, "star": {}}

def _save_fortune_feed():
    try:
        _FORTUNE_FEED["date"] = now_kst().strftime("%Y-%m-%d")
        os.makedirs(DATA, exist_ok=True)
        with open(os.path.join(DATA, "fortune_feed.json"), "w", encoding="utf-8") as f:
            json.dump(_FORTUNE_FEED, f, ensure_ascii=False, indent=2)
        print(f"🔮 fortune_feed.json 저장 완료 (zodiac {len(_FORTUNE_FEED['zodiac'])}개 · star {len(_FORTUNE_FEED['star'])}개)")
    except Exception as e:
        print(f"⚠️  fortune_feed.json 저장 실패(무시): {e}")

def main():
    global _EXISTING_TITLES
    today_str = now_kst().strftime("%Y년 %m월 %d일")
    kst_now   = now_kst()
    posts = []

    _EXISTING_TITLES = fetch_existing_titles()
    if _EXISTING_TITLES:
        print(f"🔍 중복 발행 방지: 최근 게시글 {len(_EXISTING_TITLES)}개 제목 확인 완료")

    # 수동 실행 시 강제 포함 옵션
    force_weekly        = os.environ.get("FORCE_WEEKLY",        "false").lower() == "true"
    force_monthly       = os.environ.get("FORCE_MONTHLY",       "false").lower() == "true"
    force_chinese_only  = os.environ.get("FORCE_CHINESE_ONLY",  "false").lower() == "true"
    force_date          = os.environ.get("FORCE_DATE", "").strip()  # 예: "2026-06-24"

    # ── 수동 단독 발행 모드 (Actions "Run workflow"에서 선택) ──
    #    FORCE_OMNIBUS_ONLY / FORCE_WEEKLY / FORCE_MONTHLY / FORCE_QUOTE_ONLY 중 하나라도 true면
    #    해당 글만 발행하고 종료(정규 구성·fortune_feed 갱신 없음).
    #    DRAFT_ONLY=true 를 함께 주면 공개하지 않고 Blogger 초안으로만 저장한다.
    force_omnibus_only = os.environ.get("FORCE_OMNIBUS_ONLY", "false").lower() == "true"
    force_quote_only   = os.environ.get("FORCE_QUOTE_ONLY",   "false").lower() == "true"

    if force_date:
        try:
            from datetime import datetime as _dt
            _fd = _dt.strptime(force_date, "%Y-%m-%d")
            today_str = _fd.strftime("%Y년 %m월 %d일")
            print(f"📅 FORCE_DATE 적용: {today_str}")
        except ValueError:
            print(f"⚠️  FORCE_DATE 형식 오류 (YYYY-MM-DD 필요): {force_date}")

    if DRAFT_ONLY:
        print("📝 DRAFT_ONLY 모드: 공개하지 않고 Blogger 초안으로만 저장합니다")

    _single = []
    if force_quote_only:
        _single.append(build_quote_post(today_str))
    if force_omnibus_only:
        _single.append(build_omnibus_weekly_post(today_str))
    if force_monthly:
        _single.extend(build_chinese_monthly_post(today_str, combine=True))
    if force_weekly:
        _single.extend(build_zodiac_weekly_post(today_str, combine=True))
    if _single:
        total = len(_single)
        print(f"🎯 수동 단독 발행 — {total}개 ({today_str})")
        success = 0
        for i, (title, content, labels, description) in enumerate(_single, 1):
            if post_blogger(title, content, labels, description, i, total):
                success += 1
        print(f"\n✅ 완료: {success}/{total}개 처리 성공")
        return

    # FORCE_WEEKLY=true → 별자리 주간운세 12개만 단독 발행 (위 단독 발행 모드에서 이미 처리됨, 참고용 잔존)
    if force_weekly:
        _w_posts = build_zodiac_weekly_post(today_str, combine=True)
        total = len(_w_posts)
        print(f"📅 FORCE_WEEKLY 모드: 별자리 주간운세 통합 1개만 발행 ({today_str})")
        success = 0
        for i, (title, content, labels, description) in enumerate(_w_posts, 1):
            if post_blogger(title, content, labels, description, i, total):
                success += 1
        print(f"\n✅ 완료: {success}/{total}개 게시 성공")
        return

    # FORCE_CHINESE_ONLY=true → 띠 운세 12개만 발행
    if force_chinese_only:
        print(f"🐉 FORCE_CHINESE_ONLY 모드: 띠 운세 12개만 발행 ({today_str})")
        for c in CHINESE:
            posts.append(build_chinese_post(c, today_str))
        total = len(posts)
        print(f"\n🌟 {today_str} 띠 운세 단독 발행 — 총 {total}개\n")
        success = 0
        for i, (title, content, labels, description) in enumerate(posts, 1):
            if post_blogger(title, content, labels, description, i, total):
                success += 1
        print(f"\n✅ 완료: {success}/{total}개 게시 성공")
        return

    # ① 오늘의 명언 — 매주 월요일 1개 (2026-11-02: 매일 → 주 1회 월요일로 변경)
    #    수동으로 다른 요일에 올리려면 Actions의 force_quote(FORCE_QUOTE_ONLY)로 단독 발행.
    quote_today = (kst_now.weekday() == 0)
    if quote_today:
        posts.append(build_quote_post(today_str))
        print("💬 오늘의 명언 포함 (월요일)")
    else:
        print("💬 오늘의 명언 스킵 (월요일 아님)")

    # ② 별자리 운세 12개 — 2026-10-04: 구글 블로그(Blogger) 발행은 중단하고,
    #    build_zodiac_post() 호출 자체는 그대로 유지한다. 이 함수 안에서 오늘의
    #    요약·행운아이템/색·링크를 _FORTUNE_FEED에 채워 넣는 부수효과가 일어나므로,
    #    샵콜(salon-system)이 쓰는 data/fortune_feed.json은 지금과 동일하게 계속 생성된다.
    #    반환된 (title, content, labels, description)는 posts에 넣지 않아 Blogger에는 올라가지 않는다.
    for z in ZODIACS:
        build_zodiac_post(z, today_str)

    # ③ 띠 운세 12개 — 위와 동일한 이유로 Blogger 발행만 중단, fortune_feed 계산은 유지
    for c in CHINESE:
        build_chinese_post(c, today_str)

    # ⑥⑦ 별자리통합운세·띠통합운세 — 2026-10-21: 매일 발행 일시 중단
    #    (build_zodiac_combined_post / build_chinese_combined_post 는 fortune_feed에 영향이 없어
    #     호출 자체를 하지 않는다. 다시 켤 때는 아래 두 줄의 주석만 풀면 된다.)
    # posts.append(build_zodiac_combined_post(today_str))
    # posts.append(build_chinese_combined_post(today_str))

    # ⑧ 별과띠가만나는시간 — 옴니버스 스토리텔링 1개
    #    2026-10-21: 매일 → 매주 일요일로 변경 (한 주를 시작하기 전에 읽는 글, 반복 콘텐츠 비중 감소 목적)
    #    FORCE_OMNIBUS=true 로 다른 요일에도 수동 발행 가능
    omnibus_today = (kst_now.weekday() == 6) or \
        os.environ.get("FORCE_OMNIBUS", "false").lower() == "true"
    if omnibus_today:
        posts.append(build_omnibus_weekly_post(today_str))
        print("🌙 별과띠가만나는시간 주간판 포함 (일요일)")
    else:
        print("🌙 별과띠가만나는시간 스킵 (일요일 아님)")

    # 매월 마지막주 월요일 계산 (다음 달 띠별월간 미리 발행)
    import calendar as _cal
    from datetime import date as _date2
    _last_day   = _cal.monthrange(kst_now.year, kst_now.month)[1]
    _last_monday = max(
        d for d in range(1, _last_day + 1)
        if _date2(kst_now.year, kst_now.month, d).weekday() == 0
    )
    # 2026-11-02: 띠별월간은 '마지막 월요일 전날(일요일)'에 발행 (다음 주가 오기 전에 다음달 운세)
    is_last_monday = (kst_now.day == _last_monday - 1)

    # ④ 별자리 주간운세 — 매주 토요일 (다음 주 월~일 기준으로 미리 발행. force_weekly는 위에서 단독 처리됨)
    weekly_today = (kst_now.weekday() == 5)
    if weekly_today:
        posts.extend(build_zodiac_weekly_post(today_str, combine=True))
        print(f"📅 별자리 주간운세 통합 1개 포함 (토요일 — 다음 주 기준)")
    else:
        print("📅 주간운세 스킵 (토요일 아님)")

    # ⑤ 띠별 월간운세
    # - 매월 마지막 월요일 전날(일요일): 다음달 운세 미리 발행 (월 1회만)
    # - FORCE_MONTHLY=true: 강제 발행
    if is_last_monday or force_monthly:
        posts.extend(build_chinese_monthly_post(today_str, combine=True))
        label = "마지막 월요일 전날(일요일) 다음달 발행" if is_last_monday else "강제 포함"
        print(f"📅 띠별 월간운세 통합 1개 포함 ({label})")
    else:
        print("📅 월간운세 스킵")

    total = len(posts)
    quote   = "오늘의명언 1 + " if quote_today else ""
    weekly  = "별자리주간 1(12별자리 통합) + " if weekly_today else ""
    monthly = "띠별월간 1(12띠 통합) + "   if (is_last_monday or force_monthly) else ""
    print(f"\n🌟 {today_str} 운세 포스팅 시작 — 총 {total}개\n")
    omni    = "별과띠가만나는시간 1 + " if omnibus_today else ""
    if total == 0:
        print("구성: 오늘은 발행할 글이 없는 날입니다 (샵콜용 fortune_feed.json만 갱신) = 0개\n")
    else:
        print(f"구성: {quote}{omni}{weekly}{monthly}".rstrip(" + ") + f" = {total}개\n")
    print("ℹ️  별자리운세·띠운세 개별 12개씩은 2026-10-04부터 Blogger 발행 중단(샵콜 전용 운영) — "
          "fortune_feed.json용 계산만 수행하고 블로그에는 올리지 않음\n")

    success = 0
    for i, (title, content, labels, description) in enumerate(posts, 1):
        if post_blogger(title, content, labels, description, i, total):
            success += 1

    _save_fortune_feed()
    print(f"\n✅ 완료: {success}/{total}개 게시 성공")

    # 한글 제목 PATCH가 끝내 실패해 숫자 슬러그가 화면 제목으로 남은 포스트가 있으면,
    # 전체 발행이 끝난 뒤 한 번 더(쿼터/일시 장애가 풀렸을 수 있으니) 넉넉하게 재시도한다.
    if _FAILED_TITLE_PATCHES and BLOG_ID and ACCESS_TOKEN:
        print(f"\n🔧 제목 복구 재시도 — {len(_FAILED_TITLE_PATCHES)}건")
        url = f"https://www.googleapis.com/blogger/v3/blogs/{BLOG_ID}/posts/"
        still_broken = []
        for post_id, real_title, idx in _FAILED_TITLE_PATCHES:
            fixed = False
            for attempt in range(1, 4):
                try:
                    resp = requests.patch(f"{url}{post_id}",
                        headers={"Authorization": f"Bearer {ACCESS_TOKEN}", "Content-Type": "application/json"},
                        json={"title": real_title}
                    )
                    if resp.status_code == 200:
                        print(f"   ✅ [{idx:02d}] 제목 복구 성공 — {real_title[:45]}")
                        fixed = True
                        break
                    time.sleep(30)
                except Exception:
                    time.sleep(30)
            if not fixed:
                still_broken.append((post_id, real_title))
        if still_broken:
            print(f"\n⚠️ 끝내 복구 못 한 제목 {len(still_broken)}건 — Blogger에서 직접 수정 필요:")
            for post_id, real_title in still_broken:
                print(f"   post_id={post_id}  →  {real_title}")

if __name__ == "__main__":
    main()
