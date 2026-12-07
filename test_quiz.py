import itertools, json, os
import quiz_core as c
songs = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "songs.json"), encoding="utf-8"))
genres = [c.ALL_GENRES] + sorted({s["genre"] for s in songs})
assert len({(s["title"], s["artist"]) for s in songs}) == len(songs)
for s in songs:
    assert c.decade(s) in c.DECADES and s["preview"].startswith("https://audio-ssl.itunes.apple.com/"), s
every = songs
for (mode, _), (age, _) in itertools.product(c.MODES, c.AGES):
    songs = c.for_age(every, age)
    assert len(songs) > 20 and (age == "grown" or not any(s["grown"] for s in songs)), age
    for genre in genres:
        for dec in [c.ALL_DECADES] + c.DECADES:
            for n in (2, 3, 4, 5, 6):
                g = c.Game(songs, mode, genre, dec, 30, n)
                while (q := g.next()):
                    assert len(q["choices"]) == len(set(q["choices"])) == n and q["right"] in q["choices"], q
                    if q["kind"] == "song" and not q["music"]:
                        assert sum((x["title"] in q["choices"]) and x["artist"] == q["song"]["artist"] for x in songs) == 1, q
                    if q["kind"] == "artist":
                        assert sum((x["artist"] in q["choices"]) and x["title"] == q["song"]["title"] for x in songs) == 1, q
                    left = set(q["choices"]) - set(g.hint())
                    assert len(left) == 2 and q["right"] in left
                    assert g.answer(q["right"])[0]
                assert g.correct == g.total
print("ok", len(every), "songs")
