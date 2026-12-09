"""Probe which Pinterest surfaces are reachable from a GitHub runner."""
import re, urllib.request, urllib.error

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}
TARGETS = [
    ("ideas-page",   "https://www.pinterest.com/ideas/anime-wallpaper/9351/"),
    ("search-page",  "https://www.pinterest.com/search/pins/?q=anime%20wallpaper"),
    ("board-page",   "https://www.pinterest.com/pinterest/anime/"),
    ("pin-shortlink","https://pin.it/5ccCKHsYJ"),
]
def get(url):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=45)
        return r.status, r.read(600000).decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return type(e).__name__, ""
lines=[]
for name, url in TARGETS:
    code, body = get(url)
    pins = set(re.findall(r'pinimg\.com/[a-z0-9/._-]+\.(?:jpg|jpeg|png|webp)', body, re.I))
    ids  = set(re.findall(r'"id":"(\d{10,25})"', body))
    lines.append(f"{name:14} status={code} bytes={len(body)} img_urls={len(pins)} pin_ids={len(ids)}")
    if pins: lines.append("   sample: " + list(pins)[0][:110])
    if ids:  lines.append("   ids: " + ", ".join(list(ids)[:5]))
open("probe-report.txt","w").write("\n".join(lines)+"\n")
print("\n".join(lines))
