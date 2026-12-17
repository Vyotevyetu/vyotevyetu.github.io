"""Add HD photos to shop listings and update products.json, index.html, p/<id>.html, thumbnails and catalog.csv.
Plan entries: id -> {"main": path or None, "extra": [paths], "crop": {path: box}}
If "main" is given, the HD photo becomes the main image and the old supplier photo moves into the gallery (last).
"""
import json, re, csv, io, os, sys, html
from PIL import Image

SITE = '/home/claude/site'
BASE = 'https://vyotevyetu.github.io/img/'


def prep(src, dst, crop=None, square=True):
    im = Image.open(src)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        bg = Image.new('RGBA', im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        im = bg
    im = im.convert('RGB')
    if crop:
        im = im.crop(crop)
    # trim plain white margins, then pad back evenly
    g = im.convert('L').point(lambda v: 255 if v < 246 else 0)
    bb = g.getbbox()
    whiteish = bb and (bb[2] - bb[0]) * (bb[3] - bb[1]) < 0.92 * im.width * im.height
    if whiteish and square:
        im = im.crop(bb)
        side = int(max(im.size) * 1.12)
        c = Image.new('RGB', (side, side), 'white')
        c.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
        im = c
    if max(im.size) > 1080:
        im.thumbnail((1080, 1080), Image.LANCZOS)
    im.save(dst, 'JPEG', quality=86, optimize=False, progressive=True)


def next_free(pid, used):
    n = 1
    while f'{pid}-g{n}' in used or os.path.exists(f'{SITE}/img/v/{pid}-g{n}.jpg'):
        n += 1
    used.add(f'{pid}-g{n}')
    return f'{pid}-g{n}'


def main(plan_file):
    plan = json.load(open(plan_file))
    P = json.load(open(f'{SITE}/products.json'))
    byid = {p['id']: p for p in P}
    changed = []
    for pid, spec in plan.items():
        p = byid[pid]
        used = set(p.get('imgs', []))
        imgs = list(p.get('imgs', []))
        new_extra = []
        crops = spec.get('crop', {})
        if spec.get('main'):
            old = next_free(pid, used)
            os.replace(f'{SITE}/img/{pid}.jpg', f'{SITE}/img/v/{old}.jpg')
            prep(spec['main'], f'{SITE}/img/{pid}.jpg', crops.get(spec['main']))
            t = Image.open(f'{SITE}/img/{pid}.jpg')
            t.thumbnail((390, 10000), Image.LANCZOS)
            t.save(f'{SITE}/img/t/{pid}.jpg', 'JPEG', quality=80)
            supplier_tail = [old]
        else:
            supplier_tail = []
        for src in spec.get('extra', []):
            nm = next_free(pid, used)
            prep(src, f'{SITE}/img/v/{nm}.jpg', crops.get(src))
            new_extra.append(nm)
        p['imgs'] = new_extra + imgs + supplier_tail if spec.get('main') else imgs + new_extra
        if spec.get('detail_add') and spec['detail_add'] not in p['detail']:
            p['detail'] = p['detail'].rstrip() + ' ' + spec['detail_add']
        changed.append(pid)

    json.dump(P, open(f'{SITE}/products.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    # index.html product data
    h = open(f'{SITE}/index.html', encoding='utf-8').read()
    h = re.sub(r'^const PRODUCTS = .*;$', lambda m: 'const PRODUCTS = ' + json.dumps(P, ensure_ascii=False) + ';', h, count=1, flags=re.M)
    open(f'{SITE}/index.html', 'w', encoding='utf-8').write(h)

    # product pages
    for pid in changed:
        p = byid[pid]
        fn = f'{SITE}/p/{pid}.html'
        s = open(fn, encoding='utf-8').read()
        alt = re.search(r'<img id="mainimg" src="[^"]+" alt="([^"]*)"', s).group(1)
        allimgs = [pid]
        for x in list((p.get('vi') or {}).values()) + p['imgs']:
            if x != p.get('dupmain') and x not in allimgs:
                allimgs.append(x)
        gal = '<div class="gal">' + ''.join(
            f'<img loading="lazy" src="../img/{"" if n == pid else "v/"}{n}.jpg" alt="{alt} photo {k+1}" onclick="document.getElementById(\'mainimg\').src=this.src">'
            for k, n in enumerate(allimgs)) + '</div>'
        s = re.sub(r'<div class="gal">.*?</div>', '', s, count=1)
        s = re.sub(r'(<img id="mainimg" [^>]*>)', lambda m: m.group(1) + gal, s, count=1)
        s = re.sub(r'"image": \[[^\]]*\]', lambda m: '"image": ' + json.dumps([BASE + ('' if n == pid else 'v/') + n + '.jpg' for n in allimgs]), s, count=1)
        if p['detail']:
            pass
        open(fn, 'w', encoding='utf-8').write(s)

    # catalog feed
    raw = open(f'{SITE}/catalog.csv', encoding='utf-8', newline='').read()
    rows = list(csv.reader(io.StringIO(raw)))
    hd = rows[0]; ia = hd.index('additional_image_link'); ii = hd.index('id')
    for r in rows[1:]:
        if r[ii] in changed:
            r[ia] = ','.join(BASE + 'v/' + n + '.jpg' for n in byid[r[ii]]['imgs'][:10])
    o = io.StringIO(); csv.writer(o, lineterminator='\n').writerows(rows)
    open(f'{SITE}/catalog.csv', 'w', encoding='utf-8', newline='').write(o.getvalue())
    print('updated', changed)


if __name__ == '__main__':
    main(sys.argv[1])
