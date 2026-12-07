// The rules, the same as quiz_core.py. Copyright (C) 2026 carol. GNU GPL v3 or later.
"use strict";
const ALL_GENRES = "All kinds of music", ALL_DECADES = "All decades, 1960s to now";
const DECADES = ["1960s", "1970s", "1980s", "1990s", "2000s", "2010s", "2020s"];
const MODES = [["mix", "Mix it up: a bit of everything"], ["song", "Name the song: hear it and pick the title"],
  ["artist", "Who sings it: hear it and pick the singer or band"], ["decade", "What decade: hear it and pick when it came out"],
  ["trivia", "Quiet trivia: no music or internet needed"]];
const AGES = [
  ["all", "Everyone: family-friendly songs"],
  ["little", "Little kids: children's songs"],
  ["kids", "Big kids: children's songs, movie songs and pop"],
  ["teens", "Teens: family-friendly songs from 2000 to now"],
  ["grown", "Grown-ups: every song, with some grown-up themes"],
  ["golden", "Seniors: family-friendly songs from the 1960s to the 1980s"],
];
function forAge(songs, age) {
  if (age === "grown") return songs;
  const test = { little: s => s.genre === "Kids and Family", kids: s => ["Kids and Family", "Movies and Musicals", "Pop"].includes(s.genre),
    teens: s => s.year >= 2000, golden: s => s.year < 1990 }[age] || (() => true);
  return songs.filter(s => !s.grown && test(s));
}
const decadeOf = s => Math.floor(s.year / 10) * 10 + "s";
const poolOf = (songs, genre, dec) => songs.filter(s => (genre === ALL_GENRES || s.genre === genre) && (dec === ALL_DECADES || decadeOf(s) === dec));
function makeQuestion(songs, song, mode, dec, n) {
  const music = mode !== "trivia", { title, artist } = song;
  let kind = mode, right, choices, text;
  if (mode === "mix" || mode === "trivia") kind = pick(dec === ALL_DECADES ? ["song", "artist", "decade"] : ["song", "artist"]);
  if (kind === "decade") {
    right = decadeOf(song);
    choices = [...shuffle(DECADES.filter(d => d !== right)).slice(0, n - 1), right].sort();
    text = (music ? "Listen to " : "") + `${title}, by ${artist}. Which decade did it come out?`;
  } else {
    const rank = s => (s.genre !== song.genre ? 100 : 0) + Math.floor(Math.abs(s.year - song.year) / 10);
    const near = shuffle([...songs]).sort((a, b) => rank(a) - rank(b)), same = s => s.title.toLowerCase() === title.toLowerCase();
    let cand;
    if (kind === "song") {
      right = title; cand = near.filter(s => s.artist !== artist && !same(s)).map(s => s.title);
      text = music ? "Listen to the clip. What is the name of this song?" : `Which of these songs is by ${artist}?`;
    } else {
      const also = new Set(songs.filter(same).map(s => s.artist));
      right = artist; cand = near.map(s => s.artist).filter(a => !also.has(a));
      text = music ? `Listen to ${title}. Who sings it?` : `Who sings ${title}?`;
    }
    const wrong = [...new Set(cand)].slice(0, Math.max(n - 1, 8));
    choices = shuffle([...shuffle(wrong).slice(0, n - 1), right]);
  }
  return { kind, music, text, right, choices, song };
}
class Game {
  constructor(songs, mode, genre, dec, length, n) {
    Object.assign(this, { songs, mode, dec, n, i: -1, score: 0, correct: 0, streak: 0, best: 0 });
    this.list = shuffle(poolOf(songs, genre, dec)).slice(0, length); this.total = this.list.length;
  }
  next() {
    if (++this.i >= this.total) return null;
    this.answered = this.hinted = false;
    return this.q = makeQuestion(this.songs, this.list[this.i], this.mode, this.dec, this.n);
  }
  hint() { this.hinted = true; return shuffle(this.q.choices.filter(c => c !== this.q.right)).slice(1); }
  answer(c) {
    this.answered = true;
    if (c !== this.q.right) { this.streak = 0; return [false, 0]; }
    this.streak++; this.correct++; this.best = Math.max(this.best, this.streak);
    const pts = (this.hinted ? 5 : 10) + (this.streak >= 3 ? 5 : 0);
    this.score += pts; return [true, pts];
  }
}
