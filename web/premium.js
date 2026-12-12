/* Fluentify Premium + Market, in the page.
 * Server is the authority. This draws locks, the token count, the + button,
 * and the market page. It never unlocks and never grants tokens.
 * Free: first two per group open. Chat: 5/day free, 25/day premium.
 * Market: free sees subscription + tokens. Premium sees tokens only.
 */
const Premium = (() => {
  const KEY = 'fluentify.entitlement.v1';
  const API = '/api/v1/me/entitlement';
  const LOCK_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="10.5" width="14" height="9.5" rx="2.4"/><path d="M8.2 10.5V8a3.8 3.8 0 0 1 7.6 0v2.5"/></svg>';
  const LOCK_BADGE = '<span class="vldomlock" aria-hidden="true">' + LOCK_SVG + '<span>Premium</span></span>';
  const PACK_IMG = {25:'brand/market-25.jpg',50:'brand/market-50.jpg',100:'brand/market-100.jpg',500:'brand/market-500.jpg',1000:'brand/market-1000.jpg'};
  const PACK_FA = {
    25:'\u06f2\u06f0 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0646',
    50:'\u06f3\u06f8 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0646',
    100:'\u06f7\u06f5 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0646',
    500:'\u06f3\u06f5\u06f0 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0646',
    1000:'\u06f6\u06f7\u06f0 \u0647\u0632\u0627\u0631 \u062a\u0648\u0645\u0646'};
  const PACK_EN_PRICE = {25:'20,000 Toman',50:'38,000 Toman',100:'75,000 Toman',500:'350,000 Toman',1000:'670,000 Toman'};
  let ent = null, sheetEl = null, lastFocus = null;

  function readCache(){try{const r=localStorage.getItem(KEY);return r?JSON.parse(r):null}catch(e){return null}}
  function writeCache(v){try{localStorage.setItem(KEY,JSON.stringify(v))}catch(e){}}
  function freeShape(){return{tier:'free',premium:false,developer:false,sections:{vocabulary:'limited',grammar:'limited'},free_open_per_group:2,chat:{allowance:5,daily_allowance:5,bought:0,used:0,remaining:5,daily_remaining:5,exhausted:false},market:{token_packs:[{tokens:25,price_toman:20000},{tokens:50,price_toman:38000},{tokens:100,price_toman:75000},{tokens:500,price_toman:350000},{tokens:1000,price_toman:670000}],payment_open:false}}}
  async function fetchEntitlement(){
    try{if(window.Cloud&&Cloud.enabled&&Cloud.request){const d=await Cloud.request('/me/entitlement',{});if(d&&d.entitlement)return d.entitlement}}catch(e){}
    try{const r=await fetch(API,{credentials:'include',headers:{'Accept':'application/json'}});if(!r.ok)return null;const d=await r.json();return(d&&d.data&&d.data.entitlement)||null}catch(e){return null}
  }
  function tierOf(e){if(!e)return'free';return e.tier||(e.premium?'premium':'free')}
  function isPremium(){const t=tierOf(ent);return t==='premium'||t==='developer'}
  function isKids(){return document.body&&document.body.classList.contains('kids')}
  function faNum(n){return String(n).replace(/[0-9]/g,d=>'\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9'[+d])}

  function paintVocabLocks(){
    if(isKids())return;
    document.querySelectorAll('#vpanel .vldom[data-locked="true"]').forEach((card)=>{
      if(isPremium()){card.removeAttribute('data-locked');return}
      if(card.querySelector('.vldomlock'))return;
      const b=document.createElement('span');b.innerHTML=LOCK_BADGE;const n=b.firstChild;if(n)card.appendChild(n);
      card.setAttribute('aria-label',(card.querySelector('.vldomt')?.textContent||'Domain')+' — Premium');
    });
  }
  function paintGrammarLocks(){
    if(isKids())return;
    document.querySelectorAll('#gpanel [data-locked="true"]').forEach((card)=>{
      if(isPremium()){card.removeAttribute('data-locked');return}
      if(card.querySelector('.vldomlock'))return;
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
    paintPlus();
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
      b.setAttribute('aria-label','Open market — \u0628\u0627\u0632\u0627\u0631');
      b.title='Open market — \u0628\u0627\u0632\u0627\u0631';
      b.addEventListener('click',(e)=>{e.preventDefault();e.stopPropagation();openMarket('plus')});
      wrap.appendChild(b);
    }
  }
  function paint(){if(!ent)return;document.documentElement.dataset.tier=tierOf(ent);document.documentElement.dataset.premium=isPremium()?'1':'0';paintChat();paintVocabLocks();paintGrammarLocks();document.dispatchEvent(new CustomEvent('fluentify:entitlement',{detail:{tier:tierOf(ent),entitlement:ent}}))}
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

  function marketMarkup(reason){
    const paid=isPremium();
    const chat=ent&&ent.chat?ent.chat:{};
    const daily=chat.daily_allowance!=null?chat.daily_allowance:(paid?25:5);
    const bought=chat.bought||0;
    const left=chat.remaining!=null?chat.remaining:daily;
    let h='<div class="prem-card" role="document">';
    h+='<div class="prem-head"><button type="button" class="prem-x" aria-label="Close">\u00d7</button>';
    h+='<span class="prem-seal">'+LOCK_SVG+'</span><h2 id="premTitle">Fluentify Market</h2>';
    h+='<p>'+(paid?'Buy more chat tokens. Tokens never expire.':'Premium opens every Vocabulary domain and Grammar lesson. Tokens never expire.')+'</p></div>';
    h+='<div class="prem-body">';
    if(reason==='chat')h+='<p class="prem-why">Your chat tokens for today are finished. Buy tokens or go Premium.</p>';
    else if(reason==='vocabulary'||reason==='grammar')h+='<p class="prem-why">Free accounts open the first two in each group. Premium opens everything.</p>';
    else h+='<p class="prem-why">'+(paid?'You have Premium. Buy extra tokens when the daily 25 are not enough.':'Choose Premium for full access, or buy tokens for more chat.')+'</p>';
    h+='<div class="prem-bal"><span>Daily: '+daily+'</span><span>Bought: '+bought+'</span><span>Left now: '+left+'</span></div>';
    if(!paid){
      h+='<img class="mkt-sub-img" src="brand/market-subscription.jpg" alt="">';
      h+='<div class="mkt-list"><button type="button" class="mkt-row" data-kind="subscription"><img src="brand/market-subscription.jpg" alt=""><span><span class="mkt-t">Fluentify Premium</span><span class="mkt-d" style="display:block">Every Vocabulary domain. Every Grammar lesson. 25 chat tokens a day.</span></span><span class="mkt-p"><b>Go Premium</b><small>see price at checkout</small></span></button></div>';
    }
    h+='<div class="mkt-list">';
    const best=bestTokens();
    packs().forEach(p=>{
      const img=PACK_IMG[p.tokens]||'brand/market-100.jpg';
      const per=(p.price_toman/p.tokens).toFixed(0);
      h+='<button type="button" class="mkt-row" data-kind="token_pack" data-tokens="'+p.tokens+'"><img src="'+img+'" alt=""><span><span class="mkt-t">'+p.tokens+' tokens'+(p.tokens===best?'<span class="mkt-best">BEST VALUE</span>':'')+'</span><span class="mkt-d" style="display:block">'+p.tokens+' extra chat messages. Never expire. \u00b7 '+per+' Toman each</span></span><span class="mkt-p"><b>'+(PACK_EN_PRICE[p.tokens]||(p.price_toman.toLocaleString()+' Toman'))+'</b><small>'+(PACK_FA[p.tokens]||'')+'</small></span></button>';
    });
    h+='</div>';
    h+='<p class="prem-fa">\u0628\u0627 \u062d\u0633\u0627\u0628 \u0631\u0627\u06cc\u06af\u0627\u0646 \u0641\u0642\u0637 \u062f\u0648 \u0628\u062e\u0634 \u0627\u0632 \u0647\u0631 \u06af\u0631\u0648\u0647 \u0628\u0627\u0632 \u0627\u0633\u062a. \u067e\u0631\u06cc\u0645\u06cc\u0648\u0645 \u0647\u0645\u0647 \u0686\u06cc\u0632 \u0631\u0627 \u0628\u0627\u0632 \u0645\u06cc\u06a9\u0646\u062f. \u062a\u0648\u06a9\u0646\u200c\u0647\u0627 \u0627\u0646\u0642\u0636\u0627 \u0646\u062f\u0627\u0631\u0646\u062f.</p>';
    h+='<div class="prem-row"><button type="button" class="prem-close">Not now</button></div>';
    h+='<p class="prem-note-line" data-role="status">Online payment is not open yet. Choose a pack and we save your order. No charge happens here.</p>';
    h+='</div></div>';
    return h;
  }

  function openSheet(reason,market){
    if(!sheetEl){
      sheetEl=document.createElement('div');sheetEl.className='prem-sheet';sheetEl.hidden=true;
      sheetEl.setAttribute('role','dialog');sheetEl.setAttribute('aria-modal','true');sheetEl.setAttribute('aria-labelledby','premTitle');
      document.body.appendChild(sheetEl);
      sheetEl.addEventListener('click',(ev)=>{if(ev.target===sheetEl)close()});
      document.addEventListener('keydown',(ev)=>{if(sheetEl&&!sheetEl.hidden&&ev.key==='Escape'){ev.stopPropagation();close()}},true);
    }
    sheetEl.innerHTML=marketMarkup(reason);
    const x=sheetEl.querySelector('.prem-x');if(x)x.addEventListener('click',close);
    const c=sheetEl.querySelector('.prem-close');if(c)c.addEventListener('click',close);
    sheetEl.querySelectorAll('.mkt-row').forEach(btn=>{
      btn.addEventListener('click',()=>buy(btn.dataset.kind,btn.dataset.tokens?Number(btn.dataset.tokens):0,btn));
    });
    lastFocus=document.activeElement;
    sheetEl.hidden=false;
    const f=sheetEl.querySelector('.prem-close');if(f)f.focus();
    void market;
  }
  function open(reason){openSheet(reason,false)}
  function openMarket(reason){openSheet(reason||'market',true)}
  function close(){if(!sheetEl)return;sheetEl.hidden=true;if(lastFocus&&lastFocus.focus)lastFocus.focus()}

  async function buy(kind,tokens,btn){
    if(!sheetEl)return;
    const line=sheetEl.querySelector('[data-role="status"]');
    if(typeof Cloud==='undefined'||!Cloud.enabled||!Cloud.signedIn||!Cloud.signedIn()){
      line.dataset.tone='';line.textContent='Sign in first, then choose again.';
      const ac=document.getElementById('actoggle');if(ac){close();ac.click()}return;
    }
    if(btn)btn.setAttribute('aria-disabled','true');
    line.dataset.tone='';line.textContent='Saving your order\u2026';
    try{
      const body=kind==='subscription'?{kind:'subscription'}:{kind:'token_pack',tokens:tokens};
      const data=await Cloud.request('/me/market/order',{method:'POST',body:body});
      const o=data&&data.order;
      line.dataset.tone='ok';
      if(o&&o.id)line.textContent='Order saved ('+o.id+'). Online payment is not open yet. We contact you to finish. Nothing is charged here.';
      else line.textContent='Order saved. Online payment is not open yet. Nothing is charged here.';
      if(kind==='subscription'){
        try{await Cloud.request('/me/upgrade-request',{method:'POST',body:{note:'market subscription order'}})}catch(e){}
      }
    }catch(e){
      line.dataset.tone='';line.textContent='The order did not save. Try again when you are online.';
    }finally{if(btn)btn.removeAttribute('aria-disabled')}
  }

  async function init(){
    apply(freeShape(),true);
    document.addEventListener('click',onLockedClick,true);
    ['vpanel','gpanel'].forEach(id=>{
      const host=document.getElementById(id);
      if(host&&window.MutationObserver)new MutationObserver(()=>{paintVocabLocks();paintGrammarLocks()}).observe(host,{childList:true,subtree:true});
    });
    await load();
    paintPlus();paintVocabLocks();paintGrammarLocks();
    document.addEventListener('fluentify:cloud-signed-in',()=>{load()});
    document.addEventListener('fluentify:cloud-signed-out',()=>{apply(freeShape(),false);paintVocabLocks();paintGrammarLocks()});
    window.addEventListener('online',()=>{load()});
  }
  return{init,load,open,openMarket,close,isPremium,tier:()=>tierOf(ent),entitlement:()=>ent,refresh:load,paintVocabLocks,paintGrammarLocks};
})();
window.Premium = Premium;
if(document.readyState==='loading'){document.addEventListener('DOMContentLoaded',()=>{Premium.init()},{once:true})}else{setTimeout(()=>{Premium.init()},0)}
