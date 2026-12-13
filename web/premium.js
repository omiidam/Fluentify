/* Fluentify Premium و بازارچه، در صفحه.
 * سرور مرجع است. این ماژول قفل‌ها، شمار توکن، دکمهٔ «+» و بازارچه را می‌کشد.
 * هیچ‌وقت قفل باز نمی‌کند و توکن نمی‌دهد.
 * رایگان: دو بخش اول از هر گروه. گفتگو: روزی ۵ برای رایگان، ۲۵ برای پریمیوم.
 * بازارچه داخل تنظیمات است و همهٔ متن آن فارسی است. اول دو بلوک دیده می‌شود:
 * خرید اشتراک و خرید توکن. کاربر پریمیوم فقط بلوک خرید توکن را می‌بیند.
 */
const Premium = (() => {
  const KEY = 'fluentify.entitlement.v1';
  const API = '/api/v1/me/entitlement';
  const LOCK_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="10.5" width="14" height="9.5" rx="2.4"/><path d="M8.2 10.5V8a3.8 3.8 0 0 1 7.6 0v2.5"/></svg>';
  const LOCK_BADGE = '<span class="lockbadge" aria-hidden="true">' + LOCK_SVG + '<span>Premium</span></span>';
  const PACK_IMG = {25:'brand/market-25.jpg',50:'brand/market-50.jpg',100:'brand/market-100.jpg',500:'brand/market-500.jpg',1000:'brand/market-1000.jpg'};
  const PACK_FA_PRICE = {
    25:'۲۰ هزار تومان',
    50:'۳۸ هزار تومان',
    100:'۷۵ هزار تومان',
    500:'۳۵۰ هزار تومان',
    1000:'۶۷۰ هزار تومان'};
  const SUB_FA_PRICE = {
    30:'۲۵۰٬۰۰۰ تومان',
    90:'۷۳۰ هزار تومان',
    180:'۱٬۴۰۰٬۰۰۰ تومان',
    365:'۲٬۴۰۰٬۰۰۰ تومان'};
  const SUB_FA_LABEL = {
    30:'ماهیانه',
    90:'۳ ماهه',
    180:'۶ ماهه',
    365:'۱ ساله'};
  let ent = null;

  function readCache(){try{const r=localStorage.getItem(KEY);return r?JSON.parse(r):null}catch(e){return null}}
  function writeCache(v){try{localStorage.setItem(KEY,JSON.stringify(v))}catch(e){}}
  function freeShape(){return{tier:'free',premium:false,developer:false,sections:{vocabulary:'limited',grammar:'limited'},free_open_per_group:2,chat:{allowance:5,daily_allowance:5,bought:0,used:0,remaining:5,daily_remaining:5,exhausted:false},market:{token_packs:[{tokens:25,price_toman:20000},{tokens:50,price_toman:38000},{tokens:100,price_toman:75000},{tokens:500,price_toman:350000},{tokens:1000,price_toman:670000}],subscriptions:[{days:30,months:1,price_toman:250000},{days:90,months:3,price_toman:730000},{days:180,months:6,price_toman:1400000},{days:365,months:12,price_toman:2400000}],subscription:{price_toman:250000,days:30},payment_open:false,payment_provider:'zibal'}}}
  async function fetchEntitlement(){
    try{if(window.Cloud&&Cloud.enabled&&Cloud.request){const d=await Cloud.request('/me/entitlement',{});if(d&&d.entitlement)return d.entitlement}}catch(e){}
    try{const r=await fetch(API,{credentials:'include',headers:{'Accept':'application/json'}});if(!r.ok)return null;const d=await r.json();return(d&&d.data&&d.data.entitlement)||null}catch(e){return null}
  }
  function tierOf(e){if(!e)return'free';return e.tier||(e.premium?'premium':'free')}
  function isPremium(){const t=tierOf(ent);return t==='premium'||t==='developer'}
  function isKids(){return document.body&&document.body.classList.contains('kids')}
  function faNum(n){return String(n).replace(/[0-9]/g,d=>'۰۱۲۳۴۵۶۷۸۹'[+d])}
  /* The chat draft survives a trip to the market (and a payment round
     trip): kept in session storage, restored into the box, never sent. */
  const DRAFT_KEY='fluentify.chatdraft.v1';
  function saveDraft(t){try{if(String(t||'').trim())sessionStorage.setItem(DRAFT_KEY,String(t));else sessionStorage.removeItem(DRAFT_KEY)}catch(e){}}
  function readDraft(){try{return sessionStorage.getItem(DRAFT_KEY)||''}catch(e){return ''}}
  function clearDraft(){try{sessionStorage.removeItem(DRAFT_KEY)}catch(e){}}

  function paintVocabLocks(){
    if(isKids())return;
    if(isPremium()){
      document.querySelectorAll('#vpanel .vldom.is-locked').forEach((card)=>{
        card.classList.remove('is-locked');card.removeAttribute('data-locked');
        card.querySelectorAll('.lockbadge').forEach(n=>n.remove());
        const l=card.getAttribute('aria-label');if(l&&l.endsWith(' \u2014 Premium'))card.setAttribute('aria-label',l.slice(0,-10));
      });
      return;
    }
    document.querySelectorAll('#vpanel .vldom[data-locked="true"]').forEach((card)=>{
      if(card.querySelector('.lockbadge'))return;
      const b=document.createElement('span');b.innerHTML=LOCK_BADGE;const n=b.firstChild;if(n)card.appendChild(n);
      card.setAttribute('aria-label',(card.querySelector('.vldomt')?.textContent||'بخش')+' — Premium');
    });
  }
  function paintGrammarLocks(){
    if(isKids())return;
    if(isPremium()){
      document.querySelectorAll('#gpanel .gbtn.is-locked').forEach((card)=>{
        card.classList.remove('is-locked');card.removeAttribute('data-locked');
        card.querySelectorAll('[aria-label]').forEach(a=>{const l=a.getAttribute('aria-label');if(l&&l.endsWith(' \u2014 Premium'))a.setAttribute('aria-label',l.slice(0,-10))});
        const top=card.querySelector('.gb-top');
        if(top){top.querySelectorAll('.lockbadge').forEach(n=>n.remove());if(!top.querySelector('.gb-open')){const s=document.createElement('span');s.className='gb-open';s.setAttribute('aria-hidden','true');s.textContent='\u203a';top.appendChild(s)}}
        card.querySelectorAll('.gmain .fa').forEach(f=>{if((f.textContent||'').includes('قفل است'))f.remove()});
      });
      return;
    }
    document.querySelectorAll('#gpanel [data-locked="true"]').forEach((card)=>{
      if(card.querySelector('.lockbadge'))return;
      const main=card.querySelector('.gmain');if(!main)return;
      const top=main.querySelector('.gb-top');if(!top)return;
      const b=document.createElement('span');b.innerHTML=LOCK_BADGE;const n=b.firstChild;if(n)top.appendChild(n);
      const open=main.querySelector('.gb-open');if(open)open.remove();
    });
  }
  function onLockedClick(ev){
    if(isKids()||isPremium())return;
    const v=ev.target.closest&&ev.target.closest('#vpanel .vldom[data-locked="true"]');
    const g=ev.target.closest&&ev.target.closest('#gpanel [data-locked="true"]');
    if(!v&&!g)return;
    ev.preventDefault();ev.stopPropagation();
    open(g?'grammar':'vocabulary');
  }

  function paintChat(){
    const chat=ent&&ent.chat;if(!chat)return;
    if(typeof Seed!=='undefined'&&Seed.sync)Seed.sync(chat);
    document.documentElement.dataset.chatTokens=String(chat.allowance);
    paintReturn(chat);
    restoreDraft();
    paintPlus();
  }
  function paintReturn(chat){
    const el=document.getElementById('prem-return');if(!el)return;
    if(isPremium()||isKids()){el.hidden=true;el.textContent='';return}
    const left=chat.remaining!=null?chat.remaining:chat.daily_remaining;
    const bought=chat.bought||0;
    const reset=chat.reset_at||'';
    let when='';
    if(reset){const d=new Date(reset);if(!isNaN(d)){const hh=String(d.getHours()).padStart(2,'0');const mm=String(d.getMinutes()).padStart(2,'0');when=hh+':'+mm}}
    if(left==null||!when&&!chat.exhausted){el.hidden=true;return}
    const parts=[];
    if(bought>0)parts.push('توکن خریده‌شده: '+faNum(bought));
    if(when&&chat.daily_remaining!=null&&chat.daily_remaining<=0&&bought<=0)parts.push('توکن رایگان در '+faNum(when)+' برمی‌گردد');
    else if(when)parts.push('توکن رایگان در '+faNum(when)+' تازه می‌شود');
    if(!parts.length){el.hidden=true;return}
    el.innerHTML=parts.map((p,i)=>i===parts.length-1?('<b>'+p+'</b>'):p).join(' · ');
    el.hidden=false;
  }
  function restoreDraft(){
    if(isKids())return;
    const box=document.getElementById('input');if(!box)return;
    const d=readDraft();
    if(d&&!String(box.value||'').trim())box.value=d;
  }
  function paintPlus(){
    if(isKids())return;
    let meter=document.getElementById('seedmeter');if(!meter)return;
    let wrap=meter.parentElement;
    if(!wrap||!wrap.classList.contains('seedwrap')){
      wrap=document.createElement('span');wrap.className='seedwrap';
      meter.parentNode.insertBefore(wrap,meter);wrap.appendChild(meter);
    }
    if(!wrap.querySelector('.seedplus')){
      const b=document.createElement('button');b.type='button';b.className='seedplus';b.textContent='+';
      b.setAttribute('aria-label','بازکردن بازارچه');
      b.title='بازارچه';
      b.addEventListener('click',(e)=>{e.preventDefault();e.stopPropagation();openMarket('plus')});
      wrap.appendChild(b);
    }
  }
  function paint(){if(!ent)return;document.documentElement.dataset.tier=tierOf(ent);document.documentElement.dataset.premium=isPremium()?'1':'0';paintChat();paintVocabLocks();paintGrammarLocks();const r=document.getElementById('mkt-root');if(r)paintStore(r,r.dataset.view||'root');document.dispatchEvent(new CustomEvent('fluentify:entitlement',{detail:{tier:tierOf(ent),entitlement:ent}}))}
  function apply(next,cached){if(!next)return;ent=next;if(!cached)writeCache({at:Date.now(),entitlement:next});paint()}
  async function load(){
    const fresh=await fetchEntitlement();
    if(fresh){apply(fresh,false);return ent}
    const c=readCache();
    if(c&&c.entitlement){const e=c.entitlement;const until=e.expires_at?Date.parse(e.expires_at):0;if(!e.premium||!until||until>Date.now()){apply(e,true);return ent}}
    apply(freeShape(),false);return ent;
  }

  function packs(){const m=(ent&&ent.market)||{};const list=m.token_packs||freeShape().market.token_packs;return list.slice().sort((a,b)=>a.tokens-b.tokens)}
  function bestTokens(){let best=25,bp=Infinity;packs().forEach(p=>{const per=p.price_toman/p.tokens;if(per<bp){bp=per;best=p.tokens}});return best}
  function chatNow(){return (ent&&ent.chat)||{}}

  /* ---- بازارچه ---------------------------------------------------------- */
  function balanceChips(){
    const chat=chatNow();
    const daily=chat.daily_allowance!=null?chat.daily_allowance:(isPremium()?25:5);
    const bought=chat.bought||0;
    const left=chat.remaining!=null?chat.remaining:daily;
    let h='<div class="prem-bal"><span>توکن امروز: '+faNum(daily)+'</span><span>توکن خریده‌شده: '+faNum(bought)+'</span><span>ماندهٔ اکنون: '+faNum(left)+'</span></div>';
    if(!isPremium()&&chat.reset_at){const d=new Date(chat.reset_at);if(!isNaN(d)){const hh=String(d.getHours()).padStart(2,'0');const mm=String(d.getMinutes()).padStart(2,'0');h+='<p class="prem-return" dir="rtl" lang="fa">توکن رایگان در <b>'+faNum(hh+':'+mm)+'</b> برمی‌گردد.</p>'}}
    return h;
  }

  /* First screen inside بازارچه: exactly two blocks. A paid account gets
     only خرید توکن; خرید اشتراک exists for free accounts only. */
  function storeHomeMarkup(){
    let h='<div class="mkt-home" dir="rtl" lang="fa">';
    h+=balanceChips();
    if(!isPremium()){
      h+='<button type="button" class="mkt-block" data-mkt-view="subscription"><img src="brand/market-subscription.jpg" alt=""><span class="mkt-blockt"><b>خرید اشتراک</b><small>همهٔ بخش‌های واژگان و همهٔ درس‌های گرامر باز می‌شوند. گفتگو روزی ۲۵ توکن می‌شود.</small></span><span class="mkt-chev" aria-hidden="true">‹</span></button>';
    }
    h+='<button type="button" class="mkt-block" data-mkt-view="tokens"><img src="brand/market-100.jpg" alt=""><span class="mkt-blockt"><b>خرید توکن</b><small>توکن بیشتر برای گفتگو. توکن‌های خریده‌شده هیچ‌وقت تمام نمی‌شوند.</small></span><span class="mkt-chev" aria-hidden="true">‹</span></button>';
    h+='</div>';
    return h;
  }

  function subscriptionMarkup(){
    const m=(ent&&ent.market)||{};
    const list=(m.subscriptions&&m.subscriptions.length?m.subscriptions:freeShape().market.subscriptions).slice().sort((a,b)=>a.days-b.days);
    let bestSub=365,bp=Infinity;
    list.forEach(p=>{const per=p.price_toman/(p.days||30);if(per<bp){bp=per;bestSub=p.days}});
    let h='<div class="mkt-page" dir="rtl" lang="fa">';
    h+='<img class="mkt-sub-img" src="brand/market-subscription.jpg" alt="">';
    h+='<div class="mkt-list">';
    list.forEach(p=>{
      const label=SUB_FA_LABEL[p.days]||faNum(p.months||1)+' ماهه';
      const price=SUB_FA_PRICE[p.days]||faNum(p.price_toman)+' تومان';
      h+='<button type="button" class="mkt-row" data-kind="subscription" data-days="'+p.days+'"><img src="brand/market-subscription.jpg" alt=""><span><span class="mkt-t">اشتراک '+label+(p.days===bestSub?'<span class="mkt-best">به صرفه ترین</span>':'')+'</span></span><span class="mkt-p"><b>'+price+'</b></span></button>';
    });
    h+='</div>';
    h+='</div>';
    return h;
  }

  function tokensMarkup(){
    let h='<div class="mkt-page" dir="rtl" lang="fa">';
    h+=balanceChips();
    h+='<div class="mkt-list">';
    const best=bestTokens();
    packs().forEach(p=>{
      const img=PACK_IMG[p.tokens]||'brand/market-100.jpg';
      h+='<button type="button" class="mkt-row" data-kind="token_pack" data-tokens="'+p.tokens+'"><img src="'+img+'" alt=""><span><span class="mkt-t">'+faNum(p.tokens)+' توکن'+(p.tokens===best?'<span class="mkt-best">به صرفه ترین</span>':'')+'</span></span><span class="mkt-p"><b>'+(PACK_FA_PRICE[p.tokens]||faNum(p.price_toman)+' تومان')+'</b></span></button>';
    });
    h+='</div></div>';
    return h;
  }

  /* The one painter of بازارچه. Auth gives it #mkt-root and the view name;
     it fills the room and wires every button inside. */
  function paintStore(root,view){
    if(!root)return;
    const v=view==='subscription'&&!isPremium()?'subscription':(view==='tokens'?'tokens':'root');
    root.dataset.view=v;
    root.innerHTML=v==='subscription'?subscriptionMarkup():(v==='tokens'?tokensMarkup():storeHomeMarkup());
    root.querySelectorAll('[data-mkt-view]').forEach(btn=>{
      btn.addEventListener('click',()=>goStore(btn.dataset.mktView));
    });
    root.querySelectorAll('.mkt-row').forEach(btn=>{
      btn.addEventListener('click',()=>buy(btn.dataset.kind,btn.dataset.tokens?Number(btn.dataset.tokens):0,btn,root,btn.dataset.days?Number(btn.dataset.days):0));
    });
    const back=document.createElement('button');
    back.type='button';back.className='mkt-back';back.textContent='بازگشت به بازارچه';
    back.addEventListener('click',()=>goStore('root'));
    root.prepend(back);
    if(v==='root')back.hidden=true;
  }

  function goStore(view){
    try{
      if(window.Auth&&window.Auth.openStore){window.Auth.openStore(view);return}
    }catch(e){}
    const r=document.getElementById('mkt-root');if(r)paintStore(r,view);
  }

  /* The + button and locked cards land inside بازارچه, never in a sheet. */
  function openMarket(reason,view){
    try{const box=document.getElementById('input');if(box)saveDraft(box.value)}catch(e){}
    const v=view==='subscription'||view==='tokens'?view:'root';
    if(window.Auth&&window.Auth.openStore){
      window.Auth.openStore(v);
      const ac=document.getElementById('actoggle');
      const panel=document.getElementById('acpanel');
      if(panel&&!panel.classList.contains('open')&&ac)ac.click();
      return;
    }
    const ac=document.getElementById('actoggle');if(ac)ac.click();
  }
  function open(reason){
    if(reason==='chat')openMarket('chat','tokens');
    else openMarket(reason||'market','subscription');
  }

  async function buy(kind,tokens,btn,root,days){
    if(!root)return;
    let line=root.querySelector('[data-role="status"]');
    if(!line){
      line=document.createElement('p');
      line.className='prem-note-line';line.dataset.role='status';
      line.setAttribute('role','status');
      root.appendChild(line);
    }
    const signed=typeof Cloud!=='undefined'&&Cloud.enabled&&Cloud.signedIn&&Cloud.signedIn();
    if(!signed){
      line.dataset.tone='';line.textContent='اول وارد حساب شو، بعد دوباره انتخاب کن.';
      return;
    }
    if(btn)btn.setAttribute('aria-disabled','true');
    line.dataset.tone='';line.textContent='در حال آماده‌سازی پرداخت…';
    try{
      const body=kind==='subscription'?{kind:'subscription',subscription_days:days||30}:{kind:'token_pack',tokens:tokens};
      const data=await Cloud.request('/me/market/order',{method:'POST',body:body});
      const o=data&&data.order;
      const payUrl=data&&data.pay_url;
      if(payUrl){
        line.dataset.tone='ok';
        line.textContent='دارى به صفحهٔ پرداخت می‌روی. بعد از پرداخت، توکن یا اشتراکت خودکار اضافه می‌شود.';
        window.location.href=payUrl;
        return;
      }
      // No gateway session (payment not configured on this server): the
      // order stays pending and nothing is granted. Say so plainly.
      line.dataset.tone='';
      line.textContent='سفارش ثبت شد، ولی پرداخت آنلاین روی این سرور هنوز فعال نیست. هیچ مبلغی کم نشد و چیزی اضافه نمی‌شود.';
      load();
    }catch(e){
      line.dataset.tone='';line.textContent='سفارش ذخیره نشد. وقتی به اینترنت وصل شدی، دوباره تلاش کن.';
    }finally{if(btn)btn.removeAttribute('aria-disabled')}
  }

  async function init(){
    apply(freeShape(),true);
    document.addEventListener('click',onLockedClick,true);
    ['vpanel','gpanel'].forEach(id=>{
      const host=document.getElementById(id);
      if(host&&window.MutationObserver)new MutationObserver(()=>{paintVocabLocks();paintGrammarLocks()}).observe(host,{childList:true,subtree:true});
    });
    const chatBox=document.getElementById('input');
    if(chatBox)chatBox.addEventListener('input',()=>saveDraft(chatBox.value));
    const ac=document.getElementById('acbody');
    if(ac&&window.MutationObserver)new MutationObserver(()=>{
      const r=document.getElementById('mkt-root');
      if(r&&!r.innerHTML.trim())paintStore(r,r.dataset.view||'root');
    }).observe(ac,{childList:true,subtree:true});
    await load();
    paintPlus();paintVocabLocks();paintGrammarLocks();
    const reloadPanels=()=>{try{if(window.Grammar&&Grammar.load)Grammar.load()}catch(e){}try{if(window.AdultsUI&&AdultsUI.vocab&&AdultsUI.vocab.reload)AdultsUI.vocab.reload()}catch(e){}};
    document.addEventListener('fluentify:cloud-signed-in',()=>{load();reloadPanels()});
    document.addEventListener('fluentify:cloud-signed-out',()=>{reloadPanels()});
    document.addEventListener('fluentify:cloud-signed-out',()=>{apply(freeShape(),false);paintVocabLocks();paintGrammarLocks()});
    window.addEventListener('online',()=>{load()});
  }
  return{init,load,open,openMarket,paintStore,isPremium,tier:()=>tierOf(ent),entitlement:()=>ent,refresh:load,paintVocabLocks,paintGrammarLocks,clearDraft,saveDraft,readDraft};
})();
window.Premium = Premium;
if(document.readyState==='loading'){document.addEventListener('DOMContentLoaded',()=>{Premium.init()},{once:true})}else{setTimeout(()=>{Premium.init()},0)}
