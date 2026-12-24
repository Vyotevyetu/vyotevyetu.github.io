"""Minimum-profit check for the whole shop, using costs from the "Vyote Vyetu price list" sheet.

Usage (repo root):
  python3 tools/profit_check.py PRICELIST.xlsx [--report out.csv] [--apply] [--ids id1,id2] [--min 250] [--pct 5] [--no-name-match]

PRICELIST.xlsx is the sheet exported as .xlsx (Claude Docs read with payload {"export":{"format":"xlsx"}}).
Keep it OUTSIDE the repo: the repo is public and costs must never be published.

Costs are matched to listings by the shop id written in a price-list row (newer rows name it in the note
or a "Shop id" column), then option by option on the row's price. Rows without an id are matched by
name (shared words) plus an exact price match; those show as "name match" in the report.

Without --apply it only reports. With --apply it writes nosale / sp / spo into products.json and
index.html (PRODUCTS, DEALS), sets data-nosale / data-sp on the static pages, upgrades the static
sale script, and fixes the catalog.csv sale_price column. Rules and fields: see tools/minprofit.py.
"""
import argparse, csv, io, json, os, re, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import minprofit as mp

ap = argparse.ArgumentParser()
ap.add_argument('pricelist')
ap.add_argument('--report')
ap.add_argument('--apply', action='store_true')
ap.add_argument('--ids')
ap.add_argument('--min', type=float, default=mp.MIN_PROFIT)
ap.add_argument('--pct', type=float, default=mp.MIN_PCT * 100)
ap.add_argument('--no-name-match', action='store_true')
a = ap.parse_args()
mp.MIN_PROFIT, mp.MIN_PCT = a.min, a.pct / 100

S = os.getcwd()
P = json.load(open(f'{S}/products.json', encoding='utf-8'))
byid = {p['id']: p for p in P}
only = set(a.ids.split(',')) if a.ids else None

# ---- read price list ----
import openpyxl
wb = openpyxl.load_workbook(a.pricelist, data_only=True)
rows = []
for ws in wb.worksheets:
    hdr = [c.value for c in ws[2]]
    if 'Cost (KES)' not in hdr or 'Price (KES)' not in hdr:
        continue
    ci, pi = hdr.index('Cost (KES)'), hdr.index('Price (KES)')
    for r in ws.iter_rows(min_row=3, values_only=True):
        if not r or not isinstance(r[ci], (int, float)) or not isinstance(r[pi], (int, float)) or r[ci] <= 0:
            continue
        name = str(r[0] or '')
        if name.upper().startswith(('REMOVED', 'DEAL', 'BUNDLE')):
            continue
        txt = ' '.join(str(x) for x in r if isinstance(x, str))
        rows.append(dict(sheet=ws.title, item=name, cost=float(r[ci]), price=float(r[pi]), txt=txt))

idre = re.compile(r'(?<![\w-])(' + '|'.join(sorted(map(re.escape, byid), key=len, reverse=True)) + r')(?![\w-])')
costs = {}  # id -> {base, opts, src}
for row in rows:
    for pid in dict.fromkeys(idre.findall(row['txt'])):
        p = byid[pid]
        e = costs.setdefault(pid, {'base': None, 'opts': {}, 'src': ''})
        hit = False
        if abs(p['price'] - row['price']) < 1 and e['base'] is None:
            e['base'] = row['cost']; hit = True
        for o in p.get('opts') or []:
            for v in o['v']:
                if len(v) > 1 and v[1] and abs(v[1] - row['price']) < 1 and v[0] not in e['opts']:
                    e['opts'][v[0]] = row['cost']; hit = True
        if hit and not e['src']:
            e['src'] = f"{row['sheet']}: {row['item'][:50]}"
costs = {k: v for k, v in costs.items() if v['base'] is not None or v['opts']}

if not a.no_name_match:
    stop = set('with and the for of in a to pc pcs set x cm'.split())
    tok = lambda s: {w for w in re.findall(r'[a-z0-9]+', s.lower()) if w not in stop and len(w) > 1}
    for p in P:
        if p['id'] in costs or p.get('soldout'):
            continue
        pt = tok(p['name'])
        c = sorted(((len(pt & tok(r['item'])) / max(1, len(pt | tok(r['item']))), r) for r in rows
                    if abs(r['price'] - p['price']) < 1), key=lambda x: -x[0])
        if c and c[0][0] >= 0.4 and (len(c) == 1 or c[1][0] < c[0][0] - 0.1 or c[1][1]['cost'] == c[0][1]['cost']):
            costs[p['id']] = {'base': c[0][1]['cost'], 'opts': {},
                              'src': f"name match: {c[0][1]['sheet']}: {c[0][1]['item'][:50]}"}

# ---- check products ----
report, changes = [], {}
for p in P:
    if only and p['id'] not in only:
        continue
    if p['id'] not in costs:
        continue
    c = costs[p['id']]
    fields, rr = mp.check_product(p, c['base'], c['opts'], c['src'])
    report += rr
    if fields:
        changes[p['id']] = fields

# ---- check deals ----
ix = open(f'{S}/index.html', encoding='utf-8').read()
deal_re = re.compile(r'\{ label: ("(?:[^"\\]|\\.)*"), qty: (\d+), price: (\d+), (?:(?:nosale: true|sp: \d+), )?test: (p => [^}]*?) \}')
deal_changes = {}
for m in deal_re.finditer(ix):
    label, qty, price, test = json.loads(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)
    ids = re.findall(r'p\.id === "([^"]+)"', test)
    if not ids or re.sub(r'p\.id === "[^"]+"|\|\||\s|p =>', '', test):
        continue
    if only and not (set(ids) & only):
        continue
    uc = []
    for i in ids:
        if i in costs:
            c = costs[i]
            uc += [x for x in [c['base']] + list(c['opts'].values()) if x is not None]
    if not uc or any(i not in costs for i in ids if i in byid and not byid[i].get('soldout')):
        continue
    if any(byid.get(i, {}).get('nosale') for i in ids):
        continue
    f, row = mp.check_deal(label, qty, price, max(uc))
    report.append(row)
    if f:
        deal_changes[label] = f

# ---- report ----
cols = ['verdict', 'id', 'option', 'price', 'cost', 'sale_price', 'profit_at_sale', 'floor', 'new_sale_price', 'profit_after', 'source']
moved = [r for r in report if r['verdict'] in ('smaller', 'nosale')]
if a.report:
    with open(a.report, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, cols, extrasaction='ignore'); w.writeheader()
        w.writerows(sorted(report, key=lambda r: (r['verdict'] not in ('nosale', 'smaller'), -r['price'])))
cnt = {}
for r in report:
    cnt[r['verdict']] = cnt.get(r['verdict'], 0) + 1
print(f"rule: sale must leave max(KES {a.min:.0f}, {a.pct:g}% of price) after cost + {mp.ERRAND} errand")
print(f"costs found for {len(costs)} of {len(P)} listings; {len(report)} prices checked: {cnt}")
print(f"{len(changes)} listings and {len(deal_changes)} deals would change")

if not a.apply:
    sys.exit(0)

# ---- apply ----
for pid, f in changes.items():
    p = byid[pid]
    for k in ('sp', 'spo'):
        p.pop(k, None)
    p.update(f)
json.dump(P, open(f'{S}/products.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
ix = re.sub(r'^const PRODUCTS = .*;$', lambda m: 'const PRODUCTS = ' + json.dumps(P, ensure_ascii=False) + ';', ix, count=1, flags=re.M)


def fix_deal(m):
    label = json.loads(m.group(1))
    f = deal_changes.get(label)
    if not f:
        return m.group(0)
    extra = 'nosale: true, ' if f.get('nosale') else f"sp: {f['sp']}, "
    return f'{{ label: {m.group(1)}, qty: {m.group(2)}, price: {m.group(3)}, {extra}test: {m.group(4)} }}'


ix = deal_re.sub(fix_deal, ix)
open(f'{S}/index.html', 'w', encoding='utf-8').write(ix)

touched = [byid[i] for i in changes]
for fn in glob.glob(f'{S}/c/*.html') + glob.glob(f'{S}/p/*.html') + glob.glob(f'{S}/*.html'):
    if fn.endswith('/index.html'):
        continue
    s = open(fn, encoding='utf-8').read()
    t = mp.upgrade_script(mp.mark_static(s, touched))
    pid = os.path.basename(fn)[:-5]
    if fn.startswith(f'{S}/p/') and pid in changes:
        t = mp.mark_product_page(t, byid[pid])
    if t != s:
        open(fn, 'w', encoding='utf-8').write(t)

raw = open(f'{S}/catalog.csv', encoding='utf-8', newline='').read()
cr = list(csv.reader(io.StringIO(raw)))
h = cr[0]; si, di = h.index('sale_price'), h.index('sale_price_effective_date')
for r in cr[1:]:
    p = byid.get(r[0])
    if not p:
        continue
    s_ = mp.catalog_sale(p, p['price'])
    r[si] = f'{s_} KES' if s_ else ''
    if not s_:
        r[di] = ''
    elif not r[di]:
        r[di] = '2026-11-27T00:00+03:00/2027-01-01T00:00+03:00'
o = io.StringIO(); csv.writer(o, lineterminator='\n').writerows(cr)
open(f'{S}/catalog.csv', 'w', encoding='utf-8', newline='').write(o.getvalue())
print('applied')
