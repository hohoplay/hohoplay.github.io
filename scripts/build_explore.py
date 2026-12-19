#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_explore.py — festival/index.html (아이랑 갈만한 곳·축제 : 코스 추천 + 전체목록 통합 페이지) 생성

[ADD] 2026-11-27
데이터(data/kids_places.json, data/festivals.json)와 코스 글(blog/kids-course/*.html)에서
  · 코스 추천 카드(전국 시·도별, 같은 구·군 장소 묶음)
  · 전체목록(아이랑 장소 + 진행 중·예정 축제) 첫 화면 24개 + 전체 JSON
을 읽어 festival/index.html 한 파일로 만든다. 손으로 고치지 말고 이 스크립트로 다시 만들 것.

  사용법:   python3 scripts/build_explore.py            (저장소 루트에서)
            python3 scripts/build_explore.py --root /path/to/repo

  내부 구성: scripts/explore/gen_all.py(코스 보기) → gen_list.py(전체목록 보기) → gen_merge.py(두 보기 합치기)
             → 이 파일의 post()가 실제 서비스용으로 다듬음(머리말·메뉴·푸터·날씨·내 위치·일정표 연결).
  이 스크립트는 다른 자동화(fetch_data.py, check_site_counts.py 등)가 쓰는 파일을 건드리지 않는다.
"""
import argparse, datetime, os, re, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ASSET = os.path.join(HERE, 'explore')
OUT_REL = 'festival/index.html'      # 2026-11-27: 이 통합 페이지가 /festival/ 의 새 첫 화면
MAP_REL = 'festival/map.html'        # 기존 지도 페이지(메뉴·푸터 블록을 여기서 읽는다)
DOMAIN = 'https://hohoplaylab.com'


def run_generators(root, work):
    os.chdir(root)
    for g in ('gen_all.py', 'gen_list.py', 'gen_merge.py'):
        ns = {'ROOT': root, 'ASSET': ASSET, 'WORK': work, '__name__': '__main__'}
        src = open(os.path.join(ASSET, g), encoding='utf-8').read()
        exec(compile(src, g, 'exec'), ns)
    return open(os.path.join(work, 'hohoplay_merged_sample.html'), encoding='utf-8').read()


def between(s, a, b, incl=True):
    i = s.index(a); j = s.index(b, i) + (len(b) if incl else 0)
    return s[i:j]


def sub1(s, old, new, must=True):
    if old not in s:
        if must:
            raise SystemExit('패턴을 찾지 못했어요: ' + old[:80])
        return s
    return s.replace(old, new)


# ───────────────────────── 서비스용 JS (날씨·위치·날짜·일정표·탭 연동) ─────────────────────────
PROD_JS = r'''
(function(){
var API='https://festival-api-proxy.vercel.app/api/weather',TH=60,COLD_NOTE=0,COLD_INDOOR=-3,cache={},seq=0,auto=false;
var C={seoul:[37.56,126.98],busan:[35.18,129.07],daegu:[35.87,128.6],incheon:[37.46,126.7],daejeon:[36.35,127.38],sejong:[36.48,127.29],gyeonggi:[37.4,127.2],gangwon:[37.75,128.3],chungbuk:[36.63,127.49],gyeongbuk:[36.4,128.7],gyeongnam:[35.3,128.3],chungnam:[36.5,126.8],jeonbuk:[35.8,127.1],jeonnam:[34.9,126.9],gwangju:[35.16,126.85],ulsan:[35.54,129.31],jeju:[33.4,126.55]};
var L={seoul:'서울',busan:'부산',daegu:'대구',incheon:'인천',daejeon:'대전',sejong:'세종',gyeonggi:'경기',gangwon:'강원',chungbuk:'충북',gyeongbuk:'경북',gyeongnam:'경남',chungnam:'충남',jeonbuk:'전북',jeonnam:'전남',gwangju:'광주',ulsan:'울산',jeju:'제주'};
function pad(n){return ('0'+n).slice(-2)}
function kst(){return new Date(Date.now()+9*3600000)}
function ymd(d){return ''+d.getUTCFullYear()+pad(d.getUTCMonth()+1)+pad(d.getUTCDate())}
function selDate(){var s=window.__dsel;if(s)return s.replace(/-/g,'');return ymd(kst())}
function num(v){return v==null||v===''||!isFinite(v)?null:+v}
function minT(rows,from){var c=null;rows.forEach(function(f){var t=String(f.time),v=num(f.tmp!=null?f.tmp:(f.temp!=null?f.temp:f.t));if(v==null||t<from||t>'2100')return;if(!c||v<c.v)c={v:v,h:+t.slice(0,2)}});return c}
function rainFor(data,ds){if(!data)return null;var today=ymd(kst())===ds;
if(Array.isArray(data.forecast)&&data.forecast.length){var nh=pad(kst().getUTCHours())+'00',from=today&&nh>'0900'?nh:'0900',fc=today&&nh>'0600'?nh:'0600';
var day=data.forecast.filter(function(f){return f&&f.date===ds});
var rows=day.filter(function(f){return String(f.time)>=from&&String(f.time)<='2100'&&isFinite(f.pop)});
var o={rain:false,pop:NaN,kind:'',cold:minT(day,fc),coldIn:minT(day,from)};
if(rows.length){var m=0,s={};rows.forEach(function(f){if(f.pop>m)m=f.pop});o.rain=m>=TH;o.pop=m;
rows.forEach(function(f){var y=num(f.pty!=null?f.pty:f.PTY);if(f.pop>=TH&&y>0)s[y===4?1:y]=1});
o.kind=s[3]&&!s[1]&&!s[2]?'눈':(s[1]&&!s[2]&&!s[3]?'비':'비·눈');}
return (rows.length||o.cold)?o:null;}
if(today&&typeof data.willRain==='boolean')return {rain:data.willRain,pop:data.maxPop,kind:'비·눈',cold:null,coldIn:null};return null;}
function pt(){if(window.__npos)return {la:window.__npos[0],ln:window.__npos[1],lab:'내 위치'};
var b=document.querySelector('#vc .rg.on[data-k]'),k=b&&b.getAttribute('data-k');if(k&&C[k])return {la:C[k][0],ln:C[k][1],lab:L[k]};return {la:C.seoul[0],ln:C.seoul[1],lab:'서울'};}
function get(p){var key=p.la.toFixed(2)+','+p.ln.toFixed(2),h=cache[key];if(h&&Date.now()-h.at<600000)return Promise.resolve(h.d);
var ct=window.AbortController?new AbortController():null,tm=ct?setTimeout(function(){ct.abort()},4000):null;
return fetch(API+'?lat='+p.la+'&lng='+p.ln,ct?{signal:ct.signal}:undefined).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(d){if(tm)clearTimeout(tm);if(d&&!d.error)cache[key]={at:Date.now(),d:d};return d});}
function apply(on,txt,cls){var r=document.getElementById('rain'),w=document.getElementById('wxn');if(!r||!w)return;
w.className='wxn'+(cls?' '+cls:'');
if(on){w.innerHTML=txt;w.style.display='';}else{w.style.display='none';}
if(r.checked!==on){r.checked=on;r.dispatchEvent(new Event('change'));}if(on)w.style.display='';}
function note(txt){apply(false);var w=document.getElementById('wxn');if(!w)return;w.className='wxn cold';w.innerHTML=txt;w.style.display='';}
function dayLab(ds){var k=kst();if(ds===ymd(k))return '오늘';if(ds===ymd(new Date(k.getTime()+86400000)))return '내일';return (+ds.slice(4,6))+'월 '+(+ds.slice(6,8))+'일';}
function cph(c){return (c.h<12?'아침':c.h<18?'낮':'저녁')+' '+Math.round(c.v)+'도까지 떨어져요';}
function check(){if(window.__view!=='c')return;var p=pt(),ds=selDate(),my=++seq;
get(p).then(function(d){if(my!==seq)return;var i=rainFor(d,ds),t=dayLab(ds);
if(i&&i.rain){var ic=i.kind==='눈'?'❄️':'☔',h=ic+' <b>'+p.lab+' 기준 '+t+' '+i.kind+' 예보'+(isFinite(i.pop)?' (강수확률 '+i.pop+'%)':'')+'</b>';
if(i.cold&&i.cold.v<=COLD_NOTE)h+=' · 🧣 <b>'+cph(i.cold)+'</b>';
apply(true,h+' — <b>실내 코스를 먼저</b> 보여드려요. 야외 장소가 적은 코스가 위로 올라오고, 야외 장소엔 ☔ 표시를 붙여요.');auto=true;}
else if(i&&i.coldIn&&i.coldIn.v<=COLD_INDOOR){apply(true,'🧣 <b>'+p.lab+' 기준 '+t+' '+cph(i.cold)+'</b> — <b>실내 코스를 먼저</b> 보여드려요. 야외 장소가 적은 코스가 위로 올라오고, 야외 장소엔 ☔ 표시를 붙여요.','cold');auto=true;}
else if(i&&i.cold&&i.cold.v<=COLD_NOTE){note('🧣 <b>'+p.lab+' 기준 '+t+' '+cph(i.cold)+'</b> — 따뜻하게 입고 나가세요. 실내 코스도 함께 살펴보세요.');auto=false;}
else{apply(false);auto=false;}}).catch(function(){});}
var tm2=null;function later(){clearTimeout(tm2);tm2=setTimeout(check,500)}
document.addEventListener('click',later,true);document.addEventListener('change',later,true);
setTimeout(check,300);window.__wx=check;
})();

/* 일정표 만들기: 코스 카드 / 전체목록 장소 */
(function(){
function pad(n){return ('0'+n).slice(-2)}function fmt(m){return pad(Math.floor(m/60)%24)+':'+pad(m%60)}
function modal(cb){if(window.HohoPlanModal){cb(window.HohoPlanModal);return;}var s=document.createElement('script');s.src='/festival/plan-modal.js?v=20261204a';
s.onload=function(){if(window.HohoPlanModal)cb(window.HohoPlanModal)};s.onerror=function(){alert('일정표를 불러오지 못했어요. 잠시 후 다시 시도해 주세요.')};document.head.appendChild(s);}
/* 공유 링크(?plan=…)로 들어오면 받은 일정표를 바로 연다 (검색에 따로 잡히지 않게 noindex) */
(function(){var m=/[?&]plan=([A-Za-z0-9_.-]+)/.exec(location.search);if(!m)return;
var mt=document.createElement('meta');mt.name='robots';mt.content='noindex';document.head.appendChild(mt);
var done=false;function go(){if(done)return;done=true;try{modal(function(M){M.openShared(m[1])})}catch(e){done=false}}
/* 광고·날씨 등이 느린 폰에서는 load 이벤트가 한참 늦으므로, 화면 구조가 만들어지면(DOMContentLoaded) 바로 연다 */
function start(){setTimeout(go,400)}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
window.addEventListener('load',start);})();
function course(card){var lis=[].slice.call(card.querySelectorAll('ol > li:not(.mv)')),mv=[].slice.call(card.querySelectorAll('ol > li.mv')),st=[];
try{st=JSON.parse(card.getAttribute('data-stops')||'[]')}catch(e){}
var t=600,rows=[{time:'09:30',title:'집 출발',memo:'',k:'x'}];
lis.forEach(function(l,i){var a=l.querySelector('a'),m=a&&/(kids-[A-Za-z0-9_-]+)/.exec(a.getAttribute('href')||''),memo=[];
if(i>0){var d=/약 ([\d.]+)km/.exec(mv[i-1]?mv[i-1].textContent:'');var km=d?+d[1]:3;memo.push('앞 장소에서 약 '+km+'km');t+=Math.max(15,Math.round(km*4));}
var mm=l.querySelector('.m');if(mm)memo.push(mm.textContent.trim());memo.push('머무는 시간 약 80분(예상)');
rows.push({time:fmt(t),title:'📍 '+(l.querySelector('.t')?l.querySelector('.t').textContent:''),memo:memo.join(' · '),k:'n',pid:m?m[1]:'',lat:st[i]?st[i][0]:0,lng:st[i]?st[i][1]:0});t+=80;});
rows.push({time:fmt(t+20),title:'귀가',memo:'',k:'out'});
var ds=window.__dsel||'';return {title:(card.querySelector('h3')?card.querySelector('h3').textContent:'추천 코스'),dateStr:ds,rows:rows};}
/* 일정표 위에서 "상세보기"를 누르면 상세 팝업이 일정표 아래에 깔려 안 보였다 → 그때만 팝업을 일정표 위로 올린다 */
document.addEventListener('click',function(e){var t=e.target;if(!t||!t.closest)return;var s=document.getElementById('hpSheetRoot');
if(t.closest('#hpPlanRoot a.cp-detail')){if(s){s.style.zIndex='2147483700';s.setAttribute('data-over','1');}}
else if(s&&t.closest('#hpSheetRoot .hp-plan')){s.style.zIndex='';s.removeAttribute('data-over');}});
window.__plan={place:function(id){modal(function(M){M.openPlace(id)})},spec:function(sp){modal(function(M){M.openCourse(sp)})}};
document.addEventListener('click',function(e){var b=e.target.closest('.plan[data-course]');
if(b){var c=b.closest('.card');if(!c)return;e.preventDefault();var sp=course(c);modal(function(M){M.openCourse(sp)});return;}
var p=e.target.closest('[data-plan]');if(p){e.preventDefault();var id=p.getAttribute('data-plan');modal(function(M){M.openPlace(id)});return;}
var fp=e.target.closest('[data-fplan]');if(fp){e.preventDefault();var fid=fp.getAttribute('data-fplan'),fds=window.__dsel||'';modal(function(M){M.openFestival(fid,fds)});}});
})();

/* 지도 열기: 탭·버튼·옛 지도 링크 */
(function(){
function K(){return window.KMAP}
document.addEventListener('click',function(e){
var o=e.target.closest('.openmap');if(o){e.preventDefault();if(K()){if(matchMedia('(min-width:1024px)').matches)window.scrollTo({top:0,behavior:'smooth'});else K().open();}return;}
var bk=e.target.closest('#mback');if(bk){e.preventDefault();if(K())K().close();return;}
var g=e.target.closest('a.go2');if(g&&K()){var cc=g.closest('.card');if(cc){e.preventDefault();K().openCourse(cc.getAttribute('data-id'));return;}var m=/[?&]region=([a-z]+)/.exec(g.getAttribute('href')||'');if(m){e.preventDefault();var k=m[1];K().open(function(){K().region(k)});}return;}
var a2=e.target.closest('.li a.a2');if(a2){var m2=/[?&]id=([^&]+)/.exec(a2.getAttribute('href')||'');if(m2&&K()){e.preventDefault();K().openAt(decodeURIComponent(m2[1]));}}});
var q=new URLSearchParams(location.search),id=q.get('id'),la=+q.get('lat'),ln=+q.get('lng'),rg=q.get('region');
window.addEventListener('load',function(){setTimeout(function(){
if(rg){var b=document.querySelector('#vc .rg[data-k="'+rg+'"]');if(b)b.click();}
if(!K())return;
if(id||(la&&ln))K().openAt(id||'',la,ln);},500);});
})();
'''

MAPMODE_CSS = '''<style>
#mback{display:none}
.maphint{display:none}
@media(max-width:1023px){
 body.mapmode{overflow:hidden}
 body.mapmode #pcmap{display:block;position:fixed;left:0;right:0;top:80px;bottom:0;height:auto;z-index:48;border:0}
 body.mapmode #mback{display:none!important}
 body.mapmode .mtop{width:calc(100% - 24px);left:50%}
 body.mapmode .mtop{top:8px}body.mapmode #pcsel{width:auto;min-width:132px;max-width:60%;display:block;padding:7px 10px;font-size:13px;border-width:1.5px;border-radius:10px}body.mapmode .tkw{margin-top:4px;height:26px}body.mapmode .tkw span{line-height:26px;font-size:11.5px}
 .seg a.mapt{flex:1.1;border:1.5px solid var(--pri);color:var(--pri);background:var(--card)}
 .maphint{display:block;margin:-6px 2px 12px;font-size:12px;color:var(--sub)}
 .rm{bottom:84px}
 #mcard{position:absolute;left:10px;right:10px;bottom:14px;z-index:7;background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:16px;padding:14px 14px 12px;box-shadow:0 6px 24px rgba(0,0,0,.25)}
 #mcard b{display:block;font-size:15px;padding-right:28px}#mcard span{display:block;margin:2px 0 10px;font-size:12px;color:var(--sub)}
 #mcard .x{position:absolute;right:8px;top:6px;border:0;background:none;color:var(--sub);font-size:16px;padding:6px}
 #mcard .bt{display:flex;gap:8px}#mcard .bt a,#mcard .bt button{flex:1;text-align:center;border:1px solid var(--pri);color:var(--pri);background:var(--card);border-radius:10px;padding:10px 6px;font:800 13px/1.2 inherit;font-family:inherit;text-decoration:none}
 #mcard .bt .p{background:var(--pri);color:#fff}
}
</style>'''

# 탭(코스 추천/전체목록) 사이에서 지역·검색·실내 선택을 같이 가져간다
SYNC_JS = r'''
(function(){
var vc=document.getElementById('vc'),vl=document.getElementById('vl');
window.__syncViews=function(from,to){var y=window.pageYOffset;
var f=from.querySelector('.rg.on[data-k]'),k=f&&!f.hasAttribute('data-all')?f.getAttribute('data-k'):'';
var t=to.querySelector('.rg.on[data-k]'),tk=t&&!t.hasAttribute('data-all')?t.getAttribute('data-k'):'';
if(k!==tk){var b=k?to.querySelector('.rg[data-k="'+k+'"]'):to.querySelector('.sh-all');if(b)b.click();}
var q1=from.querySelector('#q'),q2=to.querySelector('#q');if(q1&&q2&&q1.value!==q2.value){q2.value=q1.value;q2.dispatchEvent(new Event('input'));}
var i1=from.querySelector('#indoor'),i2=to.querySelector('#indoor');if(i1&&i2&&i1.checked!==i2.checked){i2.checked=i1.checked;i2.dispatchEvent(new Event('change'));}
window.scrollTo(0,y);};
})();
'''


def head(root, title, desc, canon):
    idx = open(os.path.join(root, MAP_REL), encoding='utf-8').read()
    hn_css = between(idx, '<!-- HN_CSS_START -->', '<!-- HN_CSS_END -->')
    return f'''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canon}">
<meta property="og:type" content="website">
<meta property="og:title" content="아이랑 나들이 지도 2.0 · 코스 추천">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{DOMAIN}/data/festival-og-banner.png">
<meta name="twitter:image" content="{DOMAIN}/data/festival-og-banner.png">
<meta name="twitter:card" content="summary_large_image">
<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-7990191075290055" crossorigin="anonymous"></script>
<link rel="icon" href="/favicon.svg">
{hn_css}
'''


def footer_block(root):
    idx = open(os.path.join(root, MAP_REL), encoding='utf-8').read()
    a = idx.index('<div id="footer-placeholder">')
    b = idx.index('</script>', a) + len('</script>')
    return idx[a:b]


def nav_block(root):
    idx = open(os.path.join(root, MAP_REL), encoding='utf-8').read()
    return between(idx, '<!-- HN_START -->', '<!-- HN_END -->')


def stats(root):
    import json
    P = [x for x in json.load(open(os.path.join(root, 'data/kids_places.json'), encoding='utf-8')) if not x.get('hidden')]
    n = len(P)
    indoor = sum(1 for x in P if x.get('placeType') in ('실내', '실내외'))
    free = sum(1 for x in P if x.get('costTag') == '완전무료')
    return n, indoor, free


def post(s, root, work):
    kst = datetime.datetime.utcnow() + datetime.timedelta(hours=9)
    today_txt = f'{kst.year}.{kst.month:02d}.{kst.day:02d}'
    # [FIX] 2026-12-14: 데이터 안내의 기준 시각도 맨 위 "축제 정보 … 기준"과 같은 값(축제 정보를 가져온 시각)으로 맞춘다. 못 읽으면 오늘 날짜.
    try:
        _fm = re.search(r'DATA_UPDATED_START -->데이터 기준일: ([0-9.]+ [0-9:]+)', open(os.path.join(root, MAP_REL), encoding='utf-8').read())
    except Exception:
        _fm = None
    fest_txt = _fm.group(1) if _fm else today_txt
    n, indoor, free = stats(root)
    ncourse = len(re.findall(r'<article class="card"[^>]*data-rf="1"', s)) or len(re.findall(r'<article class="card"', s))   # [FIX] 2026-12-14: 요일별 카드가 함께 들어 있어 기준 요일에 보이는 카드만 센다
    nfest = len(re.findall(r'"t":"f"', s))

    # 1) 머리말 교체 ----------------------------------------------------------------------------
    title = '아이랑 나들이 지도 2.0 · 코스 추천 | HOHO PLAY'
    # [CHANGE] 2026-11-30: 네이버 서치어드바이저 권고(설명 80자 이내)에 맞춰 줄였다(숫자가 세 자리여도 70자 안팎).
    desc = (f'전국 아이랑 갈만한 곳 {n}곳과 지금 열리는 축제를 지역·날짜·실내외·요금으로 골라 보세요. '
            f'하루 코스 {ncourse}개도 있어요.')
    i = s.index('<style>')
    css = s[i:s.index('</head>')]
    s = head(root, title, desc, f'{DOMAIN}/festival/') + css + '</head>' + s[s.index('</head>') + 7:]

    # 2) 시안 표시 제거 -------------------------------------------------------------------------
    s = re.sub(r'<span class="badge">.*?</span>\s*', '', s, count=1)
    s = re.sub(r'<div class="tip2">.*?</div>', '', s)
    s = s.replace('<a href="#about-map"', '<a href="#data-notice"')
    s = s.replace('이용 안내 ↓', '데이터 안내 ↓')
    # [ADD] 2026-12-19: 맨 위 소개 줄의 "데이터 안내 ↓" 옆에 코스 추천 안내 페이지 링크(설명문은 넣지 않고 링크만)
    s = s.replace('데이터 안내 ↓</a>', '데이터 안내 ↓</a> <a href="/festival/course-guide.html" style="color:var(--pri);font-weight:700;white-space:nowrap">코스 추천 안내 →</a>', 1)

    # 3) 날씨 줄: 시안용 스위치 → 실제 날씨(자동) ------------------------------------------------
    s = re.sub(r'<div class="wx">.*?</p></div>',
               '<div class="wx"><input type="checkbox" id="rain" hidden><p class="wxn" id="wxn" role="status" style="display:none"></p></div>',
               s, count=1, flags=re.S)

    # 4) 내 위치: 서울시청 대체값 없이 실제 위치만 ----------------------------------------------------
    fb_old = "var fb=function(){nearOn([37.5665,126.9780],true)};"
    fb_new = ("var fb=function(){var nl=document.getElementById('nlocn');nl.style.display='';"
              "nl.textContent='📍 위치를 가져오지 못했어요. 브라우저의 위치 권한을 허용한 뒤 다시 눌러 주세요.';};")
    assert s.count(fb_old) == 2, s.count(fb_old)
    s = s.replace(fb_old, fb_new)
    s = s.replace("function nearOn(p,fake){pos=p;near=true;", "function nearOn(p,fake){pos=p;window.__npos=p;near=true;")
    s = s.replace("function nearOff(){near=false;pos=null;", "function nearOff(){near=false;pos=null;window.__npos=null;")
    s = s.replace("window.__npos=p;", "window.__npos=p;window.KMAP&&KMAP.me&&KMAP.me(p);")
    s = s.replace("window.__npos=null;", "window.__npos=null;window.KMAP&&KMAP.me&&KMAP.me(null);")
    # 위치 허용 창에서 승인하는 시간까지 기다리도록 제한 시간을 늘린다
    s = s.replace("if(!done){done=true;fb()}},4000)", "if(!done){done=true;fb()}},16000)").replace("{timeout:3500}", "{timeout:15000}")
    s = s.replace("nl.textContent=fake?'📍 시안에서는 위치를 못 가져와 서울시청 기준으로 보여드려요. 실제로는 내 위치 기준이에요.':",
                  "nl.textContent=fake?'':")

    # 5) 날짜 선택 → 전역(__dsel, yyyy-mm-dd) -----------------------------------------------------
    s = s.replace("function pick(k,auto){btns.forEach(",
                  "function pick(k,auto){window.__dsel=iso(k==='tom'?add(1):k==='wk'?sat:now);btns.forEach(")
    s = s.replace("cur=d;btns.forEach(function(b){b.classList.remove('on')});",
                  "cur=d;window.__dsel=iso(d);btns.forEach(function(b){b.classList.remove('on')});")

    # 6) 지도 탭 → 기존 지도 페이지 -----------------------------------------------------------------
    s = s.replace("else alert('시안: 모바일에서는 기존 지도 화면(/festival/)으로 이동해요.');",
                  "else if(window.KMAP)KMAP.open();")
    s = s.replace('<a href="#">지도</a>', '<a href="#map" class="mapt">🗺️ 지도</a>')
    s = s.replace('class="mapt">🗺️ 지도</a></nav>', 'class="mapt">🗺️ 지도</a></nav><p class="maphint">지도를 누르면 지도 페이지로 보여줘요</p>')

    # 6b) 숫자 설명: 코스 화면 '186' = 코스 수, 전체목록 화면 숫자 = 장소 수 (메인의 "장소 676곳"과 헷갈리지 않게)
    _rg = '<p class="rgt">지역<small class="rgh">옆으로 밀어서 더 보기 →</small></p>'
    if s.count(_rg) == 2:
        _i = s.index(_rg) + len(_rg)
        s = s[:_i] + (f'<p class="cnote">숫자는 <b>코스 수</b>예요 · 전체 <b>{ncourse}개 코스</b>(장소 {n}곳) · 코스 1개 = 가까운 장소 3~4곳</p>') + s[_i:]
        _j = s.index(_rg, _i) + len(_rg)
        s = s[:_j] + (f'<p class="cnote">숫자는 <b>장소 수</b>예요 · 전체 <b>{n}곳</b></p>') + s[_j:]

    # 7) PC 지도: 메뉴(80px) 아래에 붙이기 + 카카오맵 어댑터 위임 ------------------------------------------
    s = s.replace('</head>', '<style>@media(min-width:1024px){#pcmap{top:80px;height:calc(100vh - 80px)}}'
                  '#pcmain{position:relative}#pcmap #pcsvg,#pcmap .zb{display:none!important}#pcmap{background:#eef2f7}.cnote{margin:-2px 0 10px;font-size:12px;line-height:1.5;color:var(--sub)}.cnote b{color:var(--ink,#1e293b)}</style></head>', 1)
    d1 = "var api={set:function(a){pts=a;if(visible())dots();},"
    assert d1 in s
    s = s.replace(d1, "var api={set:function(a){pts=a;if(window.KMAP&&KMAP.ready){KMAP.set(a);return}if(visible())dots();},")
    d2 = "focus:function(id,st,la,ln,el){if(!visible())return;"
    assert d2 in s
    s = s.replace(d2, "focus:function(id,st,la,ln,el){if(window.KMAP&&KMAP.ready){KMAP.focus(id,st,la,ln,el);return}if(!visible())return;")
    d3 = "hover:function(id){"
    assert d3 in s
    s = s.replace(d3, "hover:function(id){if(window.KMAP&&KMAP.ready){KMAP.hover(id);return}", 1)
    d4 = "api.region=function(k){if(!visible())return;"
    assert d4 in s
    s = s.replace(d4, "api.region=function(k){if(window.KMAP&&KMAP.ready){KMAP.region(k);return}if(!visible())return;")
    # KMAP이 늦게 준비돼도 지금 보이는 점을 다시 그리게
    s = s.replace("window.PCSYNC={c:function(){syncC()}",
                  "window.__kready=function(){if(window.PCSYNC&&PCSYNC[window.__view])PCSYNC[window.__view]()};window.PCSYNC={c:function(){syncC()}")

    # 8) 탭 이동 시 지역·검색·실내 선택 가져가기 -------------------------------------------------------
    s = s.replace("if(window.PCSYNC)window.PCSYNC[v]();}",
                  "if(window.__syncViews)window.__syncViews(v==='c'?vl:vc,v==='c'?vc:vl);if(window.PCSYNC)window.PCSYNC[v]();}")

    # 9) 푸터: 안내 박스를 새로 씀(festival/index.html 본문 복사 금지) --------------------------------------
    foot_a = s.index('<div class="wrap" id="pcfoot">')
    foot_b = s.index('<nav class="rm"')
    regcards = open(os.path.join(work, 'regcards.html'), encoding='utf-8').read()
    # [CHANGE] 2026-11-30: 지역 카드를 누르면 같은 페이지 필터(화면이 위로 올라감) 대신, 지역별 페이지(/blog/indoor-kids/지역.html)로 바로 이동한다.
    #   data-k 를 data-region 으로 바꿔 두면 페이지 안의 "카드 누르면 지역 필터" 스크립트가 반응하지 않고 링크가 그대로 열린다.
    regcards, _nrc = re.subn(r'<a class="rc" href="/festival/\?region=([a-z]+)" data-k="\1">', r'<a class="rc" href="/blog/indoor-kids/\1.html" data-region="\1">', regcards)
    assert _nrc >= 17, _nrc          # 카드 17개(시·도)가 모두 바뀌었는지 확인
    regcards = regcards.replace('지역을 누르면 그 지역 코스·장소로 이동해요.', '지역을 누르면 그 지역 장소 모음 페이지로 이동해요.')
    css_note = ('<style>#data-notice{margin:16px 0;padding:14px 16px;border:1px solid var(--line);border-radius:14px;background:var(--card);font-size:13px;line-height:1.75;color:var(--sub)}'
                '#data-notice h2{margin:0 0 6px;font-size:15px;color:var(--ink)}#data-notice p{margin:0 0 6px}#data-notice a{color:var(--pri);font-weight:700}'
                '.xl{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:12px 0 4px}.xl a{display:block;padding:10px 12px;border:1px solid var(--line);border-radius:12px;background:var(--card);color:var(--ink);text-decoration:none;font-size:13px;font-weight:800}'
                # [ADD] 2026-11-30: 지역 카드·함께 보면 좋은 페이지에 마우스를 올리면 테두리 선과 제목 밑줄이 나오게(웹게임 카드와 같은 효과). 
                '.rc,.xl a{transition:border-color .15s}.rc:hover,.xl a:hover{border-color:var(--pri,#4f46e5)}.rc:hover b,.xl a:hover{color:var(--pri,#4f46e5)}.rc:hover b{text-decoration:underline;text-underline-offset:3px}</style>')
    notice = f'''<div id="data-notice" role="note"><h2>📌 이 페이지의 데이터 안내</h2>
<p>축제 정보는 하루 최대 3회 자동으로 확인해 바뀐 내용이 있을 때 업데이트돼요. 축제 정보 기준 시각은 <b>{fest_txt}</b>(KST)이고, 축제는 한국관광공사 TourAPI·공공데이터포털 정보예요.</p>
<p>아이랑 갈만한 곳 <b>{n}곳</b>은 호호플레이가 고르고 공개된 안내로 확인해 정리했어요. 그중 실내·실내외 장소가 <b>{indoor}곳</b>, 입장료가 없는 곳이 <b>{free}곳</b>이에요. 코스 추천 {ncourse}개는 같은 구·군에 모여 있는 장소를 묶은 거라, 쉬는 날이나 운영시간은 방문 전에 꼭 확인해 주세요.</p>
<p>사진은 직접 퍼오지 않고 한국관광공사 공공데이터(TourAPI)에 등록된 사진만 불러와요. 사진이 없는 곳은 "사진 준비 중"으로 보이고, 자료에 사진이 올라오면 하루 3번 자동 갱신 때 채워져요. 자료에 사진이 없는 곳은 계속 준비 중일 수 있어요.</p>
<p>지도에 그려지는 코스 선은 OpenStreetMap 데이터(<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors</a>)를 바탕으로 OSRM 길찾기가 계산한 자동차 도로 경로 예시예요. 카드에 적힌 거리는 장소 사이 직선거리를 더한 값이라 지도의 선보다 짧게 보일 수 있고, 경로를 불러오지 못하면 선이 직선으로 보여요. 실제 이동 시간과 길은 내비게이션으로 확인해 주세요.</p>
<p>사용법: 지역·날짜·실내외·이용요금으로 좁히고, 비·눈 예보나 한파가 있는 날은 실내 코스가 먼저 나와요. 내 주변 버튼은 누를 때만 위치를 물어봐요. 지도로 한눈에 보려면 <a href="#map" class="openmap">지도 보기</a>를 눌러 보세요. 일정·요금·운영시간은 바뀔 수 있으니 방문 전 상세 페이지와 공식 안내를 꼭 확인해 주세요.</p></div>
<nav class="xl" aria-label="함께 보면 좋은 페이지"><a href="#map" class="openmap">🗺️ 지도 열기</a><a href="/festival/tools.html">🧭 오늘 어디 갈지 정하기</a><a href="/festival/worldcup.html">🏆 나들이 월드컵</a><a href="/blog/kids-course/">🧒 코스 글 모아보기</a></nav>'''
    # 지도 소개·한눈에 보기(표 1~3, 지역별 요약, FAQ): fetch_data.py가 매일 갱신하는 festival/map.html 의 about-map 구간을 그대로 가져온다
    mp = open(os.path.join(root, MAP_REL), encoding='utf-8').read()
    m = re.search(r'<section id="about-map".*?</section>', mp, flags=re.S)
    about = m.group(0) if m else ''
    new_foot = f'{css_note}<div class="wrap" id="pcfoot">{regcards}{notice}{about}</div>\n'
    s = s[:foot_a] + new_foot + s[foot_b:]

    # 지도 화면 위 버튼·아래 카드(모바일 전체화면 지도용)와 스타일
    s = s.replace('</aside>', '<button type="button" id="mback" aria-label="목록으로">← 목록</button><div id="mcard" style="display:none"></div></aside>', 1)
    s = s.replace('</head>', MAPMODE_CSS + '</head>', 1)
    # 10) 메뉴(맨 위) + 공통 푸터 + 스크립트 -------------------------------------------------------------
    s = s.replace('<body><div id="pcmain">', '<body>\n' + nav_block(root) + '\n<div id="pcmain">', 1)
    s = s.replace('<nav class="rm"', footer_block(root) + '\n<nav class="rm"', 1)
    k = s.index('<script>var ITEMS=')
    # 첫 번째 큰 <script> 끝에 서비스용 JS를 붙인다
    end1 = s.index('</script>', k)
    s = s[:end1] + SYNC_JS + PROD_JS + s[end1:]
    # 지도 스크립트 주소에 파일 내용 해시를 붙여, 파일이 바뀌면 브라우저가 옛 캐시를 쓰지 않고 새로 받게 한다
    import hashlib
    mjs = os.path.join(root, 'festival/explore-map.js')
    ver = hashlib.md5(open(mjs, 'rb').read()).hexdigest()[:8] if os.path.exists(mjs) else '1'
    # [ADD] 2026-12-05: 응급실·주차장 칩(emergency-links.js)도 파일 내용 해시를 붙여, 고치면 브라우저가 옛 캐시를 쓰지 않게 한다(예전엔 20261130a 고정이라 고쳐도 안 바뀌었다)
    ejs = os.path.join(root, 'festival/emergency-links.js')
    ever = hashlib.md5(open(ejs, 'rb').read()).hexdigest()[:8] if os.path.exists(ejs) else '1'
    # [ADD] 2026-11-30: 마우스 왼쪽 드래그로 글자가 선택되지 않게(festival/no-copy.js) + 지도 위 🚑 응급실·🎟️ 혜택 칩(festival/emergency-links.js).
    #   이 페이지는 이 스크립트가 통째로 다시 만들기 때문에, festival/index.html 을 손으로 고치면 다음 갱신 때 사라진다 — 반드시 여기에 둔다.
    s = s.replace('</body>', '<script src="/festival/detail-sheet.js?v=20261122a" defer></script>\n<script src="/festival/explore-map.js?v=' + ver + '" defer></script>\n'
                  '<script src="/festival/no-copy.js?v=20261130a"></script>\n<script src="/festival/emergency-links.js?v=' + ever + '" defer></script>\n</body>')
    # 코스 탭에서도 지도에는 아이랑 장소 전체를 찍는다(지역을 고르면 그 지역만)
    _o = "var a=[];[].forEach.call(document.querySelectorAll('#vc .card'),function(c){if(c.offsetParent===null)return;a.push({id:c.getAttribute('data-id'),la:+c.getAttribute('data-lat'),ln:+c.getAttribute('data-lng'),c:1})});api.set(a);}"
    _n = "var rb=document.querySelector('#vc .rg.on[data-k]'),rk=rb&&!rb.hasAttribute('data-all')?rb.getAttribute('data-k'):'';var a=(window.ITEMS||[]).filter(function(i){return i.t==='p'&&(!rk||i.r===rk)}).map(function(i){return {id:i.id,la:i.la,ln:i.ln}});api.set(a);}"
    assert _o in s
    s = s.replace(_o, _n)
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=os.path.dirname(HERE))
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    with tempfile.TemporaryDirectory() as work:
        merged = run_generators(root, work)
        out = post(merged, root, work)
    path = os.path.join(root, OUT_REL)
    old = open(path, encoding='utf-8').read() if os.path.exists(path) else None
    # 날짜(기준일)만 바뀐 경우를 포함해 내용이 달라졌을 때만 쓴다
    if old != out:
        open(path, 'w', encoding='utf-8').write(out)
        print('wrote', OUT_REL, len(out) // 1024, 'KB')
    else:
        print('no change')


if __name__ == '__main__':
    main()
