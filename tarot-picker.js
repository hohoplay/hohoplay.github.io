/* [TAROT-PICKER] 2026-12-20: 타로 카드 직접 고르기(부채꼴) 공용 부품
 *  - 3장 뽑기 · MBTI+타로 · 양자택일 · 관계 스프레드 · 오늘의 한 장이 모두 이 파일 하나로 같은 방식으로 카드를 뽑음
 *    · 덱 78장 전체가 뒷면으로 부채꼴에 놓이고, 좌우로 밀어 넘기며(드래그·좌우 버튼·방향키) 카드를 한 장씩 눌러 아래 칸에 담음
 *    · 담은 카드를 누르면 그 카드만 취소되고(제자리로 돌아감), 칸이 다 차도 "이 카드로 볼게요"를 눌러야 결과로 넘어감
 *  - 카드는 브라우저에서 섞은 덱 기준으로 정해지고 서버·외부 AI로 보내지 않음. 이 파일은 "어느 카드를 골랐는지"만 돌려주고, 결과 계산은 각 페이지의 기존 코드가 그대로 함
 *  - 이 파일을 불러오지 못해도 각 페이지는 예전처럼 자동 뽑기로 동작함(지워도 사이트는 정상)
 *
 *  사용: window.HoHoPicker.pick({mount, count, labels, deckLen, title, sub, backText, scroll, gate}) → Promise
 *        · scroll:false → 화면에 처음부터 바로 띄울 때(페이지를 그쪽으로 스크롤하지 않음)
 *        · gate:function → 빈 문자열이면 확정 가능, 문자열을 돌려주면 그 안내를 보여 주고 "이 카드로 볼게요"만 잠금(카드 고르기는 계속 가능). 조건이 바뀌면 HoHoPicker.refresh() 를 부름
 *        · 고른 카드는 부채 아래 "작은 칩"(과거·현재·미래 이름표)에 담기고, 칩의 ✕를 누르면 취소
 *        확정 → {indices:[덱 번호…], auto:true/false}   뒤로가기 버튼을 누르면 → null
 *
 *  ★ 뒷면 그림: 아래 BACK_IMG 한 줄로 바꿈 (지금은 /img/tarot/s/back.webp). 이 그림 파일이 없으면 카드가 빈 배경으로 보이니, 그림을 지울 땐 BACK_IMG를 ''로 비우면 기본 보라색 무늬로 돌아감 */
(function(){
 'use strict';
 if(window.HoHoPicker) return;

 var BACK_IMG = window.HOHO_TAROT_BACK_IMG || '/img/tarot/s/back.webp?v=20261223a';   // ← 카드 뒷면 이미지 주소 (비우면 기본 무늬). 2026-12-23: 호호플레이 타로 뒷면 그림 적용
 var RATIO = BACK_IMG ? 1.6 : 1.7;                   // 카드 세로/가로 비율 (뒷면 그림은 1047÷655≈1.6, 기본 무늬는 1.7)
 var STEP_DEG = 5.2;                                 // 이웃한 카드 사이 각도 (클수록 카드가 덜 겹침)
 /* 뒷면 그림 파일을 못 불러오면(없거나 네트워크 오류) 기본 보라색 무늬로 되돌림 */
 if(BACK_IMG){ try{ var _bt=new Image(); _bt.onerror=function(){ BACK_IMG=''; var rs=document.querySelectorAll('.hpk'); for(var q=0;q<rs.length;q++){ rs[q].classList.remove('hpk-img'); rs[q].style.removeProperty('--hpk-back'); } }; _bt.src=BACK_IMG; }catch(e){} }

 function css(){
  if(document.getElementById('hpk-style')) return;
  var st=document.createElement('style');st.id='hpk-style';
  st.textContent=
   '.hpk{position:relative;background:rgba(var(--tp-wrgb,255,255,255),.03);border:1px solid rgba(var(--tp-goldrgb,201,168,76),.18);border-radius:16px;padding:1rem .8rem 1.1rem;margin:0 0 1.2rem;scroll-margin-top:72px;color:var(--tp-pick,#e9e1f5);text-align:center;-webkit-user-select:none;user-select:none;-webkit-tap-highlight-color:transparent}'
  +'.hpk-title{font-size:.95rem;font-weight:800;color:var(--tp-gold2,#e8c96a);line-height:1.5;word-break:keep-all}'
  +'.hpk-sub{font-size:.76rem;color:var(--tp-dim,#9b8fb0);line-height:1.6;margin-top:.25rem;word-break:keep-all}'
  +'.hpk-left{margin:.8rem 0 .1rem;font-size:.82rem;color:var(--tp-dim,#9b8fb0);min-height:2.3rem}.hpk-left b{font-size:2.3rem;color:#fff;font-weight:900;margin-right:.3rem;line-height:1;vertical-align:-.12em}'
  +'html:not(.hp-dark) .hpk-left b{color:var(--tp-text,#2e1f4d)}'
  +'.hpk-fan{position:relative;width:100%;margin:.2rem auto 0;overflow:hidden;touch-action:pan-y;cursor:grab}'
  +'.hpk-fan.hpk-drag{cursor:grabbing}.hpk-fan.hpk-drag .hpk-c{transition:none!important}'
  +'.hpk-c{position:absolute;padding:0;margin:0;border:0;background:none;cursor:pointer;touch-action:pan-y;-webkit-tap-highlight-color:transparent;transition:transform .38s cubic-bezier(.2,.8,.2,1),opacity .28s}'
  +'.hpk-c.hpk-hide{visibility:hidden;pointer-events:none}'
  +'.hpk-c-in{display:block;position:relative;width:100%;height:100%;box-sizing:border-box;border-radius:9px;border:1px solid rgba(var(--tp-goldrgb,201,168,76),.55);box-shadow:0 2px 8px var(--tp-shadow,rgba(0,0,0,.5));background-color:#2c1857;background-image:var(--hpk-back,linear-gradient(160deg,#4d2f98,#2a1552));background-size:cover;background-position:center;transition:transform .18s}'
  +'.hpk-img .hpk-c-in{border:0;border-radius:6%/3.8%;background-color:transparent;background-size:100% 100%;background-repeat:no-repeat;box-shadow:0 0 0 1px rgba(120,70,120,.4),0 2px 8px var(--tp-shadow,rgba(0,0,0,.5))}'
  +'.hpk:not(.hpk-img) .hpk-c-in::before{content:"";position:absolute;inset:5px;border:1px solid rgba(var(--tp-goldrgb,201,168,76),.28);border-radius:6px}'
  +'.hpk:not(.hpk-img) .hpk-c-in::after{content:"\\2726";position:absolute;left:0;right:0;top:50%;transform:translateY(-50%);font-size:1.25rem;line-height:1;color:rgba(var(--tp-gold2rgb,232,201,106),.85)}'
  +'@media(hover:hover){.hpk-c:hover .hpk-c-in{transform:translateY(-10px)}}'
  +'.hpk-c:focus{outline:none}.hpk-c:focus-visible .hpk-c-in{transform:translateY(-10px);outline:2px solid var(--tp-gold2,#e8c96a);outline-offset:2px}'
  +'.hpk-c.hpk-out{opacity:0!important;pointer-events:none}.hpk-c.hpk-out .hpk-c-in{transform:translateY(-24px) scale(.9)}'
  +'.hpk-navrow{display:flex;align-items:center;justify-content:center;gap:.7rem;margin-top:.5rem}'
  +'.hpk-nv{width:34px;height:34px;border-radius:50%;border:1px solid rgba(var(--tp-goldrgb,201,168,76),.35);background:rgba(var(--tp-goldrgb,201,168,76),.1);color:var(--tp-gold2,#e8c96a);font-size:1.15rem;line-height:1;cursor:pointer;padding:0;font-family:inherit;touch-action:manipulation}'
  +'.hpk-hint{font-size:.74rem;color:var(--tp-dim,#9b8fb0)}'
  +'.hpk-chips{display:flex;flex-wrap:wrap;justify-content:center;gap:.4rem;margin-top:.7rem}'
  +'.hpk-chip{position:relative;display:inline-flex;align-items:center;gap:.4rem;max-width:100%;padding:.32rem .7rem .32rem .35rem;border-radius:999px;border:1.5px dashed rgba(167,139,250,.4);background:rgba(var(--tp-wrgb,255,255,255),.03);color:var(--tp-dim,#9b8fb0);font:inherit;font-size:.76rem;font-weight:700;line-height:1.3;cursor:default;box-sizing:border-box;-webkit-tap-highlight-color:transparent}'
  +'.hpk-chip .hpk-no{position:static;flex:0 0 auto;width:18px;height:18px;line-height:18px;font-size:.66rem}'
  +'.hpk-chip .hpk-lab{display:inline;margin:0;font-size:.76rem;color:inherit;-webkit-line-clamp:unset;overflow:visible}'
  +'.hpk-chip .hpk-mini{display:none;flex:0 0 auto;width:12px;height:19px;border-radius:3px;border:1px solid rgba(var(--tp-goldrgb,201,168,76),.65);background-color:#2c1857;background-image:var(--hpk-back,linear-gradient(160deg,#4d2f98,#2a1552));background-size:cover;background-position:center}'
  +'.hpk-chip .hpk-x{position:static;flex:0 0 auto;width:16px;height:16px;line-height:16px;font-size:.6rem}'
  +'.hpk-chip.next{border-color:#a78bfa;color:var(--tp-pick,#e9e1f5);box-shadow:0 0 0 3px rgba(167,139,250,.16)}'
  +'.hpk-chip.on{border:1px solid rgba(var(--tp-goldrgb,201,168,76),.6);background:rgba(var(--tp-goldrgb,201,168,76),.12);color:var(--tp-gold2,#e8c96a);cursor:pointer}'
  +'.hpk-chip.on .hpk-mini{display:inline-block}'
  +'.hpk-chip:disabled{opacity:1}'
  +'.hpk-gate{margin-top:.7rem;padding:.5rem .8rem;border-radius:10px;background:rgba(var(--tp-gold2rgb,232,201,106),.1);border:1px solid rgba(var(--tp-gold2rgb,232,201,106),.35);color:var(--tp-gold2,#e8c96a);font-size:.78rem;font-weight:700;line-height:1.5;word-break:keep-all}'
  +'@keyframes hpkpop{from{transform:scale(.7);opacity:0}to{transform:none;opacity:1}}'
  +'.hpk-no{position:absolute;top:-7px;left:-7px;z-index:2;width:20px;height:20px;border-radius:50%;background:#4b2a9c;color:#e9e1f5;font-size:.68rem;font-weight:800;line-height:20px;text-align:center}'
  +'.hpk-slot.next .hpk-no,.hpk-slot.on .hpk-no{background:#7c3aed;color:#fff}'
  +'.hpk-x{display:none;position:absolute;top:-7px;right:-7px;z-index:2;width:20px;height:20px;border-radius:50%;background:#9f1239;color:#fff;font-size:.66rem;font-weight:800;line-height:20px;text-align:center}'
  +'.hpk-slot.on .hpk-x{display:block}'
  +'.hpk-lab{font-size:.68rem;color:var(--tp-dim,#9b8fb0);line-height:1.4;margin-top:.4rem;word-break:keep-all;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}'
  +'.hpk-note{font-size:.74rem;color:var(--tp-dim,#9b8fb0);line-height:1.6;margin-top:.7rem;min-height:1.2em;word-break:keep-all}'
  +'.hpk-act{display:flex;flex-wrap:wrap;justify-content:center;gap:.5rem;margin-top:.8rem}'
  +'.hpk-btn{padding:.6rem 1rem;border-radius:12px;font-size:.84rem;font-weight:800;cursor:pointer;border:1px solid rgba(var(--tp-goldrgb,201,168,76),.35);background:rgba(var(--tp-goldrgb,201,168,76),.1);color:var(--tp-gold2,#e8c96a);font-family:inherit;touch-action:manipulation}'
  +'.hpk-btn.hpk-main{background:linear-gradient(135deg,#4a2880,#7c3aed);border-color:transparent;color:#fff;box-shadow:0 4px 16px rgba(120,60,200,.3)}'
  +'.hpk-btn:disabled{opacity:.4;cursor:not-allowed}'
  +'.hpk-btn.hpk-back{border-color:transparent;background:none;color:var(--tp-dim,#9b8fb0);font-weight:600}'
  +'.hpk-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}'
  +'@media(prefers-reduced-motion:reduce){.hpk *{transition:none!important;animation:none!important}}';
  document.head.appendChild(st);
 }

 function el(tag,cls,txt){var e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e;}
 function shuffle(a){a=a.slice();for(var i=a.length-1;i>0;i--){var j=Math.floor(Math.random()*(i+1));var t=a[i];a[i]=a[j];a[j]=t;}return a;}
 function range(n){var r=[];for(var i=0;i<n;i++)r.push(i);return r;}
 function clamp(v,a,b){return v<a?a:(v>b?b:v);}

 function pick(o){
  o=o||{};
  return new Promise(function(resolve){
   css();
   var mount=o.mount;
   if(!mount){resolve(null);return;}
   var count=Math.max(1,o.count||3), labels=o.labels||[], deckLen=Math.max(count,o.deckLen||78);
   var cards=[],alive=[],slotsData=[],locked=false,finished=false,autoRun=false,usedAuto=false,timers=[],ro=null,raf=0,offset=0,vel=0,drag=null,hintGone=false;
   var G={W:340,cw:60,ch:102,R:214,pad:14,thMax:0.6,step:STEP_DEG*Math.PI/180,pxPerIdx:20};

   var root=el('div','hpk'+(BACK_IMG?' hpk-img':''));
   root.setAttribute('role','group');root.setAttribute('aria-label','카드 고르기');
   if(BACK_IMG) root.style.setProperty('--hpk-back','url("'+BACK_IMG.replace(/"/g,'%22')+'")');
   root.appendChild(el('div','hpk-title',o.title||'마음속으로 질문을 떠올리며, 끌리는 카드를 골라 보세요'));
   root.appendChild(el('div','hpk-sub',o.sub||'카드를 좌우로 밀어 넘기며, 끌리는 카드를 한 장씩 눌러 아래 이름표에 담아 주세요. 고르기 어려우면 ‘알아서 뽑기’를 눌러도 돼요.'));
   var left=el('div','hpk-left');root.appendChild(left);
   var sr=el('div','hpk-sr');sr.setAttribute('aria-live','polite');root.appendChild(sr);
   var fan=el('div','hpk-fan');fan.setAttribute('role','group');fan.setAttribute('aria-label','뒷면 카드 '+deckLen+'장. 좌우 방향키로 넘길 수 있어요');root.appendChild(fan);
   var navrow=el('div','hpk-navrow');root.appendChild(navrow);
   var navL=el('button','hpk-nv','‹');navL.type='button';navL.setAttribute('aria-label','카드를 왼쪽으로 넘기기');navrow.appendChild(navL);
   var hint=el('span','hpk-hint','카드를 좌우로 밀어 넘겨 보세요');navrow.appendChild(hint);
   var navR=el('button','hpk-nv','›');navR.type='button';navR.setAttribute('aria-label','카드를 오른쪽으로 넘기기');navrow.appendChild(navR);
   var slotsEl=el('div','hpk-chips');root.appendChild(slotsEl);
   var gateEl=el('div','hpk-gate');gateEl.style.display='none';gateEl.setAttribute('role','status');root.appendChild(gateEl);
   var note=el('div','hpk-note');root.appendChild(note);
   var act=el('div','hpk-act');root.appendChild(act);
   var confirmBtn=el('button','hpk-btn hpk-main','✦ 이 카드로 볼게요 ✦');confirmBtn.type='button';confirmBtn.style.display='none';act.appendChild(confirmBtn);
   var autoBtn=el('button','hpk-btn hpk-main','알아서 뽑기');autoBtn.type='button';act.appendChild(autoBtn);
   var resetBtn=el('button','hpk-btn','다시 섞기');resetBtn.type='button';act.appendChild(resetBtn);
   var backBtn=null;
   if(o.backText){backBtn=el('button','hpk-btn hpk-back',o.backText);backBtn.type='button';act.appendChild(backBtn);}

   var old=mount.querySelector('.hpk');if(old) old.remove();
   mount.appendChild(root);

   function later(fn,ms){var t=setTimeout(fn,ms);timers.push(t);return t;}
   function filled(){var n=0;for(var i=0;i<slotsData.length;i++) if(slotsData[i]) n++;return n;}
   function firstEmpty(){for(var i=0;i<count;i++) if(!slotsData[i]) return i;return -1;}
   function refreshAlive(){alive=cards.filter(function(c){return !c.picked;});}

   function updateUI(){
    var rem=count-filled();
    left.textContent='';
    if(rem>0){left.appendChild(el('b',null,String(rem)));left.appendChild(el('span',null,'장 남음'));sr.textContent=rem+'장 남음';}
    else{left.appendChild(el('span',null,'카드를 모두 골랐어요'));sr.textContent='카드를 모두 골랐어요';}
    var slots=slotsEl.children,ne=firstEmpty();
    for(var i=0;i<slots.length;i++){
     var on=!!slotsData[i],b=slots[i],nm=(labels[i]||((i+1)+'번째 카드'));
     b.classList.toggle('on',on);
     b.classList.toggle('next',i===ne);
     b.setAttribute('aria-label',on?(nm+' 카드 취소하기'):(nm+' 자리, 아직 안 골랐어요'));
     b.disabled=!on||locked||autoRun;
    }
    var gmsg='';
    if(typeof o.gate==='function'){try{gmsg=o.gate()||'';}catch(e){gmsg='';}}
    gateEl.textContent=gmsg;gateEl.style.display=(gmsg&&!locked)?'':'none';
    confirmBtn.style.display=rem===0?'':'none';
    autoBtn.style.display=rem===0?'none':'';
    autoBtn.disabled=locked||autoRun;resetBtn.disabled=locked||autoRun;if(backBtn)backBtn.disabled=locked||autoRun;confirmBtn.disabled=locked||autoRun||!!gmsg;
    note.textContent=locked?'':(rem===0?'바꾸고 싶은 카드는 눌러서 취소할 수 있어요. 마음에 들면 아래 버튼을 눌러 주세요.':(filled()>0?'고른 카드를 누르면 취소하고 다시 고를 수 있어요.':''));
   }

   /* ── 부채꼴 배치: 78장 전체가 한 호(弧) 위에 놓이고, offset(가운데 카드 번호)을 움직여 넘김 ── */
   function geom(){
    var W=fan.clientWidth||340;
    var cw=Math.max(54,Math.min(76,Math.round(W*0.2))),ch=Math.round(cw*RATIO),R=Math.round(ch*2.1),pad=14;
    var half=W/2-3,thMax=0,deg,t;
    for(deg=38;deg>=8;deg--){t=deg*Math.PI/180;if(R*Math.sin(t)+(cw/2)*Math.cos(t)<=half){thMax=t;break;}}
    if(!thMax) thMax=8*Math.PI/180;
    G.W=W;G.cw=cw;G.ch=ch;G.R=R;G.pad=pad;G.thMax=thMax;
    G.pxPerIdx=Math.max(8,(R-ch/2)*G.step);
    var r=R-ch,ymin=r*Math.cos(thMax)-(cw/2)*Math.sin(thMax);
    fan.style.height=Math.ceil(R-ymin+pad+6)+'px';
    cards.forEach(function(c){
     c.btn.style.width=cw+'px';c.btn.style.height=ch+'px';
     c.btn.style.left=(W/2-cw/2)+'px';c.btn.style.top=pad+'px';
     c.btn.style.transformOrigin='50% '+R+'px';
    });
   }
   function render(){
    var lim=G.thMax+G.step*1.4;
    for(var j=0;j<alive.length;j++){
     var c=alive[j],th=(j-offset)*G.step,a=Math.abs(th);
     if(a>lim){if(!c.hid){c.btn.classList.add('hpk-hide');c.hid=true;}continue;}
     if(c.hid){c.btn.classList.remove('hpk-hide');c.hid=false;}
     c.btn.style.transform='rotate('+th+'rad)';
     c.btn.style.opacity=clamp((lim-a)/(G.step*2.2),0,1);
     c.btn.tabIndex=a<=G.thMax?0:-1;
    }
   }
   function setOffset(v){offset=clamp(v,0,Math.max(0,alive.length-1));render();}

   /* ── 움직임: 드래그·관성·자동 이동 ── */
   function stopMotion(){if(raf){cancelAnimationFrame(raf);raf=0;}fan.classList.remove('hpk-drag');vel=0;}
   function animateTo(target,ms){
    stopMotion();
    target=clamp(target,0,Math.max(0,alive.length-1));
    var from=offset,t0=0,dur=ms||320;
    if(Math.abs(target-from)<0.01){setOffset(target);return;}
    fan.classList.add('hpk-drag');
    (function loop(ts){
     if(!t0) t0=ts;
     var p=Math.min(1,(ts-t0)/dur),e=1-Math.pow(1-p,3);
     setOffset(from+(target-from)*e);
     if(p<1) raf=requestAnimationFrame(loop); else {raf=0;fan.classList.remove('hpk-drag');}
    })(performance.now());
   }
   function inertia(){
    if(Math.abs(vel)<0.0004){fan.classList.remove('hpk-drag');return;}
    var last=0;
    (function loop(ts){
     if(!last) last=ts;
     var dt=Math.min(40,ts-last);last=ts;
     var nx=offset+vel*dt;
     if(nx<=0||nx>=alive.length-1){setOffset(nx);vel=0;}
     else{setOffset(nx);vel*=Math.exp(-dt/320);}
     if(Math.abs(vel)>=0.0004) raf=requestAnimationFrame(loop); else {raf=0;fan.classList.remove('hpk-drag');}
    })(performance.now());
   }
   function hideHint(){if(hintGone) return;hintGone=true;hint.textContent='좌우 버튼이나 방향키로도 넘길 수 있어요';}

   fan.addEventListener('pointerdown',function(e){
    if(locked||finished||autoRun) return;
    if(e.pointerType==='mouse'&&e.button!==0) return;
    stopMotion();
    drag={id:e.pointerId,x:e.clientX,lastX:e.clientX,lastT:e.timeStamp,v:0,moved:false};
   });
   fan.addEventListener('pointermove',function(e){
    if(!drag||e.pointerId!==drag.id) return;
    var dx=e.clientX-drag.x;
    if(!drag.moved&&Math.abs(dx)>6){drag.moved=true;try{fan.setPointerCapture(e.pointerId);}catch(err){}fan.classList.add('hpk-drag');hideHint();}
    if(drag.moved){
     var d=e.clientX-drag.lastX,dt=Math.max(1,e.timeStamp-drag.lastT);
     setOffset(offset-d/G.pxPerIdx);
     drag.v=0.75*drag.v+0.25*(-d/G.pxPerIdx/dt);
     drag.lastX=e.clientX;drag.lastT=e.timeStamp;
    }
   });
   function endDrag(e,cancel){
    if(!drag||e.pointerId!==drag.id) return;
    var d=drag;drag=null;
    try{fan.releasePointerCapture(e.pointerId);}catch(err){}
    if(d.moved){
     if(!cancel&&e.timeStamp-d.lastT<80){vel=d.v;inertia();} else fan.classList.remove('hpk-drag');
    }
   }
   fan.addEventListener('pointerup',function(e){endDrag(e,false);});
   fan.addEventListener('pointercancel',function(e){endDrag(e,true);});
   fan.addEventListener('wheel',function(e){
    if(Math.abs(e.deltaX)>Math.abs(e.deltaY)&&Math.abs(e.deltaX)>2){e.preventDefault();stopMotion();setOffset(offset+e.deltaX/G.pxPerIdx);hideHint();}
   },{passive:false});
   fan.addEventListener('keydown',function(e){
    if(locked||autoRun) return;
    if(e.key==='ArrowLeft'){e.preventDefault();animateTo(offset-3,260);hideHint();}
    else if(e.key==='ArrowRight'){e.preventDefault();animateTo(offset+3,260);hideHint();}
   });
   navL.addEventListener('click',function(){if(locked||autoRun) return;animateTo(offset-7,340);hideHint();});
   navR.addEventListener('click',function(){if(locked||autoRun) return;animateTo(offset+7,340);hideHint();});

   /* ── 카드 담기 / 취소 / 확정 ── */
   function buildFan(){
    stopMotion();
    var order=shuffle(range(deckLen));
    fan.textContent='';cards=[];slotsData=[];
    for(var k=0;k<deckLen;k++){
     (function(k){
      var b=el('button','hpk-c');b.type='button';
      b.setAttribute('aria-label','카드 '+(k+1)+'번 고르기');
      b.appendChild(el('span','hpk-c-in'));
      var c={k:k,deckIdx:order[k],btn:b,picked:false,hid:false};
      b.addEventListener('click',function(){take(c,false);});
      fan.appendChild(b);cards.push(c);
     })(k);
    }
    slotsEl.textContent='';
    for(var s=0;s<count;s++){
     (function(s){
      var ch=el('button','hpk-slot hpk-chip');ch.type='button';
      ch.appendChild(el('span','hpk-no',String(s+1)));
      ch.appendChild(el('span','hpk-mini'));
      ch.appendChild(el('span','hpk-lab',labels[s]||(String(s+1)+'번째 카드')));
      ch.appendChild(el('span','hpk-x','✕'));
      ch.addEventListener('click',function(){cancelSlot(s);});
      slotsEl.appendChild(ch);
     })(s);
    }
    refreshAlive();geom();offset=(alive.length-1)/2;render();updateUI();
   }

   function take(c,viaAuto){
    if(finished||locked||c.picked) return;
    if(autoRun&&!viaAuto) return;
    var i=firstEmpty();if(i<0) return;
    c.picked=true;c.slot=i;slotsData[i]=c;
    c.btn.classList.add('hpk-out');c.btn.tabIndex=-1;
    refreshAlive();offset=clamp(offset,0,Math.max(0,alive.length-1));render();updateUI();
    later(function(){if(c.picked) c.btn.classList.add('hpk-hide');},340);
   }
   function cancelSlot(i){
    if(finished||locked||autoRun) return;
    var c=slotsData[i];if(!c) return;
    slotsData[i]=null;c.picked=false;
    c.btn.classList.remove('hpk-out');c.btn.classList.remove('hpk-hide');c.hid=false;c.btn.tabIndex=0;
    refreshAlive();updateUI();
    var pos=alive.indexOf(c);
    if(pos>=0) animateTo(pos,340); else render();
   }
   function finish(){
    if(finished||locked||filled()<count) return;
    locked=true;updateUI();
    later(function(){
     finished=true;
     var idx=slotsData.map(function(c){return c.deckIdx;});
     cleanup();resolve({indices:idx,auto:usedAuto});
    },380);
   }
   function cleanup(){
    timers.forEach(clearTimeout);timers=[];
    stopMotion();
    if(ro){try{ro.disconnect();}catch(e){}ro=null;}
    window.removeEventListener('resize',onResize);
    document.removeEventListener('hopicker:refresh',updateUI);
    if(root.parentNode) root.parentNode.removeChild(root);
   }

   var rz=null;
   function onResize(){clearTimeout(rz);rz=setTimeout(function(){geom();render();},80);}
   window.addEventListener('resize',onResize);
   document.addEventListener('hopicker:refresh',updateUI);
   if(typeof ResizeObserver==='function'){try{ro=new ResizeObserver(function(){onResize();});ro.observe(fan);}catch(e){ro=null;}}

   confirmBtn.addEventListener('click',finish);
   autoBtn.addEventListener('click',function(){
    if(locked||finished||autoRun) return;
    autoRun=true;usedAuto=true;updateUI();
    (function step(){
     if(finished) return;
     var ne=firstEmpty();
     if(ne<0){autoRun=false;updateUI();return;}
     var c=alive[Math.floor(Math.random()*alive.length)],pos=alive.indexOf(c);
     animateTo(pos,240);
     later(function(){take(c,true);later(step,160);},260);
    })();
   });
   resetBtn.addEventListener('click',function(){if(locked||finished||autoRun) return;usedAuto=false;buildFan();});
   if(backBtn) backBtn.addEventListener('click',function(){if(finished||locked||autoRun) return;finished=true;cleanup();resolve(null);});

   buildFan();
   if(o.scroll!==false){try{root.scrollIntoView({behavior:'smooth',block:'start'});}catch(e){}}
  });
 }

 window.HoHoPicker={pick:pick,refresh:function(){try{document.dispatchEvent(new Event('hopicker:refresh'));}catch(e){}},version:'20261220e'};
})();
