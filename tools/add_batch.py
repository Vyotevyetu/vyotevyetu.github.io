"""Add a batch of new products to the shop.
Usage: python3 tools/add_batch.py new_products.json new_deals.json   (run from the repo root; newest first)
Updates products.json, index.html (PRODUCTS, SUBS, DEALS),
p/<id>.html pages, c/<cat>.html category pages, sitemap.xml and catalog.csv.

Minimum-profit check: give each new product its supplier cost as "cost": 3000 (and per option
"costs": {"3x6 ft": 3000, ...} when options cost different amounts). The sale price is then
capped so the item still makes max(KES 150, 5% of price) after the KES 150 errand, or the item
stays out of the sale (see tools/minprofit.py). Deals use the dearest item's cost x qty.
The cost keys are removed before anything is saved: costs never reach the public shop."""
import json, re, csv, io, html, urllib.parse, datetime, os, sys
S = os.getcwd()
B = 'https://vyotevyetu.github.io/'
TODAY = datetime.date.today().isoformat()

NEW = json.load(open(sys.argv[1]))
DEALS = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else []

sys.path.insert(0, os.path.join(S, 'tools'))
import minprofit as mp
MP_ROWS, MISSING = [], []
UNIT = {}
for p in NEW:
    cs = [x for x in [p.get('cost')] + list((p.get('costs') or {}).values()) if x is not None]
    if cs:
        UNIT[p['id']] = max(cs)
        f, rr = mp.check_product(p, p.get('cost'), p.get('costs'))
        p.update(f); MP_ROWS += rr
    elif not p.get('soldout'):
        MISSING.append(p['id'])
    mp.strip_cost(p)
for d in DEALS:
    ids_ = d.get('ids') or [d['id']]
    uc = d.get('cost') or (max(UNIT[i] for i in ids_) if all(i in UNIT for i in ids_) else None)
    if uc:
        f, row = mp.check_deal(d['label'], d['qty'], d['price'], uc)
        d.update(f); MP_ROWS.append(row)
    mp.strip_cost(d)

P = json.load(open(f'{S}/products.json'))
ids = {p['id'] for p in P}
for p in NEW:
    assert p['id'] not in ids, p['id']
P = NEW + P
json.dump(P, open(f'{S}/products.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

ix = open(f'{S}/index.html', encoding='utf-8').read()
CATS = dict(json.loads(re.search(r'const CATS = (\[.*?\]);', ix).group(1)))
DEPTS = json.loads(re.search(r'const DEPTS = (\[.*?\]);', ix).group(1))
DEPTOF = {c: re.sub(r'^\W+\s*', '', d[1]) for d in DEPTS for c in d[2]}
SUBS = json.loads(re.search(r'^const SUBS = (\{.*?\});$', ix, re.M).group(1))
for p in NEW:
    if p['sub'] not in SUBS.get(p['cat'], []):
        SUBS.setdefault(p['cat'], []).append(p['sub'])
ix = re.sub(r'^const PRODUCTS = .*;$', lambda m: 'const PRODUCTS = ' + json.dumps(P, ensure_ascii=False) + ';', ix, count=1, flags=re.M)
ix = re.sub(r'^const SUBS = .*;$', lambda m: 'const SUBS = ' + json.dumps(SUBS, ensure_ascii=False) + ';', ix, count=1, flags=re.M)
def _test(d):
    ids = d.get('ids') or [d['id']]
    return ' || '.join('p.id === %s' % json.dumps(i) for i in ids)
def _extra(d):
    return 'nosale: true, ' if d.get('nosale') else ('sp: %d, ' % d['sp'] if d.get('sp') else '')
dl = ''.join('{ label: %s, qty: %d, price: %d, %stest: p => %s }, ' % (json.dumps(d['label']), d['qty'], d['price'], _extra(d), _test(d)) for d in DEALS)
assert ix.count('const DEALS = [ ') == 1
ix = ix.replace('const DEALS = [ ', 'const DEALS = [ ' + dl, 1)
open(f'{S}/index.html', 'w', encoding='utf-8').write(ix)


def slug(s): return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', s.lower())).strip('-')
def plain(n): return re.sub(r'^[^\w(]+\s*', '', n).strip()
def kes(x): return f'KES {x:,}'
def e(s): return html.escape(s, quote=True)


tpl = open(f'{S}/p/epilator-crystal.html', encoding='utf-8').read()
STYLE = tpl[tpl.index('<style>'):tpl.index('</head>')]
FOOT = tpl[tpl.index('<footer>'):]
SCRIPT_T = tpl[tpl.index('</main><script>') + 7:tpl.index('<footer>')]
byid = {p['id']: p for p in P}


def page(p):
    pid, nm, cat, sub = p['id'], plain(p['name']), p['cat'], p['sub']
    cl = CATS[cat]
    url = f'{B}p/{pid}.html'
    opts = p.get('opts') or []
    title = f'{nm} – {kes(p["price"])} | Vyetu Vyote Kenya'
    d = p['detail']
    cut = d if len(d) <= 115 else d[:d.rfind(' ', 0, 115)].rstrip(',.;:') + '…'
    pre = kes(p['price']) + ' · ' + (f'{len(opts[0]["v"])} {opts[0]["n"].lower()}s. ' if opts else '')
    desc = f'{pre}{cut} Order on WhatsApp 0114 308 114, delivery in Nairobi.'
    allimgs = [pid]
    for x in list((p.get('vi') or {}).values()) + p.get('imgs', []):
        if x != p.get('dupmain') and x not in allimgs:
            allimgs.append(x)
    imgurls = [B + 'img/' + ('' if n == pid else 'v/') + n + '.jpg' for n in allimgs]
    ld = [{"@context": "https://schema.org", "@type": "Product", "name": nm, "description": d, "image": imgurls, "sku": pid,
           "category": e(cl) + ' > ' + sub,
           "offers": {"@type": "Offer", "price": p['price'], "priceCurrency": "KES", "availability": "https://schema.org/InStock",
                      "itemCondition": "https://schema.org/NewCondition", "url": url,
                      "seller": {"@type": "Organization", "name": "Vyetu Vyote", "url": B}}},
          {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": "Shop", "item": B},
              {"@type": "ListItem", "position": 2, "name": cl, "item": f'{B}c/{cat}.html'},
              {"@type": "ListItem", "position": 3, "name": nm, "item": url}]}]
    h = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n']
    h.append(f'<script src="../deal.js"></script><title>{e(title)}</title><meta name="description" content="{e(desc)}">\n')
    h.append(f'<link rel="canonical" href="{url}"><meta name="theme-color" content="#0b5d43">\n')
    h.append('<meta property="og:type" content="product"><meta property="og:site_name" content="Vyetu Vyote"><meta property="og:locale" content="en_KE">\n')
    h.append(f'<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">\n')
    mi = f'{B}img/{pid}.jpg'
    h.append(f'<meta property="og:image" content="{mi}"><meta property="og:image:secure_url" content="{mi}"><meta property="og:image:type" content="image/jpeg"><meta property="og:image:alt" content="{e(title)}"><meta property="og:url" content="{url}">\n')
    h.append(f'<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{e(title)}"><meta name="twitter:image" content="{mi}">\n')
    h.append(f'<link rel="icon" href="{B}img/logo-mark.svg"><link rel="apple-touch-icon" href="{B}img/apple-touch-icon.png">\n')
    h.append('<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + '</script>\n')
    h.append(STYLE + '</head><body>\n')
    h.append(f'<header><a href="{B}"><img src="../img/apple-touch-icon.png" alt="Vyetu Vyote logo"></a><a href="{B}">Vyetu Vyote</a></header><main>')
    h.append(f'<div class="crumb"><a href="{B}">Shop</a> › <a href="{B}c/{cat}.html">{e(cl)}</a> › <a href="{B}c/{cat}.html#{slug(sub)}">{e(sub)}</a></div>\n')
    gal = ''.join(f'<img loading="lazy" src="../img/{"" if n == pid else "v/"}{n}.jpg" alt="{e(nm)} photo {k+1}" onclick="document.getElementById(\'mainimg\').src=this.src">' for k, n in enumerate(allimgs))
    vids = ''.join(f'<video controls playsinline preload="none" poster="../vid/{v}.jpg" src="../vid/{v}.mp4" style="width:100%;max-width:420px;border-radius:12px;margin-top:10px;background:#000"></video>' for v in p.get('vids', []))
    h.append(f'<div class="prod"{mp.static_attr(p)}><div><img id="mainimg" src="../img/{pid}.jpg" alt="{e(nm)}" width="1080"><div class="gal">{gal}</div>{vids}</div><div><h1>{e(nm)}</h1>\n')
    h.append(f'<div class="price" id="pr">{kes(p["price"])} <span class="unit">· {e(p["unit"])}</span></div><h2 style="margin-top:14px">Key features</h2><ul>')
    h.append(''.join(f'<li>{e(x.strip().rstrip("."))}</li>' for x in re.split(r'(?<=[a-z])\. ', d) if x.strip()))
    h.append(f'</ul><table><tr><th colspan="2">Specifications</th></tr><tr><td>Sold as</td><td>{e(p["unit"])}</td></tr><tr><td>Category</td><td>{e(cl)}</td></tr><tr><td>Type</td><td>{e(sub)}</td></tr><tr><td>Condition</td><td>Brand new</td></tr>')
    h.append(''.join(f'<tr><td>{e(o["n"])}</td><td>{len(o["v"])} options</td></tr>' for o in opts))
    h.append(f'<tr><td>Product code</td><td>{pid}</td></tr></table>')
    if opts:
        h.append('<p class="note">Pick your choice, then tap Order:</p>')
        for o in opts:
            h.append(f'<select data-n="{e(o["n"])}" aria-label="{e(o["n"])}">' + ''.join(
                f'<option value="{e(v[0])}" data-p="{v[1] if len(v) > 1 else ""}">{e(v[0])}</option>' for v in o['v']) + '</select>')
        h.append(''.join(f'<p><b>{e(o["n"])}:</b> {e(", ".join(v[0] for v in o["v"]))}</p>' for o in opts))
    msg = f'Hi Vyetu Vyote, I would like to order: {nm} ({kes(p["price"])}). {url}'
    h.append(f'\n<a class="btn wa" id="order" href="https://wa.me/254114308114?text={urllib.parse.quote(msg, safe=":/")}" rel="nofollow">Order on WhatsApp</a>\n')
    h.append(f'<a class="btn shop" href="{B}#p={pid}">Open in the shop to add more items</a>\n')
    h.append("<p class=\"note\">Delivery in Nairobi and worldwide (at customer's cost). Pay by M-Pesa to 0114 308 114. Questions? WhatsApp or call 0114 308 114.</p></div></div>\n")
    more = [x for x in P if x['cat'] == cat and x['id'] != pid and not x.get('soldout')][:8]
    h.append(f'<h2>More {e(cl.lower())}</h2><div class="grid">' + ''.join(
        f'<a class="card" href="{B}p/{x["id"]}.html"><img loading="lazy" src="../img/t/{x["id"]}.jpg" alt="{e(plain(x["name"]))}"><div><b>{e(plain(x["name"]))}</b><span>{kes(x["price"])}</span></div></a>' for x in more) + '</div>\n')
    h.append(f'<p><a href="{B}c/{cat}.html">See all {e(cl.lower())} →</a></p></main>')
    sc = re.sub(r'base=\d+,name=".*?",url="[^"]*";', lambda m: f'base={p["price"]},name={json.dumps(nm, ensure_ascii=False)},url="{url}";', SCRIPT_T, count=1)
    h.append(sc + FOOT)
    open(f'{S}/p/{pid}.html', 'w', encoding='utf-8').write(''.join(h))


for p in NEW:
    page(p)


def card(p):
    nm = plain(p['name'])
    return f'<a class="card"{mp.static_attr(p)} href="{B}p/{p["id"]}.html"><img loading="lazy" src="../img/t/{p["id"]}.jpg" alt="{e(nm)}"><div><b>{e(nm)}</b><span>{kes(p["price"])}</span></div></a>'


for cat in sorted({p['cat'] for p in NEW}):
    fn = f'{S}/c/{cat}.html'
    s = open(fn, encoding='utf-8').read()
    for p in [x for x in NEW if x['cat'] == cat][::-1]:
        sg = slug(p['sub'])
        hid = f'<h2 id="{sg}">'
        if hid in s:
            i = s.index(hid)
            m = re.compile(r'<span class="note">\((\d+)\)</span>').search(s, i)
            s = s[:m.start()] + f'<span class="note">({int(m.group(1)) + 1})</span>' + s[m.end():]
            g = s.index('<div class="grid">', i) + len('<div class="grid">')
            s = s[:g] + card(p) + s[g:]
        else:
            sec = (f'<h2 id="{sg}">{e(p["sub"])} <span class="note">(1)</span></h2><p class="note"><a href="{B}#c={cat}&s={sg}">Open in the shop</a></p>'
                   f'<div class="grid">{card(p)}</div>')
            k = s.index('</main>')
            s = s[:k] + sec + s[k:]
            nav = re.compile(r'(<p class="note">(?:<a href="#[^"]+">[^<]*</a>(?: · )?)+)</p>').search(s)
            s = s[:nav.end() - 4] + f' · <a href="#{sg}">{e(p["sub"])}</a>' + s[nav.end() - 4:]
        # ItemList: new item first, renumber
        m = re.search(r'"numberOfItems": (\d+), "itemListElement": (\[.*?\])\}', s)
        items = json.loads(m.group(2))
        items.insert(0, {"@type": "ListItem", "position": 1, "url": f'{B}p/{p["id"]}.html', "name": plain(p['name'])})
        for k2, it in enumerate(items):
            it['position'] = k2 + 1
        s = s[:m.start()] + f'"numberOfItems": {int(m.group(1)) + 1}, "itemListElement": ' + json.dumps(items, ensure_ascii=False) + '}' + s[m.end():]
    added = sum(1 for x in NEW if x['cat'] == cat)
    lo = min(x['price'] for x in NEW if x['cat'] == cat)
    def fixn(m):
        return f'{int(m.group(1)) + added} items from KES {min(lo, int(m.group(2).replace(",", ""))):,}'
    s = re.sub(r'(\d+) items from KES ([\d,]+)', fixn, s)
    s = re.sub(r'From KES ([\d,]+)\. Order', lambda m: f'From KES {min(lo, int(m.group(1).replace(",", ""))):,}. Order', s)
    open(fn, 'w', encoding='utf-8').write(s)

# sitemap: new product pages after the category block (same place as the last batch)
sm = open(f'{S}/sitemap.xml', encoding='utf-8').read()
first = re.search(r'<url><loc>https://vyotevyetu\.github\.io/p/', sm).start()
add = ''.join(f'<url><loc>{B}p/{p["id"]}.html</loc><lastmod>{TODAY}</lastmod><priority>0.6</priority></url>\n' for p in NEW)
sm = sm[:first] + add + sm[first:]
for cat in {p['cat'] for p in NEW}:
    sm = re.sub(rf'(<loc>{re.escape(B)}c/{cat}\.html</loc><lastmod>)[\d-]+', rf'\g<1>{TODAY}', sm)
open(f'{S}/sitemap.xml', 'w', encoding='utf-8').write(sm)


# catalog feed
def band(x):
    return 'Under 500' if x < 500 else '500 to 1000' if x <= 1000 else '1000 to 3000' if x <= 3000 else '3000 to 10000' if x <= 10000 else 'Over 10000'


raw = open(f'{S}/catalog.csv', encoding='utf-8', newline='').read()
rows = list(csv.reader(io.StringIO(raw)))
new_rows = []
for p in NEW:
    optxt = ''.join(f' Options: {o["n"]}: ' + ', '.join(v[0] for v in o['v']) for o in p.get('opts', []))
    descr = f"{p['detail']}{optxt} Sold as {p['unit']}. Delivery in Nairobi and worldwide at customer's cost."
    allimgs = [x for x in list((p.get('vi') or {}).values()) + p.get('imgs', []) if x != p['id']]
    s_ = mp.catalog_sale(p, p['price']) or p['price']
    new_rows.append([p['id'], plain(p['name']), descr, 'in stock', 'new', f"{p['price']} KES", f'{B}p/{p["id"]}.html', f'{B}img/{p["id"]}.jpg', '',
                     'Home & Garden > Decor' if p['cat'] == 'decor' else 'Home & Garden > Kitchen & Dining', f'{CATS[p["cat"]]} > {p["sub"]}',
                     ','.join(f'{B}img/v/{x}.jpg' for x in allimgs[:10]), DEPTOF[p['cat']], band(p['price']), 'New',
                     'Deal' if 'Any ' in p['detail'] else '', f'{s_} KES' if s_ < p['price'] else '',
                     '2026-11-27T00:00+03:00/2027-01-01T00:00+03:00' if s_ < p['price'] else '', 'no'])
rows = rows[:1] + new_rows + rows[1:]
o = io.StringIO(); csv.writer(o, lineterminator='\n').writerows(rows)
open(f'{S}/catalog.csv', 'w', encoding='utf-8', newline='').write(o.getvalue())
print('done', [p['id'] for p in NEW])
for r in MP_ROWS:
    if r['verdict'] in ('smaller', 'nosale'):
        print('profit check: %s %s %s: normal sale %s leaves %s, needs %s -> %s' % (
            r['verdict'].upper(), r['id'], r['option'], r['sale_price'], r['profit_at_sale'], r['floor'],
            'full price' if r['verdict'] == 'nosale' else 'sale %s (profit %s)' % (r['new_sale_price'], r['profit_after'])))
if MISSING:
    print('profit check SKIPPED (no "cost" given):', ', '.join(MISSING))
