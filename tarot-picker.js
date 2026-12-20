/* [TAROT-PICKER] 2026-12-20: 타로 카드 직접 고르기(부채꼴) 공용 부품
 *  - 3장 뽑기 · MBTI+타로 · 양자택일 · 관계 스프레드가 모두 이 파일 하나로 같은 방식(뒷면 카드가 부채꼴로 펼쳐지고, 한 장씩 눌러 칸에 담기)으로 카드를 뽑음
 *  - 카드는 브라우저에서 섞은 덱 기준으로 정해지고 서버·외부 AI로 보내지 않음. 이 파일은 "어느 카드를 골랐는지"만 돌려주고, 결과 계산은 각 페이지의 기존 코드가 그대로 함
 *  - 이 파일을 불러오지 못해도 각 페이지는 예전처럼 자동 뽑기로 동작함(지워도 사이트는 정상)
 *
 *  사용: window.HoHoPicker.pick({mount, count, labels, deckLen, title, sub, backText}) → Promise
 *        선택 완료 → {indices:[덱 번호…], auto:true/false}   뒤로가기 버튼을 누르면 → null
 *
 *  ★ 나중에 타로 카드 이미지로 바꿀 때: 아래 BACK_IMG 한 줄만 고치면 됨 (예: '/img/tarot/back.webp'). 빈 문자열이면 기본 보라색 무늬 */
(function(){
 'use strict';
 if(window.HoHoPicker) return;

 var BACK_IMG = window.HOHO_TAROT_BACK_IMG || '';   // ← 카드 뒷면 이미지 주소 (비우면 기본 무늬)
 var RATIO = 1.7;                                    // 카드 세로/가로 비율 (실제 타로 카드와 비슷)
 var FAN_N = 15;                                     // 부채꼴에 펼치는 카드 수

 function css(){
  if(document.getElementById('hpk-style')) return;
  var st=document.createElement('style');st.id='hpk-style';
  st.textContent=
   '.hpk{position:relative;background:rgba(255,255,255,.03);border:1px solid rgba(201,168,76,.18);border-radius:16px;padding:1rem .8rem 1.1rem;margin:0 0 1.2rem;scroll-margin-top:72px;color:#e9e1f5;text-align:center;-webkit-user-select:none;user-select:none;-webkit-tap-highlight-color:transparent}'
  +'.hpk-title{font-size:.95rem;font-weight:800;color:#e8c96a;line-height:1.5;word-break:keep-all}'
  +'.hpk-sub{font-size:.76rem;color:#9b8fb0;line-height:1.6;margin-top:.25rem;word-break:keep-all}'
  +'.hpk-left{margin:.8rem 0 .1rem;font-size:.82rem;color:#9b8fb0}.hpk-left b{font-size:2.3rem;color:#fff;font-weight:900;margin-right:.3rem;line-height:1;vertical-align:-.12em}'
  +'.hpk-fan{position:relative;width:100%;margin:.2rem auto 0;overflow:visible}'
  +'.hpk-c{position:absolute;padding:0;margin:0;border:0;background:none;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent;transition:transform .38s cubic-bezier(.2,.8,.2,1),opacity .28s}'
  +'.hpk-c-in{display:block;position:relative;width:100%;height:100%;box-sizing:border-box;border-radius:9px;border:1px solid rgba(201,168,76,.55);box-shadow:0 2px 8px rgba(0,0,0,.5);background-color:#2c1857;background-image:var(--hpk-back,linear-gradient(160deg,#4d2f98,#2a1552));background-size:cover;background-position:center;transition:transform .18s}'
  +'.hpk:not(.hpk-img) .hpk-c-in::before{content:"";position:absolute;inset:5px;border:1px solid rgba(201,168,76,.28);border-radius:6px}'
  +'.hpk:not(.hpk-img) .hpk-c-in::after{content:"\\2726";position:absolute;left:0;right:0;top:50%;transform:translateY(-50%);font-size:1.25rem;line-height:1;color:rgba(232,201,106,.85)}'
  +'@media(hover:hover){.hpk-c:hover .hpk-c-in{transform:translateY(-10px)}}'
  +'.hpk-c:focus{outline:none}.hpk-c:focus-visible .hpk-c-in{transform:translateY(-10px);outline:2px solid #e8c96a;outline-offset:2px}'
  +'.hpk-c.hpk-out{opacity:0;pointer-events:none}.hpk-c.hpk-out .hpk-c-in{transform:translateY(-24px) scale(.9)}'
  +'.hpk-slots{display:flex;justify-content:center;gap:.6rem;margin-top:1rem}'
  +'.hpk-slot{flex:1 1 0;max-width:96px;min-width:0}'
  +'.hpk-slot-card{position:relative;width:100%;box-sizing:border-box;border-radius:9px;border:1.5px dashed rgba(167,139,250,.35);background:rgba(255,255,255,.02);transition:border-color .2s,box-shadow .2s}'
  +'.hpk-slot-card::before{content:"";display:block;padding-top:'+(RATIO*100)+'%}'
  +'.hpk-slot.next .hpk-slot-card{border-color:#a78bfa;box-shadow:0 0 0 3px rgba(167,139,250,.16)}'
  +'.hpk-slot.on .hpk-slot-card{border:1px solid rgba(201,168,76,.55);background:none}'
  +'.hpk-slot-back{position:absolute;inset:0;border-radius:8px;background-color:#2c1857;background-image:var(--hpk-back,linear-gradient(160deg,#4d2f98,#2a1552));background-size:cover;background-position:center;animation:hpkpop .3s cubic-bezier(.2,.9,.3,1.2) both}'
  +'.hpk:not(.hpk-img) .hpk-slot-back::after{content:"\\2726";position:absolute;left:0;right:0;top:50%;transform:translateY(-50%);font-size:1.1rem;line-height:1;color:rgba(232,201,106,.85)}'
  +'@keyframes hpkpop{from{transform:scale(.7);opacity:0}to{transform:none;opacity:1}}'
  +'.hpk-no{position:absolute;top:-7px;left:-7px;z-index:2;width:20px;height:20px;border-radius:50%;background:#4b2a9c;color:#e9e1f5;font-size:.68rem;font-weight:800;line-height:20px;text-align:center}'
  +'.hpk-slot.next .hpk-no,.hpk-slot.on .hpk-no{background:#7c3aed;color:#fff}'
  +'.hpk-lab{font-size:.68rem;color:#9b8fb0;line-height:1.4;margin-top:.4rem;word-break:keep-all;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}'
  +'.hpk-act{display:flex;flex-wrap:wrap;justify-content:center;gap:.5rem;margin-top:1rem}'
  +'.hpk-btn{padding:.6rem 1rem;border-radius:12px;font-size:.84rem;font-weight:800;cursor:pointer;border:1px solid rgba(201,168,76,.35);background:rgba(201,168,76,.1);color:#e8c96a;font-family:inherit;touch-action:manipulation}'
  +'.hpk-btn.hpk-main{background:linear-gradient(135deg,#4a2880,#7c3aed);border-color:transparent;color:#fff;box-shadow:0 4px 16px rgba(120,60,200,.3)}'
  +'.hpk-btn:disabled{opacity:.4;cursor:not-allowed}'
  +'.hpk-btn.hpk-back{border-color:transparent;background:none;color:#9b8fb0;font-weight:600}'
  +'.hpk-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}'
  +'@media(prefers-reduced-motion:reduce){.hpk *{transition:none!important;animation:none!important}}';
  document.head.appendChild(st);
 }

 function el(tag,cls,txt){var e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e;}
 function shuffle(a){a=a.slice();for(var i=a.length-1;i>0;i--){var j=Math.floor(Math.random()*(i+1));var t=a[i];a[i]=a[j];a[j]=t;}return a;}
 function range(n){var r=[];for(var i=0;i<n;i++)r.push(i);return r;}

 function pick(o){
  o=o||{};
  return new Promise(function(resolve){
   css();
   var mount=o.mount;
   if(!mount){resolve(null);return;}
   var count=Math.max(1,o.count||3), labels=o.labels||[], deckLen=Math.max(count,o.deckLen||78);
   var fanN=FAN_N;
   var order=[],cards=[],picks=[],locked=false,finished=false,usedAuto=false,timers=[],ro=null;

   var root=el('div','hpk'+(BACK_IMG?' hpk-img':''));
   root.setAttribute('role','group');root.setAttribute('aria-label','카드 고르기');
   if(BACK_IMG) root.style.setProperty('--hpk-back','url("'+BACK_IMG.replace(/"/g,'%22')+'")');
   root.appendChild(el('div','hpk-title',o.title||'마음속으로 질문을 떠올리며, 끌리는 카드를 골라 보세요'));
   root.appendChild(el('div','hpk-sub',o.sub||'카드를 한 장씩 눌러 아래 칸에 담아 주세요. 고르기 어려우면 ‘알아서 뽑기’를 눌러도 돼요.'));
   var left=el('div','hpk-left');root.appendChild(left);
   var sr=el('div','hpk-sr');sr.setAttribute('aria-live','polite');root.appendChild(sr);
   var fan=el('div','hpk-fan');root.appendChild(fan);
   var slotsEl=el('div','hpk-slots');root.appendChild(slotsEl);
   var act=el('div','hpk-act');root.appendChild(act);
   var autoBtn=el('button','hpk-btn hpk-main','알아서 뽑기');autoBtn.type='button';act.appendChild(autoBtn);
   var resetBtn=el('button','hpk-btn','다시 섞기');resetBtn.type='button';act.appendChild(resetBtn);
   var backBtn=null;
   if(o.backText){backBtn=el('button','hpk-btn hpk-back',o.backText);backBtn.type='button';act.appendChild(backBtn);}

   var old=mount.querySelector('.hpk');if(old) old.remove();
   mount.appendChild(root);

   function later(fn,ms){var t=setTimeout(fn,ms);timers.push(t);return t;}

   function updateLeft(){
    var rem=count-picks.length;
    left.textContent='';
    if(rem>0){left.appendChild(el('b',null,String(rem)));left.appendChild(el('span',null,'장 남음'));sr.textContent=rem+'장 남음';}
    else{left.appendChild(el('span',null,'카드를 모두 골랐어요'));sr.textContent='카드를 모두 골랐어요';}
    var slots=slotsEl.children;
    for(var i=0;i<slots.length;i++){
     slots[i].classList.toggle('on',i<picks.length);
     slots[i].classList.toggle('next',i===picks.length);
    }
   }

   /* 부채꼴 배치: 남은 카드를 같은 호 위에 다시 펼침 (남을수록 간격이 넓어져 누르기 쉬워짐) */
   function layout(){
    var W=fan.clientWidth||340;
    var cw=Math.max(54,Math.min(76,Math.round(W*0.2))),ch=Math.round(cw*RATIO),R=Math.round(ch*2.1),pad=14;
    var half=W/2-3,thMax=0,deg,t;
    for(deg=38;deg>=8;deg--){t=deg*Math.PI/180;if(R*Math.sin(t)+(cw/2)*Math.cos(t)<=half){thMax=t;break;}}
    if(!thMax) thMax=8*Math.PI/180;
    var alive=cards.filter(function(c){return !c.picked;});
    var n=alive.length;
    var step=n>1?Math.min(2*thMax/(n-1),9*Math.PI/180):0;
    var ymin=R,r=R-ch,i;
    cards.forEach(function(c){
     c.btn.style.width=cw+'px';c.btn.style.height=ch+'px';
     c.btn.style.left=(W/2-cw/2)+'px';c.btn.style.top=pad+'px';
     c.btn.style.transformOrigin='50% '+R+'px';
    });
    alive.forEach(function(c,k){
     var th=(k-(n-1)/2)*step;
     c.btn.style.transform='rotate('+th+'rad)';
     var a=Math.abs(th),y=r*Math.cos(a)-(cw/2)*Math.sin(a);
     if(y<ymin) ymin=y;
    });
    if(!n) ymin=r;
    fan.style.height=Math.ceil(R-ymin+pad+6)+'px';
   }

   function buildFan(){
    /* 화면이 좁으면 카드를 덜 펼쳐서, 겹친 카드의 보이는 폭(손가락이 닿는 폭)을 지킴 */
    var Wn=fan.clientWidth||340;
    fanN=Math.min(deckLen,Math.max(Math.max(count+6,10),Math.min(FAN_N,Math.round(Wn/28))));
    order=shuffle(range(deckLen));
    fan.textContent='';cards=[];
    for(var k=0;k<fanN;k++){
     (function(k){
      var b=el('button','hpk-c');b.type='button';
      b.setAttribute('aria-label','카드 '+(k+1)+'번 고르기');
      b.appendChild(el('span','hpk-c-in'));
      var c={k:k,deckIdx:order[k],btn:b,picked:false};
      b.addEventListener('click',function(){take(c,false);});
      fan.appendChild(b);cards.push(c);
     })(k);
    }
    slotsEl.textContent='';
    for(var s=0;s<count;s++){
     var sl=el('div','hpk-slot'),sc=el('div','hpk-slot-card');
     sc.appendChild(el('span','hpk-no',String(s+1)));
     sl.appendChild(sc);
     sl.appendChild(el('div','hpk-lab',labels[s]||(String(s+1)+'번째 카드')));
     slotsEl.appendChild(sl);
    }
    picks=[];updateLeft();layout();
   }

   function take(c,viaAuto){
    if(finished||c.picked||picks.length>=count) return;
    if(locked&&!viaAuto) return;
    c.picked=true;c.btn.classList.add('hpk-out');c.btn.tabIndex=-1;
    picks.push(c.deckIdx);
    var sc=slotsEl.children[picks.length-1].querySelector('.hpk-slot-card');
    if(sc) sc.appendChild(el('span','hpk-slot-back'));
    updateLeft();layout();
    if(picks.length>=count) finish();
   }

   function finish(){
    if(finished) return;
    finished=true;locked=true;
    autoBtn.disabled=true;resetBtn.disabled=true;if(backBtn)backBtn.disabled=true;
    later(function(){cleanup();resolve({indices:picks.slice(),auto:usedAuto});},560);
   }

   function cleanup(){
    timers.forEach(clearTimeout);timers=[];
    if(ro){try{ro.disconnect();}catch(e){}ro=null;}
    window.removeEventListener('resize',onResize);
    if(root.parentNode) root.parentNode.removeChild(root);
   }

   var rz=null;
   function onResize(){clearTimeout(rz);rz=setTimeout(layout,80);}
   window.addEventListener('resize',onResize);
   if(typeof ResizeObserver==='function'){try{ro=new ResizeObserver(function(){onResize();});ro.observe(fan);}catch(e){ro=null;}}

   autoBtn.addEventListener('click',function(){
    if(locked||finished) return;
    locked=true;usedAuto=true;
    autoBtn.disabled=true;resetBtn.disabled=true;
    var step=function(){
     if(picks.length>=count||finished) return;
     var alive=cards.filter(function(c){return !c.picked;});
     if(!alive.length) return;
     take(alive[Math.floor(Math.random()*alive.length)],true);
     if(picks.length<count) later(step,260);
    };
    step();
   });
   resetBtn.addEventListener('click',function(){if(locked||finished) return;buildFan();});
   if(backBtn) backBtn.addEventListener('click',function(){if(finished) return;finished=true;cleanup();resolve(null);});

   buildFan();
   try{root.scrollIntoView({behavior:'smooth',block:'start'});}catch(e){}
  });
 }

 window.HoHoPicker={pick:pick,version:'20261220a'};
})();
