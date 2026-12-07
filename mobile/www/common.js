// Shared helpers: speech, sounds, settings. Copyright (C) 2026 carol. GNU GPL v3 or later.
"use strict";
const $ = id => document.getElementById(id);
const native = window.AppNative || null;
const store = {
  get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { say("Could not save. The phone's storage for this app may be full."); return false; } }
};
const prefs = Object.assign({ speech: true, sound: true, big: false, dark: false, rate: 1, volume: 70, autoplay: false, links: true }, store.get("prefs", {}));
function screenReader() { return !!(native && native.isScreenReaderOn()); }
let ac = null;
function tone(notes, type) {
  if (!prefs.sound) return;
  try {
    ac = ac || new AudioContext(); ac.resume();
    let t = ac.currentTime + .02;
    for (const [f, d] of notes) {
      const o = ac.createOscillator(), g = ac.createGain();
      o.type = type || "sine"; o.frequency.value = f;
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(.35, t + .01);
      g.gain.setValueAtTime(.35, Math.max(t + .01, t + d - .03)); g.gain.linearRampToValueAtTime(0, t + d);
      o.connect(g).connect(ac.destination); o.start(t); o.stop(t + d); t += d;
    }
  } catch (e) { /* no sound available */ }
}
function el(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k.startsWith("aria-") || k === "role" || k === "for" || k === "href") e.setAttribute(k, v);
    else e[k] = v;
  }
  e.append(...kids); return e;
}
function button(text, fn) { return el("button", { type: "button", textContent: text, onclick: () => fn() }); }
const pick = a => a[Math.floor(Math.random() * a.length)];
function shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }
function applyPrefs() { document.body.classList.toggle("big", prefs.big); document.body.classList.toggle("dark", prefs.dark); store.set("prefs", prefs); }
addEventListener("DOMContentLoaded", applyPrefs);

// Short messages. TalkBack reads the live region; otherwise the phone's voice speaks.
let flip = false;
function speak(text) { if (prefs.speech && native && !screenReader()) native.speak(text, prefs.rate, true); }
function say(text) { flip = !flip; $("status").textContent = text + (flip ? " " : ""); speak(text); }
