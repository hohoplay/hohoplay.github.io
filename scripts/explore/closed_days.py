# -*- coding: utf-8 -*-
"""장소 hours 글자에서 '매주 쉬는 요일'을 뽑는다. 확신할 때만 요일을 돌려주고, 애매하면 None(= 열린 것으로 본다)."""
import re
D='월화수목금토일'
_TOK=r'(?:[월화수목금토일]요일|(?<![가-힣0-9])[월화수목금토일](?![가-힣]))'
_SEP=r'\s*(?:[·ㆍ,/、]|와|과|및|,\s*)\s*'
_RNG=r'\s*[~\-–∼]\s*'
_SET=rf'{_TOK}(?:{_SEP}{_TOK})*'
_SETR=rf'(?:{_TOK}{_RNG}{_TOK}|{_SET})'
_KW=r'(?:정기\s*)?(?:휴관|휴무|휴장)'
PAT=[re.compile(rf'(?:매주\s*)?(?P<d>{_SETR})\s*(?:은|는)?\s*(?:마다\s*)?{_KW}'),
     re.compile(rf'(?:휴관일|휴무일|정기\s*휴무일?|정기\s*휴관일?|휴관|휴무)\s*[:：]?\s*(?:매주\s*)?(?P<d>{_SETR})(?![가-힣]{{0,0}}[0-9]{{1,2}}:)')]
PARTIAL=re.compile(r'(첫째|둘째|셋째|넷째|다섯째|마지막|격주|\d\s*째|매월|[0-9]\s*·\s*[0-9]\s*(?:번째|째)|월\s*\d\s*회|\d\s*주)')
def _days(s):
    out=set()
    m=re.fullmatch(rf'({_TOK}){_RNG}({_TOK})',s.strip())
    if m:
        a=D.index(m.group(1)[0]); b=D.index(m.group(2)[0])
        i=a
        while True:
            out.add(i)
            if i==b: break
            i=(i+1)%7
        return out
    for t in re.findall(_TOK,s): out.add(D.index(t[0]))
    return out
_WEEKLY=re.compile(rf'매주\s*(?P<d>{_SETR})')
_OPEN=re.compile(rf'(?<![가-힣0-9])(?P<d>{_TOK}{_RNG}{_TOK}|{_SET})\s*(?:\d{{1,2}}\s*[:시]|\d{{1,2}}\s*-\s*\d)')
_TOKY=r'(?:[월화수목금토일](?:요일)?)'
_SETY=rf'{_TOKY}(?:{_SEP}{_TOKY})*'
_GEN=re.compile(rf'(?<![가-힣0-9])(?P<d>{_SETY})(?P<mid>[^.;]{{0,60}}?)(?:정기\s*)?(?:휴관|휴무|휴장|쉽니다|쉬어요)')
_ALLOW=re.compile(r'\d{1,2}\s*월\s*\d{1,2}\s*일|\d{1,2}\s*월\s*\d{1,2}\s*일|설날|설|추석|신정|명절|연휴|당일|전날|다음\s*날|다음\s*평일|그\s*다음\s*날|그다음\s*평일|공휴일|법정공휴일|근로자의\s*날|노동절|및|이|은|는|도|과|와|에|만|정기|매주|·|,|/|\s|입니다|이며|하고|그리고')
SEASON=re.compile(r'(방학|동절기|하절기|임시|시즌|계절|하계|동계)')
OVERRIDE={'수원광교박물관':{0},'챔프스포츠어드벤처파크':{1}}   # 글이 '매주 월요일 / 그 밖에 …'처럼 키워드 없이 쓰인 곳 (월=0)
def parse(hours,title=''):
    if title in OVERRIDE: return set(OVERRIDE[title]),'ok'
    """returns (set(weekday idx Mon=0..Sun=6), flag) flag: 'ok' | 'partial' | 'none' """
    t=re.sub(r'\s+',' ',hours or '')
    found=set(); partial=False
    for pat in PAT:
        for m in pat.finditer(t):
            pre=t[max(0,m.start()-8):m.start()]
            ctx=t[max(0,m.start()-8):m.end()+6]
            if PARTIAL.search(pre) or PARTIAL.search(m.group(0)): partial=True; continue
            found|=_days(m.group('d'))
    # 매주 월요일·1월1일·설날 휴관 / 매주 월요일(월요일이 공휴일이면 다음날) 휴관 처럼 키워드가 조금 뒤에 오는 문장
    for m in _WEEKLY.finditer(t):
        pre=t[max(0,m.start()-8):m.start()]
        if PARTIAL.search(pre): partial=True; continue
        tail=re.split(r'\.\s|\.$|\s/\s|\s-\s',t[m.end():m.end()+70])[0]
        if re.search(r'휴관|휴무|휴장',tail): found|=_days(m.group('d'))
    pos=0
    while True:
        m=_GEN.search(t,pos)
        if not m: break
        pos=m.start()+1          # 겹쳐 있어도 다음 요일 글자부터 다시 본다
        d=m.group('d')
        if '요일' not in d: continue
        mid=re.sub(r'\([^)]*\)','',m.group('mid'))
        if _ALLOW.sub('',mid).strip(' ,:.'): continue
        pre=t[max(0,m.start()-14):m.start()]
        if PARTIAL.search(pre) or SEASON.search(pre): partial=True; continue
        found|=_days(d)
    # 열린 요일이 정확히 6일(예: 화~일 09:00~18:00)이면 나머지 하루가 쉬는 날
    if not found:
        op=set()
        for m in _OPEN.finditer(t): op|=_days(m.group('d'))
        if len(op)==6: found|=set(range(7))-op
    if found and len(found)>=7: return set(),'partial'   # 전 요일 휴무는 오탐으로 본다
    if found: return found,'ok'
    return set(),('partial' if partial else 'none')
