#!/usr/bin/env python3
"""Copies songs.json into www/songs.js for the phone app."""
import json, os
d = os.path.dirname(os.path.abspath(__file__))
songs = json.load(open(os.path.join(d, "..", "songs.json"), encoding="utf-8"))
keep = [{k: s[k] for k in ("title", "artist", "year", "genre", "grown", "preview", "link")} for s in songs]
open(os.path.join(d, "www", "songs.js"), "w", encoding="utf-8").write("const SONGS = " + json.dumps(keep, ensure_ascii=False) + ";\n")
