/* Deal of the day: one item at a bigger discount, changing at midnight Nairobi time.
   POOL rows: [product id, deal price]. Deal prices were checked against supplier cost + KES 150 errand.
   The item for a day is POOL[(days since START) % POOL.length]. */
(function () {
  var START = "2026-12-21";
  var POOL = [
    ["air-fryer", 4990],
    ["utensils-silicone-12", 1250],
    ["carpet-3d-5x8", 3190],
    ["bp-monitor-arm", 1490],
    ["stainless-set", 3590],
    ["mat-kitchen-rubber-2pc-d", 990],
    ["cookset-rosegold-12", 5990],
    ["pillow-latex-contour", 1490],
    ["gl-hex-3613", 990],
    ["popcorn-maker-1200", 1850],
    ["carpet-hd-6x9", 2690],
    ["box-acrylic-airtight-4", 1790],
    ["laundry-trolley-3", 1850],
    ["tumbler-40oz-swirl", 1490]
  ];
  function nbiDate(t) {
    try { return new Intl.DateTimeFormat("en-CA", { timeZone: "Africa/Nairobi" }).format(t); }
    catch (e) { return new Date(t.getTime() + 3 * 3600e3).toISOString().slice(0, 10); }
  }
  var now = new Date(), today = nbiDate(now);
  var day = Math.round((Date.parse(today + "T00:00:00Z") - Date.parse(START + "T00:00:00Z")) / 864e5);
  var pv = /[?&]dealday=(\d+)/.exec(location.search); if (pv) day = +pv[1];
  var n = ((day % POOL.length) + POOL.length) % POOL.length;
  var ends = Date.parse(today + "T00:00:00+03:00") + 864e5; /* next midnight in Nairobi */
  var label = new Date(today + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
  window.VV_DEAL = { id: POOL[n][0], price: POOL[n][1], ends: ends, date: today, label: label, pool: POOL, n: n };

  /* product pages p/<id>.html: show today's price and quote it in the WhatsApp order link */
  function onPage() {
    var D = window.VV_DEAL, id = location.pathname.split("/").pop().replace(".html", "");
    if (id !== D.id) return;
    var pr = document.getElementById("pr"); if (!pr) return;
    var m = /KES[\s\u00a0]([\d,]+)/.exec(document.title || ""); var reg = m ? +m[1].replace(/,/g, "") : 0;
    var K = function (x) { return "KES\u00a0" + x.toLocaleString("en-US"); };
    var unit = pr.querySelector(".unit"); var u = unit ? unit.outerHTML : "";
    pr.innerHTML = K(D.price) + (reg > D.price ? ' <s style="opacity:.6;font-weight:400">' + K(reg) + "</s>" : "") + " " + u;
    var b = document.createElement("p");
    b.style.cssText = "background:#e08e0b;color:#2a1d00;font-weight:800;padding:8px 12px;border-radius:10px;display:inline-block;margin:6px 0";
    b.textContent = "⚡ Deal of the day: " + K(D.price) + (reg > D.price ? " (" + Math.round((1 - D.price / reg) * 100) + "% off)" : "") + ", today " + D.label + " only";
    pr.parentNode.insertBefore(b, pr);
    var o = document.getElementById("order");
    if (o) { var h1 = document.querySelector("h1"); o.href = "https://wa.me/254114308114?text=" + encodeURIComponent("Hi Vyetu Vyote, I would like to order: " + (h1 ? h1.textContent.trim() : id) + " at the deal of the day price " + K(D.price).replace("\u00a0", " ") + " (" + D.label + "). " + location.href.split("?")[0]); }
  }
  if (/\/p\/[^/]+\.html$/.test(location.pathname)) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { setTimeout(onPage, 0); });
    else setTimeout(onPage, 0);
  }
})();
