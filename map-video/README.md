# Gatundu North — ward by ward (test clip)

A 37-second vertical (1080×1920) animated map video, made entirely from code:
satellite imagery + real ward boundaries + timed text, rendered frame by frame to MP4.

## Files

| File | What it is |
|---|---|
| `clip.html` | The animation. Everything on screen is driven by one function, `renderFrame(t)`. Edit `BEATS` (text per scene) and `CAMS` (camera moves) to change the story. |
| `prep_data.py` | Turns the OpenStreetMap boundaries in `data/` into `data/scene.json` (areas, label points, density dots). |
| `render.mjs` | Opens `clip.html` in headless Chromium, captures every frame, and pipes them to ffmpeg. |
| `assets/` | Photos from Wikimedia Commons, with their credits in `credits.json`. |

## Make a video

```bash
npm install                       # maplibre-gl + fonts
python3 prep_data.py              # only if the boundaries or ward numbers change
node render.mjs --at 5,12,30      # preview stills -> out/still_*.jpg
node render.mjs                   # full video -> out/gatundu-north.mp4 (about 10–15 min)
```

To add a voiceover, record it to match the timings below, then:

```bash
ffmpeg -i out/gatundu-north.mp4 -i voice.m4a -c:v copy -c:a aac -shortest out/final.mp4
```

## Voiceover script (matches the on-screen timings)

| Time | Say |
|---|---|
| 0:00 | This is Gatundu North, in Kiambu County. |
| 0:04 | A hundred and nine thousand, eight hundred and seventy people, on 286 square kilometres. |
| 0:07 | That's about 384 people per square kilometre, spread over four wards. |
| 0:09 | Githobokoni is the giant — 169 square kilometres, right up against Kieni Forest. |
| 0:12 | Gituamba is tea country, home to the Mataara Tea Factory. |
| 0:15 | Chania holds Kamwangi, the sub-county headquarters. |
| 0:18 | And Mang'u is the smallest ward — and the most crowded. |
| 0:21 | Tea is green gold here: Gachege and Mataara factories process the leaf. |
| 0:24 | There's also coffee, dairy, avocados, vegetables and arrowroots. |
| 0:27 | It used to be one seat, Gatundu — Jomo Kenyatta's constituency until 1978. |
| 0:30 | In 1997 it split into Gatundu North and Gatundu South. |
| 0:33 | Four wards. Which one is yours? |

## Facts and sources

- **Population 109,870 and area 286 km²**: KNBS 2019 Kenya Population and Housing Census, Vol. II.
- **Ward areas** (Githobokoni 169, Gituamba 59, Chania 32, Mang'u 27 km²): measured from the OpenStreetMap ward boundaries. They add up to 287 km², which matches the census.
- **Ward populations** (≈22,415 / 25,435 / 26,977 / 26,785): the approximate figures on the Gatundu North NG-CDF website. **These are not the official 2019 ward counts.** They add up to 101,612, not 109,870. Swap in the official KNBS ward figures when you have them (edit `WARD_POP` in `prep_data.py`); the densities on screen come from these numbers.
- **Tea factories**: Gachege (Githobokoni ward) and Mataara (Gituamba ward), from OpenStreetMap and KTDA.
- **Crops**: Kiambu news reports (K24, The Star, The Standard).
- **History**: Wikipedia, *Gatundu North Constituency*. Gatundu was Jomo Kenyatta's seat (1963–78). It was split into North and South for the 1997 election.

## Credits that must stay on screen

- Imagery © Esri, Maxar, Earthstar Geographics
- Boundaries © OpenStreetMap contributors
- Tea photo: Cmwaura, CC BY-SA 4.0. Coffee photo: Daniel Case, CC BY-SA 4.0 (Wikimedia Commons)
