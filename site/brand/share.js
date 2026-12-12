// Sharing. [data-share] buttons share straight away; [data-preview] buttons first show the picture
// that will be shared. On phones the share sheet gets the picture itself (so it can go straight to an
// Instagram Story); otherwise the plain share sheet; otherwise the link is copied.
async function shareIt(d, say) {
  const url = new URL(d.url || location.href, location.href).href, text = d.text || document.title;
  try {
    if (d.img && navigator.canShare) {
      const blob = await (await fetch(d.img)).blob();
      const file = new File([blob], "island-almanac.jpg", { type: blob.type || "image/jpeg" });
      if (navigator.canShare({ files: [file] })) { await navigator.share({ files: [file], text: text + " " + url }); return; }
    }
    if (navigator.share) { await navigator.share({ title: "Island Almanac", text, url }); return; }
  } catch (e) { if (e && e.name === "AbortError") return; }
  try { await navigator.clipboard.writeText(url); say("Link copied"); } catch (e) { say(url); }
}
function flash(b) {
  return t => { const old = b.dataset.label || b.textContent; b.dataset.label = old; b.textContent = t; setTimeout(() => { b.textContent = old; }, 2200); };
}

let sheet = null;
function preview(d, opener) {
  if (!sheet) {
    const st = document.createElement("style");
    st.textContent = `.iaveil{position:fixed;inset:0;background:rgba(4,44,83,.55);display:grid;place-items:center;z-index:99;padding:16px}
.iaveil[hidden]{display:none}.iasheet{background:#FAEEDA;color:#042C53;border-radius:20px;padding:18px 20px 20px;width:min(100%,400px);max-height:100%;overflow:auto;display:grid;gap:14px;box-shadow:0 20px 60px rgba(0,0,0,.3);font-family:Inter,system-ui,sans-serif}
.iasheet .t{display:flex;justify-content:space-between;align-items:center}.iasheet h2{font:500 20px Lora,Georgia,serif;margin:0}
.iasheet .x{border:0;background:none;font-size:26px;line-height:1;cursor:pointer;color:#4F6077;padding:4px 8px}
.iasheet img{width:100%;max-height:56vh;object-fit:contain;border-radius:12px;background:#F3E4CB}
.iasheet .r{display:flex;gap:10px}.iasheet .r>*{flex:1;min-height:44px;border-radius:999px;font:600 15px Inter,sans-serif;display:grid;place-items:center;text-decoration:none;cursor:pointer}
.iasheet .p{background:#042C53;color:#FAEEDA;border:0}.iasheet .s{border:2px solid #042C53;color:#042C53;background:none}
.iasheet small{color:#4F6077;font-size:13px;text-align:center}.iasheet small button{border:0;background:none;color:#042C53;text-decoration:underline;font:inherit;cursor:pointer;padding:0}`;
    document.head.appendChild(st);
    sheet = document.createElement("div");
    sheet.className = "iaveil"; sheet.hidden = true;
    sheet.innerHTML = `<div class="iasheet" role="dialog" aria-modal="true" aria-labelledby="iaT"><div class="t"><h2 id="iaT">Share this story</h2><button class="x" type="button" aria-label="Close">×</button></div>
<img alt=""><div class="r"><button class="p" type="button">Share</button><a class="s" download="island-almanac.jpg">Save picture</a></div>
<small>Sized for Instagram Stories, tagged @island_almanac. Or <button type="button" class="c">copy the link</button>.</small></div>`;
    document.body.appendChild(sheet);
    const close = () => { sheet.hidden = true; if (sheet._opener) sheet._opener.focus(); };
    sheet.addEventListener("click", ev => { if (ev.target === sheet || ev.target.closest(".x")) close(); });
    document.addEventListener("keydown", ev => { if (ev.key === "Escape" && !sheet.hidden) close(); });
    sheet.querySelector(".p").addEventListener("click", ev => shareIt(sheet._d, flash(ev.currentTarget)));
    sheet.querySelector(".c").addEventListener("click", async ev => {
      const say = flash(ev.currentTarget), url = new URL(sheet._d.url, location.href).href;
      try { await navigator.clipboard.writeText(url); say("link copied"); } catch (e) { say(url); }
    });
  }
  sheet._d = d; sheet._opener = opener;
  const img = sheet.querySelector("img");
  img.src = d.img; img.alt = "The picture that will be shared: " + (opener.closest("li") ? opener.closest("li").querySelector("p")?.textContent || "" : "");
  sheet.querySelector(".s").href = d.img;
  sheet.hidden = false;
  sheet.querySelector(".p").focus();
}

document.addEventListener("click", ev => {
  const p = ev.target.closest("[data-preview]");
  if (p) { ev.preventDefault(); preview({ ...p.dataset }, p); return; }
  const b = ev.target.closest("[data-share]");
  if (b) { ev.preventDefault(); shareIt({ ...b.dataset }, flash(b)); }
});
