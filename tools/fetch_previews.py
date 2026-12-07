#!/usr/bin/env python3
"""Make songs.json from tools/songs.txt, finding each song's 30 second preview with Apple's public search."""
import json, os, re, time, unicodedata, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "songs.json")
BAD = re.compile(r"karaoke|tribute|instrumental|made famous|cover|live|remaster(ed)? live|workout|8-bit|lullaby|acoustic|demo|sped up|slowed|re-?record", re.I)

def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]", "", s.replace("the ", ""))

def base(s):
    return norm(re.sub(r"\(.*?\)|\[.*?\]", "", s).split(" - ")[0]) or norm(s)

def search(term):
    url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(dict(term=term, entity="song", limit=25, country="US"))
    for wait in (0, 30, 60, 90):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.load(r)["results"]
        except Exception as e:
            print("retry:", e, flush=True)
    return []

old = {}
if os.path.exists(OUT):
    old = {(s["title"], s["artist"]): s for s in json.load(open(OUT, encoding="utf-8")) if not s.pop("explicit", False)}
songs, missing, genre, grown = [], [], "", False
for line in open(os.path.join(HERE, "songs.txt"), encoding="utf-8"):
    line = line.strip()
    if line.startswith("#"):
        genre, _, grown = line[1:].strip().partition(", "); grown = bool(grown); continue
    if not line:
        continue
    year, title, artist = line.split("|")
    s = dict(old.get((title, artist), {}), title=title, artist=artist, year=int(year), genre=genre, grown=grown)
    if "preview" not in s:
        best = None
        for r in search(title + " " + artist):
            if not r.get("previewUrl") or base(title) != base(r.get("trackName", "")): continue
            a, b = norm(artist), norm(r.get("artistName", ""))
            if a not in b and b not in a: continue
            if r.get("trackExplicitness") == "explicit": continue  # clean versions only
            if BAD.search(r["trackName"].replace(title, "")) or re.search(r"karaoke|tribute|\blive\b", r.get("collectionName", ""), re.I): continue
            best = r
            break
        time.sleep(3.2)
        if best:
            r = best
            s.update(id=r["trackId"], preview=r["previewUrl"], link=r["trackViewUrl"].replace("&uo=4", ""))
        else:
            missing.append(line); print("missing", line, flush=True); continue
    songs.append(s)
    if len(songs) % 25 == 0: print(len(songs), flush=True)
    json.dump(songs, open(OUT + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
os.replace(OUT + ".tmp", OUT)
print("done", len(songs), "missing", len(missing))
