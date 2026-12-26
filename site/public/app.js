import { at as file, Stage, THREE, model, maps, json, dressed, rigged, grey, edges, solid, patch, full, still, clamp, ease, setQuality } from './viewer.js';
import { pump, STARTS, TOTAL } from './story.js';
import fr from './fr.js';
import glyphs from './glyphs.js';

const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const icon = name => `<svg aria-hidden="true"><use href="${file('icons.svg')}#${name}"/></svg>`;
const press = (box, on) => box.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b === on));
const safe = s => s.replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c]);
/** Colours a line of a recipe. */
const ink = s => safe(s).replace(/("[^"]*"?)|(#.*)|\b(f\.\w+|\.\w+(?=\())|(\B\.\d+|\b\d[\d.]*)/g, (m, a, b, c, d) => a ? `<span class="j">${m}</span>` : b ? `<span class="d">${m}</span>` : c ? `<span class="f">${m}</span>` : d ? `<span class="n">${m}</span>` : m);

/* ---- language: English in the page, French from fr.js ---- */
let lang = 'en';
const english = {}, redo = [];
const T = pair => pair[lang === 'fr' ? 1 : 0];
const speak = f => { redo.push(f); f(); };            // run now, and again when the language changes
document.querySelectorAll('[data-t]').forEach(e => english[e.dataset.t] = e.innerHTML);
document.querySelectorAll('[data-tl]').forEach(e => english[e.dataset.tl] ??= e.getAttribute('aria-label'));
function setLang(to) {
  lang = to;
  document.documentElement.lang = to;
  const words = to === 'fr' ? fr : english;
  document.querySelectorAll('[data-t]').forEach(e => e.innerHTML = words[e.dataset.t] ?? english[e.dataset.t]);
  document.querySelectorAll('[data-tl]').forEach(e => e.setAttribute('aria-label', words[e.dataset.tl] ?? english[e.dataset.tl]));
  document.querySelectorAll('#langs button').forEach(b => b.setAttribute('aria-pressed', b.dataset.lang === to));
  $('flag').firstElementChild.setAttribute('href', file('icons.svg') + '#flag-' + to);
  redo.forEach(f => f());
}
const saved = (key, value) => { try { if (value) localStorage[key] = value; return localStorage[key]; } catch { } };
document.querySelectorAll('#langs button').forEach(b => b.onclick = () => { saved('lang', b.dataset.lang); setLang(b.dataset.lang); });

/* ---- settings ---- */
{
  const choice = (box, now, act) => box.querySelectorAll('button').forEach(b => { b.setAttribute('aria-pressed', b.dataset.v === now); b.onclick = () => { press(box, b); act(b.dataset.v); }; });
  choice($('motion'), still ? 'off' : 'on', v => { saved('motion', v); location.reload(); });      // every view reads it once, at the start
  const q = saved('quality') || 'auto';
  choice($('quality'), q, v => { saved('quality', v); setQuality(v); });
  if (q !== 'auto') setQuality(q);
  document.querySelectorAll('.menu a').forEach(a => a.onclick = () => $('settings').hidePopover?.());
}

/* ---- the big word: five letters that the hammer flattens, and that swell near the pointer ---- */
function hammered(word) {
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
if (!still && matchMedia('(hover: hover)').matches) for (const [box, id] of [['footer', 'word2']]) {
  const word = hammered($(id)), area = document.querySelector(box);
  area.onpointermove = e => word.lean(e.clientX);
  area.onpointerleave = () => word.rest();
}

/* ---- appearing, and starting things when they come near ---- */
function near(box, start, margin = '600px') {
  const io = new IntersectionObserver(e => { if (e.some(x => x.isIntersecting)) { io.disconnect(); start(); } }, { rootMargin: margin });
  io.observe(box);
}
const visible = (box, f, threshold = .45) => new IntersectionObserver(e => f(e.at(-1).isIntersecting), { threshold }).observe(box);
const appear = new IntersectionObserver(all => { let i = 0; for (const e of all) if (e.isIntersecting) { e.target.style.setProperty('--late', i++ * 70 + 'ms'); e.target.classList.add('in'); appear.unobserve(e.target); } }, { rootMargin: '0px 0px -8% 0px' });

// A 3D view: without WebGL, or when a file fails, its picture stays.
const wait = ['Loading…', 'Chargement…'], sorry = ["This view couldn't load. Reload the page to try again.", "Cette vue n'a pas pu être chargée. Recharge la page."];
function note(box, words) { box.querySelector('.state')?.remove(); if (words) box.append(el('div', { className: 'state', textContent: T(words) })); }
async function load(box, make) {
  const late = setTimeout(() => note(box, wait), 400);
  try { const got = await make(); box.querySelector('.spare')?.remove(); note(box); return got; }
  catch (e) { console.warn(e); note(box, box.querySelector('.spare') ? null : sorry); return null; }
  finally { clearTimeout(late); }
}
function shower(box, options) {                        // shows the last thing asked for, whatever order the files arrive in
  let stage, turn = 0;
  const show = async (make, frame) => {
    const mine = ++turn, o = await load(box, async () => { show.stage = stage ??= new Stage(box, options); return make(); });
    if (o && mine === turn) stage.show(o, frame);
    return stage;
  };
  return show;
}

/* ---- first screen ---- */
{
  const show = shower($('hero'), { turn: true, from: [1, .22, 1.1], tight: .97 }), box = $('swatches'), top = $('top'), word = hammered($('word'));
  const paints = [['jerrycan', 'Army green', 'Vert armée', '#4a5238', '#ff5a26'], ['jerrycan_sand', 'Sand', 'Sable', '#a8916c', '#bcaaff'], ['jerrycan_red', 'Red', 'Rouge', '#8c2a20', '#ffb8d2'], ['jerrycan_rusty', 'Rusty', 'Rouillé', '#7a452a', '#d8ff4a']];
  let at = 0, timer, fall = still ? 1 : 0;
  const pick = async i => {
    at = i;
    press(box, box.children[i]);
    top.style.setProperty('--field', paints[i][4]);
    document.querySelector('[name=theme-color]').content = paints[i][4];
    return show(() => dressed(paints[i][0]));
  };
  paints.forEach(([key, a, b, colour], i) => {
    const text = el('span'), dot = el('i'), one = el('button', { type: 'button', onclick: () => { clearInterval(timer); if (!show.stage) $('hero').querySelector('.spare')?.setAttribute('src', file(`img/${key}.webp`)); pick(i); } }, dot, text);
    dot.style.background = colour;
    box.append(one);
    speak(() => one.title = text.textContent = T([a, b]));
  });
  pick(0).then(stage => {                                       // it falls like a hammer, and the word gives way
    if (!stage || still) return;
    stage.wipe = 1; stage.front(9);
    const high = .62;
    let v = 0, y = high, hit = false;
    stage.o.position.y = y;
    stage.tick = (now, dt) => {
      if (fall) return false;
      v -= 5.2 * dt; y += v * dt;
      if (y <= 0) { if (!hit) { hit = true; word.strike(); } y = 0; v = Math.abs(v) > .35 ? -v * .24 : 0; if (!v) fall = 1; }
      stage.o.position.y = y;
      return true;
    };
  });
  if (!still && matchMedia('(hover: hover)').matches) { top.onpointermove = e => fall && word.lean(e.clientX); top.onpointerleave = () => word.rest(); }
  // the paints follow one another until someone chooses, or turns the object
  if (!still) timer = setInterval(() => {
    if (show.stage?.touched) return clearInterval(timer);
    if (show.stage?.seen && fall && !document.hidden) pick((at + 1) % paints.length);
  }, 5200);
}

/* ---- the guided build ---- */
{
  const steps = [
    ['cube', ['Pour the slab', 'Couler la dalle'], ['A box with rounded edges, an uneven skin, and 26 pebbles strewn on top.', 'Une boîte aux arêtes arrondies, une surface irrégulière, et 26 cailloux semés dessus.'],
      'slab = f.box(.50, .50, .12)\n        .bevel(.012, 2)\n        .grid(.06).noise(.003, .12)\nf.scatter(pebble, slab, 26, gap=.035)'],
    ['shapes', ['Three plain shapes', 'Trois formes simples'], ['A turned column, a flat plate, a bent tube. Sizes are in metres.', 'Une colonne tournée, une plaque, un tube coudé. Les mesures sont en mètres.'],
      'column = f.lathe(profile, 32)\nfoot   = f.outline(f.rect2d(.28, .28, r=.05), .03)\nspout  = f.tube(path, .034, bend=.06)'],
    ['drop', ['Melt them into one casting', "Les fondre d'une seule pièce"], ['One number, the radius, rounds every corner where they meet, as in real cast iron.', 'Un seul nombre, le rayon, arrondit les angles où elles se touchent, comme dans la vraie fonte.'],
      'body = column.smooth_add(foot, r=.035)\n             .smooth_add(spout, r=.03)'],
    ['drill', ['Bore the spout', 'Percer le bec'], ['A cut is just another shape taken away. If it missed, the recipe would stop and say so.', "Une découpe est une forme qu'on retire. Si elle ratait, la recette s'arrêterait et le dirait."],
      'body.cut(f.tube(path, .026, bend=.06))'],
    ['bolt', ['Bolt the parts on', 'Monter les pièces'], ['Each part says what holds it. More than 1 mm of gap is an error.', "Chaque pièce dit ce qui la tient. Plus de 1 mm d'écart est une erreur."],
      'f.part(nuts,  "steel", on="body")\nf.part(cap,   "paint", on="body")\nf.part(fork,  "paint", on="cap")\nf.part(lever, "paint", on=("pin", "rod"))\nf.part(knob,  "wood",  on="lever")'],
    ['lever', ['Check the lever has room', 'Vérifier que le levier a la place'], ['The prop stays still in game. This only proves the lever could swing 35° without a clash.', "L'objet reste fixe en jeu. Ceci prouve seulement que le levier tournerait de 35° sans rien cogner."],
      'assert f.swing_clear([lever, knob],\n    [body, slab], pin, "y", deg=-35) > .02,\n    "the lever hits the pump"'],
    ['palette', ['Paint it', 'Le peindre'], ['A material and a colour for each part. Change one word and you have a variant.', 'Une matière et une couleur par pièce. Change un mot et tu as une variante.'],
      'iron = dict(look="paint", colour="7a2f26")\nVARIANTS = {"green": dict(colour="3f5a45")}'],
    ['rust', ['Let the years pass', 'Laisser passer les années'], ['Chips on the edges, rust, streaks. Everything is baked into five textures.', 'Éclats sur les arêtes, rouille, coulures. Tout est cuit dans cinq textures.'],
      'wear=.6, rust=.45'],
    ['shield', ['Give it a collision', 'Lui donner une collision'], ['Four plain boxes stop players and bullets.', 'Quatre boîtes simples arrêtent les joueurs et les balles.'],
      'f.hull(f.box(.50, .50, .12),\n       f.box(.17, .17, .98, at=(0, 0, .12)),\n       ...)'],
    ['flag', ['Done', 'Terminé'], ['A 33-line recipe, a minute and a half on a 4-core machine. Drag the pump to turn it.', 'Une recette de 33 lignes, une minute et demie sur une machine à 4 cœurs. Fais glisser la pompe pour la tourner.'],
      '$ python ../forge make water_pump\nok   water_pump: 6056 tris,\n     0.76 x 0.50 x 1.24 m, 48 collision tris']
  ];
  const sec = $('build'), rail = $('rail'), scrub = $('scrub'), play = $('play');
  let film, t = still ? TOTAL : 0, going = !still, hand = still, inView = false, step = -1, spin = 0, typed = -1;
  const buttons = steps.map(([name], i) => {
    const b = el('button', { type: 'button', innerHTML: icon(name), onclick: () => { hand = true; go(still ? STARTS[i + 1] - .01 : STARTS[i]); going = !still; button(); } });
    b.style.setProperty('--f', 0);
    rail.append(el('li', {}, b));
    return b;
  });
  const button = () => {
    const over = t >= TOTAL, [name, words] = over ? ['again', ['Replay the build', 'Rejouer la construction']] : going ? ['pause', ['Pause', 'Pause']] : ['play', ['Play the build', 'Lancer la construction']];
    if (play.dataset.is !== name + lang) { play.innerHTML = icon(name); play.setAttribute('aria-label', T(words)); play.dataset.is = name + lang; }
  };
  const paint = force => {
    const i = Math.min(steps.length - 1, Math.max(0, STARTS.findLastIndex(x => t >= x))), k = clamp((t - STARTS[i]) / (STARTS[i + 1] - STARTS[i]));
    if (i !== step || force) {
      step = i; typed = -1;
      $('step-name').textContent = T(steps[i][1]);
      $('step-text').textContent = T(steps[i][2]);
      const now = document.querySelector('#build .now');
      if (!still) { now.classList.remove('flash'); void now.offsetWidth; now.classList.add('flash'); }
      buttons.forEach((b, j) => { b.classList.toggle('done', j < i); b.setAttribute('aria-current', j === i ? 'step' : 'false'); b.setAttribute('aria-label', `${j + 1}. ${T(steps[j][1])}`); b.title = T(steps[j][1]); });
    }
    buttons.forEach((b, j) => b.style.setProperty('--f', j < i ? 1 : j === i ? k : 0));
    const code = steps[i][3], n = still ? code.length : Math.min(code.length, Math.floor((t - STARTS[i]) * 62));
    if (n !== typed) { typed = n; $('step-code').innerHTML = ink(code.slice(0, n)) + (n < code.length ? '<b class="caret"></b>' : '') + `<i class="hold">${safe(code.slice(n))}</i>`; }
    scrub.value = t / TOTAL * 1000;
    scrub.style.setProperty('--at', t / TOTAL * 100 + '%');
    scrub.setAttribute('aria-valuetext', `${i + 1}/${steps.length} ${T(steps[i][1])}`);
    const tag = i === 2 ? 'r = ' + (.008 + .027 * clamp((t - STARTS[2] - .7) / 1.9)).toFixed(3).slice(1) + ' m' : i === 5 ? (35 * clamp((t - STARTS[5] - .4) / 1.25)).toFixed(0) + '°' : i === 9 ? '1.24 m' : '';
    $('story-tag').textContent = tag;
    $('story-tag').classList.toggle('on', !!tag);
    button();
  };
  const go = to => { t = clamp(to, 0, TOTAL); paint(); film?.set(t, spin); };
  const floor = () => { const r = sec.getBoundingClientRect(), way = r.height - innerHeight; return way > 40 ? clamp(-r.top / way) * TOTAL : 0; };
  play.onclick = () => { hand = true; if (t >= TOTAL) { t = 0; spin = 0; going = true; } else going = !going; go(t); };
  scrub.oninput = () => { hand = true; going = false; go(scrub.value / 1000 * TOTAL); };
  visible(document.querySelector('#build .pin'), on => inView = on, .35);
  speak(() => paint(true));
  near(sec, () => load($('story'), async () => {
    film = await pump($('story'));
    film.set(t);
    film.stage.tick = (now, dt) => {
      if (!inView || document.hidden || (!going && t < TOTAL)) return false;
      if (t >= TOTAL) { if (still) return false; spin += dt * .16; film.set(t, spin); return true; }
      const push = hand ? 0 : (floor() - t) * dt * 3;                                        // scrolling on makes it hurry, never go back
      go(t + Math.max(dt, push));
      return true;
    };
  }), '900px');
}

/* ---- pipeline: the five real textures of the pump ---- */
speak(() => $('maps').innerHTML = [['color', 'Colour', 'Couleur'], ['normal', 'Relief', 'Relief'], ['rough', 'Roughness', 'Rugosité'], ['metal', 'Metal', 'Métal'], ['ao', 'Shaded recesses', 'Creux ombrés']]
  .map(([k, a, b], i) => `<figure style="--i:${i}"><img src="${file(`img/map-${k}.webp`)}" width="300" height="300" loading="lazy" alt=""><figcaption>${T([a, b])}</figcaption></figure>`).join(''));

/* ---- toolbox ---- */
glyphs.forEach(([call, a, b, art]) => {
  const words = el('p'), card = el('button', { type: 'button', className: 'tool up', innerHTML: `<svg viewBox="0 0 170 116" aria-hidden="true">${art}</svg><code>${safe(call)}</code>` }, words);
  const again = () => { if (still) return; card.classList.remove('go'); void card.offsetWidth; card.classList.add('go'); };
  card.onclick = card.onpointerenter = again;
  near(card, () => setTimeout(again, 250), '0px 0px -12% 0px');
  $('tools').append(card);
  speak(() => words.textContent = T([a, b]));
});

/* ---- from new to wreck: the same can baked four times, blended ---- */
{
  const slider = $('age'), names = [['new', 'neuf'], ['used', 'servi'], ['worn', 'usé'], ['wreck', 'épave']], sets = [[0, 0], [.35, .25], [.65, .6], [1, 1]];
  let stage, mat, all, auto = !still, on = false, clock = 0;
  const fields = ['#bcaaff', '#ffb8d2', '#ff9466', '#e8562a'], word = $('age-word');
  const draw = () => {
    const v = slider.value / 100, i = Math.min(2, Math.floor(v)), k = v - i, mix = j => (sets[i][j] + (sets[i + 1][j] - sets[i][j]) * k).toFixed(2).replace(/^0/, '');
    const said = T(names[Math.round(v)]).toUpperCase();
    if (word.textContent !== said) word.textContent = said;
    word.style.fontVariationSettings = `"wdth" ${110 - Math.abs(v - Math.round(v)) * 90}`;
    $('years').style.setProperty('--field', `color-mix(in oklab, ${fields[i]}, ${fields[i + 1]} ${k * 100}%)`);
    $('age-out').textContent = `wear=${mix(0)}, rust=${mix(1)}`;
    slider.style.setProperty('--at', v / 3 * 100 + '%');
    const cut = $('cut-view').style;
    cut.setProperty('--a', clamp(v * 1.2)); cut.setProperty('--b', clamp(v * .7 + .25)); cut.setProperty('--c', clamp((v - .7) / 1.2));
    if (!mat) return;
    const u = mat.userData.u;
    Object.assign(mat, { map: all[i].color, normalMap: all[i].normal, roughnessMap: all[i].orm, metalnessMap: all[i].orm });
    u.colB.value = all[i + 1].color; u.norB.value = all[i + 1].normal; u.ormB.value = all[i + 1].orm; u.kB.value = k;
    stage.dirty = true;
  };
  slider.oninput = () => { auto = false; draw(); };
  slider.value = still ? 200 : 0;
  speak(draw);
  visible($('can'), x => on = x, .5);
  near($('can'), () => load($('can'), async () => {
    const [m, ...t] = await Promise.all([model('jerrycan_years_0'), ...[0, 1, 2, 3].map(i => maps(`jerrycan_years_${i}`))]);
    all = t;
    const made = full(t[0]);
    made.aoMap = t[2].orm;
    patch(made, 'years', { colB: { value: null }, norB: { value: null }, ormB: { value: null }, kB: { value: 0 } }, {
      head: 'uniform sampler2D colB,norB,ormB;uniform float kB;',
      color: 'float kk=smoothstep(0.,1.,clamp(kB*1.7-bump(vW*70.)*.7,0.,1.));diffuseColor.rgb=mix(diffuseColor.rgb,texture2D(colB,vMapUv).rgb,kk);',
      rough: 'vec3 oB=texture2D(ormB,vMapUv).rgb;roughnessFactor=mix(roughnessFactor,oB.g,kk);metalnessFactor=mix(metalnessFactor,oB.b,kk);',
      normal: 'vec3 nB=texture2D(norB,vMapUv).xyz*2.-1.;normal=normalize(mix(normal,normalize(tbn*nB),kk));'
    });
    stage = new Stage($('can'), { from: [1, .25, .55], tight: .9 });
    mat = made;
    draw();
    stage.show(new THREE.Mesh(m.g, mat), null, false);
    stage.tick = (now, dt) => {
      if (!auto || !on) return false;
      clock += dt;
      slider.value = ease((clock - .6) / 7) * 300;
      if (clock > 8) auto = false;
      draw();
      return true;
    };
  }));
}

/* ---- workshop ---- */
{
  const show = shower($('big'), { from: [1, .45, 1.2], turn: true, tight: .9 });
  const modes = [
    ['full', 'sun', ['Finished', 'Rendu'], ['The prop with its five textures, lit by your browser.', "L'objet avec ses cinq textures, éclairé par ton navigateur."]],
    ['color', 'palette', ['Colour', 'Couleur'], ['The tint alone, with no light. Chipped paint, rust and streaks are already in it.', 'La teinte seule, sans lumière. La peinture partie, la rouille et les coulures y sont déjà.']],
    ['normal', 'relief', ['Relief', 'Relief'], ['The shape in grey with its relief map: wood grain, chips, weave. No extra triangle.', 'La forme en gris, avec sa texture de relief : grain du bois, éclats, tissage. Aucun triangle de plus.']],
    ['rough', 'rough', ['Roughness', 'Rugosité'], ['Light is matt, like rust or mud. Dark is smooth, with sharp reflections.', 'Clair : mat, comme la rouille ou la boue. Sombre : lisse, les reflets sont nets.']],
    ['metal', 'metal', ['Metal', 'Métal'], ['White is bare metal. Paint is black, except where it has come off.', 'Blanc : du métal nu. La peinture est noire, sauf là où elle est partie.']],
    ['ao', 'hollow', ['Recesses', 'Creux'], ['Dark is where the sky hardly reaches. Recesses stay shaded at no cost in game.', 'Sombre : la lumière du ciel arrive mal. Les creux restent ombrés sans calcul dans le jeu.']],
    ['wire', 'mesh', ['Triangles', 'Triangles'], ['What the graphics card really draws.', 'Ce que la carte graphique dessine vraiment.']],
    ['collision', 'shield', ['Collision', 'Collision'], ['In orange, what stops players and bullets: a few plain shapes, cheaper than the drawing.', 'En orange, ce qui arrête les joueurs et les balles : quelques formes simples, moins chères que le dessin.']]
  ];
  const things = [
    ['weapon_crate', ['Weapon crate', "Caisse d'armes"], ['Boards on battens, steel corners, rope handles, stencilled markings.', 'Des planches sur tasseaux, des cornières en acier, des poignées en corde, des marquages au pochoir.']],
    ['water_pump', ['Water pump', 'Pompe à eau'], ['One casting made of three melted shapes, a lever, a concrete slab.', "Une fonte faite de trois formes fondues, un levier, une dalle de béton."]],
    ['water_pump_green', ['Green pump', 'Pompe verte'], ['The same recipe with another paint and more rust.', 'La même recette, une autre peinture et plus de rouille.']],
    ['jerrycan', ['Jerrycan', 'Jerrycan'], ['Three handles, a lever cap and the pressed cross of the real 20 litre can.', 'Les trois poignées, le bouchon à levier et la croix emboutie du vrai bidon de 20 litres.']],
    ['barrel', ['Barrel', 'Tonneau'], ['A ready-made shape, <code>f.barrel</code>, with a <code>f.rope</code> round it.', 'Une forme toute prête, <code>f.barrel</code>, entourée de <code>f.rope</code>.']],
    ['barrel_old', ['Old barrel', 'Vieux tonneau'], ['A variant of the barrel: grey wood, rusty hoops.', 'Une variante du tonneau : bois gris, cerclages rouillés.']],
    ['sandbag_wall', ['Sandbags', 'Sacs de sable'], ['Every bag is a little different and sags on those below.', "Chaque sac est un peu différent et s'affaisse sur ceux du dessous."]],
    ['basket', ['Basket', 'Panier'], ['A real weave: <code>f.basket</code> passes each strand in front, then behind.', "Un vrai tressage : <code>f.basket</code> passe chaque brin d'un côté puis de l'autre."]],
    ['covered_crate', ['Covered crate', 'Caisse bâchée'], ['<code>f.cover</code> lays the tarp and works out its folds.', 'La bâche est posée par <code>f.cover</code>, qui calcule ses plis.']]
  ];
  const fields = {'weapon_crate': '#bcaaff', 'water_pump': '#ffb8d2', 'water_pump_green': '#ff5a26', 'jerrycan': '#d8ff4a', 'barrel': '#bcaaff', 'barrel_old': '#ff9466', 'sandbag_wall': '#ff5a26', 'basket': '#bcaaff', 'covered_crate': '#ffb8d2'};
  let thing = 0, mode = 0, tour = !still, clock = 0, seen = false;
  const facts = json('faits').catch(() => ({})), box = $('big'), LONG = 3.6;
  const words = async () => {
    const [key, name, text] = things[thing];
    $('thing-name').textContent = T(name);
    $('thing-text').innerHTML = T(text);                       // our own fixed text, above
    $('mode-text').textContent = T(modes[mode][3]);
    box.dataset.label = `${T(name)}, ${T(modes[mode][2])}, 3D`;
    show.stage?.name();
    const f = (await facts)[key];
    if (f && things[thing][0] === key) $('figures').replaceChildren(...[[f.tris.toLocaleString(lang), ['triangles', 'triangles']], [f.size, ['cm (L × W × H)', 'cm (L × l × h)']], [f.lines, ['lines of recipe', 'lignes de recette']]]
      .map(([v, k]) => el('div', {}, el('dt', { textContent: T(k) }), el('dd', { textContent: v }))));
  };
  const draw = () => { clock = 0; $('booth').style.setProperty('--field', fields[things[thing][0]]); press($('modes'), $('modes').children[mode]); press($('picks'), $('picks').children[thing]); words(); show(() => dressed(things[thing][0], modes[mode][0])); };
  const touring = on => { tour = on; $('booth').classList.toggle('touring', on); $('tour').innerHTML = icon(on ? 'pause' : 'play'); $('tour').setAttribute('aria-label', T(on ? ['Pause the tour', 'Arrêter la visite'] : ['Tour every layer', 'Faire défiler les couches'])); };
  modes.forEach(([, pic, name], i) => {
    const text = el('span'), b = el('button', { type: 'button', innerHTML: icon(pic), onclick: () => { touring(false); mode = i; draw(); } }, text);
    $('modes').append(b);
    speak(() => text.textContent = T(name));
  });
  things.forEach(([key, name], i) => {
    const text = el('span'), b = el('button', { type: 'button', style: `--c:${fields[key]}`, onclick: () => { thing = i; if (tour) mode = 0; draw(); } }, el('img', { src: file(`img/cut-${key}.webp`), alt: '', loading: 'lazy', width: 800, height: 640 }), text);
    $('picks').append(b);
    speak(() => text.textContent = T(name));
  });
  $('tour').onclick = () => { touring(!tour); clock = LONG; };
  redo.push(() => { touring(tour); words(); });
  touring(tour);
  visible(box, x => seen = x, .5);
  near(box, () => {
    draw();
    setInterval(() => {                                       // the layers follow one another until someone chooses one
      if (!tour || !seen || document.hidden || !show.stage || show.stage.wipe < 1) return;
      clock += .2;
      if (clock < LONG) return;
      mode = (mode + 1) % modes.length;
      if (!mode) thing = (thing + 1) % things.length;
      draw();
    }, 200);
  });
}

/* ---- the chest that opens ---- */
{
  const box = $('chest'), hinge = new THREE.Vector3();
  let rig, stage, wide = false, now_, auto = !still, bones = false, hulls = false, line;
  const words = () => {
    $('open').innerHTML = icon('lever') + `<span>${T(wide ? ['Close it', 'Le fermer'] : ['Open it', "L'ouvrir"])}</span>`;
    $('axis').innerHTML = `<span>${T(['Show the hinge', "Montrer l'axe"])}</span>`;
    $('hulls').innerHTML = `<span>${T(['Show the collision', 'Montrer la collision'])}</span>`;
    $('cs').innerHTML = `Renderer.Animation.Parameters\n    .Set( <span class="j">"b_open"</span>, <span class="n">${wide}</span> );`;
  };
  const turn = () => {
    wide = !wide;
    words();
    if (!rig) return;
    const to = rig.mixer.clipAction(rig.clips[wide ? 'open' : 'close']);
    to.reset().setLoop(THREE.LoopOnce);
    to.clampWhenFinished = true;
    to.play();
    if (now_ && now_ !== to) now_.crossFadeTo(to, .12);
    now_ = to;
    if (still) { rig.mixer.update(9); after(); }
  };
  const after = () => {
    const lid = rig.bones[1], deg = Math.round(2 * Math.acos(Math.min(1, Math.abs(lid.quaternion.w))) * 180 / Math.PI);
    $('lid').textContent = deg + '°';
    $('lid').classList.toggle('on', deg > 0);
    stage.dirty = true;
  };
  $('open').onclick = () => { auto = false; turn(); };
  $('axis').onclick = () => { bones = !bones; $('axis').setAttribute('aria-pressed', bones); if (line) { line.visible = bones; stage.dirty = true; } };
  $('hulls').onclick = () => { hulls = !hulls; $('hulls').setAttribute('aria-pressed', hulls); if (rig) { rig.solids.forEach(s => s.visible = hulls); stage.dirty = true; } };
  speak(words);
  near(box, () => load(box, async () => {
    rig = await rigged('chest');
    stage = new Stage(box, { from: [.9, .55, 1], tight: .92 });
    rig.bones[1].getWorldPosition(hinge);
    line = new THREE.Mesh(new THREE.CylinderGeometry(.006, .006, 1.15, 12).rotateX(0), new THREE.MeshBasicMaterial({ color: 0xff5a1f, depthTest: false, transparent: true }));
    line.rotation.z = Math.PI / 2;                              // the lid turns about the recipe's y: x here
    line.position.copy(hinge);
    line.visible = bones;
    rig.solids.forEach(s => { s.visible = hulls; s.children.forEach(x => x.material.color.set(0xd8ff4a)); });          // lime: orange is lost on the wood
    rig.o.add(line);
    stage.show(rig.o, new THREE.Box3(new THREE.Vector3(-.48, 0, -.52), new THREE.Vector3(.48, .86, .3)), false);
    if (wide) { wide = false; turn(); }
    let rest = 0;
    visible(box, on => { if (on && auto) { auto = false; if (!wide) setTimeout(() => wide || turn(), 500); } }, .6);
    stage.tick = (now, dt) => {
      if (!now_ || (now_.paused && (rest += dt) > .3)) return false;
      if (!now_.paused) rest = 0;
      rig.mixer.update(dt);
      after();
      return true;
    };
  }));
}

/* ---- the boar: its sheet, its movements, the words that ask for another one ---- */
{
  const s = $('sheetslide'), draw = () => $('sheetcmp').style.setProperty('--x', s.value + '%');
  s.oninput = draw;
  draw();
  const moves = [['idle', ['Stand', 'Debout']], ['walk', ['Walk', 'Marche']], ['run', ['Run', 'Course']], ['attack', ['Attack', 'Attaque']], ['death', ['Fall', 'Chute']], ['death_run', ['Fall at a run', 'Chute en course']]], once = ['attack', 'death', 'death_run'];
  let which = 1, rig, playing;
  const play = i => {
    which = i;
    press($('gaits'), $('gaits').children[i]);
    if (!rig) return;
    const name = moves[i][0], to = rig.mixer.clipAction(rig.clips[name]);
    to.reset().setLoop(once.includes(name) ? THREE.LoopOnce : THREE.LoopRepeat, Infinity);
    to.clampWhenFinished = true;
    to.play();
    if (playing && playing !== to) playing.crossFadeTo(to, .2);
    playing = to;
    if (still) { rig.mixer.update(once.includes(name) ? 9 : .3); rig.follow?.(); }
    rig.stage.dirty = true;
  };
  moves.forEach(([, words], i) => { const b = el('button', { type: 'button', onclick: () => play(i) }); $('gaits').append(b); speak(() => b.textContent = T(words)); });
  play(which);
  near($('boar'), () => load($('boar'), async () => {
    const got = await rigged('boar');
    got.stage = new Stage($('boar'), { from: [1, .22, .6], tight: .8 });
    got.stage.s.environmentIntensity = .42;                   // a dark coat: less light, or it turns grey
    got.stage.sun.intensity = 1.5;
    got.stage.show(got.o, new THREE.Box3(new THREE.Vector3(-.4, 0, -.85), new THREE.Vector3(.4, 1, .85)), false);
    rig = got;
    play(which);
    rig.mixer.addEventListener('finished', e => { if (e.action.getClip().name === 'attack') play(0); });
    const hips = got.bones.find(b => b.name === 'hips'), at = new THREE.Vector3(), rest = hips.getWorldPosition(at).z;
    const follow = () => {                                      // it falls forward: the view goes with it, or it would leave the frame
      rig.o.position.z = 0;
      rig.o.updateMatrixWorld(true);
      if (playing.getClip().name === 'death_run') rig.o.position.z = rest - hips.getWorldPosition(at).z;
    };
    rig.stage.tick = (now, dt) => { if (still || playing.paused) return false; rig.mixer.update(dt); follow(); return true; };
    rig.follow = follow;
  }));

  const beast = $('beast'), sheets = [['The body', 'Le corps'], ['The head', 'La tête']];
  let asked = 0, texts = [];
  const write = () => {
    const what = beast.value.trim() || 'your animal';
    $('ask').innerHTML = safe(texts[asked] || '').replace(/\[[^\]]*\]/, () => `<span class="j">${safe(what)}</span>`).replace(/\[[^\]]*\]/g, m => `<span class="f">${m}</span>`);
  };
  beast.value = 'adult male European wild boar (Sus scrofa)';
  beast.oninput = write;
  sheets.forEach((words, i) => { const b = el('button', { type: 'button', onclick: () => { asked = i; press($('which'), b); write(); } }); $('which').append(b); speak(() => b.textContent = T(words)); });
  press($('which'), $('which').children[0]);
  near($('ask'), async () => {                                  // the same words as in the guide
    try { texts = (await (await fetch(file('animals.md'))).text()).match(/^> .+$/gm).map(x => x.slice(2)); write(); }
    catch { note($('ask'), sorry); }
  });
}

/* ---- Tripo: the films, and the two boars side by side ---- */
{
  const film = $('film'), acts = [['walk', ['Walk', 'Marche']], ['run', ['Run', 'Course']], ['charge', ['Charge', 'Charge']], ['fall', ['Fall', 'Chute']]];
  let seen = false;
  const play = i => {
    press($('acts'), $('acts').children[i]);
    film.src = file(`img/tripo-${acts[i][0]}.mp4`);
    if (seen && !still) film.play().catch(() => { });
  };
  film.controls = still;
  acts.forEach(([, words], i) => { const b = el('button', { type: 'button', onclick: () => { seen = true; play(i); } }); $('acts').append(b); speak(() => b.textContent = T(words)); });
  press($('acts'), $('acts').children[0]);
  new IntersectionObserver(([e]) => {
    if (e.isIntersecting && !film.src) play(0);
    seen = e.isIntersecting;
    if (!seen) film.pause(); else if (!still) film.play().catch(() => { });
  }, { threshold: .2 }).observe(film);

  const s = $('duelslide'), draw = () => $('duel').style.setProperty('--x', s.value + '%'), [tripo, ours] = $('duel').querySelectorAll('img');
  const angles = [['side', ['Side', 'De côté']], ['head', ['Head', 'La tête']], ['fur', ['Coat', 'Le poil']], ['back', ['Back', 'De dos']], ['mesh', ['Triangles', 'Triangles']]];
  s.oninput = draw;
  draw();
  angles.forEach(([key, words], i) => {
    const b = el('button', { type: 'button', onclick: () => { press($('angles'), b); tripo.src = file(`img/versus-${key}-tripo.webp`); ours.src = file(`img/versus-${key}-forge.webp`); } });
    b.setAttribute('aria-pressed', !i);
    $('angles').append(b);
    speak(() => b.textContent = T(words));
  });
}

/* ---- pictures taken in the game, some of them twice: Forge alone, and with models from Tripo ---- */
{
  const shots = [['clearing', ['The clearing', 'La clairière']], ['jacket', ['Jacket', 'Veste']], ['chest', ['Chest', 'Coffre']], ['boar', ['Boar', 'Sanglier']], ['sandbags', ['Sandbags', 'Sacs']]];
  const twins = {                                               // the pictures that also exist as img/game-NAME-tripo.webp, and who did what in them
    clearing: ['Boar, crate, barrel, chest and sandbags started as Tripo models. The jacket and the scene are by Forge sbox.', 'Sanglier, caisse, tonneau, coffre et sacs sont partis de modèles Tripo. La veste et la scène sont de Forge sbox.'],
    chest: ['Tripo for the outside. Forge sbox for the inside, the hinges and the opening. 11,679 triangles.', "Tripo pour l'extérieur. Forge sbox pour l'intérieur, les charnières et l'ouverture. 11 679 triangles."],
    boar: ['Tripo for the shape and the coat. Forge sbox for the skeleton and the movements. About 19,500 triangles.', 'Tripo pour la forme et le pelage. Forge sbox pour le squelette et les mouvements. Environ 19 500 triangles.'],
    sandbags: ['Tripo for the shape, 992,066 triangles brought down to 15,500 by Forge sbox.', 'Tripo pour la forme, 992 066 triangles ramenés à 15 500 par Forge sbox.']
  };
  const scene = $('scene'), first = scene.querySelector('img'), made = { 'game-clearing': first };
  let on = 0, tripo = false, under = first, over = null;
  const picture = async (name, words) => {
    const pic = made[name] ??= el('img', { src: file(`img/${name}.webp`), width: 1920, height: 1080, className: name.endsWith('-tripo') ? 'twin' : 'plain' });
    if (!pic.isConnected) { first.after(pic); await pic.decode().catch(() => { }); void pic.offsetWidth; }
    pic.alt = T(words);
    return pic;
  };
  const draw = async () => {
    const [key, words] = shots[on], has = key in twins, wanted = [on, tripo].join();
    press($('shots'), $('shots').children[on]);
    press($('way'), $('way').children[+(tripo && has)]);
    $('way').children[1].disabled = !has;
    $('way-note').textContent = !has ? T(['Clothes are always cut by Forge sbox: they have to follow the body.', 'Les vêtements sont toujours taillés par Forge sbox : ils doivent suivre le corps.']) : tripo ? T(twins[key]) : '';
    const plain = await picture(`game-${key}`, words), twin = has && tripo ? await picture(`game-${key}-tripo`, words) : null;
    if (wanted !== [on, tripo].join()) return;                   // another one was chosen meanwhile
    if (under !== plain) { if (under !== first) under.classList.remove('on'); plain.classList.add('on'); under = plain; }
    if (over !== twin) { over?.classList.remove('on'); twin?.classList.add('on'); over = twin; }
  };
  shots.forEach(([, words], i) => { const b = el('button', { type: 'button', onclick: () => { on = i; draw(); } }); $('shots').append(b); speak(() => b.textContent = T(words)); });
  [['Forge alone', 'Forge seul'], ['Forge + Tripo', 'Forge + Tripo']].forEach((words, i) => { const b = el('button', { type: 'button', onclick: () => { tripo = !!i; draw(); } }); $('way').append(b); speak(() => b.textContent = T(words)); });
  speak(draw);
}

/* ---- jobs ---- */
{
  const jobs = [
    ['cut-sandbag_wall', '#world', ['Fill a camp, then walk in it', 'Meubler un camp et y marcher'], ['Crates, barrels, sandbags: one short recipe each, and they all age the same way. Another recipe sets them in the grass.', "Caisses, tonneaux, sacs de sable : une courte recette chacun, et tous vieillissent de la même façon. Une autre recette les pose dans l'herbe."], 'scene clearing'],
    ['cut-jerrycan_rusty', '#years', ['One prop, many looks', 'Un objet, plusieurs allures'], ['A variant changes the paint, the rust or the size in one line. Your scene stops looking copied and pasted.', "Une variante change la peinture, la rouille ou la taille en une ligne. Ta scène n'a plus l'air copiée-collée."], 'make jerrycan:all'],
    ['cut-chest', '#moves', ['Loot that opens', 'Un butin qui s’ouvre'], ['A chest, a locker, a door. The inside is painted too, and players can put things in it.', "Un coffre, un casier, une porte. L'intérieur est peint aussi, et on peut y poser des choses."], 'make chest'],
    ['cut-boar', '#animals', ['An animal that walks and charges', 'Un animal qui marche et charge'], ['Drawn by an image model, then sculpted, painted, haired and animated by the recipe.', "Dessiné par un modèle d'images, puis sculpté, peint, couvert de poils et animé par la recette."], 'make boar'],
    ['contour-new', '#photo', ['Copy a real object', 'Copier un vrai objet'], ['Save a flat photo beside the recipe: the outline is compared until it fits.', "Range une photo à plat près de la recette : le contour est comparé jusqu'à ce qu'il colle."], 'look jerrycan'],
    ['marque-caisse', '#marks', ['Brand it for your faction', 'Aux couleurs de ta faction'], ['Your text, your lot numbers, your logo, worn with the paint.', 'Ton texte, tes numéros de lot, ton logo, usés avec la peinture.'], 'f.mark("RIFLES", ...)']
  ];
  jobs.push(['tripo-game-run', '#tripo', ['A creature or a statue from a few pictures', 'Une créature ou une statue à partir de quelques images'], ['Tripo sculpts it, Forge sbox makes it light and brings it to s&amp;box. Optional: this is the only job here that needs a paid service.', "Tripo la sculpte, Forge sbox l'allège et l'amène dans s&amp;box. En option : c'est le seul de ces travaux qui demande un service payant."], 'f.scan("boar.glb", 1.54)']);
  speak(() => $('jobs').innerHTML = jobs.map(([pic, to, a, b, cmd], i) => `<a href="${to}" style="--c:${['#ff5a26', '#bcaaff', '#ffb8d2', '#d8ff4a', '#f4f1f8', '#ff9466', '#bcaaff'][i]}"><h3 class="big">${T(a)}</h3><p>${T(b)}</p><code>${safe(cmd)}</code><img src="${file(`img/${pic}.webp`)}" alt="" loading="lazy" width="320" height="320"></a>`).join(''));
}

/* ---- the ammo box: shared by the markings and the checks ---- */
const olive = 0x59643f;
const lump = async (name, colour = olive) => { const { g } = await model(name), o = new THREE.Group(); o.add(new THREE.Mesh(g, grey(colour)), edges(g, 0x1b1e14, .35)); return o; };

/* ---- your own words ---- */
{
  const field = $('words'), c = el('canvas', { width: 1024, height: 256 }), x = c.getContext('2d');
  let map, stage;
  const draw = async () => {
    const s = field.value.toUpperCase();
    $('mark-code').innerHTML = ink(`f.mark("${s.replace(/"/g, '')}", (0, .075, .134), "left", height=.024)`);
    if (!map) return;
    await document.fonts.load('400 100px Stencil');
    x.clearRect(0, 0, 1024, 256);
    let size = 200;
    do x.font = `400 ${size -= 6}px Stencil`; while (x.measureText(s).width > 980);
    Object.assign(x, { textAlign: 'center', textBaseline: 'middle', fillStyle: '#d8d2b4' });
    x.fillText(s, 512, 136);
    map.needsUpdate = true;
    stage.dirty = true;
  };
  field.oninput = draw;
  draw();
  near($('box'), () => load($('box'), async () => {
    const [a, b] = await Promise.all([lump('s3'), lump('s4')]), o = new THREE.Group();
    stage = new Stage($('box'), { from: [1.2, .4, .55], tight: .9 });
    map = new THREE.CanvasTexture(c);
    map.colorSpace = THREE.SRGBColorSpace;
    map.anisotropy = 8;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(.2, .05), new THREE.MeshStandardMaterial({ map, transparent: true, roughness: .8 }));
    m.position.set(.0754, .134, 0);
    m.rotation.y = Math.PI / 2;
    o.add(a, b, m);
    stage.show(o, null, false);
    draw();
  }));
}

/* ---- the botched box ---- */
{
  const bad = [['r', 'FAIL', ' broken_box: 252 tris, 0.30 x 0.15 x 0.27 m'], ['r', 'error', ': measures (0.30, 0.15, 0.27), meant (0.30, 0.15, 0.19)'], ['r', 'error', ': a piece touches nothing near (0.00, 0.00, 0.26)'], ['r', 'error', ': lid stands 5.0 mm off body'], ['r', 'error', ': handle stands 49.1 mm off lid']];
  const good = [['g', 'ok', '   mended_box: 408 tris, 0.30 x 0.15 x 0.23 m']];
  let mended = false, k = 0, stage, lid, handle, mendedHandle, timer, begun = false;
  const out = $('report'), fix = $('fix');
  const say = async () => {
    clearInterval(timer);
    const lines = mended ? good : bad, head = `<span class="d">$ python ../forge look ${mended ? 'mended_box' : 'broken_box'}</span>`;
    let n = still || !begun ? lines.length : 0;
    const put = () => out.innerHTML = [head, ...lines.slice(0, n).map(([c, a, b]) => `<span class="${c}">${a}</span>${safe(b)}`)].join('\n') + '\n'.repeat(bad.length - n);
    put();
    if (n < lines.length) timer = setInterval(() => { n++; put(); if (n >= lines.length) clearInterval(timer); }, 480);
  };
  const label = () => { fix.innerHTML = icon(mended ? 'again' : 'check') + `<span>${T(mended ? ['Break it again', 'La recasser'] : ['Mend the recipe', 'Réparer la recette'])}</span>`; };
  speak(label);
  say();
  fix.onclick = () => { mended = !mended; begun = true; label(); say(); if (still) { k = +mended; place(); } };
  const P = { lid: new THREE.Vector3(.076, .1725, .13), handle: new THREE.Vector3(0, .235, .05) };
  const pins = () => { for (const n of ['lid', 'handle']) { const [x, y] = stage.place(P[n]); $('pin-' + n).style.transform = `translate(${x}px,${y}px)`; $('pin-' + n).classList.toggle('on', k < .05); } };
  const place = () => {
    lid.position.y = .015 * (1 - ease(k * 1.6));
    handle.position.y = -.04 * ease(k * 1.2 - .1);
    handle.visible = k < .8;
    mendedHandle.visible = k >= .8;
    stage.dirty = true;
  };
  visible($('faulty'), on => { if (on && !begun) { begun = true; say(); } }, .5);
  near($('faulty'), () => load($('faulty'), async () => {
    const [a, b] = await Promise.all([lump('s2'), lump('s4')]), o = new THREE.Group(), steel = new THREE.MeshStandardMaterial({ color: 0x8b8f92, roughness: .35, metalness: .9 });
    const bar = pts => new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map(p => new THREE.Vector3(...p)), false, 'catmullrom', .12), 48, .006, 12), steel);
    lid = b;
    handle = bar([[0, .26, -.05], [0, .26, .05]]);
    mendedHandle = bar([[0, .186, -.05], [0, .212, -.05], [0, .22, -.042], [0, .22, .042], [0, .212, .05], [0, .186, .05]]);
    o.add(a, lid, handle, mendedHandle);
    stage = new Stage($('faulty'), { from: [1, .22, .62] });
    place();
    stage.after = pins;
    stage.show(o, new THREE.Box3(new THREE.Vector3(-.075, 0, -.15), new THREE.Vector3(.075, .27, .15)), false);
    stage.tick = (now, dt) => { const to = +mended; if (k === to) return false; k = clamp(k + Math.sign(to - k) * dt / .9); place(); return true; };
  }));
  const faults = [['flicker', ['Overlapping surfaces', 'Surfaces superposées'], ['they flicker in game', 'elles scintillent en jeu']], ['list', ['A planned part is missing', 'Pièce prévue mais oubliée'], ['on your list, not in the prop', "dans ta liste, pas dans l'objet"]],
    ['stamp', ['A marking off target', 'Marquage à côté'], ['it lands on no surface', 'il ne tombe sur aucune surface']], ['flip', ['A part inside out', "Pièce à l'envers"], ['you see through it', 'on voit à travers']],
    ['ghost', ['Collision too wide', 'Collision trop large'], ['an invisible wall', 'un mur invisible']], ['image', ['Texture missing or stretched', 'Texture absente ou étirée'], ['a blurred or empty surface', 'une surface floue ou vide']],
    ['mesh', ['Too many triangles', 'Trop de triangles'], ['over the budget you set', 'au-dessus du budget fixé']], ['float', ['A piece in mid-air', "Pièce en l'air"], ['nothing holds it', 'rien ne la tient']]];
  speak(() => $('faults').innerHTML = faults.map(([i, a, b]) => `<li>${icon(i)}<div><b>${T(a)}</b><span>${T(b)}</span></div></li>`).join(''));
}

/* ---- the drawing: its lines grow when it comes on screen ---- */
near($('sheet'), async () => {
  try {
    const r = await fetch(file('img/pump-plan.svg'));
    if (!r.ok) throw new Error(r.status);
    $('sheet').innerHTML = await r.text();                     // our own file
    visible($('sheet'), on => on && $('sheet').classList.add('go'), .25);
  } catch { note($('sheet'), sorry); }
});

/* ---- first version against corrected version ---- */
{
  const s = $('slide'), box = $('versus');
  let auto = !still;
  const draw = () => { box.style.setProperty('--x', s.value + '%'); s.style.setProperty('--at', s.value + '%'); $('score').textContent = `${Math.round(90 + 7 * s.value / 100)}${lang === 'fr' ? ' %' : '%'}`; };
  s.value = still ? 100 : 0;
  s.oninput = () => { auto = false; draw(); };
  speak(draw);
  visible(box, on => {
    if (!on || !auto) return;
    const from = performance.now(), run = now => { if (!auto) return; const k = (now - from - 500) / 2600; s.value = 100 * ease(k); draw(); if (k < 1) requestAnimationFrame(run); else auto = false; };
    requestAnimationFrame(run);
  }, .5);
}

/* ---- with an AI ---- */
{
  const wishes = [['an army ammunition box from the 1960s, 30 × 15 × 19 cm. Green metal, paint worn at the corners, a little rust at the foot. Hinged lid, handle on top, CAL .50 stencilled on the side', "une caisse de munitions de l'armée, années 1960, 30 × 15 × 19 cm. Métal vert, peinture usée aux angles, un peu de rouille au pied. Couvercle à charnière, poignée dessus, CAL .50 au pochoir sur le côté", ['army ammunition box, in detail', "caisse de munitions, en détail"]], ['a rusty fuel tank on two steel cradles', 'une cuve à fuel rouillée sur deux berceaux en acier'], ['a wooden workbench with a vise', 'un établi en bois avec un étau'], ['a dented road sign on a leaning post', 'un panneau routier cabossé sur un poteau penché'], ['a stack of three car tyres', 'une pile de trois pneus'], ['a weathered stone lion, 1.30 m tall. Use Tripo, I have an account, and tell me the cost first', "un lion en pierre abîmé, 1,30 m de haut. Utilise Tripo, j'ai un compte, et dis-moi le coût d'abord", ['stone lion, with Tripo', 'lion en pierre, avec Tripo']]];
  const wish = $('wish');
  let which = 0;
  const draw = () => {
    const what = wish.value.trim().replace(/\.$/, '') || '...';
    $('prompt').textContent = T([
      `Install Forge sbox if it isn't there yet: clone https://github.com/ctacquet/forge next to this s&box project, then install its requirements.txt.\nRead its AGENTS.md and follow it.\nThen make this prop for my game: ${what}.\nIf something that matters is missing, ask me before you model.\nWork with "look" until there are no errors and the picture is right, show me the picture, and run "make" once I agree.`,
      `Installe Forge sbox s'il n'est pas encore là : clone https://github.com/ctacquet/forge à côté de ce projet s&box, puis installe son requirements.txt.\nLis son AGENTS.md et suis-le.\nFabrique ensuite cet objet pour mon jeu : ${what}.\nS'il manque quelque chose d'important, demande-moi avant de modéliser.\nTravaille avec « look » jusqu'à ce qu'il n'y ait plus d'erreur et que l'image soit bonne, montre-moi l'image, et lance « make » quand je suis d'accord.`]);
  };
  wish.oninput = () => { which = -1; press($('chips'), null); draw(); };
  speak(() => {
    if (which >= 0) wish.value = T(wishes[which]);
    $('chips').replaceChildren(...wishes.map((w, i) => { const b = el('button', { type: 'button', textContent: T(w[2] || w), onclick: () => { which = i; wish.value = T(w); press($('chips'), b); draw(); } }); b.setAttribute('aria-pressed', i === which); return b; }));
    draw();
  });
}

document.querySelectorAll('[data-copy]').forEach(b => {
  const label = (i, words) => b.innerHTML = icon(i) + `<span>${T(words)}</span>`, rest = () => label('copy', ['Copy', 'Copier']);
  speak(rest);
  b.onclick = async () => {
    const box = $(b.dataset.copy);
    try { await navigator.clipboard.writeText(box.textContent); label('check', ['Copied', 'Copié']); }
    catch { getSelection().selectAllChildren(box); label('check', ['Selected', 'Sélectionné']); }
    setTimeout(rest, 1800);
  };
});
document.querySelectorAll('[data-code]').forEach(p => p.innerHTML = ink(p.textContent));

/* ---- how far down the page, and which section ---- */
{
  const bar = document.querySelector('.read'), links = [...document.querySelectorAll('.links a')];
  addEventListener('scroll', () => bar.style.transform = `scaleX(${scrollY / (document.documentElement.scrollHeight - innerHeight)})`, { passive: true });
  const io = new IntersectionObserver(all => all.forEach(e => e.isIntersecting && links.forEach(a => a.classList.toggle('here', a.hash === '#' + e.target.id))), { rootMargin: '-45% 0px -50% 0px' });
  document.querySelectorAll('section,header').forEach(s => io.observe(s));
}
document.querySelectorAll('.up').forEach(e => appear.observe(e));

let first = new URLSearchParams(location.search).get('lang');
try { first ||= localStorage.lang; } catch { }
setLang(first === 'fr' ? 'fr' : 'en');
