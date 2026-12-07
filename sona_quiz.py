#!/usr/bin/env python3
# Sona Quiz: an accessible music quiz for blind and sighted players.
# Copyright (C) 2026 carol. SPDX-License-Identifier: GPL-3.0-or-later
import datetime, json, math, os, shutil, struct, subprocess, sys, tempfile, threading, urllib.request, wave
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib
try:
    gi.require_version("Gst", "1.0")
    from gi.repository import Gst
    Gst.init(None)
except (ValueError, ImportError):
    Gst = None
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("SONA_QUIZ_DATA", HERE)
sys.path.insert(0, DATA)
import quiz_core as core

NAME = "Sona Quiz"
SAVE_DIR = os.path.join(GLib.get_user_data_dir(), "sona-quiz")
SAVE = os.path.join(SAVE_DIR, "save.json")
SOUND_DIR = os.path.join(GLib.get_user_cache_dir(), "sona-quiz")
SOUNDS = {"right": [(660, .1), (880, .18)], "wrong": [(240, .15), (180, .25)],
          "win": [(523, .12), (659, .12), (784, .12), (1047, .3)]}
DEFAULTS = dict(volume=70, sounds=True, autoplay=False, voice=False, text=100, contrast=False, links=True)

HELP = """Welcome to Sona Quiz, with songs from the 1960s to now.

How to play
Sona Quiz is for all ages. Choose an age group: everyone, little kids, big kids, teens, grown-ups or seniors. Grown-up songs only play if you choose Grown-ups. Little kids may like 2 answers to choose from.
1. On the Play tab, choose a game, a kind of music and a decade. Then press Start the quiz.
2. Press Play the clip to hear about 30 seconds of the song. You can hear it as often as you like.
3. Choose an answer. There is no time limit.
4. Press Next question to go on.

Points
A right answer is 10 points. If you use a hint, it is 5 points. Three or more right in a row earns 5 extra points each time.

Keys during a quiz
1 to 6: choose that answer
P: play or stop the clip
R: read the question and answers again
H: hint, which leaves only two answers
S: hear your score
K: skip this question
N: next question
Plus and Minus: music volume
Escape: end the quiz

Keys anywhere
Tab and Shift Tab: move between controls
Alt 1 to Alt 4: the Play, Scores, Settings and Help tabs
F1: this help
Control Q: quit

Music and the internet
Clips are short previews from Apple and need the internet. If a clip can't be played, you get a spoken clue instead. Quiet trivia needs no music or internet, and works well if you can't hear the music.

Sona Quiz is free software under the GNU General Public License, version 3 or later. The songs belong to their owners and are not included in this program."""

CONTRAST_CSS = """
* { background-color: #000; background-image: none; color: #fff; text-shadow: none; box-shadow: none; border-color: #fff; }
button, combobox button, notebook tab { border: 2px solid #fff; }
button:hover { background-color: #333; }
notebook tab:checked, notebook tab:checked * { background-color: #ffe14d; color: #000; }
switch:checked, check:checked, scale highlight { background-color: #ffe14d; color: #000; }
textview text selection, label selection { background-color: #ffe14d; color: #000; }
button:disabled, button:disabled * { color: #bbb; }
"""
BASE_CSS = """
*:focus { outline: 3px solid %s; outline-offset: 1px; }
window, menu, .background { font-size: %dpt; }
button { min-height: 36px; }
.big { font-size: 130%%; font-weight: bold; }
"""


def name(widget, text, desc=None):
    a = widget.get_accessible()
    a.set_name(text)
    if desc:
        a.set_description(desc)
    return widget


def button(text, fn):
    b = Gtk.Button(label=text, use_underline=True)
    b.get_child().set_line_wrap(True)
    name(b, text.replace("_", ""))
    b.connect("clicked", lambda *_: fn())
    return b


def label(text="", big=False):
    lab = Gtk.Label(label=text, xalign=0, wrap=True)
    if big:
        lab.get_style_context().add_class("big")
    return lab


class Player:
    """Plays song clips and sound effects."""
    def __init__(self, on_state):
        self.on_state, self.pb, self.token, self.tmp = on_state, None, 0, None
        self.volume = .7
        self.playing = False
        self.make_sounds()

    def make_sounds(self):
        try:
            os.makedirs(SOUND_DIR, exist_ok=True)
            for n, notes in SOUNDS.items():
                path = os.path.join(SOUND_DIR, n + ".wav")
                if os.path.exists(path):
                    continue
                out = bytearray()
                for f, d in notes:
                    k = int(22050 * d)
                    for i in range(k):
                        out += struct.pack("<h", int(12000 * min(1, i / 200, (k - i) / 400) * math.sin(2 * math.pi * f * i / 22050)))
                with wave.open(path, "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050); w.writeframes(bytes(out))
        except OSError:
            pass

    def _bin(self, path, done):
        pb = Gst.ElementFactory.make("playbin", None) if Gst else None
        if pb is None:
            return None
        pb.set_property("uri", GLib.filename_to_uri(path, None))
        pb.set_property("volume", self.volume)
        bus = pb.get_bus()
        bus.add_signal_watch()

        def msg(_b, m):
            if m.type in (Gst.MessageType.EOS, Gst.MessageType.ERROR):
                if m.type == Gst.MessageType.ERROR:
                    print("audio:", m.parse_error()[0].message, file=sys.stderr)
                bus.remove_signal_watch()
                pb.set_state(Gst.State.NULL)
                done(m.type == Gst.MessageType.EOS)
        bus.connect("message", msg)
        pb.set_state(Gst.State.PLAYING)
        return pb

    def effect(self, n):
        path = os.path.join(SOUND_DIR, n + ".wav")
        if os.path.exists(path):
            self.fx = self._bin(path, lambda ok: None)

    def play(self, song):
        self.stop()
        if not song.get("preview"):
            return self.on_state("failed")
        self.playing = True
        self.token += 1
        self.on_state("loading")
        threading.Thread(target=self._load, args=(song, self.token), daemon=True).start()

    @staticmethod
    def _get(url):
        if not url.startswith("https://"):
            raise ValueError("not a secure address")
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "SonaQuiz/1.0"}), timeout=15) as r:
            return r.read(8_000_000)

    def _load(self, song, token):
        data = None
        try:
            data = self._get(song["preview"])
        except Exception:
            try:  # the clip may have moved: ask for its new address
                found = json.loads(self._get(f"https://itunes.apple.com/lookup?id={int(song['id'])}"))
                data = self._get(found["results"][0]["previewUrl"])
            except Exception as e:
                print("clip:", e, file=sys.stderr)
        GLib.idle_add(self._loaded, data, token)

    def _loaded(self, data, token):
        if token != self.token:
            return False
        if data:
            fd, self.tmp = tempfile.mkstemp(suffix=".m4a", prefix="sona-quiz-")
            with os.fdopen(fd, "wb") as f:
                f.write(data)

            def done(ok):
                if token == self.token:
                    self.stop(quiet=True)
                    self.on_state("ended" if ok else "failed")
            self.pb = self._bin(self.tmp, done)
            if self.pb:
                self.on_state("playing")
                return False
        self.stop(quiet=True)
        self.on_state("failed")
        return False

    def stop(self, quiet=False):
        was, self.playing = self.playing, False
        self.token += 1
        if self.pb:
            self.pb.get_bus().remove_signal_watch()
            self.pb.set_state(Gst.State.NULL)
            self.pb = None
        if self.tmp:
            try:
                os.unlink(self.tmp)
            except OSError:
                pass
            self.tmp = None
        if was and not quiet:
            self.on_state("stopped")

    def set_volume(self, v):
        self.volume = (v / 100) ** 2
        if self.pb:
            self.pb.set_property("volume", self.volume)


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=NAME, default_width=760, default_height=680)
        with open(os.path.join(DATA, "songs.json"), encoding="utf-8") as f:
            self.songs = json.load(f)
        self.prefs, self.scores = dict(DEFAULTS), []
        try:
            with open(SAVE, encoding="utf-8") as f:
                d = json.load(f)
            self.prefs.update(d.get("prefs", {}))
            self.scores = d.get("scores", [])
        except (OSError, ValueError):
            pass
        self.game, self.speak_id, self.voice, self.auto_id = None, 0, None, 0
        self.css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        self.player = Player(self.on_clip)
        self.player.set_volume(self.prefs["volume"])

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=10)
        self.add(root)
        self.tabs = Gtk.Notebook()
        name(self.tabs, "Main tabs")
        root.pack_start(self.tabs, True, True, 0)
        self.status = label()
        self.status.set_selectable(True)
        root.pack_start(self.status, False, False, 0)
        self.stack = Gtk.Stack()
        self.build_setup()
        self.build_question()
        self.build_results()
        for title, page in (("Play", self.stack), ("Scores", self.build_scores()),
                            ("Settings", self.build_settings()), ("Help", self.build_help())):
            sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
            sc.add(page)
            page.set_focus_vadjustment(sc.get_vadjustment())  # scroll to whatever has the focus
            name(sc, title)
            name(page, title + " page")
            self.tabs.append_page(sc, name(Gtk.Label(label=title), title + " tab"))
        self.tabs.connect("switch-page", lambda _n, _p, i: self.player.stop(quiet=False) if i else None)
        self.connect("key-press-event", self.on_key)
        self.connect("destroy", lambda *_: (self.player.stop(True), self.hush()))
        self.style()
        self.show_all()
        self.stack.set_visible_child_name("setup")
        self.start_btn.grab_focus()
        self.say(f"Welcome to {NAME}. {len(self.songs)} songs, from the 1960s to now. Choose your game, then press Start the quiz. Press F1 for help.")

    # ----- pages -----
    def page(self, n=None):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=12)
        if n:
            self.stack.add_named(b, n)
        return b

    def choice(self, box, text, items, active=0):
        c = Gtk.ComboBoxText()
        for i in items:
            c.append_text(i)
        c.set_active(active)
        lab = Gtk.Label(label=text, use_underline=True, xalign=0)
        lab.set_mnemonic_widget(c)
        acc = text.replace("_", "")
        name(c, acc)
        c.forall(lambda w: name(w, acc) if isinstance(w, Gtk.ToggleButton) else
                 isinstance(w, Gtk.Container) and w.forall(lambda x: name(x, acc) if isinstance(x, Gtk.ToggleButton) else None))
        box.pack_start(lab, False, False, 0)
        box.pack_start(c, False, False, 0)
        return c

    def build_setup(self):
        b = self.page("setup")
        b.pack_start(label("Set up your quiz", True), False, False, 0)
        genres = list(dict.fromkeys(s["genre"] for s in self.songs))
        self.c_age = self.choice(b, "Age g_roup", [t for _k, t in core.AGES])
        self.c_mode = self.choice(b, "Ga_me", [t for _k, t in core.MODES])
        self.c_genre = self.choice(b, "_Kind of music", [core.ALL_GENRES] + genres)
        self.c_dec = self.choice(b, "_Decade", [core.ALL_DECADES] + core.DECADES)
        self.c_len = self.choice(b, "How many _questions", ["5", "10", "20", "30"], 1)
        self.c_n = self.choice(b, "_Answers to choose from", ["2, easiest, good for young children", "3", "4", "5", "6"], 2)
        self.start_btn = button("_Start the quiz", self.start)
        b.pack_start(self.start_btn, False, False, 0)
        b.pack_start(button("Qu_it", self.close), False, False, 0)

    def build_question(self):
        b = self.page("question")
        self.q_head = label()
        b.pack_start(self.q_head, False, False, 0)
        self.q_text = label(big=True)
        b.pack_start(self.q_text, False, False, 0)
        self.play_btn = button("_Play the clip", self.toggle_clip)
        b.pack_start(self.play_btn, False, False, 0)
        self.ans = []
        for i in range(6):
            a = button("", lambda i=i: self.answer(i))
            a.set_use_underline(False)
            b.pack_start(a, False, False, 0)
            self.ans.append(a)
        self.next_btn = button("_Next question", self.next)
        self.link = Gtk.LinkButton.new_with_label("https://music.apple.com", "Hear the full song on Apple Music")
        b.pack_start(self.next_btn, False, False, 0)
        b.pack_start(self.link, False, False, 0)
        row = Gtk.Box(spacing=6)
        self.hint_btn = button("_Hint", self.hint)
        self.skip_btn = button("S_kip", lambda: self.answer(None))
        for w in (self.hint_btn, self.skip_btn, button("_Read again", self.read), button("_End quiz", self.end)):
            row.pack_start(w, True, True, 0)
        b.pack_start(row, False, False, 0)

    def build_results(self):
        b = self.page("results")
        b.pack_start(label("Quiz finished", True), False, False, 0)
        self.res = label(big=True)
        b.pack_start(self.res, False, False, 0)
        self.again = button("_Play again", self.start)
        b.pack_start(self.again, False, False, 0)
        b.pack_start(button("_Change the quiz", self.setup), False, False, 0)

    def build_scores(self):
        b = self.page()
        b.pack_start(label("Your best scores", True), False, False, 0)
        self.score_view = self.text("Best scores list")
        b.pack_start(self.score_view, True, True, 0)
        b.pack_start(button("_Clear scores", self.clear_scores), False, False, 0)
        self.show_scores()
        return b

    def text(self, acc, content=""):
        t = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False, left_margin=8)
        t.get_buffer().set_text(content)
        t.get_buffer().place_cursor(t.get_buffer().get_start_iter())
        return name(t, acc)

    def build_settings(self):
        b = self.page()
        b.pack_start(label("Settings", True), False, False, 0)
        for key, text, lo, hi, step in (("volume", "Music _volume, percent", 0, 100, 5), ("text", "_Text size, percent", 80, 250, 10)):
            s = Gtk.SpinButton.new_with_range(lo, hi, step)
            s.set_value(self.prefs[key])
            s.connect("value-changed", lambda w, k=key: self.pref(k, w.get_value_as_int()))
            lab = Gtk.Label(label=text, use_underline=True, xalign=0)
            lab.set_mnemonic_widget(s)
            name(s, text.replace("_", ""))
            b.pack_start(lab, False, False, 0)
            b.pack_start(s, False, False, 0)
            if key == "volume":
                self.vol = s
        for key, text in (("contrast", "_High contrast: white and yellow on black"), ("sounds", "Right and wrong _sound effects"),
                          ("autoplay", "Play each clip _by itself, after the question is read"),
                          ("voice", "_Read aloud with the game's own voice (for when no screen reader is on)"),
                          ("links", "Show the Apple Music _link after each answer")):
            c = Gtk.CheckButton(label=text, use_underline=True, active=bool(self.prefs[key]))
            c.get_child().set_line_wrap(True)
            name(c, text.replace("_", ""))
            c.connect("toggled", lambda w, k=key: self.pref(k, w.get_active()))
            b.pack_start(c, False, False, 0)
        return b

    def build_help(self):
        b = self.page()
        self.help = self.text("Help text", HELP)
        b.pack_start(self.help, True, True, 0)
        return b

    # ----- settings, saving, speaking -----
    def style(self):
        size = 12 * self.prefs["text"] / 100
        css = (CONTRAST_CSS if self.prefs["contrast"] else "") + BASE_CSS % ("#ffe14d" if self.prefs["contrast"] else "#c04a00", round(size))
        self.css.load_from_data(css.encode())

    def pref(self, k, v):
        self.prefs[k] = v
        if k == "volume":
            self.player.set_volume(v)
        if k in ("text", "contrast"):
            self.style()
        if k == "voice" and not v:
            self.hush()
        self.save()

    def save(self):
        try:
            os.makedirs(SAVE_DIR, exist_ok=True)
            with open(SAVE + ".tmp", "w", encoding="utf-8") as f:
                json.dump(dict(prefs=self.prefs, scores=self.scores), f)
            os.replace(SAVE + ".tmp", SAVE)
        except OSError as e:
            print("save:", e, file=sys.stderr)

    def hush(self):
        if self.voice and self.voice.poll() is None:
            self.voice.terminate()

    def say(self, text):
        self.status.set_text(text)
        if self.speak_id:
            GLib.source_remove(self.speak_id)
        # A short wait, so the screen reader's focus message doesn't cut this off.
        self.speak_id = GLib.timeout_add(200, self.announce, text)

    def announce(self, text):
        self.speak_id = 0
        try:
            self.get_accessible().emit("announcement", text)
        except TypeError:
            pass
        if self.prefs["voice"] and shutil.which("espeak-ng"):
            self.hush()
            self.voice = subprocess.Popen(["espeak-ng", "--", text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return False

    # ----- playing -----
    def setup(self):
        self.game = None
        self.stack.set_visible_child_name("setup")
        self.start_btn.grab_focus()
        self.say("Set up your quiz.")

    def start(self):
        mode = core.MODES[self.c_mode.get_active()][0]
        dec = self.c_dec.get_active_text()
        self.desc = f"{core.AGES[self.c_age.get_active()][1].split(':')[0]}, {core.MODES[self.c_mode.get_active()][1].split(':')[0]}, {self.c_genre.get_active_text()}, {dec}"
        note = ""
        if mode == "decade" and dec != core.ALL_DECADES:
            dec, note = core.ALL_DECADES, "This game uses all decades. "
        want = int(self.c_len.get_active_text())
        songs = core.for_age(self.songs, core.AGES[self.c_age.get_active()][0])
        g = core.Game(songs, mode, self.c_genre.get_active_text(), dec, want, int(self.c_n.get_active_text()[0]))
        if not g.total:
            self.say("There are no songs for that age group, kind of music and decade together. Please change one of them.")
            return
        if g.total < want:
            note += f"There {'is 1 song' if g.total == 1 else f'are {g.total} songs'} for these choices. "
        self.game = g
        self.next(note)

    def next(self, note=""):
        self.player.stop(quiet=True)
        self.cancel_auto()
        g = self.game
        q = g.next()
        if q is None:
            return self.finish()
        self.clue = ""
        self.q_head.set_text(f"Question {g.i + 1} of {g.total}. Score {g.score}.")
        self.q_text.set_text(q["text"])
        for i, a in enumerate(self.ans):
            on = i < len(q["choices"])
            a.set_visible(on)
            a.set_sensitive(True)
            if on:
                self.mark(i, f"{i + 1}. {q['choices'][i]}")
        self.play_btn.set_visible(q["music"])
        self.set_play("_Play the clip")
        self.next_btn.hide()
        self.link.hide()
        self.hint_btn.set_sensitive(g.n > 2)
        self.skip_btn.set_sensitive(True)
        self.stack.set_visible_child_name("question")
        (self.play_btn if q["music"] else self.ans[0]).grab_focus()
        self.read(note)
        if q["music"] and self.prefs["autoplay"]:
            # leave time for the question to be read
            self.auto_id = GLib.timeout_add(2500 + 65 * len(self.status.get_text()), self.auto)

    def cancel_auto(self):
        if self.auto_id:
            GLib.source_remove(self.auto_id)
            self.auto_id = 0

    def auto(self):
        self.auto_id = 0
        if self.game and not self.game.answered and not self.player.playing and self.tabs.get_current_page() == 0:
            self.player.play(self.game.q["song"])
        return False

    def mark(self, i, text):
        self.ans[i].set_label(text)
        self.ans[i].get_child().set_line_wrap(True)
        name(self.ans[i], text)

    def set_play(self, text):
        self.play_btn.set_label(text)
        name(self.play_btn, text.replace("_", ""))

    def read(self, note=""):
        g = self.game
        if g.answered:
            return self.say(self.last)
        opts = " ".join(f"{i + 1}: {c}." for i, c in enumerate(g.q["choices"]) if self.ans[i].get_sensitive())
        self.say(f"{note}Question {g.i + 1} of {g.total}. {g.q['text']} {self.clue} {opts}" + (" Press P to play the clip." if g.q["music"] and not self.prefs["autoplay"] else ""))

    def toggle_clip(self):
        self.cancel_auto()
        if self.player.playing:
            self.player.stop()
        else:
            self.hush()
            self.player.play(self.game.q["song"])

    def on_clip(self, state):
        self.set_play("Sto_p the clip" if state in ("loading", "playing") else "_Play the clip")
        if state == "failed" and self.game:
            g = self.game
            s = g.q["song"]
            self.clue = {"song": f"Clue: it is by {s['artist']}, from {s['year']}.", "artist": f"Clue: it is {s['genre']}, from {s['year']}.",
                         "decade": f"Clue: it is {s['genre']}."}[g.q["kind"]]
            self.say("The clip could not be played. Please check the internet. " + ("" if g.answered else self.clue))

    def hint(self):
        g = self.game
        if g.answered or g.hinted or g.n < 3:
            return
        gone = g.hint()
        for i, c in enumerate(g.q["choices"]):
            if c in gone:
                self.mark(i, f"{i + 1}. {c} (removed)")
                self.ans[i].set_sensitive(False)
        left = [f"{i + 1}: {c}" for i, c in enumerate(g.q["choices"]) if c not in gone]
        next(a for a in self.ans if a.get_sensitive()).grab_focus()
        self.hint_btn.set_sensitive(False)
        self.say(f"Hint. It is either {left[0]}, or {left[1]}.")

    def answer(self, i):
        g = self.game
        if g.answered:
            return
        q, s = g.q, g.q["song"]
        if i is not None and (i >= len(q["choices"]) or not self.ans[i].get_sensitive()):
            return
        self.cancel_auto()
        pick = None if i is None else q["choices"][i]
        ok, pts = g.answer(pick)
        for j, c in enumerate(q["choices"]):
            if c == q["right"]:
                self.mark(j, f"✓ {j + 1}. {c} (right answer)")
            elif c == pick:
                self.mark(j, f"✗ {j + 1}. {c} (your answer)")
            name(self.ans[j], self.ans[j].get_label().lstrip("✓✗ "))
        if self.prefs["sounds"] and i is not None:
            self.player.effect("right" if ok else "wrong")
        first = f"Correct! {pts} points." if ok else ("Skipped." if i is None else "Sorry, not this time.")
        streak = f" {g.streak} in a row!" if g.streak >= 3 else ""
        info = f" The answer is {s['title']}, by {s['artist']}, from {s['year']}."
        self.last = f"{first}{streak}{info} Your score is {g.score}."
        self.q_head.set_text(f"Question {g.i + 1} of {g.total}. Score {g.score}.")
        self.hint_btn.set_sensitive(False)
        self.skip_btn.set_sensitive(False)
        t = "_Next question" if g.i + 1 < g.total else "See how you did (_N)"
        self.next_btn.set_label(t)
        name(self.next_btn, "Next question" if g.i + 1 < g.total else "See how you did")
        self.next_btn.show()
        if self.prefs["links"] and s.get("link"):
            self.link.set_uri(s["link"])
            self.link.set_tooltip_text("Opens your web browser")
            name(self.link, f"Hear all of {s['title']} on Apple Music, opens your web browser")
            self.link.show()
        self.next_btn.grab_focus()
        self.say(self.last)

    def end(self):
        if not self.game:
            return
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.YES_NO, text="End this quiz now?")
        r = d.run()
        d.destroy()
        if r == Gtk.ResponseType.YES:
            self.player.stop(quiet=True)
            self.cancel_auto()
            self.setup()

    def finish(self):
        g, self.game = self.game, None
        pct = g.correct * 100 // g.total
        cheer = "Perfect! You are a music superstar!" if pct == 100 else "Wonderful playing!" if pct >= 70 else "Good job!" if pct >= 40 else "Good try! Play again and you'll get more."
        old = max([x["score"] for x in self.scores], default=0)
        text = f"{cheer} You got {g.correct} of {g.total} right and scored {g.score} points. Your longest streak was {g.best}."
        if g.score > old:
            text += " That's a new best score!"
        self.scores.append(dict(score=g.score, correct=g.correct, total=g.total, game=self.desc, date=datetime.date.today().isoformat()))
        self.scores = sorted(self.scores, key=lambda x: -x["score"])[:20]
        self.save()
        self.show_scores()
        self.res.set_text(text)
        self.stack.set_visible_child_name("results")
        self.again.grab_focus()
        if self.prefs["sounds"]:
            self.player.effect("win")
        self.say("Quiz finished. " + text)

    def show_scores(self):
        lines = [f"{i}. {x['score']} points, {x['correct']} of {x['total']} right. {x['game']}. {x['date']}" for i, x in enumerate(self.scores, 1)]
        buf = self.score_view.get_buffer()
        buf.set_text("\n".join(lines) or "No scores yet. Play a quiz to get one.")
        buf.place_cursor(buf.get_start_iter())

    def clear_scores(self):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.YES_NO, text="Clear all your scores?")
        r = d.run()
        d.destroy()
        if r == Gtk.ResponseType.YES:
            self.scores = []
            self.save()
            self.show_scores()
            self.say("Scores cleared.")

    def go_tab(self, i):
        self.tabs.set_current_page(i)
        if i == 3:
            self.help.grab_focus()
        elif i == 1:
            self.score_view.grab_focus()
        else:
            self.tabs.grab_focus()

    def on_key(self, _w, ev):
        k = Gdk.keyval_name(Gdk.keyval_to_lower(ev.keyval)) or ""
        k = k[3:] if k.startswith("KP_") else k
        alt, ctrl = ev.state & Gdk.ModifierType.MOD1_MASK, ev.state & Gdk.ModifierType.CONTROL_MASK
        if k == "F1":
            self.go_tab(3); return True
        if ctrl and k == "q":
            self.close(); return True
        if alt and k in ("1", "2", "3", "4"):
            self.go_tab(int(k) - 1); return True
        if alt or ctrl or not self.game or self.tabs.get_current_page() != 0:
            return False
        g = self.game
        if k in ("1", "2", "3", "4", "5", "6"):
            self.answer(int(k) - 1)
        elif k == "p" and g.q["music"]:
            self.toggle_clip()
        elif k == "r":
            self.read()
        elif k == "h":
            self.hint()
        elif k == "s":
            self.say(f"Your score is {g.score}. {g.correct} right so far.")
        elif k == "k":
            self.answer(None)
        elif k == "n" and g.answered:
            self.next()
        elif k in ("plus", "equal", "Add", "minus", "Subtract"):
            self.vol.set_value(self.prefs["volume"] + (-5 if k in ("minus", "Subtract") else 5))
            self.say(f"Volume {self.prefs['volume']} percent.")
        elif k == "Escape":
            self.end()
        else:
            return False
        return True


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="io.github.carol_weeks.SonaQuiz")

    def do_activate(self):
        (self.props.active_window or Window(self)).present()


if __name__ == "__main__":
    GLib.set_prgname("sona-quiz")
    GLib.set_application_name(NAME)
    sys.exit(App().run([sys.argv[0]]))
