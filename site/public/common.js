// What every page shares: small helpers, the settings, the bar "on this page", the copy buttons. A page with 3D adds its own script, named after it.
import { at, clamp, edges, grey, model, setQuality, Stage, still, THREE } from './viewer.js';

export const $ = id => document.getElementById(id);
export const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
export const icon = name => `<svg aria-hidden="true"><use href="${at('icons.svg')}#${name}"/></svg>`;
export const press = (box, on) => box.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b === on));
export const safe = s => s.replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c]);
/** Colours a line of a recipe. */
export const ink = s => safe(s).replace(/("[^"]*"?)|(#.*)|\b([fcbhsr]\.\w+|\.\w+(?=\())|(\B\.\d+|\b\d[\d.]*)/g, (m, a, b, c, d) => a ? `<span class="j">${m}</span>` : b ? `<span class="d">${m}</span>` : c ? `<span class="f">${m}</span>` : d ? `<span class="n">${m}</span>` : m);
/** A page is in one language, English or French: a pair holds both. */
export const lang = document.documentElement.lang;
export const T = pair => pair[lang === 'fr' ? 1 : 0];
/** A row of buttons of which one is chosen: words are [English, French]. */
export function tabs(box, all, act, first = 0) {
  const bs = all.map((words, i) => el('button', { type: 'button', textContent: T(words), onclick: () => { press(box, bs[i]); act(i); } }));
  box.append(...bs);
  press(box, bs[first]);
  return bs;
}
/** A picture over another, uncovered by a slider. */
export function wiper(box) {
  const s = box.querySelector('input'), draw = () => box.style.setProperty('--x', s.value + '%');
  s.oninput = draw;
  draw();
}

/* ---- starting things when they come near ---- */
export function near(box, start, margin = '600px') {
  const io = new IntersectionObserver(e => { if (e.some(x => x.isIntersecting)) { io.disconnect(); start(); } }, { rootMargin: margin });
  io.observe(box);
}
export const visible = (box, f, threshold = .45) => new IntersectionObserver(e => f(e.at(-1).isIntersecting), { threshold }).observe(box);

// A 3D view: without WebGL, or when a file fails, its picture stays.
const wait = ['Loading…', 'Chargement…'];
export const sorry = ["This view couldn't load. Reload the page to try again.", "Cette vue n'a pas pu être chargée. Recharge la page."];
export function note(box, words) { box.querySelector('.state')?.remove(); if (words) box.append(el('div', { className: 'state', textContent: T(words) })); }
export async function load(box, make) {
  const late = setTimeout(() => note(box, wait), 400);
  try { const got = await make(); box.querySelector('.spare')?.remove(); note(box); return got; }
  catch (e) { console.warn(e); note(box, box.querySelector('.spare') ? null : sorry); return null; }
  finally { clearTimeout(late); }
}
export function shower(box, options) {                        // shows the last thing asked for, whatever order the files arrive in
  let stage, turn = 0;
  const show = async (make, frame, wipe) => {
    const mine = ++turn, o = await load(box, async () => { show.stage = stage ??= new Stage(box, options); return make(); });
    if (o && mine === turn) stage.show(o, frame, wipe);
    return stage;
  };
  return show;
}

/** The ammo box in one colour with its edges, for the markings and the checks. */
export const lump = async (name, colour = 0x59643f) => { const { g } = await model(name), o = new THREE.Group(); o.add(new THREE.Mesh(g, grey(colour)), edges(g, 0x1b1e14, .35)); return o; };

/** Short silent films, one per button, that play while they are on screen. */
export function films(video, box, all, file) {
  let seen = false;
  const go = () => { if (seen && !still) video.play().catch(() => { }); };
  const play = i => { video.src = at(`img/${file(all[i][0])}.mp4`); go(); };
  video.controls = still;
  tabs(box, all.map(x => x[1]), i => { seen = true; play(i); });
  new IntersectionObserver(([e]) => {
    seen = e.isIntersecting;
    if (seen && !video.src) play(0);
    if (seen) go(); else video.pause();
  }, { threshold: .2 }).observe(video);
}

/* ---- settings ---- */
const saved = (key, value) => { try { if (value) localStorage[key] = value; return localStorage[key]; } catch { } };
{
  const choice = (box, now, act) => box.querySelectorAll('button').forEach(b => { b.setAttribute('aria-pressed', b.dataset.v === now); b.onclick = () => { press(box, b); act(b.dataset.v); }; });
  choice($('motion'), still ? 'off' : 'on', v => { saved('motion', v); location.reload(); });      // every view reads it once, at the start
  const q = saved('quality') || 'auto';
  choice($('quality'), q, v => { saved('quality', v); setQuality(v); });
  if (q !== 'auto') setQuality(q);
  document.querySelectorAll('[data-lang]').forEach(a => {                                              // the same place, in the other language
    if (a.dataset.lang === lang) a.setAttribute('aria-current', 'true');
    a.onclick = () => { saved('lang', a.dataset.lang); a.hash = location.hash; };
  });
}

/* ---- the big word: five letters that the hammer flattens, and that swell near the pointer ---- */
export function hammered(word) {
  const letters = [...word.children], w = letters.map(() => 100), v = letters.map(() => 0);
  let to = w.slice(), running = false, last = 0;
  const step = now => {
    const dt = Math.min(.03, (now - last) / 1000 || .016);
    last = now;
    let busy = false;
    letters.forEach((b, i) => {
      v[i] += ((to[i] - w[i]) * 190 - v[i] * 13) * dt;
      w[i] += v[i] * dt;
      if (Math.abs(v[i]) > .4 || Math.abs(to[i] - w[i]) > .2) busy = true;
      b.style.setProperty('--w', clamp(w[i], 50, 150).toFixed(1));
    });
    running = busy;
    if (busy) requestAnimationFrame(step);
  };
  const go = () => { if (!running && !still) { running = true; last = performance.now(); requestAnimationFrame(step); } };
  const even = widths => { const all = widths.reduce((a, b) => a + b); to = widths.map(x => x * 500 / all); go(); };
  return {
    strike() { letters.forEach((_, i) => { const far = Math.abs(i - 2); w[i] = 100 - (far ? 14 : 50); v[i] = far ? 90 : 900; }); go(); },
    lean(x) { even(letters.map((b, i) => { const r = b.getBoundingClientRect(), d = (r.left + r.width / 2 - x) / innerWidth; return 62 + 86 * Math.exp(-d * d * 22); })); },
    rest() { even(letters.map(() => 100)); }
  };
}
/* ---- on this page: the part being read ---- */
{
  const bar = document.querySelector('.local'), links = [...document.querySelectorAll('.local a')];
  if (bar) {
    const row = bar.firstElementChild, parts = links.map(a => document.querySelector(a.hash));
    let here;
    const find = () => {
      const now = links[parts.findLastIndex(p => p.getBoundingClientRect().top < innerHeight * .4)];
      if (now === here) return;
      here?.removeAttribute('aria-current');
      (here = now)?.setAttribute('aria-current', 'location');
      if (now) row.scrollTo({ left: now.offsetLeft - (row.clientWidth - now.offsetWidth) / 2, behavior: still ? 'auto' : 'smooth' });
    };
    addEventListener('scroll', find, { passive: true });
    find();
  }
}

/* ---- copy, and colours in the recipes ---- */
document.querySelectorAll('[data-copy]').forEach(b => {
  const label = (i, words) => b.innerHTML = icon(i) + `<span>${T(words)}</span>`, rest = () => label('copy', ['Copy', 'Copier']);
  rest();
  b.onclick = async () => {
    const box = $(b.dataset.copy);
    try { await navigator.clipboard.writeText(box.textContent); label('check', ['Copied', 'Copié']); }
    catch { getSelection().selectAllChildren(box); label('check', ['Selected', 'Sélectionné']); }
    setTimeout(rest, 1800);
  };
});
document.querySelectorAll('[data-code]').forEach(p => p.innerHTML = ink(p.textContent));
