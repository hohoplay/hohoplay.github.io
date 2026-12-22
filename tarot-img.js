/* [TAROT-IMG] 2026-12-23: 타로 카드 그림 공용 부품
 *  - 카드 그림 주소 만들기 · 그림이 들어간 카드 HTML 만들기 · "누르면 크게 보기" 확대 창
 *  - 3장 뽑기 · MBTI+타로 등 결과 화면(fortune.html)과 타로 카드 78장 해설 페이지가 같은 파일을 씀
 *  - 이 파일을 불러오지 못하거나 그림이 없으면 각 페이지는 예전처럼 이모지 카드로 보여 줌(지워도 사이트는 정상)
 *  - 그림 폴더: /img/tarot/  (원본 655px · s/ 330px · t/ 140px · back.webp = 뒷면)
 *
 *  window.HoHoTarotImg
 *    .src(card, size)        → 그림 주소. size: '' | 's' | 't'
 *    .back(size)             → 뒷면 그림 주소
 *    .faceHtml(card, isRev)  → 결과 카드 칸 안에 넣는 <img> HTML (눌러서 확대 가능, 실패하면 이모지로 대체)
 *    .hintHtml()             → "그림을 누르면 크게 볼 수 있어요" 안내 한 줄
 *    .thumbHtml(card, isRev, px) → 글 줄 옆에 놓는 작은 그림 HTML (눌러서 확대 가능)
 *    .open(info, list, idx)  → 확대 창 열기 */
(function(){
 'use strict';
 if(window.HoHoTarotImg) return;

 var BASE='/img/tarot/';
 var V='20261223a';
 var MAJORS=['the fool','the magician','the high priestess','the empress','the emperor','the hierophant','the lovers','the chariot','strength','the hermit','wheel of fortune','justice','the hanged man','death','temperance','the devil','the tower','the star','the moon','the sun','judgement','the world'];

 function esc(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}

 function slug(card){
  if(!card) return '';
  var en=String(card.card_name||card.name||'').toLowerCase().replace(/[^a-z ]/g,' ').replace(/\s+/g,' ').trim();
  if(!en) return '';
  var mi=MAJORS.indexOf(en);
  if(mi>=0) return (mi<10?'0':'')+mi+'_'+en.replace(/ /g,'_');
  return en.replace(/ /g,'_');
 }
 function src(card,size){
  var s=typeof card==='string'?card:slug(card);
  if(!s) return '';
  return BASE+(size?size+'/':'')+s+'.webp?v='+V;
 }
 function back(size){return BASE+(size?size+'/':'')+'back.webp?v='+V;}

 function info(card,isRev){
  return {
   slug:slug(card),
   ko:card.card_name_ko||card.name_ko||card.card_name||'',
   en:card.card_name||'',
   rev:!!isRev,
   kw:(function(){
    var k=card.keywords_ko||'';
    if(typeof k!=='string') k='';
    return k.replace(/[,，·]/g,' · ').replace(/\s*·\s*·\s*/g,' · ').trim();
   })(),
   emoji:card.emoji||'🃏'
  };
 }
 function attrs(i){
  return ' data-tz="'+esc(i.slug)+'" data-tz-ko="'+esc(i.ko)+'" data-tz-en="'+esc(i.en)+'" data-tz-rev="'+(i.rev?1:0)+'" data-tz-kw="'+esc(i.kw)+'" data-tz-emoji="'+esc(i.emoji)+'"';
 }
 function faceHtml(card,isRev){
  var i=info(card,isRev);
  if(!i.slug) return '<div class="tarot-emoji">'+esc(i.emoji)+'</div>';
  return '<img class="tz-img tz-face" src="'+src(i.slug,'s')+'" alt="'+esc(i.ko+' '+i.en+(i.rev?' (역방향)':''))+'" width="165" height="264" decoding="async" draggable="false"'+attrs(i)+' tabindex="0" role="button" aria-label="'+esc(i.ko)+' 카드 크게 보기">';
 }
 function hintHtml(){return '<div class="tz-hint">🔍 그림을 누르면 크게 볼 수 있어요</div>';}
 function thumbHtml(card,isRev,px){
  var i=info(card,isRev); px=px||30;
  if(!i.slug) return '<span style="font-size:1.2rem">'+esc(i.emoji)+'</span>';
  return '<img class="tz-img tz-thumb" src="'+src(i.slug,'t')+'" alt="'+esc(i.ko+' '+i.en)+'" width="'+px+'" height="'+Math.round(px*1.6)+'" loading="lazy" decoding="async" draggable="false"'+attrs(i)+' tabindex="0" role="button" aria-label="'+esc(i.ko)+' 카드 크게 보기" style="width:'+px+'px;height:auto;'+(i.rev?'transform:rotate(180deg);':'')+'">';
 }

 /* ── 스타일 ── */
 function css(){
  if(document.getElementById('tz-css')) return;
  var st=document.createElement('style');st.id='tz-css';
  st.textContent=[
   '.tz-img{cursor:zoom-in;-webkit-tap-highlight-color:transparent;user-select:none;-webkit-user-select:none}',
   '.tz-face{display:block;width:100%;max-width:150px;height:auto;margin:0 auto .35rem;filter:drop-shadow(0 3px 8px rgba(0,0,0,.35))}',
   '.tarot-card:not(.t-revealed) .tarot-back-sym{font-size:0;line-height:0;width:84px;height:134px;border-radius:6%/3.8%;background:url('+back('s')+') center/100% 100% no-repeat;box-shadow:0 0 0 1px rgba(120,70,120,.4),0 4px 12px rgba(0,0,0,.3)}',
   '.tz-hint{font-size:.62rem;color:var(--tp-dim2,#8a7f9a);text-align:center;margin:0 0 .35rem;letter-spacing:.02em}',
   '.tz-thumb{flex:0 0 auto;border-radius:3px}',
   '.tz-img:focus-visible{outline:2px solid #a78bfa;outline-offset:2px}',
   '#tz-modal{position:fixed;inset:0;z-index:100000;display:none;align-items:center;justify-content:center;background:rgba(10,8,25,.88);padding:16px;-webkit-backdrop-filter:blur(3px);backdrop-filter:blur(3px)}',
   '#tz-modal.on{display:flex}',
   '#tz-box{position:relative;display:flex;flex-direction:column;align-items:center;max-width:min(94vw,520px);width:100%;max-height:100%;color:#f5efff;text-align:center}',
   '#tz-imgwrap{position:relative;width:100%;display:flex;justify-content:center}',
   '#tz-big{display:block;max-width:100%;max-height:68vh;width:auto;height:auto;border-radius:3.5%;box-shadow:0 10px 40px rgba(0,0,0,.6);transition:transform .35s ease,opacity .2s}',
   '#tz-big.rev{transform:rotate(180deg)}',
   '#tz-ko{font-size:1.15rem;font-weight:800;margin:.8rem 0 .1rem;color:#fff}',
   '#tz-en{font-size:.78rem;letter-spacing:.06em;color:#d8cdf2}',
   '#tz-dir{display:inline-block;margin:.45rem 0 0;padding:.18rem .65rem;border-radius:999px;font-size:.72rem;font-weight:700;background:rgba(167,139,250,.22);color:#e9ddff}',
   '#tz-kw{font-size:.8rem;color:#ddd3f3;margin-top:.45rem;line-height:1.6;word-break:keep-all}',
   '#tz-go{display:none;margin-top:.7rem;padding:.5rem 1rem;border-radius:12px;border:1px solid rgba(255,255,255,.3);background:rgba(255,255,255,.1);color:#fff;font-size:.82rem;font-weight:700;text-decoration:none}',
   '#tz-go.on{display:inline-block}',
   '#tz-x{position:absolute;top:-6px;right:-2px;z-index:3;width:38px;height:38px;border-radius:50%;border:0;background:rgba(255,255,255,.16);color:#fff;font-size:1.15rem;line-height:1;cursor:pointer}',
   '.tz-nv{position:absolute;top:34%;z-index:3;width:40px;height:40px;border-radius:50%;border:0;background:rgba(255,255,255,.16);color:#fff;font-size:1.2rem;line-height:1;cursor:pointer;display:none}',
   '.tz-nv.on{display:block}',
   '#tz-prev{left:-6px}#tz-next{right:-6px}',
   '#tz-cnt{font-size:.72rem;color:#bdb0dc;margin-top:.5rem}',
   '@media(min-width:640px){#tz-prev{left:-52px}#tz-next{right:-52px}#tz-x{right:-52px;top:0}}'
  ].join('');
  document.head.appendChild(st);
 }

 /* ── 확대 창 ── */
 var M=null,state={list:[],idx:0},lastFocus=null,onKey=null;
 function build(){
  if(M) return;
  css();
  M=document.createElement('div');M.id='tz-modal';M.setAttribute('role','dialog');M.setAttribute('aria-modal','true');M.setAttribute('aria-label','타로 카드 크게 보기');
  M.innerHTML='<div id="tz-box"><button type="button" id="tz-x" aria-label="닫기">✕</button>'
   +'<button type="button" class="tz-nv" id="tz-prev" aria-label="이전 카드">‹</button><button type="button" class="tz-nv" id="tz-next" aria-label="다음 카드">›</button>'
   +'<div id="tz-imgwrap"><img id="tz-big" alt="" decoding="async" draggable="false"></div>'
   +'<div id="tz-ko"></div><div id="tz-en"></div><div id="tz-dir"></div><div id="tz-kw"></div>'
   +'<a id="tz-go" href="#">이 카드 해설 보기</a><div id="tz-cnt"></div></div>';
  document.body.appendChild(M);
  M.addEventListener('click',function(e){ if(e.target===M||e.target.id==='tz-imgwrap'||e.target.id==='tz-box') close(); });
  M.querySelector('#tz-x').addEventListener('click',close);
  M.querySelector('#tz-prev').addEventListener('click',function(e){e.stopPropagation();step(-1);});
  M.querySelector('#tz-next').addEventListener('click',function(e){e.stopPropagation();step(1);});
  M.querySelector('#tz-go').addEventListener('click',function(){close();});
 }
 function show(){
  var it=state.list[state.idx]; if(!it) return;
  var big=M.querySelector('#tz-big');
  big.className=it.rev?'rev':'';
  big.alt=it.ko+' '+it.en;
  big.src=src(it.slug,'s');
  var full=new Image();full.onload=function(){ if(state.list[state.idx]===it) big.src=full.src; };full.src=src(it.slug,'');
  M.querySelector('#tz-ko').textContent=it.ko;
  M.querySelector('#tz-en').textContent=it.en;
  var d=M.querySelector('#tz-dir');
  if(it.dirShow===false){d.style.display='none';} else {d.style.display='';d.textContent=it.rev?'🔄 역방향 (그림이 거꾸로 보여요)':'✨ 정방향';}
  var kw=M.querySelector('#tz-kw');kw.textContent=it.kw||'';kw.style.display=it.kw?'':'none';
  var go=M.querySelector('#tz-go');
  if(it.href){go.href=it.href;go.classList.add('on');} else go.classList.remove('on');
  var n=state.list.length,many=n>1;
  M.querySelector('#tz-prev').classList.toggle('on',many);M.querySelector('#tz-next').classList.toggle('on',many);
  M.querySelector('#tz-cnt').textContent=many?(state.idx+1)+' / '+n:'';
 }
 function step(dv){var n=state.list.length;if(n<2) return;state.idx=(state.idx+dv+n)%n;show();}
 function open(it,list,idx){
  if(!it||!it.slug) return;
  build();
  state.list=(list&&list.length)?list:[it];state.idx=(idx!=null&&idx>=0)?idx:0;
  lastFocus=document.activeElement;
  show();M.classList.add('on');
  document.documentElement.style.overflow='hidden';
  onKey=function(e){
   if(e.key==='Escape') close();
   else if(e.key==='ArrowLeft') step(-1);
   else if(e.key==='ArrowRight') step(1);
  };
  document.addEventListener('keydown',onKey);
  try{M.querySelector('#tz-x').focus({preventScroll:true});}catch(err){}
 }
 function close(){
  if(!M) return;
  M.classList.remove('on');
  document.documentElement.style.overflow='';
  if(onKey){document.removeEventListener('keydown',onKey);onKey=null;}
  try{if(lastFocus&&lastFocus.focus) lastFocus.focus({preventScroll:true});}catch(err){}
 }

 function fromEl(el){
  return {slug:el.getAttribute('data-tz')||'',ko:el.getAttribute('data-tz-ko')||'',en:el.getAttribute('data-tz-en')||'',rev:el.getAttribute('data-tz-rev')==='1',kw:el.getAttribute('data-tz-kw')||'',href:el.getAttribute('data-tz-href')||''};
 }
 function trigger(el){
  var it=fromEl(el);
  var gEl=el.closest?el.closest('[data-tz-group]'):null;
  var list=[it],idx=0;
  if(gEl){
   var els=gEl.querySelectorAll('[data-tz]');
   list=[];
   for(var i=0;i<els.length;i++){
    var ce=els[i].closest?els[i].closest('.tarot-card'):null;
    if(ce&&!ce.classList.contains('t-revealed')&&els[i]!==el) continue;   /* 아직 공개 안 한 카드는 목록에서 뺌(미리 보이면 안 됨) */
    list.push(fromEl(els[i])); if(els[i]===el) idx=list.length-1;
   }
  }
  open(it,list,idx);
 }
 document.addEventListener('click',function(e){
  var t=e.target&&e.target.closest?e.target.closest('[data-tz]'):null;
  if(!t||(M&&M.contains(t))) return;
  e.preventDefault();e.stopPropagation();
  trigger(t);
 },true);
 document.addEventListener('keydown',function(e){
  if(e.key!=='Enter'&&e.key!==' ') return;
  var t=e.target;
  if(t&&t.classList&&t.classList.contains('tz-img')){e.preventDefault();trigger(t);}
 });
 /* 그림 파일이 없을 때 → 예전 이모지로 */
 document.addEventListener('error',function(e){
  var t=e.target;
  if(!t||t.tagName!=='IMG'||!t.classList||!t.classList.contains('tz-img')) return;
  var em=t.getAttribute('data-tz-emoji')||'🃏';
  var rep=document.createElement('div');
  if(t.classList.contains('tz-face')){rep.className='tarot-emoji';rep.textContent=em;}
  else {rep.style.cssText='font-size:1.2rem;display:inline-block';rep.textContent=em;}
  if(t.parentNode) t.parentNode.replaceChild(rep,t);
 },true);

 /* ── 타로 카드 78장 해설 페이지: 작은 카드 한눈에 보기 + 카드별 작은 그림 ── */
 function enhance78(){
  var blocks=document.querySelectorAll('[id^="tcm-"],[id^="tmn-"]');
  if(!blocks.length||document.getElementById('tz-grid')) return;
  css();
  var items=[];
  for(var i=0;i<blocks.length;i++){
   var b=blocks[i];
   if(!/^t(cm|mn)-\d+$/.test(b.id)) continue;
   var h=b.querySelector('h3');if(!h) continue;
   var tx=(h.textContent||'').replace(/\s+/g,' ').trim();
   var m=tx.match(/^(?:(\d+)\.\s*)?(.+?)\s*·\s*(.+)$/);
   if(!m) continue;
   var en=m[3].trim(),ko=m[2].trim();
   var s=slug({card_name:en});
   if(!s) continue;
   items.push({slug:s,ko:ko,en:en,rev:false,kw:'',href:'#'+b.id,dirShow:false,_h:h,_id:b.id});
  }
  if(items.length<10) return;
  /* 카드 목록(링크 모음) 바로 뒤에 작은 카드 격자 */
  var firstA=document.querySelector('a[href^="#tcm-"]');
  var anchor=firstA?firstA.parentNode:null;
  var host=anchor&&anchor.parentNode?anchor.parentNode:null;
  var grid=document.createElement('div');grid.id='tz-grid';
  grid.style.cssText='margin:14px 0 6px';
  var html='<div style="font-size:15px;font-weight:900;margin:0 0 4px">🃏 카드 한눈에 보기</div><div style="font-size:12.5px;opacity:.75;margin:0 0 10px;line-height:1.6">작은 카드를 누르면 크게 볼 수 있고, 해설 보기로 바로 이동해요.</div>'
   +'<div data-tz-group="78" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(64px,1fr));gap:8px">';
  for(var j=0;j<items.length;j++){
   var it=items[j];
   html+='<button type="button" style="all:unset;box-sizing:border-box;display:block;text-align:center;cursor:zoom-in">'
    +'<img class="tz-img" src="'+src(it.slug,'t')+'" alt="'+esc(it.ko+' '+it.en)+'" width="140" height="224" loading="lazy" decoding="async" draggable="false" style="display:block;width:100%;height:auto;border-radius:4px" data-tz="'+esc(it.slug)+'" data-tz-ko="'+esc(it.ko)+'" data-tz-en="'+esc(it.en)+'" data-tz-rev="0" data-tz-kw="" data-tz-href="'+esc(it.href)+'" data-tz-emoji="🃏">'
    +'<span style="display:block;font-size:10.5px;line-height:1.3;margin-top:2px;opacity:.8">'+esc(it.ko)+'</span></button>';
  }
  html+='</div>';
  grid.innerHTML=html;
  if(host&&anchor.nextSibling) host.insertBefore(grid,anchor.nextSibling); else if(host) host.appendChild(grid);
  /* 카드별 해설 맨 앞에 작은 그림 */
  for(var k=0;k<items.length;k++){
   var t=items[k],hh=t._h;
   var im=document.createElement('img');
   im.className='tz-img';im.src=src(t.slug,'s');im.alt=t.ko+' '+t.en;im.width=84;im.height=134;im.loading='lazy';im.decoding='async';im.draggable=false;
   im.setAttribute('data-tz',t.slug);im.setAttribute('data-tz-ko',t.ko);im.setAttribute('data-tz-en',t.en);im.setAttribute('data-tz-rev','0');im.setAttribute('data-tz-kw','');im.setAttribute('data-tz-emoji','🃏');
   im.setAttribute('tabindex','0');im.setAttribute('role','button');im.setAttribute('aria-label',t.ko+' 카드 크게 보기');
   im.style.cssText='float:right;width:84px;height:auto;margin:0 0 8px 12px;border-radius:4px;box-shadow:0 2px 8px rgba(0,0,0,.25)';
   hh.parentNode.insertBefore(im,hh);
   var nx=hh.nextElementSibling; if(nx&&nx.tagName==='P') nx.style.overflow='hidden';   /* 사진 옆으로 한 줄 핵심 칸이 줄어들게(겹침 방지) */
  }
 }
 try{ if(document.head) css(); }catch(err){}
 function ready(fn){ if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',fn); else fn(); }
 ready(function(){ try{enhance78();}catch(err){} });

 window.HoHoTarotImg={src:src,back:back,faceHtml:faceHtml,hintHtml:hintHtml,thumbHtml:thumbHtml,open:open,close:close,slug:slug,_enhance78:enhance78};
})();
