"""Build data/scene.json for the Gatundu North test clip from the OSM boundaries."""
import json, math, random

random.seed(7)
wards_fc = json.load(open("data/gatundu_north.geojson"))
ctx_fc = json.load(open("data/context.geojson"))

# Approximate ward populations published by Gatundu North NG-CDF (gatundu-north.ngcdf.go.ke).
# Not the 2019 ward census table; shown on screen as "≈".
WARD_POP = {"Githobokoni": 22415, "Gituamba": 25435, "Chania": 26977, "Mang'u": 26785}
COLORS = {"Githobokoni": "#2EC4B6", "Gituamba": "#FFB627", "Chania": "#FF6B6B", "Mang'u": "#B388FF"}
PEOPLE_PER_DOT = 250

def ring_area_km2(ring):
    lat0 = math.radians(sum(p[1] for p in ring) / len(ring)); R = 6371.0088
    xy = [(math.radians(p[0]) * R * math.cos(lat0), math.radians(p[1]) * R) for p in ring]
    return abs(sum(xy[i][0] * xy[i - 1][1] - xy[i - 1][0] * xy[i][1] for i in range(len(xy)))) / 2

def inside(pt, ring):
    x, y = pt; c = False; j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]; xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c

def bbox(ring):
    xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
    return [min(xs), min(ys), max(xs), max(ys)]

def dist_to_edge(pt, ring):
    best = 1e9
    for i in range(len(ring) - 1):
        (x1, y1), (x2, y2) = ring[i], ring[i + 1]
        dx, dy = x2 - x1, y2 - y1
        t = max(0, min(1, ((pt[0] - x1) * dx + (pt[1] - y1) * dy) / (dx * dx + dy * dy or 1)))
        best = min(best, math.hypot(pt[0] - x1 - t * dx, pt[1] - y1 - t * dy))
    return best

def label_point(ring):
    """Interior point far from the edges (coarse grid search)."""
    b = bbox(ring); best = None
    for i in range(41):
        for j in range(41):
            p = (b[0] + (b[2] - b[0]) * i / 40, b[1] + (b[3] - b[1]) * j / 40)
            if inside(p, ring):
                d = dist_to_edge(p, ring)
                if best is None or d > best[0]:
                    best = (d, p)
    return list(best[1])

wards, dots, gn = [], [], None
for f in wards_fc["features"]:
    name = f["properties"]["name"]; ring = f["geometry"]["coordinates"][0]
    area = ring_area_km2(ring)
    if name == "Gatundu North":
        gn = {"ring": ring, "bbox": bbox(ring), "area": area}
        continue
    pop = WARD_POP[name]
    wards.append({"name": name, "color": COLORS[name], "area": round(area, 1), "pop": pop,
                  "density": round(pop / area), "bbox": bbox(ring), "label": label_point(ring)})
    b = bbox(ring); n = round(pop / PEOPLE_PER_DOT)
    while n:
        p = (random.uniform(b[0], b[2]), random.uniform(b[1], b[3]))
        if inside(p, ring):
            dots.append({"type": "Feature", "properties": {"ward": name, "r": random.random()},
                         "geometry": {"type": "Point", "coordinates": [round(p[0], 5), round(p[1], 5)]}})
            n -= 1

ward_features = []
for f in wards_fc["features"]:
    if f["properties"]["name"] != "Gatundu North":
        ward_features.append({"type": "Feature", "properties": {"name": f["properties"]["name"],
                              "color": COLORS[f["properties"]["name"]]}, "geometry": f["geometry"]})

ctx = {f["properties"]["name"]: f for f in ctx_fc["features"]}
gs_ring = ctx["Gatundu South"]["geometry"]["coordinates"][0]
ki_geom = ctx["Kiambu"]["geometry"]
ki_ring = ki_geom["coordinates"][0] if ki_geom["type"] == "Polygon" else max(
    (p[0] for p in ki_geom["coordinates"]), key=len)

scene = {
    "census": {"population": 109870, "area_official": 286, "year": 2019},
    "gn": {"bbox": gn["bbox"], "label": label_point(gn["ring"]), "area": round(gn["area"], 1)},
    "gs": {"bbox": bbox(gs_ring), "label": label_point(gs_ring)},
    "kiambu": {"bbox": bbox(ki_ring)},
    "wards": wards,
    "places": [
        {"name": "Kamwangi", "note": "Sub-county HQ", "lnglat": [36.9002480, -0.9585820], "kind": "town"},
        {"name": "Gachege Tea Factory", "lnglat": [36.8067258, -0.9092387], "kind": "tea"},
        {"name": "Mataara Tea Factory", "lnglat": [36.7989956, -0.8611256], "kind": "tea"},
        {"name": "Kieni Forest", "lnglat": [36.6757214, -0.8540496], "kind": "forest"},
    ],
    "geo": {
        "wards": {"type": "FeatureCollection", "features": ward_features},
        "dots": {"type": "FeatureCollection", "features": dots},
        "gnLine": {"type": "Feature", "properties": {}, "geometry": {"type": "LineString", "coordinates": gn["ring"]}},
        "gs": {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [gs_ring]}},
        "gn": {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [gn["ring"]]}},
        "kiambu": {"type": "Feature", "properties": {}, "geometry": {"type": "LineString", "coordinates": ki_ring}},
    },
}
json.dump(scene, open("data/scene.json", "w"))
for w in wards:
    print(w["name"], w["area"], "km2", w["pop"], "pop", w["density"], "/km2", "label", [round(v, 3) for v in w["label"]])
print("GN area", gn["area"], "dots", len(dots), "density", round(109870 / 286))
