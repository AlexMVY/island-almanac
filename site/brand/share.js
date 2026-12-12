// "Share" buttons: on phones, the share sheet with the day's picture (so it can go straight to an
// Instagram Story); otherwise the plain share sheet; otherwise copy the link.
async function share(b){
  const url=new URL(b.dataset.url||location.href,location.href).href, text=b.dataset.text||document.title;
  const say=t=>{const old=b.dataset.label||b.textContent;b.dataset.label=old;b.textContent=t;setTimeout(()=>{b.textContent=old},2200)};
  try{
    if(b.dataset.img&&navigator.canShare){
      const blob=await (await fetch(b.dataset.img)).blob();
      const file=new File([blob],"island-almanac.jpg",{type:blob.type||"image/jpeg"});
      if(navigator.canShare({files:[file]})){await navigator.share({files:[file],text:text+" "+url});return}
    }
    if(navigator.share){await navigator.share({title:"Island Almanac",text,url});return}
  }catch(e){if(e&&e.name==="AbortError")return}
  try{await navigator.clipboard.writeText(url);say("Link copied")}catch(e){say(url)}
}
document.addEventListener("click",ev=>{const b=ev.target.closest("[data-share]");if(b){ev.preventDefault();share(b)}});
