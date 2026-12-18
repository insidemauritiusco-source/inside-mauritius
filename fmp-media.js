(function(){'use strict';
const FEED='https://raw.githubusercontent.com/insidemauritiusco-source/fmp-no7-news/main/data/fmp-facebook-media.json';
const HOSTS=new Set(['facebook.com','www.facebook.com','m.facebook.com','youtube.com','www.youtube.com','youtu.be','tiktok.com','www.tiktok.com']);
function approvedItems(data,now=Date.now()){
 const result=[],seen=new Set();
 for(const entry of Array.isArray(data?.items)?data.items:[]){
  if(!entry||entry.approved!==true||typeof entry.caption!=='string'||!entry.caption.trim())continue;
  let url;try{url=new URL(entry.url)}catch{continue}
  if(url.protocol!=='https:'||url.username||url.password||url.port||!HOSTS.has(url.hostname))continue;
  if(typeof entry.date!=='string'||!/^\d{4}-\d{2}-\d{2}(?:T|$)/.test(entry.date))continue;
  const stamp=Date.parse(entry.date);if(!Number.isFinite(stamp)||stamp>now||seen.has(url.href))continue;
  seen.add(url.href);result.push({caption:entry.caption.trim().slice(0,220),url:url.href,stamp,kind:entry.kind==='video'?'Video':'Media'});
 }
 return result.sort((a,b)=>b.stamp-a.stamp).slice(0,30);
}
if(typeof module!=='undefined'&&module.exports){module.exports={approvedItems};return}
const grid=document.getElementById('fmpMediaGrid'),status=document.getElementById('fmpMediaStatus');if(!grid||!status)return;
let busy=false;
async function refresh(){
 if(busy)return;busy=true;
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),12000);
 try{
  const response=await fetch(FEED,{cache:'no-store',signal:controller.signal,credentials:'omit'});
  if(!response.ok)throw Error('Source unavailable');
  const items=approvedItems(await response.json()),fragment=document.createDocumentFragment();
  for(const item of items){
   const card=document.createElement('article');card.className='im-fmp-card';
   const date=document.createElement('small');date.textContent=item.kind+' · '+new Date(item.stamp).toLocaleDateString('en-GB',{timeZone:'Indian/Mauritius',dateStyle:'medium'})+' · FMP source';
   const title=document.createElement('h3');title.textContent=item.caption;
   const link=document.createElement('a');link.href=item.url;link.target='_blank';link.rel='noopener noreferrer';link.textContent='View original publication';
   card.append(date,title,link);fragment.append(card);
  }
  grid.replaceChildren(fragment);status.textContent=items.length?'Authorised FMP publications · dates from source.':'No authorised FMP media publications are available yet.';
 }catch{status.textContent=grid.childElementCount?'Feed temporarily unavailable · showing previously loaded publications.':'FMP media feed temporarily unavailable.'}
 finally{clearTimeout(timer);busy=false}
}
refresh();setInterval(()=>{if(!document.hidden)refresh()},3600000);
})();
