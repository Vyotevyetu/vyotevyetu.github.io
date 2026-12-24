#!/usr/bin/env python3
"""Build eye-catching WhatsApp/Facebook preview images + meta for every s/*.html share page.
Only re-renders pages whose content changed (cache in seo/share_cache.json)."""
import json, re, os, glob, hashlib, math, datetime, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

S = '/home/claude/site'; B = 'https://vyotevyetu.github.io/'
CACHE = '/home/claude/seo/share_cache.json'
FB = '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf'
FONTS = sorted(glob.glob('/usr/share/fonts/truetype/google-fonts/Poppins-*.ttf'))
FM = next((f for f in FONTS if f.endswith('Poppins-Medium.ttf')), FB)
FR = next((f for f in FONTS if f.endswith('Poppins-Regular.ttf')), FM)
SALE_END = datetime.date(2027, 1, 1)
SALE_ON = datetime.date.today() < SALE_END
K = 2  # supersample

ix = open(f'{S}/index.html').read()
CATS = dict(json.loads(re.search(r'const CATS = (\[.*?\]);', ix).group(1)))
DEPTS = {d[0]: (d[1], d[2]) for d in json.loads(re.search(r'const DEPTS = (\[.*?\]);', ix).group(1))}
P = [p for p in json.load(open(f'{S}/products.json')) if not p.get('soldout')]

def slug(s): return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', s.lower())).strip('-')
def strip_emoji(s): return re.sub(r'^[^\w(]+\s*', '', s).strip()
def sp(p):
    x = p['price']
    if not SALE_ON or p.get('nosale') or x < 500: return x
    if p.get('sp'): return p['sp']  # smaller cut from the minimum-profit check (tools/minprofit.py)
    if x <= 1000: t = x - 40
    elif x <= 3000: t = x * 0.93
    else: t = max(x * 0.92, x - 1000)
    t = int(t); h = t // 100 * 100
    for c in (h + 90, h + 50, h - 10, h - 50):
        if c <= t: return c
    return t

maxadd = max(p.get('added', '') for p in P)
newcut = (datetime.date.fromisoformat(maxadd) - datetime.timedelta(days=14)).isoformat()

def products_for(c, s):
    if c == 'all': L = P; t = 'All products'
    elif c == 'new': L = [p for p in P if p.get('added', '') >= newcut]; t = 'New arrivals'
    elif c == 'deals': L = [p for p in P if p.get('was') or p.get('hero') or 'Any ' in p.get('detail', '')]; t = 'Deals & bundle offers'
    elif c in DEPTS: L = [p for p in P if p['cat'] in DEPTS[c][1]]; t = strip_emoji(DEPTS[c][0])
    else:
        L = [p for p in P if p['cat'] == c]; t = CATS.get(c, c).split(':')[0]
        if s:
            L = [p for p in L if slug(p.get('sub', '')) == s]
            if L: t = L[0]['sub']
    return t, L

def pick(L):
    have = [p for p in L if os.path.exists(f"{S}/img/{p['id']}.jpg")]
    have.sort(key=lambda p: (bool(p.get('best')), bool(p.get('hero')), p.get('added', '')), reverse=True)
    out, subs = [], set()
    for p in have:
        if p.get('sub') not in subs or len(have) < 6:
            out.append(p); subs.add(p.get('sub'))
        if len(out) == 3: break
    for p in have:
        if len(out) == 3: break
        if p not in out: out.append(p)
    return out

def F(path, size): return ImageFont.truetype(path, size * K)

def wrap(d, text, font, width, maxlines):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=font) <= width: cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines if len(lines) <= maxlines else None

def card(img_path, w, h, price):
    c = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 22 * K, fill='white')
    im = Image.open(img_path).convert('RGB')
    pad = 16 * K
    bw, bh = w - 2 * pad, h - 2 * pad
    ar = im.width / im.height
    if 0.6 <= ar <= 1.7:
        sc = max(bw / im.width, bh / im.height); im = im.resize((max(bw, int(im.width * sc)), max(bh, int(im.height * sc))), Image.LANCZOS)
        l, t = (im.width - bw) // 2, (im.height - bh) // 2; im = im.crop((l, t, l + bw, t + bh))
    else:
        im.thumbnail((bw, bh), Image.LANCZOS)
    m = Image.new('L', im.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), 14 * K, fill=255)
    c.paste(im, ((w - im.width) // 2, (h - im.height) // 2), m)
    f = F(FB, 22); txt = f'KES {price:,}'
    tw = d.textlength(txt, font=f); ph = 44 * K
    x0, y0 = 14 * K, h - ph - 14 * K
    d.rounded_rectangle((x0, y0, x0 + tw + 32 * K, y0 + ph), ph // 2, fill='#0b5d43')
    d.text((x0 + 16 * K, y0 + ph // 2), txt, font=f, fill='white', anchor='lm')
    return c

def place(base, cimg, x, y, angle):
    r = cimg.rotate(angle, resample=Image.BICUBIC, expand=True)
    sh = Image.new('RGBA', r.size, (0, 0, 0, 0))
    sh.paste((0, 0, 0, 110), (0, 0), r.split()[3])
    sh = sh.filter(ImageFilter.GaussianBlur(18 * K))
    base.alpha_composite(sh, (x + 10 * K, y + 18 * K))
    base.alpha_composite(r, (x, y))

LOGO = Image.open(f'{S}/img/apple-touch-icon.png').convert('RGBA')

def render(title, n, lo, items, out):
    W, H = 1200 * K, 630 * K
    bg = Image.new('RGBA', (W, H))
    top, bot = (14, 110, 80), (4, 48, 35)
    g = Image.linear_gradient('L').resize((W, H))
    bg = Image.composite(Image.new('RGBA', (W, H), bot + (255,)), Image.new('RGBA', (W, H), top + (255,)), g)
    glow = Image.new('RGBA', (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
    gd.ellipse((W * 0.52, -H * 0.25, W * 1.15, H * 0.9), fill=(255, 255, 255, 28))
    gd.ellipse((-W * 0.2, H * 0.6, W * 0.35, H * 1.4), fill=(255, 197, 49, 30))
    bg.alpha_composite(glow.filter(ImageFilter.GaussianBlur(60 * K)))
    d = ImageDraw.Draw(bg)
    if SALE_ON:  # confetti
        import random; rnd = random.Random(title)
        for _ in range(38):
            x, y = rnd.randint(0, W), rnd.randint(0, H); r = rnd.randint(3, 7) * K
            if x < 540 * K and 110 * K < y < 560 * K: continue
            col = rnd.choice([(255, 197, 49, 170), (230, 57, 70, 160), (255, 255, 255, 120)])
            d.ellipse((x - r, y - r, x + r, y + r), fill=col)
    # cards on the right
    n_it = len(items)
    if n_it >= 3:
        place(bg, card(f"{S}/img/{items[1]['id']}.jpg", 250 * K, 250 * K, sp(items[1])), 905 * K, 28 * K, 4)
        place(bg, card(f"{S}/img/{items[2]['id']}.jpg", 250 * K, 250 * K, sp(items[2])), 915 * K, 330 * K, -4)
        place(bg, card(f"{S}/img/{items[0]['id']}.jpg", 400 * K, 400 * K, sp(items[0])), 545 * K, 115 * K, -3)
    elif n_it == 2:
        place(bg, card(f"{S}/img/{items[1]['id']}.jpg", 300 * K, 300 * K, sp(items[1])), 860 * K, 150 * K, 4)
        place(bg, card(f"{S}/img/{items[0]['id']}.jpg", 400 * K, 400 * K, sp(items[0])), 560 * K, 110 * K, -3)
    elif n_it == 1:
        place(bg, card(f"{S}/img/{items[0]['id']}.jpg", 430 * K, 430 * K, sp(items[0])), 660 * K, 95 * K, -2)
    d = ImageDraw.Draw(bg)
    # brand row
    lg = LOGO.resize((58 * K, 58 * K), Image.LANCZOS)
    m = Image.new('L', lg.size, 0); ImageDraw.Draw(m).ellipse((0, 0, lg.width - 1, lg.height - 1), fill=255)
    d.ellipse((46 * K, 42 * K, 108 * K, 104 * K), fill='white')
    bg.paste(lg, (48 * K, 44 * K), m)
    d.text((122 * K, 73 * K), 'VYETU VYOTE', font=F(FB, 26), fill='white', anchor='lm')
    # measure block
    for size in (66, 58, 50, 44, 38, 34):
        tf = F(FB, size); lines = wrap(d, title, tf, 470 * K, 3 if size <= 50 else 2)
        if lines: break
    lines = lines or [title]
    bh = (58 if SALE_ON else 0) + len(lines) * int(size * 1.12) + 14 + 44
    y = int((130 + (560 - 130 - bh) / 2) * K)
    if SALE_ON:
        f = F(FB, 19); t = 'FESTIVE SALE  ·  ENDS 31 DEC'
        tw = d.textlength(t, font=f)
        d.rounded_rectangle((48 * K, y, 48 * K + tw + 36 * K, y + 40 * K), 20 * K, fill='#e63946')
        d.text((66 * K, y + 20 * K), t, font=f, fill='white', anchor='lm'); y += 58 * K
    for ln in lines:
        d.text((46 * K, y), ln, font=tf, fill='white'); y += int(size * 1.12) * K
    y += 14 * K
    # items pill + from price
    f = F(FB, 22); t = f'{n} ITEM' + ('S' if n != 1 else '')
    tw = d.textlength(t, font=f)
    d.rounded_rectangle((48 * K, y, 48 * K + tw + 36 * K, y + 44 * K), 22 * K, fill='#ffc531')
    d.text((66 * K, y + 22 * K), t, font=f, fill='#053b2b', anchor='lm')
    if lo:
        x = 48 * K + tw + 54 * K
        d.text((x, y + 22 * K), 'from', font=F(FM, 22), fill=(255, 255, 255, 220), anchor='lm')
        x += d.textlength('from ', font=F(FM, 22))
        d.text((x, y + 24 * K), f'KES {lo:,}', font=F(FB, 40), fill='#ffc531', anchor='lm')
    d.text((48 * K, 586 * K), 'Delivery in Nairobi & worldwide  ·  Pay with M-Pesa', font=F(FM, 19), fill=(255, 255, 255, 200), anchor='lm')
    bg.convert('RGB').resize((1200, 630), Image.LANCZOS).save(out, quality=86, optimize=False)

def esc(s): return s.replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;')

def main(only=None):
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    changed = 0
    for f in sorted(glob.glob(f'{S}/s/*.html')):
        name = os.path.basename(f)[:-5]
        h = open(f).read()
        m = re.search(r'#c=([\w-]+)(?:&s=([\w-]+))?', h)
        if not m: continue
        c, s = m.group(1), m.group(2)
        title, L = products_for(c, s)
        if not L: continue
        lo = min(sp(p) for p in L); items = pick(L)
        sig = hashlib.md5(json.dumps([title, len(L), lo, [(p['id'], sp(p), os.path.getmtime(f"{S}/img/{p['id']}.jpg")) for p in items], SALE_ON, 'v3']).encode()).hexdigest()
        out = f'{S}/img/share/{name}.jpg'
        if cache.get(name) != sig or not os.path.exists(out):
            render(title, len(L), lo, items, out); cache[name] = sig; changed += 1
        v = hashlib.md5(open(out, 'rb').read()).hexdigest()[:8]
        n = len(L); its = f'{n} item' + ('s' if n != 1 else '')
        ogt = f'{title}: {its} from KES {lo:,}'
        desc = f'Fresh picks at Vyetu Vyote, Nairobi. Delivery in Nairobi & worldwide, pay with M-Pesa.'
        h2 = re.sub(r'<title>.*?</title>', f'<title>{esc(title)}: {its} | Vyetu Vyote</title>', h, count=1)
        h2 = re.sub(r'(<meta name="description" content=")[^"]*', lambda m: m.group(1) + esc(desc), h2)
        h2 = re.sub(r'(<meta property="og:description" content=")[^"]*', lambda m: m.group(1) + esc(desc), h2)
        h2 = re.sub(r'(<meta property="og:title" content=")[^"]*', lambda m: m.group(1) + esc(ogt), h2)
        h2 = re.sub(r'(img/share/' + re.escape(name) + r'\.jpg)\?v=\w+', lambda m: m.group(1) + '?v=' + v, h2)
        if h2 != h: open(f, 'w').write(h2)
    json.dump(cache, open(CACHE, 'w'))
    print('share images rendered:', changed)

if __name__ == '__main__':
    main()
