"""Pick the 61 Snopes25 claims that are about a still image and download the claim image.

The image is the page's og:image (the picture shown at the top of the Snopes page).
Only the image file is kept; the Snopes article text is never read or stored.
Usage: python vmad/multimodal/get_images.py
"""
import csv, json, re, time, urllib.request
from pathlib import Path

HERE = Path(__file__).parent
IMG_WORDS = re.compile(r"\b(image|images|photo|photos|photograph|picture|screenshot|meme)\b", re.I)
UA = {"User-Agent": "Mozilla/5.0 (vmad-research)"}

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read()

rows = [r for r in csv.DictReader(open(HERE.parent / "snopes25_448.csv")) if IMG_WORDS.search(r["claim"])]
(HERE / "images").mkdir(exist_ok=True)
out = []
for r in rows:
    dst = HERE / "images" / f"{r['id']}.jpg"
    rec = {k: r[k] for k in ("id", "claim", "date", "gold", "url")}
    try:
        if not dst.exists():
            html = get(r["url"]).decode("utf-8", "ignore")
            m = re.search(r'<meta property="og:image" content="([^"]+)"', html)
            if not m:
                raise ValueError("no og:image")
            rec["image_url"] = m.group(1)
            dst.write_bytes(get(m.group(1)))
            time.sleep(1)
        rec["image"] = f"images/{dst.name}"
    except Exception as e:
        rec["error"] = str(e)
    out.append(rec)
    print(rec["id"], rec.get("error", "ok"))
json.dump(out, open(HERE / "image_claims.json", "w"), indent=1)
print(len(out), "claims,", sum("image" in r for r in out), "images")
