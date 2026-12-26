// The home page: the jerrycan that falls on the word, and the pump that builds itself.
import { at, clamp, dressed, still } from './viewer.js';
import { $, el, hammered, icon, ink, load, near, press, safe, shower, T, visible } from './common.js';
import { pump, STARTS, TOTAL } from './story.js';

/* ---- first screen ---- */
{
  const show = shower($('hero'), { turn: true, from: [1, .22, 1.1], tight: .97 }), box = $('swatches'), top = $('top'), word = hammered($('word'));
  const paints = [['jerrycan', 'Army green', 'Vert armée', '#4a5238', '#ff5a26'], ['jerrycan_sand', 'Sand', 'Sable', '#a8916c', '#bcaaff'], ['jerrycan_red', 'Red', 'Rouge', '#8c2a20', '#ffb8d2'], ['jerrycan_rusty', 'Rusty', 'Rouillé', '#7a452a', '#d8ff4a']];
  let now = 0, timer, fall = still ? 1 : 0;
  const pick = async i => {
    now = i;
    press(box, box.children[i]);
    top.style.setProperty('--field', paints[i][4]);
    document.querySelector('[name=theme-color]').content = paints[i][4];
    return show(() => dressed(paints[i][0]));
  };
  paints.forEach(([key, a, b, colour], i) => {
    const text = el('span'), dot = el('i'), one = el('button', { type: 'button', onclick: () => { clearInterval(timer); if (!show.stage) $('hero').querySelector('.spare')?.setAttribute('src', at(`img/${key}.webp`)); pick(i); } }, dot, text);
    dot.style.background = colour;
    box.append(one);
    one.title = text.textContent = T([a, b]);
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
    if (show.stage?.seen && fall && !document.hidden) pick((now + 1) % paints.length);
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
    if (play.dataset.is !== name) { play.innerHTML = icon(name); play.setAttribute('aria-label', T(words)); play.dataset.is = name; }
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
  paint(true);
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
