"""Minimum-profit check for sale prices (Festive Sale, Black Friday and later sales).

The shop's sale formula (saleP in index.html) takes 40 off items up to 1,000, 7% off 1,000-3,000
and 8% off above 3,000, at most 1,000 off. On thin-margin items that can wipe out the profit.

Rule: after the sale cut, an item must still make at least
    max(MIN_PROFIT, MIN_PCT x regular price)   after supplier cost and the KES 150 errand.
If the normal sale price leaves less, the item gets the biggest cut that still leaves that much
(a "smaller cut", stored as p["sp"] / p["spo"][option]), or no sale price at all ("nosale")
when that cut would be under KES 40.

Shop fields written (none of them reveal cost; they are prices customers see anyway):
    nosale: true            whole listing stays at full price during sales
    sp: 13890               sale price for the listing's main price
    spo: {"3x6 ft": 3490, "4x6 ft": 0}   sale price per option, 0 = that option stays at full price
Deals (DEALS in index.html) get  nosale: true  or  sp: N  the same way.

Costs never go into the repo: they come from the price list (profit_check.py) or from the
"cost"/"costs" keys in a batch file, which add_batch.py removes before saving.
"""
import re

ERRAND = 150       # errand fee per order, as in the price list "After errand (150)" column
MIN_PROFIT = 150   # Vyote chose 150 on 24 Dec (deal.js keeps 250 for the one-day deal)
MIN_PCT = 0.05     # big-ticket items keep at least 5% of their price
MIN_CUT = 40       # a cut smaller than this isn't worth showing as a sale


def sale_price(x):
    """Same as saleP() in index.html."""
    if not x or x < 500:
        return x
    t = x - 40 if x <= 1000 else int(x * (0.93 if x <= 3000 else 0.92))
    t = max(t, x - 1000)
    n = t // 10 * 10
    while n % 100 not in (50, 90):
        n -= 10
    return n


def charm_up(x):
    n = -(-int(x) // 10) * 10
    while n % 100 not in (50, 90):
        n += 10
    return n


def floor_for(price):
    return max(MIN_PROFIT, MIN_PCT * price)


def capped(price, cost):
    """(price shown during the sale, verdict). verdict: none | ok | smaller | nosale"""
    sp = sale_price(price)
    if sp >= price:
        return price, 'none'
    need = floor_for(price)
    if sp - cost - ERRAND >= need:
        return sp, 'ok'
    t = charm_up(cost + ERRAND + need)
    if t > price - MIN_CUT:
        return price, 'nosale'
    return t, 'smaller'


def _row(pid, opt, price, cost, shown, verdict, src=''):
    sp = sale_price(price)
    return dict(id=pid, option=opt, price=price, cost=cost, sale_price=sp,
                profit_at_sale=round(sp - cost - ERRAND), floor=round(floor_for(price)),
                new_sale_price=shown, profit_after=round(shown - cost - ERRAND), verdict=verdict, source=src)


def check_product(p, base_cost=None, opt_costs=None, src=''):
    """Work out sale fields for one product. Returns (fields, rows).
    fields: {} (no change) or any of nosale / sp / spo to set on the product.
    Listings already marked nosale, sold out or with a hand-set hero price are left alone."""
    opt_costs = opt_costs or {}
    if p.get('soldout') or p.get('nosale') or p.get('hero'):
        return {}, []
    rows, spo, verdicts = [], {}, []
    priced = [v for o in (p.get('opts') or []) for v in o['v'] if len(v) > 1 and v[1]]
    if priced:
        for v in priced:
            cost = opt_costs.get(v[0])
            if cost is None and base_cost is not None and v[1] == p['price']:
                cost = base_cost
            if cost is None:
                continue
            shown, verdict = capped(v[1], cost)
            rows.append(_row(p['id'], v[0], v[1], cost, shown, verdict, src))
            verdicts.append(verdict)
            if verdict == 'smaller':
                spo[v[0]] = shown
            elif verdict == 'nosale':
                spo[v[0]] = 0
        fields = {}
        if verdicts and all(x in ('nosale', 'none') for x in verdicts) and 'nosale' in verdicts \
                and len(verdicts) == len(priced):
            return {'nosale': True}, rows
        if spo:
            fields['spo'] = spo
        # main price follows the option with the same price
        same = [r for r in rows if r['price'] == p['price']]
        if same and same[0]['verdict'] in ('smaller', 'nosale'):
            fields['sp'] = same[0]['new_sale_price'] if same[0]['verdict'] == 'smaller' else p['price']
        return fields, rows
    if base_cost is None:
        return {}, []
    shown, verdict = capped(p['price'], base_cost)
    rows.append(_row(p['id'], '', p['price'], base_cost, shown, verdict, src))
    if verdict == 'nosale':
        return {'nosale': True}, rows
    if verdict == 'smaller':
        return {'sp': shown}, rows
    return {}, rows


def check_deal(label, qty, price, unit_cost):
    """Deal check: cost = qty x the dearest item's cost. Returns (fields, row)."""
    cost = qty * unit_cost
    shown, verdict = capped(price, cost)
    row = _row('DEAL', label, price, cost, shown, verdict)
    if verdict == 'nosale':
        return {'nosale': True}, row
    if verdict == 'smaller':
        return {'sp': shown}, row
    return {}, row


def strip_cost(d):
    for k in ('cost', 'costs'):
        d.pop(k, None)
    return d


# ---------- static pages (c/, p/, landing pages): data-nosale / data-sp attributes ----------
B = 'https://vyotevyetu.github.io/'


def static_attr(p):
    """Attribute for cards/rows/product block of a listing, or '' when the normal sale applies."""
    if p.get('nosale'):
        return ' data-nosale'
    m = {}
    if p.get('sp'):
        m[p['price']] = p['sp']
    for o in p.get('opts') or []:
        for v in o['v']:
            if len(v) > 1 and v[1] and v[0] in (p.get('spo') or {}):
                m[v[1]] = p['spo'][v[0]] or v[1]
    if not m:
        return ''
    # keep every other option on its normal sale price
    for o in p.get('opts') or []:
        for v in o['v']:
            if len(v) > 1 and v[1] and v[1] not in m:
                m[v[1]] = sale_price(v[1])
    if p['price'] not in m:
        m[p['price']] = sale_price(p['price'])
    return ' data-sp="' + ','.join(f'{k}:{v}' for k, v in sorted(m.items())) + '"'


ATTR = r'(?: data-nosale| data-sp="[^"]*")?'


def mark_static(html, prods):
    """Set data-nosale / data-sp on every card, table row and product block of the given products."""
    if not prods:
        return html
    attrs = {p['id']: static_attr(p) for p in prods}
    alt = '|'.join(re.escape(i) for i in sorted(attrs, key=len, reverse=True))
    card = re.compile(r'<a class="card"' + ATTR + r' href="' + re.escape(B) + r'p/(' + alt + r')\.html"')
    html = card.sub(lambda m: f'<a class="card"{attrs[m.group(1)]} href="{B}p/{m.group(1)}.html"', html)
    row = re.compile(r'<tr' + ATTR + r'><td><a href="' + re.escape(B) + r'p/(' + alt + r')\.html"')
    html = row.sub(lambda m: f'<tr{attrs[m.group(1)]}><td><a href="{B}p/{m.group(1)}.html"', html)
    return html


def mark_product_page(html, p):
    return re.sub(r'<div class="prod"' + ATTR + '>', f'<div class="prod"{static_attr(p)}>', html, count=1)


# the sale script on static pages: make it honour data-nosale and data-sp
SCRIPT_NEW = ('a.forEach(function(t){var q=t.parentNode&&t.parentNode.closest&&t.parentNode.closest("[data-nosale],[data-sp]"),o={};'
              'if(q&&q.hasAttribute("data-nosale"))return;if(q)q.getAttribute("data-sp").split(",").forEach(function(k){k=k.split(":");o[k[0]]=+k[1]});'
              't.nodeValue=t.nodeValue.replace(/KES ([\\d,]+)/g,function(m,v){var x=+v.replace(/,/g,""),y=q?(o[x]||x):sp(x);')
SCRIPT_OLD = [
    'a.forEach(function(t){if(t.parentNode&&t.parentNode.closest&&t.parentNode.closest("[data-nosale]"))return;'
    't.nodeValue=t.nodeValue.replace(/KES ([\\d,]+)/g,function(m,v){var x=+v.replace(/,/g,""),y=sp(x);',
    'a.forEach(function(t){t.nodeValue=t.nodeValue.replace(/KES ([\\d,]+)/g,function(m,v){var x=+v.replace(/,/g,""),y=sp(x);',
]


def upgrade_script(html):
    for old in SCRIPT_OLD:
        html = html.replace(old, SCRIPT_NEW)
    return html


# ---------- catalog.csv sale_price column ----------
def catalog_sale(p, regular):
    """Sale price for the catalogue feed ('' when none)."""
    if p.get('nosale') or p.get('soldout'):
        return ''
    if regular == p['price'] and p.get('sp'):
        s = p['sp']
    elif p.get('hero') and regular == p['price']:
        s = p['hero']
    else:
        s = sale_price(regular)
    return s if s < regular else ''
