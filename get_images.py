"""
get_images.py: fills the images/ folder for Spec Check in one go.

Run it from the site folder (the one with index.html):
    python get_images.py

It searches Wikimedia Commons (free-license photos), downloads a small
web-sized copy of the best match for every image slot the site uses,
saves it under the exact name the code expects, and writes
images/CREDITS.md with the author and license of each photo.

Only uses Python's standard library. Re-running skips files that already
exist, so you can delete one bad photo and run it again to get another.
To force a different photo for a slot, edit its search words below.
"""
import json, os, re, sys, time, urllib.parse, urllib.request, html, ssl, shutil, subprocess

API = "https://commons.wikimedia.org/w/api.php"
UA = "SpecCheckClassProject/1.0 (CSUN CIT 480 student project)"
PHOTO_W, LOGO_W = 900, 240   # pixel width of downloaded copies (keeps the site fast)

GUIDES = {
    "check-oil": "engine oil dipstick",
    "oil-change": "car oil change drain",
    "tire-care": "tire pressure gauge",
    "air-filter": "car engine air filter",
    "cabin-filter": "cabin air filter car",
    "battery-terminals": "car battery terminal",
    "brake-check": "car disc brake caliper",
    "coolant-check": "engine coolant reservoir",
    "belts-hoses": "serpentine belt engine",
    "spark-plugs": "spark plug",
    "warning-lights": "check engine light dashboard",
}
VEHICLES = [
    ("BMW", "3 Series"), ("BMW", "X3"), ("BMW", "X5"),
    ("Chevrolet", "Equinox"), ("Chevrolet", "Malibu"), ("Chevrolet", "Silverado 1500"),
    ("Dodge", "Charger"), ("Dodge", "Durango"), ("Dodge", "Grand Caravan"),
    ("Ford", "Escape"), ("Ford", "Explorer"), ("Ford", "F-150"),
    ("Honda", "Accord"), ("Honda", "CR-V"), ("Honda", "Civic"),
    ("Hyundai", "Elantra"), ("Hyundai", "Sonata"), ("Hyundai", "Tucson"),
    ("Mercedes-Benz", "C-Class"), ("Mercedes-Benz", "E-Class"), ("Mercedes-Benz", "GLC"),
    ("Nissan", "Altima"), ("Nissan", "Rogue"), ("Nissan", "Sentra"),
    ("Toyota", "Camry"), ("Toyota", "Corolla"), ("Toyota", "RAV4"),
    ("Volkswagen", "Jetta"), ("Volkswagen", "Passat"), ("Volkswagen", "Tiguan"),
]
MAKES = sorted({m for m, _ in VEHICLES} | {"Subaru"})
# Exact Wikimedia Commons files for each brand's logo (checked by hand).
LOGO_FILES = {
    "BMW": "BMW.svg",
    "Chevrolet": "Chevrolet-logo.svg",
    "Dodge": "Dodge logo.svg",
    "Ford": "Ford logo flat.svg",
    "Honda": "Honda.svg",
    "Hyundai": "Hyundai Motor Company logo.svg",
    "Mercedes-Benz": "Mercedes-Benz Logo 2010.svg",
    "Nissan": "Nissan 2020 logo.svg",
    "Toyota": "Toyota logo (Red).svg",
    "Volkswagen": "Volkswagen logo 2019.svg",
    "Subaru": "Subaru logo.svg",
}

def slug(s):
    return re.sub(r"^-|-$", "", re.sub(r"[^a-z0-9]+", "-", s.lower()))

def load_generations():
    if not os.path.exists("generations.js"):
        return {}
    src = open("generations.js", encoding="utf-8").read()
    return json.loads(src[src.index("{"): src.rindex("}") + 1])

def jobs():
    yield "images/hero.jpg", "car engine bay", "photo", PHOTO_W
    yield "images/footer-art.jpg", "mechanic tools wrench set", "photo", PHOTO_W
    for gid, q in GUIDES.items():
        yield f"images/guides/{gid}.jpg", q, "photo", PHOTO_W
    # One photo per generation, so a 2024 F-150 shows a 2021+ truck, not a 1970s one.
    for key, starts in load_generations().items():
        make, model = key.split("|")
        for i, start in enumerate(starts):
            end = starts[i + 1] - 1 if i + 1 < len(starts) else 2026
            yield (f"images/vehicles/{slug(make)}-{slug(model)}-{start}.jpg",
                   (make, model), "gen", PHOTO_W, (start, end))
    for make in MAKES:
        yield f"images/makes/{slug(make)}.png", "File:" + LOGO_FILES[make], "logo", LOGO_W

# Python's bundled certificates can be out of date on some PCs, which shows up
# as "CERTIFICATE_VERIFY_FAILED". So: use certifi if it is installed, and if
# Python still cannot verify, fall back to Windows' built-in curl.exe, which
# uses the Windows certificate store. Certificate checks stay on either way.
try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    CTX = ssl.create_default_context()
CURL = shutil.which("curl")
use_curl = False

def get_curl(url):
    r = subprocess.run([CURL, "-sSfL", "--max-time", "30", "-A", UA, url], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("curl: " + r.stderr.decode(errors="replace").strip())
    return r.stdout

def get(url, tries=5):
    global use_curl
    for i in range(tries):
        try:
            if use_curl:
                return get_curl(url)
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
                return r.read()
        except Exception as e:
            if not use_curl and CURL and "CERTIFICATE" in str(e).upper():
                print("  (Python's certificates failed, switching to Windows curl)")
                use_curl = True
                continue
            if i == tries - 1: raise
            wait = 15 * (i + 1) if "429" in str(e) else 2 * (i + 1)
            if "429" in str(e): print(f"  (Wikimedia says slow down, waiting {wait}s)")
            time.sleep(wait)
    return get_curl(url) if use_curl else None

def search(query, kind, width, years=None):
    if query.startswith("File:"):   # exact file, no searching
        params = {"action": "query", "format": "json", "titles": query,
                  "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata", "iiurlwidth": width}
        return pick(json.loads(get(API + "?" + urllib.parse.urlencode(params))), kind)
    params = {
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrlimit": 30 if years else 12, "gsrsearch": query + (" filetype:drawing" if kind == "logo" else " filetype:bitmap"),
        "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata", "iiurlwidth": width,
    }
    return pick(json.loads(get(API + "?" + urllib.parse.urlencode(params))), kind, years)

# Hand-checked photos for generations and facelifts the automatic search gets wrong or misses.
PINNED = {
    "images/vehicles/mercedes-benz-e63-amg-2014.jpg": "File:Mercedes-Benz E-Klasse (W212) E 63 AMG (2014) (52451060697).jpg",
    "images/vehicles/mercedes-benz-e63-amg-2010.jpg": "File:Mercedes-Benz W212 E 63 AMG Black 01.jpg",
    "images/vehicles/mercedes-benz-e63-amg-2007.jpg": "File:2006-2009 Mercedes-Benz E 63 AMG (W211) sedan 01.jpg",
    "images/vehicles/mercedes-benz-e-class-2014.jpg": "File:Mercedes-Benz E-Klasse (W212) E 300 BlueTEC (2015) (52018660974).jpg",
    "images/vehicles/mercedes-benz-e-class-2010.jpg": "File:2010 Mercedes-Benz E350 4Matic in Palladium Silver Metallic, Front Right, 05-22-2022.jpg",
    "images/vehicles/mercedes-benz-c-class-2001.jpg": "File:2002 Mercedes-Benz C 200 Kompressor (W 203) Elegance sedan (2010-06-22).jpg",
    "images/vehicles/bmw-x5-m-2024.jpg": "File:2025 BMW X5 M Competition.jpg",
    "images/vehicles/bmw-x5-m-2020.jpg": "File:BMW X5 M (F95) China.jpg",
    "images/vehicles/bmw-x5-m-2015.jpg": "File:BMW X5 M F15 Donington Grey 01.jpg",
    "images/vehicles/bmw-m5-2006.jpg": "File:BMW M5 (E60) Greater Toronto Area, Canada (1).jpg",
    "images/vehicles/bmw-m5-2000.jpg": "File:2003 BMW M5 (E39) (6307329802).jpg",
    "images/vehicles/bmw-x5-m-2010.jpg": "File:BMW X5 M - Flickr - Alexandre Prévot (1).jpg",
    "images/vehicles/mercedes-benz-c63-amg-2024.jpg": "File:Mercedes-AMG C 63 S E Performance (W206) front.jpg",
    "images/vehicles/bmw-3-series-2009.jpg": "File:2009 BMW 328i sedan.jpg",
    "images/vehicles/bmw-3-series-2016.jpg": "File:2017 BMW 330i xDrive Sedan in Jet Black, front right, 2025-10-17.jpg",
    "images/vehicles/bmw-3-series-2019.jpg": "File:2020 BMW 330i xDrive in Mineral White, Front Right, 07-19-2022.jpg",
    "images/vehicles/bmw-3-series-2023.jpg": "File:BMW 3-Series (G20) 330i (2023) (53490165475).jpg",
    "images/vehicles/bmw-5-series-2024.jpg": "File:BMW 5-Series (G60) 530i xDrive (2024) (53797791357).jpg",
    "images/vehicles/bmw-x5-2019.jpg": "File:2019 BMW X5 xDrive30d M Sport Automatic 3.0 Front.jpg",
    "images/vehicles/bmw-x5-2024.jpg": "File:2024 BMW X5.jpg",
    "images/vehicles/dodge-challenger-2008.jpg": "File:2010 Dodge Challenger RT, Front Right, 10-26-2020.jpg",
    "images/vehicles/dodge-challenger-2015.jpg": "File:2015 Dodge Challenger RT Scat Pack in Pitch Black, Front Right, 05-13-2022.jpg",
    "images/vehicles/dodge-charger-2006.jpg": "File:2008 Dodge Charger SE in Inferno Red Crystal Pearl, Front Left, 08-17-2023.jpg",
    "images/vehicles/dodge-charger-2011.jpg": "File:2013 Dodge Charger.jpg",
    "images/vehicles/dodge-charger-2015.jpg": "File:2019 Dodge Charger SXT in B5 Blue Pearl, Front Right, 05-21-2022.jpg",
    "images/vehicles/dodge-charger-2024.jpg": "File:2024 Dodge Charger Daytona RT, front 4.14.25.jpg",
    "images/vehicles/dodge-durango-2011.jpg": "File:2012 Dodge Durango RT.jpg",
    "images/vehicles/dodge-durango-2014.jpg": "File:2018 Dodge Durango RT 5.7L Hemi front 4.20.19.jpg",
    "images/vehicles/dodge-durango-2021.jpg": "File:2021 Dodge Durango GT (facelift), front 6.8.22.jpg",
    "images/vehicles/dodge-grand-caravan-2008.jpg": "File:2008 Dodge Grand Caravan in Modern Blue Pearlcoat, front left, 10-12-2025.jpg",
    "images/vehicles/dodge-grand-caravan-2011.jpg": "File:2017 Dodge Grand Caravan GT, front 10.27.21.jpg",
    "images/vehicles/honda-accord-2008.jpg": "File:2008 Honda Accord EX-L, Front Right, 11-21-2021.jpg",
    "images/vehicles/honda-accord-2013.jpg": "File:2013 Honda Accord EX-L, Front Left, 09-15-2020.jpg",
    "images/vehicles/honda-accord-2016.jpg": "File:2016 Honda Accord EX sedan, front right.jpg",
    "images/vehicles/honda-accord-2018.jpg": "File:2018 Honda Accord front 4.1.18.jpg",
    "images/vehicles/honda-accord-2021.jpg": "File:2021 Honda Accord Sport (facelift), front 11.30.21.jpg",
    "images/vehicles/honda-civic-2012.jpg": "File:2012 Honda Civic LX Sedan in Alabaster Silver Metallic, front right, 2025-06-14.jpg",
    "images/vehicles/honda-civic-2014.jpg": "File:2014 Honda Civic Si Sedan in Rallye Red, front left, 2024-10-04.jpg",
    "images/vehicles/honda-civic-2016.jpg": "File:2016 Honda Civic EX-T in Modern Steel Metallic, front left, 04-26-2025.jpg",
    "images/vehicles/honda-civic-2019.jpg": "File:2019 Honda Civic LX sedan, front left.jpg",
    "images/vehicles/hyundai-elantra-2017.jpg": "File:2017 Hyundai Elantra, Front Right, 04-27-2021.jpg",
    "images/vehicles/hyundai-elantra-2019.jpg": "File:2019 Hyundai Elantra, Front Right, 10-31-2020.jpg",
    "images/vehicles/hyundai-elantra-2021.jpg": "File:2021 Hyundai Elantra Limited in Quartz White, front right.jpg",
    "images/vehicles/hyundai-elantra-2024.jpg": "File:2024 Hyundai Elantra (facelift), front 2.2.24.jpg",
    "images/vehicles/hyundai-sonata-2006.jpg": "File:2008 Hyundai Sonata (Montreal).jpg",
    "images/vehicles/hyundai-sonata-2015.jpg": "File:2015 Hyundai Sonata Sport (cropped).jpg",
    "images/vehicles/hyundai-sonata-2018.jpg": "File:2018 Hyundai Sonata SE, Front Left, 06-07-2020.jpg",
    "images/vehicles/hyundai-sonata-2024.jpg": "File:2024 Hyundai Sonata (facelift), front.jpg",
    "images/vehicles/mercedes-benz-c-class-2019.jpg": "File:2020 Mercedes-Benz C300 AMG Line Night Edition Premium 2.0 Front.jpg",
    "images/vehicles/mercedes-benz-c-class-2022.jpg": "File:2022 Mercedes-Benz C300 AMG Line Premium - 1999cc 2.0 (258PS) Petrol - Obsidian Black - 02-2024, Front.jpg",
    "images/vehicles/mercedes-benz-cla-2014.jpg": "File:2014 Mercedes-Benz CLA 250 (C 117) Sport 4MATIC sedan (2015-07-16) 01.jpg",
    "images/vehicles/mercedes-benz-cla-2017.jpg": "File:2017 Mercedes-Benz CLA 45 AMG (C 117) sedan (2018-10-29) 01.jpg",
    "images/vehicles/mercedes-benz-e-class-2021.jpg": "File:2021 Mercedes-Benz E 200 front.jpg",
    "images/vehicles/mercedes-benz-e-class-2024.jpg": "File:Mercedes-Benz E-Klasse (W214) E 350 4MATIC (2024) (54168582360).jpg",
    "images/vehicles/mercedes-benz-glc-2016.jpg": "File:2017 Mercedes-Benz GLC 220d AMG Line 4MATIC Front.jpg",
    "images/vehicles/nissan-altima-2016.jpg": "File:2016 Nissan Altima SV, Front Left, 03-26-2021.jpg",
    "images/vehicles/nissan-altima-2019.jpg": "File:2019 Nissan Altima front 12.24.18.jpg",
    "images/vehicles/nissan-altima-2023.jpg": "File:2023 Nissan Altima SR in Brilliant Silver Metallic, front right.jpg",
    "images/vehicles/nissan-rogue-2014.jpg": "File:2014 Nissan Rogue S AWD front left.jpg",
    "images/vehicles/nissan-rogue-2017.jpg": "File:2017 Nissan Rogue, Front Right, 09-13-2020.jpg",
    "images/vehicles/nissan-rogue-2024.jpg": "File:2024 Nissan Rogue SV Moonroof in Gun Metallic, front right, 2026-06-14.jpg",
    "images/vehicles/chevrolet-silverado-1500-2007.jpg": "File:Chevrolet Silverado LT Z71 4x4 2010 (16612319159).jpg",
    "images/vehicles/subaru-crosstrek-2013.jpg": "File:2013 Subaru XV Crosstrek, front left view.jpg",
    "images/vehicles/subaru-forester-2003.jpg": "File:2003-2005 Subaru Forester -- 02-14-2012.jpg",
    "images/vehicles/subaru-impreza-2012.jpg": "File:2012 Subaru Impreza Sport -- 02-29-2012 front.JPG",
    "images/vehicles/toyota-corolla-2014.jpg": "File:2014 Toyota Corolla S (E170).jpg",
    "images/vehicles/toyota-corolla-2017.jpg": "File:2017 Toyota Corolla LE in Falcon Grey Metallic, front left, 2025-04-27.jpg",
    "images/vehicles/toyota-corolla-2020.jpg": "File:2020 Toyota Corolla SE Upgrade Package Sedan in Classic Silver Metallic, front left, 2025-04-20.jpg",
    "images/vehicles/volkswagen-atlas-2018.jpg": "File:2018 Volkswagen Atlas SE, front 3.24.23.jpg",
    "images/vehicles/volkswagen-atlas-2021.jpg": "File:2021 Volkswagen Atlas SE, front 3.24.23.jpg",
    "images/vehicles/volkswagen-atlas-2024.jpg": "File:2024 Volkswagen Atlas Peak Edition SE 2.0T, front 12.17.23.jpg",
    "images/vehicles/volkswagen-jetta-2015.jpg": "File:2016 Volkswagen Jetta S TSI, front right, 09-02-2022.jpg",
    "images/vehicles/volkswagen-jetta-2019.jpg": "File:2019 Volkswagen Jetta 1.4L front 3.22.19.jpg",
    "images/vehicles/volkswagen-jetta-2022.jpg": "File:2022 Volkswagen Jetta Comfortline Sport in Platinum Grey Metallic, Front Right, 04-24-2022.jpg",
    "images/vehicles/volkswagen-passat-2001.jpg": "File:2004 Volkswagen Passat GLS TDI in Black, Front Left, 08-01-2022.jpg",
    "images/vehicles/volkswagen-passat-2012.jpg": "File:2014 Volkswagen Passat NMS front view.jpg",
    "images/vehicles/volkswagen-passat-2016.jpg": "File:2016 Volkswagen Passat SE, front 4.4.23.jpg",
    "images/vehicles/volkswagen-passat-2020.jpg": "File:2020 Volkswagen Passat (NMS II), front 8.29.20.jpg",
}

# How each make and model can appear in a Commons file name.
MAKE_NAMES = {"Mercedes-Benz": r"Mercedes(?:-Benz|-AMG)?", "Chevrolet": r"Chevrolet|Chevy", "Volkswagen": r"Volkswagen|VW"}
MODEL_NAMES = {
    "3 Series": r"3[ -]Series|3\d\d[ixde]{0,2}",
    "5 Series": r"5[ -]Series|5\d\d[ixde]{0,2}",
    "C-Class": r"C-Class|C ?\d{3}",
    "E-Class": r"E-Class|E ?\d{3}",
    "Silverado 1500": r"Silverado(?: 1500)?(?! ?[23]500)",
    "Crosstrek": r"(?:XV )?Crosstrek",
    "C63 AMG": r"(?:AMG )?C ?63(?: S)?(?: AMG)?",
    "E63 AMG": r"(?:AMG )?E ?63(?: S)?(?: AMG)?",
    "F-150 Raptor": r"F-150 (?:SVT )?Raptor",
    "Elantra N": r"Elantra N(?! ?Line)",
}
# File names with these words are skipped (wrong variant, or not a photo of the outside of the car).
BAD_WORDS = re.compile(r"lightning|raptor|type r|interior|dashboard|engine|rear|concept|police|"
                       r"interceptor|taxi|racing|race car|nascar|ambulance|fire truck|cockpit|seats?\b|trunk|badge|wheel|"
                       r"grille|detail|emblem|logo|headlight|taillight|tail light|suspension|chassis|cutaway|display|"
                       r"steering|console|door panel|cargo|close|\bb8\b|china|\bjapan|\bindia|\bbrazil|"
                       # different models that share a name: Corolla Cross, Camry Solara, Passat CC, Impreza WRX, etc.
                       r"t-modell|kombi|super bee|daytona|hellcat|\bsrt|star wars|novelty|wagon|estate|variant|coup[eé]|convertible|cabrio|tourer|fielder|altis|\bsti\b|pursuit|crown badge|"
                       r"x5 m\b|elantra n\b(?! ?line)|corolla cross|corolla im\b|solara|passat cc|wrx|sport trac|verso|elantra gt|elantra touring", re.I)

def is_bad(title, model):
    """True if the file name has a word from BAD_WORDS, unless that word is part of
    the model's own name (so 'Raptor' is fine for the F-150 Raptor, not the F-150)."""
    m = model.lower()
    return any(x.group(0).lower() not in m for x in BAD_WORDS.finditer(title))

def title_years(title, make, model):
    """Model years a file name starts with, e.g. '2006 Ford F-150 XLT...' -> (2006, 2006),
    '2001-2004 Dodge Grand Caravan' -> (2001, 2004). None if it doesn't follow that pattern."""
    mk = MAKE_NAMES.get(make, re.escape(make))
    md = MODEL_NAMES.get(model, re.escape(model))
    m = re.match(rf"File:(\d{{4}})(?:[-–](\d{{4}}))? (?:{mk}) (?:{md})(?![\w-])", title, re.I)
    if not m:
        return None
    a = int(m.group(1)); b = int(m.group(2) or a)
    return a, b

def find_generation_photo(make, model, years, width):
    start, end = years
    mid = (start + end) // 2
    order = sorted(range(max(start, 1990), min(end, 2026) + 1), key=lambda y: abs(y - mid))
    # Search by model name; for models usually named by trim (328i, C300) search the make instead.
    word = {"3 Series": "BMW", "5 Series": "BMW", "C-Class": "Mercedes", "E-Class": "Mercedes", "Silverado 1500": "Silverado",
            "C63 AMG": "AMG", "E63 AMG": "AMG", "X5 M": "X5", "F-150 Raptor": "Raptor",
            "Civic Type R": "Type R", "Elantra N": "Elantra"}.get(model, model)
    for year in order:
        params = {"action": "query", "format": "json", "list": "search", "srnamespace": 6, "srlimit": 50,
                  "srprop": "", "srsearch": f'intitle:{year} intitle:"{word}" filetype:bitmap'}
        hits = json.loads(get(API + "?" + urllib.parse.urlencode(params))).get("query", {}).get("search", [])
        good = []
        for h in hits:
            t = h["title"]
            yrs = title_years(t, make, model)
            # the whole year range in the name must sit inside this generation
            if yrs and start <= yrs[0] and yrs[1] <= end and not is_bad(t, model):
                good.append(t)
        if not good:
            continue
        # front views first; then side/three-quarter shots; never rely on unlabeled close-ups first
        good.sort(key=lambda t: (0 if "front" in t.lower() else 1 if re.search(r"left|right|side|profile", t, re.I) else 2))
        params = {"action": "query", "format": "json", "titles": "|".join(good[:10]),
                  "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata", "iiurlwidth": width}
        data = json.loads(get(API + "?" + urllib.parse.urlencode(params)))
        for p in data.get("query", {}).get("pages", {}).values():
            p["index"] = good.index(p["title"]) if p["title"] in good else 99
        url, info = pick(data, "photo")
        if url:
            return url, info
        time.sleep(1)
    return None, None

def in_years(title, years):
    # True if the file name mentions a model year inside this generation.
    return any(years[0] <= int(y) <= years[1] for y in re.findall(r"(?<!\d)(19\d\d|20\d\d)(?!\d)", title))

def pick(data, kind, years=None):
    pages = sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    if years:   # prefer photos whose file name says a year in this generation
        pages = [p for p in pages if in_years(p["title"], years)] + [p for p in pages if not in_years(p["title"], years)]
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        mime, url = ii.get("mime", ""), ii.get("thumburl")
        if not url: continue
        if kind == "photo" and (mime != "image/jpeg" or ii.get("width", 0) < ii.get("height", 1)):
            continue   # landscape JPEG photos only
        if kind == "logo" and mime not in ("image/svg+xml", "image/png"):
            continue
        meta = ii.get("extmetadata", {})
        clean = lambda k: html.unescape(re.sub(r"<[^>]+>", "", meta.get(k, {}).get("value", ""))).strip()
        return url, {"title": p["title"].replace("File:", ""), "author": clean("Artist") or "Unknown",
                     "license": clean("LicenseShortName") or "See source", "source": ii.get("descriptionurl", "")}
    return None, None

def main():
    root = os.path.dirname(os.path.abspath(__file__))
    os.chdir(root)
    if not os.path.exists("index.html"):
        sys.exit("Put this script in the site folder (next to index.html) and run it again.")
    credits_path = "images/CREDITS.md"
    credits = {}
    if os.path.exists(credits_path):
        for line in open(credits_path, encoding="utf-8"):
            m = re.match(r"\| `([^`]+)` \|", line)
            if m: credits[m.group(1)] = line.rstrip("\n")
    all_jobs = [j + (None,) * (5 - len(j)) for j in jobs()]
    print("Tip: to redo the car photos, delete the images\\vehicles folder first.\n"); got = skipped = missed = 0
    for i, (path, query, kind, width, years) in enumerate(all_jobs, 1):
        tag = f"[{i}/{len(all_jobs)}] {path}"
        # a hand-picked photo replaces whatever was downloaded there before
        stale_pin = path in PINNED and PINNED[path].replace("File:", "") not in credits.get(path, "")
        if os.path.exists(path) and not stale_pin:
            print(f"{tag}: already there, skipping"); skipped += 1; continue
        try:
            if kind == "gen" and path in PINNED:
                url, info = search(PINNED[path], "photo", width)
            elif kind == "gen":
                url, info = find_generation_photo(query[0], query[1], years, width)
            else:
                url, info = search(query, kind, width, years)
            if not url:
                if kind == "gen":
                    print(f"{tag}: no clearly matching photo for {years[0]}-{years[1]}, skipping (site shows the brand logo)")
                else:
                    print(f"{tag}: no match for '{query}' (edit its search words and re-run)")
                missed += 1; continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f: f.write(get(url))
            row = f"| `{path}` | {info['title']} | {info['author']} | {info['license']} | {info['source']} |"
            credits[path] = row.replace("\n", " ")
            print(f"{tag}: saved ({os.path.getsize(path)//1024} KB)"); got += 1
            time.sleep(2)   # be polite to Wikimedia (too fast = error 429)
        except Exception as e:
            print(f"{tag}: failed ({e})"); missed += 1
    os.makedirs("images", exist_ok=True)
    with open(credits_path, "w", encoding="utf-8") as f:
        f.write("# Image credits\n\nAll images from Wikimedia Commons. Brand logos are trademarks of their owners, used for a class project.\n\n")
        f.write("| File | Title | Author | License | Source |\n|---|---|---|---|---|\n")
        for p in sorted(credits): f.write(credits[p] + "\n")
    print(f"\nDone: {got} downloaded, {skipped} already there, {missed} missing. Credits in {credits_path}")

if __name__ == "__main__":
    main()
