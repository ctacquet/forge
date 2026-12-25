import { Stage, THREE, model, dressed, grey, edges, solid } from './viewer.js';

const $ = id => document.getElementById(id);
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const press = (box, on) => [...box.querySelectorAll('button')].forEach(b => b.setAttribute('aria-pressed', b === on));

// A stage starts when it comes near the screen; without WebGL its picture stays.
function near(box, start) {
  const io = new IntersectionObserver(e => {
    if (!e.some(x => x.isIntersecting)) return;
    io.disconnect();
    start();
  }, { rootMargin: '500px' });
  io.observe(box);
}
function open(box, options) {
  try { return new Stage(box, options); } catch { return null; }
}
// Shows the last thing asked for, whatever order the files arrive in.
function shower(box, options) {
  let stage, turn = 0;
  return async (make, frame) => {
    const mine = ++turn;
    stage ??= open(box, options);
    if (!stage) return false;
    const wait = setTimeout(() => mine === turn && box.append(el('div', { className: 'etat', textContent: 'Chargement…' })), 250);
    try {
      const o = await make();
      if (mine !== turn) return true;
      box.querySelector('.repli')?.remove();
      stage.show(o, frame);
      return true;
    } catch {
      if (mine === turn) box.querySelector('.repli') || box.append(el('div', { className: 'etat', textContent: "L'objet n'a pas pu être chargé. Recharge la page." }));
      return false;
    } finally {
      clearTimeout(wait);
      box.querySelectorAll('.etat').forEach(e => e.textContent === 'Chargement…' && e.remove());
    }
  };
}

/* first screen */
{
  const show = shower($('hero'), { turn: true, from: [1, .4, 1.25] });
  const said = [['jerrycan', 'Vert armée', '#4a5238'], ['jerrycan_sand', 'Sable', '#a8916c'], ['jerrycan_red', 'Rouge', '#8c2a20'], ['jerrycan_rusty', 'Rouillé', '#7a452a']];
  for (const [key, name, colour] of said) {
    const dot = el('i'); dot.style.background = colour;
    const b = el('button', { type: 'button', onclick: () => { press($('teintes'), b); $('hero').querySelector('.repli')?.setAttribute('src', `img/${key}.webp`); show(() => dressed(key)); } }, dot, name);
    b.setAttribute('aria-pressed', key === 'jerrycan');
    $('teintes').append(b);
  }
  show(() => dressed('jerrycan'));
}

/* recipe, line by line */
{
  const show = shower($('pas'), { from: [.75, .55, 1.2] });
  const frame = new THREE.Box3(new THREE.Vector3(-.085, 0, -.16), new THREE.Vector3(.085, .19, .16));
  const mesh = async (name, colour) => { const { g } = await model(name), o = new THREE.Group(); o.add(new THREE.Mesh(g, grey(colour)), edges(g)); return o; };
  const all = async (...jobs) => { const o = new THREE.Group(); o.add(...await Promise.all(jobs)); return o; };
  const tool = async () => { const { g } = await model('s3tool'), o = new THREE.Group(); o.add(new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: 0xc8371e, transparent: true, opacity: .35, depthWrite: false })), edges(g, 0xc8371e, 1)); return o; };
  const words = async () => {                       // a stand-in for the painted text, before the textures are made
    await document.fonts.load('400 100px Stencil');
    const c = el('canvas', { width: 512, height: 128 }), x = c.getContext('2d');
    Object.assign(x, { font: '400 110px Stencil', textAlign: 'center', textBaseline: 'middle', fillStyle: '#d8d2b4' });
    x.fillText('CAL .50', 256, 68);
    const map = new THREE.CanvasTexture(c), m = new THREE.Mesh(new THREE.PlaneGeometry(.16, .04), new THREE.MeshBasicMaterial({ map, transparent: true }));
    map.colorSpace = THREE.SRGBColorSpace;
    m.position.set(.0753, .134, 0);
    m.rotation.y = Math.PI / 2;
    return m;
  };
  const olive = 0x66724a;
  const steps = [
    ['Une boîte de 30 × 15 × 17 cm', 'body = f.box(.30, .15, .17)', () => mesh('s1')],
    ['Ses arêtes arrondies de 6 mm', '           .bevel(.006, 2)', () => mesh('s2')],
    ['Un creux taillé dans le côté', 'body.cut(f.box(.2, .02, .05, at=(0, .075, .06)))', () => all(mesh('s3'), tool())],
    ['De la peinture kaki, usée et un peu rouillée', 'f.part(body, "paint", "4a5238", wear=.6, rust=.3)', () => mesh('s3', olive)],
    ['Un couvercle, plus usé que le corps', 'f.part(f.box(.30, .15, .03, at=(0, 0, .16)).bevel(.004),\n       "paint", "4a5238", wear=.8)', () => all(mesh('s3', olive), mesh('s4', olive))],
    ['Un texte peint au pochoir', 'f.mark("CAL .50", (0, .075, .134), "left", height=.024)', () => all(mesh('s3', olive), mesh('s4', olive), words())],
    ['La collision : une simple boîte', 'f.hull(f.box(.30, .15, .19))', async () => all(mesh('s3', olive), mesh('s4', olive), words(), model('ammo_box').then(m => solid(m.col)))],
    ["L'objet terminé, textures cuites", '$ python ../forge-sbox make ammo_box', () => dressed('ammo_box')]
  ];
  let timer;
  const pick = i => { press($('etapes'), $('etapes').children[i].firstChild); show(steps[i][2], frame); };
  const stop = () => { clearInterval(timer); timer = 0; $('lecture').textContent = 'Lancer la construction'; };
  steps.forEach(([name, code], i) => {
    const b = el('button', { type: 'button', onclick: () => { stop(); pick(i); } }, el('b', { textContent: name }), el('code', { textContent: code }));
    $('etapes').append(el('li', {}, b));
  });
  press($('etapes'), $('etapes').lastChild.firstChild);
  $('lecture').onclick = () => {
    if (timer) return stop();
    let i = 0;
    pick(0);
    $('lecture').textContent = 'Arrêter';
    timer = setInterval(() => { pick(++i); if (i === steps.length - 1) stop(); }, still ? 2600 : 1700);
  };
  near($('pas'), () => { if (!timer) show(steps.at(-1)[2], frame); });
}

/* workshop */
{
  const show = shower($('grand'), { from: [1, .5, 1.2] });
  const modes = [
    ['rendu', 'Rendu', "L'objet avec ses cinq textures, éclairé par ton navigateur."],
    ['couleur', 'Couleur', 'La teinte seule, sans lumière. La peinture partie, la rouille et les coulures y sont déjà.'],
    ['relief', 'Relief', "La forme en gris, avec sa texture de relief : grain du bois, éclats, tissage. Aucun triangle de plus."],
    ['rugosite', 'Rugosité', 'Clair : mat, comme la rouille ou la boue. Sombre : lisse, les reflets sont nets.'],
    ['metal', 'Métal', "Blanc : du métal nu. La peinture est noire, sauf là où elle est partie."],
    ['creux', 'Creux', 'Sombre : la lumière du ciel arrive mal. Les creux restent ombrés sans calcul dans le jeu.'],
    ['aretes', 'Triangles', 'Ce que la carte graphique dessine vraiment.'],
    ['collision', 'Collision', 'En orange, ce qui arrête les joueurs et les balles : quelques formes simples, moins chères que le dessin.']
  ];
  const things = [
    ['weapon_crate', "Caisse d'armes", 'Des planches sur tasseaux, des cornières en acier, des poignées en corde et des marquages au pochoir.'],
    ['jerrycan', 'Jerrycan', "Les poignées, le bouchon à levier et la croix emboutie du vrai bidon de 20 litres."],
    ['jerrycan_rusty', 'Jerrycan rouillé', 'La même recette, avec plus de rouille et une autre peinture.'],
    ['barrel', 'Tonneau', 'Une forme toute prête, <code>f.barrel</code>, entourée de <code>f.rope</code>.'],
    ['barrel_old', 'Vieux tonneau', 'Une variante du tonneau : bois gris, cerclages rouillés.'],
    ['sandbag_wall', 'Sacs de sable', "Chaque sac est un peu différent et s'affaisse sur ceux du dessous."],
    ['basket', 'Panier', "Un vrai tressage : <code>f.basket</code> passe chaque brin d'un côté puis de l'autre."],
    ['covered_crate', 'Caisse bâchée', 'La bâche est posée par <code>f.cover</code>, qui calcule ses plis.']
  ];
  let thing = things[0], mode = modes[0];
  const facts = fetch('m/faits.json').then(r => r.json()).catch(() => ({}));
  const draw = async () => {
    const [key, name, words] = thing, m = mode[0];
    $('nom').textContent = name;
    $('mot').innerHTML = words;                       // our own fixed text, above
    $('dit').textContent = mode[2];
    $('grand').querySelector('canvas')?.setAttribute('aria-label', `${name}, affichage ${mode[1]}, en 3D`);
    show(() => dressed(key, m));
    const f = (await facts)[key];
    if (f && thing[0] === key) $('chiffres').replaceChildren(...[[f.tris.toLocaleString('fr-FR'), 'triangles'], [f.size, 'cm (L × l × h)'], [f.lines, 'lignes de recette']]
      .map(([v, k]) => el('div', {}, el('dt', { textContent: k }), el('dd', { textContent: v }))));
  };
  for (const m of modes) {
    const b = el('button', { type: 'button', textContent: m[1], onclick: () => { mode = m; press($('modes'), b); draw(); } });
    $('modes').append(b);
  }
  for (const t of things) {
    const b = el('button', { type: 'button', onclick: () => { thing = t; press($('choix'), b); draw(); } }, el('img', { src: `img/${t[0]}.webp`, alt: '', loading: 'lazy', width: 320, height: 320 }), el('span', { textContent: t[1] }));
    $('choix').append(b);
  }
  press($('modes'), $('modes').firstChild);
  press($('choix'), $('choix').firstChild);
  near($('grand'), draw);
}

$('copie').onclick = async () => {
  try { await navigator.clipboard.writeText($('cmd').textContent); $('copie').textContent = 'Copié'; }
  catch { getSelection().selectAllChildren($('cmd')); $('copie').textContent = 'Sélectionné'; }
  setTimeout(() => $('copie').textContent = 'Copier', 1800);
};
