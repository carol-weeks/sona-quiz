// Sona Quiz for Android: the screens. Copyright (C) 2026 carol. GNU GPL v3 or later.
"use strict";
const main = $("main"), TABS = ["Play", "Scores", "Settings", "Help"];
const FX = { right: [[660,.1],[880,.18]], wrong: [[240,.15],[180,.25]], win: [[523,.12],[659,.12],[784,.12],[1047,.3]] };
const HELP = [["How to play", ["For all ages. Choose an age group: everyone, little kids, big kids, teens, grown-ups or seniors. Grown-up songs only play if you choose Grown-ups. Little kids may like 2 answers to choose from.", "On the Play tab, choose a game, a kind of music and a decade. Then press Start the quiz.",
  "Press Play the clip to hear about 30 seconds of the song, as often as you like.", "Choose an answer. There is no time limit.", "Press Next question to go on."]],
  ["Points", ["A right answer is 10 points. With a hint it is 5 points.", "Three or more right in a row earns 5 extra points each time."]],
  ["Music and the internet", ["Clips are short previews from Apple and need the internet. If a clip can't be played, you get a clue instead.",
  "Quiet trivia needs no music or internet, and works well if you can't hear the music."]],
  ["Accessibility", ["Works with TalkBack, switch access and keyboards. With TalkBack, swipe to move and double tap to choose.",
  "With TalkBack off, the phone's own voice can read everything. Text size and contrast are on the Settings tab."]],
  ["License", ["Free software under the GNU General Public License, version 3 or later. The songs belong to their owners and are not included in this app."]]];
let tab = 0, game = null, view = "setup", ui = {}, timer = 0, desc = "";
const setup = Object.assign({ age: "all", mode: "mix", genre: ALL_GENRES, dec: ALL_DECADES, len: "10", n: "4" }, store.get("setup", {}));
let scores = store.get("scores", []);

// ----- music -----
const audio = new Audio();
let playing = false;
function stopClip() { clearTimeout(timer); playing = false; audio.pause(); audio.removeAttribute("src"); audio.load(); clipLabel(); }
function clipLabel() { if (ui.play) ui.play.textContent = playing ? "Stop the clip" : "Play the clip"; }
function playClip() {
  clearTimeout(timer); if (native) native.stop();
  playing = true; audio.src = game.q.song.preview; setVolume(); clipLabel();
  audio.play().catch(e => { if (e.name !== "AbortError") clipFailed(); });
}
function setVolume() { audio.volume = (prefs.volume / 100) ** 2; }
function clipFailed() {
  if (!playing || !game) return;
  stopClip();
  const s = game.q.song;
  const clue = { song: `Clue: it is by ${s.artist}, from ${s.year}.`, artist: `Clue: it is ${s.genre}, from ${s.year}.`, decade: `Clue: it is ${s.genre}.` }[game.q.kind];
  say("The clip could not be played. Please check the internet. " + (game.answered ? "" : clue));
}
audio.addEventListener("error", clipFailed);
audio.addEventListener("ended", () => { playing = false; clipLabel(); });
window.appPause = () => stopClip();

// ----- tabs -----
TABS.forEach((t, i) => $("tabs").append(el("button", { type: "button", role: "tab", id: "tab" + i, textContent: t, "aria-controls": "main",
  onclick: () => show(i), onkeydown: e => {
    const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (d) { const j = (i + d + 4) % 4; show(j); $("tab" + j).focus(); e.preventDefault(); }
  } })));
function show(i) {
  stopClip(); tab = i; ui = {}; $("status").textContent = "";
  TABS.forEach((_, j) => { $("tab" + j).setAttribute("aria-selected", String(j === i)); $("tab" + j).tabIndex = j === i ? 0 : -1; });
  main.setAttribute("aria-labelledby", "tab" + i);
  main.replaceChildren();
  [drawPlay, drawScores, drawSettings, drawHelp][i]();
}
// A heading that takes the focus, so TalkBack reads it when the screen changes.
function heading(text, focus) {
  const h = el("h2", { textContent: text, tabIndex: -1 }); main.append(h);
  if (focus) { scrollTo(0, 0); h.focus(); }
  return h;
}
function drawPlay() { if (view === "question") drawQuestion(false); else if (view === "results") drawResults(false); else drawSetup(false); }

// ----- set up -----
function drawSetup(focus) {
  view = "setup"; game = null; main.replaceChildren(); ui = {};
  heading("Set up your quiz", focus);
  const genres = [...new Set(SONGS.map(s => s.genre))];
  for (const [k, text, items] of [["age", "Age group", AGES], ["mode", "Game", MODES], ["genre", "Kind of music", [ALL_GENRES, ...genres]], ["dec", "Decade", [ALL_DECADES, ...DECADES]],
    ["len", "How many questions", ["5", "10", "20", "30"]], ["n", "Answers to choose from", [["2", "2, easiest, good for young children"], "3", "4", "5", "6"]]]) {
    const s = el("select", { onchange: e => { setup[k] = e.target.value; store.set("setup", setup); } },
      ...items.map(i => Array.isArray(i) ? el("option", { value: i[0], textContent: i[1] }) : el("option", { value: i, textContent: i })));
    s.value = setup[k]; main.append(el("label", {}, text, s));
  }
  main.append(button("Start the quiz", start));
}
function start() {
  let dec = setup.dec, note = "";
  desc = [AGES.find(a => a[0] === setup.age)[1].split(":")[0], MODES.find(m => m[0] === setup.mode)[1].split(":")[0], setup.genre, setup.dec].join(", ");
  if (setup.mode === "decade" && dec !== ALL_DECADES) { dec = ALL_DECADES; note = "This game uses all decades. "; }
  const g = new Game(forAge(SONGS, setup.age), setup.mode, setup.genre, dec, +setup.len, +setup.n);
  if (!g.total) return say("There are no songs for that age group, kind of music and decade together. Please change one of them.");
  if (g.total < +setup.len) note += g.total === 1 ? "There is 1 song for these choices. " : `There are ${g.total} songs for these choices. `;
  game = g; next(note);
}

// ----- questions -----
function next(note) {
  stopClip(); $("status").textContent = "";
  if (!game.next()) return finish();
  game.gone = []; game.picked = undefined; view = "question"; drawQuestion(true, note || "");
}
function readAll(note) {
  const g = game;
  if (g.answered) return g.last;
  return `${note || ""}Question ${g.i + 1} of ${g.total}. ${g.q.text} ` + g.q.choices.filter(c => !g.gone.includes(c)).map(c => `${g.q.choices.indexOf(c) + 1}: ${c}.`).join(" ");
}
function drawQuestion(focus, note = "") {
  const g = game, q = g.q; main.replaceChildren(); ui = {};
  heading(g.answered ? g.last : `${note}Question ${g.i + 1} of ${g.total}. ${q.text}`, focus);
  main.append(el("p", { textContent: `Score ${g.score}` }));
  if (g.answered) {
    main.append(button(g.i + 1 < g.total ? "Next question" : "See how you did", () => next()));
    if (prefs.links) main.append(el("a", { href: q.song.link, textContent: `Hear all of ${q.song.title} on Apple Music`,
      onclick: e => { e.preventDefault(); stopClip(); if (native) native.openLink(q.song.link); else open(q.song.link); } }));
  }
  if (q.music) { ui.play = button("", () => playing ? stopClip() : playClip()); clipLabel(); main.append(ui.play); }
  const list = el("div", { role: "group", "aria-label": "Answers" });
  q.choices.forEach((c, i) => {
    const b = button(`${i + 1}. ${c}`, () => answer(c)); b.classList.add("answer");
    if (g.gone.includes(c)) { b.textContent += " (removed)"; b.disabled = true; }
    if (g.answered) {
      b.disabled = true;
      if (c === q.right) { b.classList.add("right"); b.textContent += " (right answer)"; }
      else if (c === g.picked) { b.classList.add("wrong"); b.textContent += " (your answer)"; }
    }
    list.append(b);
  });
  main.append(list);
  if (!g.answered) {
    if (!g.hinted && g.n > 2) main.append(button("Hint", hint));
    main.append(button("Skip this question", () => answer(null)));
  }
  main.append(button("Read again", () => say(readAll())), button("End quiz", end));
  if (focus) {
    const text = readAll(note); speak(text);
    if (!g.answered && q.music && prefs.autoplay)
      timer = setTimeout(() => { if (game === g && view === "question" && tab === 0 && !g.answered) playClip(); }, 2500 + 65 * text.length);
  }
}
function hint() {
  game.gone = game.hint(); const keep = playing; drawQuestion(false); playing = keep; clipLabel();
  main.querySelector(".answer:not(:disabled)").focus();
  const left = game.q.choices.filter(c => !game.gone.includes(c));
  say(`Hint. It is either ${left[0]}, or ${left[1]}.`);
}
function answer(c) {
  const g = game, s = g.q.song; if (g.answered) return;
  clearTimeout(timer); $("status").textContent = "";
  const [ok, pts] = g.answer(c); g.picked = c;
  if (c !== null) { tone(FX[ok ? "right" : "wrong"]); if (navigator.vibrate) navigator.vibrate(ok ? 80 : [80, 80, 80]); }
  g.last = (ok ? `Correct! ${pts} points.` : c === null ? "Skipped." : "Sorry, not this time.") + (g.streak >= 3 ? ` ${g.streak} in a row!` : "")
    + ` The answer is ${s.title}, by ${s.artist}, from ${s.year}. Your score is ${g.score}.`;
  if (prefs.speech && !screenReader()) stopClip();
  drawQuestion(true);
}
function end() { if (confirm("End this quiz now?")) { stopClip(); drawSetup(true); } }
function finish() {
  const g = game, pct = g.correct * 100 / g.total;
  g.result = (pct === 100 ? "Perfect! You are a music superstar!" : pct >= 70 ? "Wonderful playing!" : pct >= 40 ? "Good job!" : "Good try! Play again and you'll get more.")
    + ` You got ${g.correct} of ${g.total} right and scored ${g.score} points. Your longest streak was ${g.best}.`
    + (g.score > Math.max(0, ...scores.map(x => x.score)) ? " That's a new best score!" : "");
  scores.push({ score: g.score, correct: g.correct, total: g.total, game: desc, date: new Date().toLocaleDateString() });
  scores = scores.sort((a, b) => b.score - a.score).slice(0, 20); store.set("scores", scores);
  tone(FX.win); drawResults(true);
}
function drawResults(focus) {
  view = "results"; main.replaceChildren(); ui = {};
  heading("Quiz finished. " + game.result, focus);
  main.append(button("Play again", start), button("Change the quiz", () => drawSetup(true)));
  if (focus) speak("Quiz finished. " + game.result);
}

// ----- other tabs -----
function drawScores() {
  heading("Your best scores");
  if (!scores.length) return main.append(el("p", { textContent: "No scores yet. Play a quiz to get one." }));
  main.append(el("ol", {}, ...scores.map(x => el("li", { textContent: `${x.score} points, ${x.correct} of ${x.total} right. ${x.game}. ${x.date}` }))),
    button("Clear scores", () => { if (confirm("Clear all your scores?")) { scores = []; store.set("scores", scores); show(1); say("Scores cleared."); } }));
}
function drawSettings() {
  heading("Settings");
  for (const [k, t, lo, hi, step] of [["volume", "Music volume, percent", 0, 100, 5], ["rate", "Speaking speed of the game's voice", .5, 2.5, .25]])
    main.append(el("label", {}, t, el("input", { type: "range", min: lo, max: hi, step, value: prefs[k], onchange: e => { prefs[k] = +e.target.value; applyPrefs(); setVolume(); } })));
  for (const [k, t] of [["big", "Large text"], ["dark", "High contrast: white and yellow on black"], ["sound", "Right and wrong sound effects"],
    ["autoplay", "Play each clip by itself, after the question is read"], ["speech", "Read aloud when TalkBack is off"], ["links", "Show the Apple Music link after each answer"]])
    main.append(el("label", { className: "check" }, el("input", { type: "checkbox", checked: prefs[k], onchange: e => { prefs[k] = e.target.checked; applyPrefs(); if (native && !prefs.speech) native.stop(); } }), " " + t));
}
function drawHelp() {
  heading("Help");
  for (const [h, lines] of HELP) main.append(el("h3", { textContent: h }), ...lines.map(textContent => el("p", { textContent })));
}
window.appBack = () => {
  if (tab) { show(0); return true; }
  if (view === "question") { end(); return true; }
  if (view === "results") { drawSetup(true); return true; }
  return false;
};
show(0);
