# Nightly photo clean-up — runbook

Shop: https://vyotevyetu.github.io (repo vyotevyetu/vyotevyetu.github.io, GitHub Pages).
Goal each night: fix the main photos of the next 15–20 products in `tools/photo_queue.json`
(ordered most-viewed first), then publish and log.

## Setup (fresh session)
```
git clone https://github.com/vyotevyetu/vyotevyetu.github.io /home/claude/site
mkdir -p /home/claude/seo /home/claude/dl /home/claude/night
cp /home/claude/site/tools/share.py /home/claude/site/tools/share_cache.json /home/claude/seo/
cp /home/claude/site/tools/apply_hd.py /home/claude/site/tools/sheet.py /home/claude/dl/
```
Poppins fonts for share.py live in /usr/share/fonts/truetype/google-fonts/ (if missing, skip share.py).

## For each queue item (take from the top; skip ids already in photo_log.json)
Look at `img/<id>.jpg` and the product name/detail in `products.json`. Then, in this order:

1. **Exact HD photo online.** Firecrawl image search (`sources:["images"]`) with brand + model code + name.
   Shell `curl` can download from Jumia (`ke.jumia.is/unsafe/fit-in/680x680/...`), Amazon, Alibaba/AliExpress CDNs and most shop sites;
   Facebook/Instagram `lookaside` links do not download. Accept ONLY the exact same product
   (same shape, design, colours, model code). Never another brand's look-alike.
   Apply with `apply_hd.py plan.json` (plan: `{"<id>":{"main":"/abs/path.jpg","extra":[...]}}`, crop optional as pixel box);
   the old photo moves to the end of the gallery automatically.
2. **Poster text on the photo.** Crop to the product only (no headlines, icon rows, badges, prices, phone numbers).
   Keep brand labels/codes that are printed on the product itself. Use `apply_hd.prep(src, dst, crop_box)`;
   put the crop as the new main via apply_hd plan (`main` = cropped file) so the poster stays in the gallery.
3. **Blurry/low-res (under 700px) and nothing better online.** Canva AI upscale:
   `upload-asset-from-url` with `https://vyotevyetu.github.io/img/<id>.jpg` → `upscale-image` → `get-upscale-image-job`
   → curl the download link → `prep()` into `img/<id>.jpg` and save a 390px-wide thumb to `img/t/<id>.jpg`
   (direct replace, no gallery move). (Vyote is keeping Canva Pro, so keep using this.)
   Crop first (step 2) if needed, publish, then upscale the published crop.

Always check results visually (contact sheet via `sheet.py out.jpg files...`). If unsure a match is exact, skip it and log "no exact match".
Never change prices, names, categories or text. Never delete products.

## Publish
```
cd /home/claude/site && python3 /home/claude/seo/share.py
cp /home/claude/seo/share_cache.json tools/
```
Append `{"id":..., "date":"YYYY-MM-DD", "action":"hd|crop|upscale|skip", "source":"url or note"}` to `tools/photo_log.json`.
Test: serve locally (`python3 -m http.server 8765`), open `/` and one fixed `p/<id>.html` at 390x844 in Playwright, no page errors.
Then `git add -A && git commit -m "Night photo clean-up <date>" && git push origin HEAD`.

## Report
Send the owner (Vyote) a short message: how many fixed (by type), list of names, items skipped and why,
items where his own photo or the supplier's original (sent as WhatsApp "Document") would help.

## Adding a new product batch
Prepare photos with `apply_hd.prep()` (main `img/<id>.jpg` + 390px thumb `img/t/<id>.jpg`, options/gallery in `img/v/`, videos in `vid/<id>-1.mp4` + `.jpg` poster).
Write the new listings (newest first) and their cart deals as JSON like `tools/batch_example_products.json` and `tools/batch_example_deals.json`, then from the repo root:
`python3 tools/add_batch.py new_products.json new_deals.json`
It updates products.json, index.html (PRODUCTS, SUBS, DEALS), new p/ pages, c/ category pages (cards, counts, new sections), sitemap.xml and catalog.csv. Run it once per batch (it refuses ids that already exist).
