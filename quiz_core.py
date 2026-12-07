# Sona Quiz: the rules. Copyright (C) 2026 carol. SPDX-License-Identifier: GPL-3.0-or-later
import random

ALL_GENRES = "All kinds of music"
ALL_DECADES = "All decades, 1960s to now"
DECADES = ["1960s", "1970s", "1980s", "1990s", "2000s", "2010s", "2020s"]
AGES = [
    ("all", "Everyone: family-friendly songs"),
    ("little", "Little kids: children's songs"),
    ("kids", "Big kids: children's songs, movie songs and pop"),
    ("teens", "Teens: family-friendly songs from 2000 to now"),
    ("grown", "Grown-ups: every song, with some grown-up themes"),
    ("golden", "Seniors: family-friendly songs from the 1960s to the 1980s"),
]
MODES = [
    ("mix", "Mix it up: a bit of everything"),
    ("song", "Name the song: hear it and pick the title"),
    ("artist", "Who sings it: hear it and pick the singer or band"),
    ("decade", "What decade: hear it and pick when it came out"),
    ("trivia", "Quiet trivia: no music or internet needed"),
]


def decade(song):
    return f"{song['year'] // 10 * 10}s"


def for_age(songs, age):
    if age == "grown":
        return list(songs)
    songs = [s for s in songs if not s["grown"]]
    test = {"little": lambda s: s["genre"] == "Kids and Family",
            "kids": lambda s: s["genre"] in ("Kids and Family", "Movies and Musicals", "Pop"),
            "teens": lambda s: s["year"] >= 2000,
            "golden": lambda s: s["year"] < 1990}.get(age, lambda s: True)
    return [s for s in songs if test(s)]


def pool(songs, genre, dec):
    return [s for s in songs if genre in (ALL_GENRES, s["genre"]) and dec in (ALL_DECADES, decade(s))]


def make_question(songs, song, mode, dec, n, rng=random):
    """Returns a dict with kind, music, text, right and choices."""
    music = mode != "trivia"
    kind = mode
    if mode in ("mix", "trivia"):
        kinds = ["song", "artist"]
        if dec == ALL_DECADES:
            kinds.append("decade")
        kind = rng.choice(kinds)
    title, artist = song["title"], song["artist"]
    near = sorted(songs, key=lambda s: (s["genre"] != song["genre"], abs(s["year"] - song["year"]) // 10, rng.random()))
    if kind == "decade":
        right = decade(song)
        wrong = rng.sample([d for d in DECADES if d != right], n - 1)
        text = f"{title}, by {artist}. Which decade did it come out?"
        if music:
            text = "Listen to " + text
        choices = sorted(wrong + [right])
    else:
        # Never offer a second answer that is also true.
        if kind == "song":
            right = title
            cand = [s["title"] for s in near if s["artist"] != artist and s["title"].lower() != title.lower()]
            text = "Listen to the clip. What is the name of this song?" if music else f"Which of these songs is by {artist}?"
        else:
            right = artist
            also = {s["artist"] for s in songs if s["title"].lower() == title.lower()}
            cand = [s["artist"] for s in near if s["artist"] not in also]
            text = f"Listen to {title}. Who sings it?" if music else f"Who sings {title}?"
        wrong = list(dict.fromkeys(cand))[:max(n - 1, 8)]
        choices = rng.sample(wrong, n - 1) + [right]
        rng.shuffle(choices)
    return dict(kind=kind, music=music, text=text, right=right, choices=choices, song=song)


class Game:
    def __init__(self, songs, mode, genre, dec, length, n, rng=random):
        self.songs, self.mode, self.dec, self.n, self.rng = songs, mode, dec, n, rng
        p = pool(songs, genre, dec)
        self.list = rng.sample(p, min(length, len(p)))
        self.i = -1
        self.score = self.correct = self.streak = self.best = 0

    @property
    def total(self):
        return len(self.list)

    def next(self):
        self.i += 1
        if self.i >= self.total:
            return None
        self.q = make_question(self.songs, self.list[self.i], self.mode, self.dec, self.n, self.rng)
        self.answered = self.hinted = False
        return self.q

    def hint(self):
        """Takes away wrong answers until two are left. Returns the ones taken away."""
        wrong = [c for c in self.q["choices"] if c != self.q["right"]]
        self.hinted = True
        return self.rng.sample(wrong, len(wrong) - 1)

    def answer(self, choice):
        """Returns (was it right, points). A choice of None means skip."""
        self.answered = True
        if choice != self.q["right"]:
            self.streak = 0
            return False, 0
        self.streak += 1
        self.correct += 1
        self.best = max(self.best, self.streak)
        pts = (5 if self.hinted else 10) + (5 if self.streak >= 3 else 0)
        self.score += pts
        return True, pts
