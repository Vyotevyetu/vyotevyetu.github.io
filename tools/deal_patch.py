"""Add the Deal of the day to the shop home page.

Usage (from the repo root):
  python3 tools/deal_patch.py index.html deal-preview.html --preview   # preview page, not indexed
  python3 tools/deal_patch.py index.html index.html                    # go live

The pool and prices live in deal.js. Safe to run once per file (refuses if already patched).
"""
import sys

src, dst = sys.argv[1], sys.argv[2]
preview = "--preview" in sys.argv
s = open(src, encoding="utf-8").read()
if "VV_DEAL" in s:
    sys.exit("already has the deal of the day")


def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        sys.exit(f"expected {count} match(es), found {n}: {old[:70]!r}")
    s = s.replace(old, new)


CSS = """
/* deal of the day */
.dod{margin:12px 0 14px;border-radius:18px;overflow:hidden;background:linear-gradient(135deg,#e08e0b,#f5a524);color:#2a1d00;box-shadow:0 8px 24px -14px rgba(120,70,0,.6)}
.dod-h{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 14px 0}
.dod-h b{font:800 1.08rem var(--display);letter-spacing:-.01em}
.dod-cd{display:inline-flex;align-items:center;gap:6px;font:800 .78rem var(--body);background:rgba(42,29,0,.14);padding:4px 10px;border-radius:999px;white-space:nowrap}
.dod-cd .dcdt{font-variant-numeric:tabular-nums}
.dod-b{display:flex;gap:12px;padding:10px 12px 12px;align-items:stretch}
.dod-im{position:relative;flex:0 0 42%;max-width:220px;aspect-ratio:1;border:0;padding:0;border-radius:14px;overflow:hidden;background:#fff;cursor:pointer}
.dod-im img{width:100%;height:100%;object-fit:cover}
.dod-off{position:absolute;left:8px;top:8px;background:#d9412e;color:#fff;font:800 .8rem var(--body);padding:3px 8px;border-radius:8px}
.dod-t{flex:1;min-width:0;display:flex;flex-direction:column;justify-content:center;gap:4px}
.dod-n{margin:0;font:700 .95rem/1.25 var(--body);display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.dod-p{margin:2px 0 0;display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 8px}
.dod-p b{font:800 1.45rem var(--display);color:#7a1a10}
.dod-p s{font:600 .88rem var(--body);opacity:.7}
.dod-s{margin:0;font:700 .78rem var(--body)}
.dod-a{display:flex;align-items:center;gap:8px;margin-top:6px}
.dod-a .add,.dod-a .step,.dod-a .choose{background:#0b5d43;color:#fff}
.dod-a .step button{color:#fff}
.dod-v{border:0;border-radius:12px;background:rgba(255,255,255,.75);color:#2a1d00;font:800 .82rem var(--body);padding:0 14px;height:38px;cursor:pointer}
@media (min-width:700px){.dod-p b{font-size:1.8rem}.dod-n{font-size:1.1rem}}
"""
i = s.find("</style>")
s = s[:i] + CSS + s[i:]

# load deal.js before the main script, and keep preview pages out of search
head_add = '<script src="deal.js"></script>\n'
if preview:
    head_add = '<meta name="robots" content="noindex, nofollow">\n' + head_add
rep("<title>", head_add + "<title>")

# 1) apply the deal price after the Festive Sale prices are set
rep("const pct = (now, was) =>",
    "const DEAL = (() => { const D = window.VV_DEAL; if (!D) return null; const p = PRODUCTS.find(x => x.id === D.id); "
    "if (!p || p.soldout || !(D.price < p.price)) return null; const reg = p.was || p.price; p.was = reg; p.price = D.price; p.dealday = 1; "
    "(p.opts || []).forEach(o => o.v.forEach(v => { if (v[1]) { v[2] = v[2] || v[1]; v[1] = D.price; } })); return Object.assign({}, D, { reg }); })();\n"
    "const pct = (now, was) =>")

# 2) no bundle deals on top of the deal of the day
rep("if (SALE_ON) DEALS.forEach(",
    "if (DEAL) DEALS.forEach(d => { const t = d.test; d.test = p => p.id !== DEAL.id && t(p); });\n"
    "if (SALE_ON) DEALS.forEach(")

# 3) the WhatsApp order message names the deal and its date
rep("@ ${fmt(it.price)} = ${fmt(q * it.price)}`",
    "@ ${fmt(it.price)}${it.dealday ? \" (Deal of the day, \" + DEAL.label + \")\" : \"\"} = ${fmt(q * it.price)}`")

# 4) the strip on the home page, after the promo bubbles
rep('<div id="hrows"></div>', '<div id="hdeal"></div>\n  <div id="hrows"></div>')

JS = r"""
/* ===== deal of the day ===== */
(function(){
if(!DEAL||!byId[DEAL.id]) return;
const p=byId[DEAL.id], off=pct(p.price,p.was);
function render(){
 $("hdeal").innerHTML=`<section class="dod" aria-label="Deal of the day"><div class="dod-h"><b>⚡ Deal of the day</b><span class="dod-cd">Ends in <span class="dcdt"></span></span></div>
 <div class="dod-b"><button class="dod-im" type="button" data-view="${p.id}" aria-label="${esc(p.name)}"><img src="img/${p.id}.jpg" alt="${esc(p.name)}" loading="eager"><span class="dod-off">-${off}%</span></button>
 <div class="dod-t"><p class="dod-n">${esc(p.name.replace(/^\W+\s*/,""))}</p><p class="dod-p"><b>${fmt(p.price)}</b><s>${fmt(p.was)}</s></p>
 <p class="dod-s">You save ${fmt(p.was-p.price)} · today, ${esc(DEAL.label)}, only</p>
 <div class="dod-a"><span data-hb="${p.id}">${buyHTML(p)}</span><button class="dod-v" type="button" data-view="${p.id}">View</button></div></div></div></section>`;
 tk();
}
function tk(){ const d=Math.max(0,DEAL.ends-Date.now()); if(!d){ location.reload(); return; } const s=Math.floor(d/1000); const t=[s/3600,s%3600/60,s%60].map(x=>String(Math.floor(x)).padStart(2,"0")).join(":"); document.querySelectorAll(".dcdt").forEach(e=>e.textContent=t); }
render(); setInterval(tk,1000);
addEventListener("pageshow",()=>{try{render()}catch(e){}});
document.addEventListener("visibilitychange",()=>{ if(!document.hidden && Date.now()>=DEAL.ends) location.reload(); });
const _rv=renderVBuy; renderVBuy=function(){ const r=_rv.apply(this,arguments); if(vid===DEAL.id) $("vprice").insertAdjacentHTML("beforeend",`<span class="vdeal">⚡ Deal of the day: today, ${esc(DEAL.label)}, only</span>`); return r; };
})();
"""
# after the Jumia-style home block
anchor = 'addEventListener("pageshow",()=>{try{renderHome()}catch(e){}});\n})();\n'
rep(anchor, anchor + JS)

open(dst, "w", encoding="utf-8").write(s)
print("wrote", dst)
