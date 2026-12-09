"""Add wallpapers that exist in AniPix-Walls-2 to the AniPix-Walls index.

The fetch workflow downloads images into Walls-2 and commits them there, but
wallpapers.json lives in Walls-1 and nothing was appending the new files. Files
accumulated in the repo while the app never saw them.

Runs against the public API, so it needs no cross-repo token: it reads Walls-2,
writes Walls-1, and commits with the same repo's own token.
"""
import json, base64, subprocess, sys

def gh(*a, inp=None):
    return subprocess.run(["gh", "api"] + list(a), capture_output=True, text=True, input=inp)

W1 = "nobelfamily537-dev/AniPix-Walls"
W2 = "nobelfamily537-dev/AniPix-Walls-2"
CDN = "https://cdn.jsdelivr.net/gh/nobelfamily537-dev/AniPix-Walls-2@main"
CATS = ("anime", "anime2", "game")

def tree(repo):
    return json.loads(gh(f"repos/{repo}/git/trees/main").stdout).get("tree", [])

def w2_files():
    out = {}
    for c in CATS:
        r = gh(f"repos/{W2}/contents/{c}")
        if r.returncode != 0:
            continue
        for f in json.loads(r.stdout):
            out.setdefault(c, []).append(f["name"])
    return out

def w1_index():
    sha = next(t["sha"] for t in tree(W1) if t["path"] == "wallpapers.json")
    raw = gh(f"repos/{W1}/git/blobs/{sha}", "--jq", ".content").stdout
    return json.loads(base64.b64decode(raw))

def main(dry=False):
    files = w2_files()
    idx = w1_index()
    have = {e["id"] for v in idx["categories"].values() for e in v}

    # tags from the most recent staging manifest, when it still matches
    tags_by_id = {}
    r = gh(f"repos/{W2}/contents/staging/manifest.json")
    if r.returncode == 0:
        try:
            m = json.loads(base64.b64decode(json.loads(r.stdout)["content"]))
            for e in m:
                tags_by_id[e["id"]] = e.get("tags") or []
        except Exception:
            pass

    added = 0
    for cat, names in files.items():
        thumbs = {n for n in names if n.endswith("_thumb.webp")}
        for n in sorted(names):
            if not n.endswith(".webp") or n.endswith("_thumb.webp"):
                continue
            wid = n[:-5]
            if wid in have or f"{wid}_thumb.webp" not in thumbs:
                continue
            tags = tags_by_id.get(wid) or []
            tags = sorted(set([t for t in tags if t] + [cat, "wallpaper", "portrait"]))
            idx["categories"].setdefault(cat, []).insert(0, {
                "id": wid,
                "thumb": f"{CDN}/{cat}/{wid}_thumb.webp",
                "full": f"{CDN}/{cat}/{wid}.webp",
                "tags": ",".join(tags),
            })
            for t in tags:
                idx["tags"].setdefault(t, [])
                if wid not in idx["tags"][t]:
                    idx["tags"][t].insert(0, wid)
            have.add(wid)
            added += 1

    print(f"  new entries: {added}")
    if dry or not added:
        return added
    idx["version"] = int(idx.get("version", 1)) + 1
    body = json.dumps(idx, ensure_ascii=False, separators=(",", ":")).encode()
    nb = json.loads(gh("--method", "POST", f"repos/{W1}/git/blobs", "--input", "-",
        inp=json.dumps({"content": base64.b64encode(body).decode(), "encoding": "base64"})).stdout)["sha"]
    cur = json.loads(gh(f"repos/{W1}/git/trees/main").stdout)["sha"]
    nt = json.loads(gh("--method", "POST", f"repos/{W1}/git/trees", "--input", "-",
        inp=json.dumps({"base_tree": cur, "tree": [
            {"path": "wallpapers.json", "mode": "100644", "type": "blob", "sha": nb}]})).stdout)["sha"]
    par = json.loads(gh(f"repos/{W1}/commits/main").stdout)["sha"]
    cp = {"message": f"Index {added} wallpapers that were sitting unused in AniPix-Walls-2\n\n"
          "The fetch workflow commits images to Walls-2, but wallpapers.json lives\n"
          "here, so every run added files the app could never see. This reads the\n"
          "public file listing from Walls-2 and appends anything missing.",
          "tree": nt, "parents": [par],
          "author": {"name": "Lavkush Kumar", "email": "nobelfamily537@gmail.com"}}
    nc = json.loads(gh("--method", "POST", f"repos/{W1}/git/commits", "--input", "-",
        inp=json.dumps(cp)).stdout)["sha"]
    rr = gh("--method", "PATCH", f"repos/{W1}/git/refs/heads/main", "-f", f"sha={nc}", "-F", "force=false")
    print("  committed:", json.loads(rr.stdout)["object"]["sha"][:10], "| v", idx["version"])
    return added

if __name__ == "__main__":
    main(dry="--dry" in sys.argv)
