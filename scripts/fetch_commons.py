"""Download CC-licensed football videos from Wikimedia Commons and record attribution.
Usage: python scripts/fetch_commons.py "File:Kickoff Baker v Benedictine 2014.webm" [...]
License/author are read from the Commons API per file and written to data/videos/ATTRIBUTION.md."""
import pathlib
import re
import sys

import requests

API = "https://commons.wikimedia.org/w/api.php"
S = requests.Session()
S.headers["User-Agent"] = "RouteVisionAI-research/0.1 (portfolio project)"
strip = lambda s: re.sub("<[^>]+>", "", s or "").strip()

titles = sys.argv[1:]
r = S.get(API, params=dict(action="query", format="json", titles="|".join(titles), prop="imageinfo",
                           iiprop="url|size|extmetadata", iiextmetadatafilter="LicenseShortName|LicenseUrl|Artist")).json()
out_dir = pathlib.Path("data/videos/raw"); out_dir.mkdir(parents=True, exist_ok=True)
lines = []
for p in r["query"]["pages"].values():
    ii = p["imageinfo"][0]; md = ii["extmetadata"]; g = lambda k: strip(md.get(k, {}).get("value"))
    name = p["title"].split(":", 1)[1]
    dst = out_dir / re.sub(r"[^A-Za-z0-9._-]+", "_", name)
    print(f"{name}: {g('LicenseShortName')} by {g('Artist')} ({ii['size'] / 1e6:.1f} MB)")
    dst.write_bytes(S.get(ii["url"], timeout=300).content)
    lines.append(f"- `{dst.name}` - \"{name}\" by {g('Artist')} - {g('LicenseShortName')} ({g('LicenseUrl')}) - {ii['descriptionurl']}")
with open("data/videos/ATTRIBUTION.md", "a") as f:
    f.write("\n".join(lines) + "\n")
