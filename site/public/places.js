// The page of the places: the cabin built from a plan, the plants in the wind, the pictures of a scene.
import { at, dressed, still, wind } from './viewer.js';
import { $, el, ink, near, press, shower, T, tabs } from './common.js';
import { raised } from './cabin.js';

/* ---- the plan of the cabin, to click on ---- */
{
  const box = $('house'), desk = $('plan'), show = shower(box, { from: [1, .55, .75], turn: true, tight: .88 });
  const plans = [
    [['One room', 'Une pièce'], ['+-+', 'W.|', '+D+']],
    [['With a terrace', 'Avec terrasse'], ['+-+W+', '|. .|', '+-+D+', ' , , ', '     ']],
    [['An L', 'Un L'], ['+-+W+', '|. .W', '+D+ +', '  |.|', '  +-+']]
  ];
  const NAMES = { '-': ['wall', 'mur'], '|': ['wall', 'mur'], W: ['window', 'fenêtre'], D: ['door', 'porte'], ' ': ['nothing', 'rien'], '.': ['room', 'pièce'], ',': ['open floor', 'plancher découvert'] };
  const ROWS = 7, COLS = 7;                                     // three squares by three
  let cells;
  const cell = (i, j) => cells[i]?.[j] ?? ' ';
  const squares = (i, j) => [-1, 1].flatMap(p => [-1, 1].map(q => cell(i + p, j + q)));
  const sides = (i, j) => j % 2 ? [cell(i - 1, j), cell(i + 1, j)] : [cell(i, j - 1), cell(i, j + 1)];
  /** Walls close every room, posts stand where walls meet. */
  const tidy = () => {
    for (let i = 0; i < ROWS; i++) for (let j = 0; j < COLS; j++) if (i % 2 !== j % 2 && sides(i, j).every(c => c !== '.') ) cells[i][j] = ' ';
    for (let i = 0; i < ROWS; i += 2) for (let j = 0; j < COLS; j += 2)
      cells[i][j] = squares(i, j).includes('.') && (new Set(squares(i, j)).size > 1 || [cell(i - 1, j), cell(i + 1, j), cell(i, j - 1), cell(i, j + 1)].some(c => c !== ' ')) ? '+' : ' ';
  };
  const lines = () => {                                         // without the empty rows and columns round it
    let rows = [...Array(ROWS).keys()].filter(i => cells[i].some(c => c !== ' ')), cols = [...Array(COLS).keys()].filter(j => cells.some(r => r[j] !== ' '));
    if (!rows.length) return [];
    const even = (a, b) => [a - a % 2, b + b % 2], [t, d] = even(rows[0], rows.at(-1)), [l, r] = even(cols[0], cols.at(-1));
    return cells.slice(t, d + 1).map(row => row.slice(l, r + 1).join(''));
  };
  const build = () => {
    $('plan-code').innerHTML = ink('s.build("cabin", [\n' + lines().map(l => `    "${l}"`).join(',\n') + '])');
    return show(() => raised(lines()), null, false);
  };
  const buttons = {};
  const label = (i, j) => {
    const b = buttons[[i, j]], c = cells[i][j], room = i % 2 && j % 2, near_ = !room && sides(i, j).includes('.');
    b.dataset.is = c === '|' ? '-' : c;
    b.disabled = !room && !near_;
    b.setAttribute('aria-label', `${T(room ? ['Square', 'Case'] : ['Side', 'Côté'])} ${(i + 1) / 2 | 0}, ${(j + 1) / 2 | 0} : ${T(NAMES[c])}`);
  };
  const draw = () => {
    for (let i = 0; i < ROWS; i++) for (let j = 0; j < COLS; j++) if (i % 2 || j % 2) label(i, j); else buttons[[i, j]].dataset.is = cells[i][j];
  };
  const change = (i, j) => {
    if (i % 2 && j % 2) {
      const to = { ' ': '.', '.': ',', ',': ' ' }[cells[i][j]], only = cells.flat().filter(c => c === '.').length === 1;
      if (cells[i][j] === '.' && only) return;                  // one room at least
      cells[i][j] = to;
      for (const [p, q] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) {
        const [a, b] = [cell(i + p, j + q), cell(i + 2 * p, j + 2 * q)], roof = (to === '.') + (b === '.');
        if (roof === 2) cells[i + p][j + q] = ' ';              // two rooms side by side open on each other
        else if (roof === 1 && a === ' ') cells[i + p][j + q] = q ? '|' : '-';
      }
    } else {
      const wall = i % 2 ? '|' : '-';
      cells[i][j] = { [wall]: 'W', W: 'D', D: ' ', ' ': wall }[cells[i][j]];
    }
    press($('plans'), null);
    tidy(); draw(); build();
  };
  for (let i = 0; i < ROWS; i++) for (let j = 0; j < COLS; j++) {
    const post = !(i % 2 || j % 2), b = buttons[[i, j]] = post ? el('i') : el('button', { type: 'button', onclick: () => change(i, j) });
    b.className = post ? 'post' : i % 2 && j % 2 ? 'room' : i % 2 ? 'upright' : 'flat';
    desk.append(b);
  }
  const start = i => {
    const p = plans[i][1], top = p.length < 5 ? 2 : 0;
    cells = Array.from({ length: ROWS }, (_, a) => Array.from({ length: COLS }, (_, b) => p[a - top]?.[b - (p[0].length < 5 ? 2 : 0)] ?? ' '));
    tidy(); draw();
  };
  tabs($('plans'), plans.map(p => p[0]), i => { start(i); build(); }, 1);
  start(1);
  $('plan-code').innerHTML = ink('s.build("cabin", [\n' + lines().map(l => `    "${l}"`).join(',\n') + '])');
  near(box, build);
}

/* ---- plants ---- */
{
  const box = $('tree'), show = shower(box, { from: [1, .12, .8], tight: .86 }), slider = $('wind');
  const kinds = [['leafy_tree', ['Broadleaf', 'Feuillu'], 'f.plant(6.5, 3.1, "tree",\n        colour="4f6b2c", tip="93a24a", seed=4)'], ['leafy_tree_autumn', ['In autumn', 'En automne'], 'f.plant(6.5, 3.1, "tree",\n        colour="8a5a1e", tip="d0a03a", seed=4)'], ['fir', ['Fir', 'Sapin'], 'f.plant(8, 3.4, "fir",\n        colour="24402a", tip="55733f", seed=2)']];
  const blow = () => { wind.uWind.value = +slider.value; $('wind-out').textContent = slider.value; slider.style.setProperty('--at', slider.value / 1.5 + '%'); if (show.stage) show.stage.dirty = true; };
  const pick = async i => {
    $('tree-code').innerHTML = ink(kinds[i][2]);
    const stage = await show(() => dressed(kinds[i][0]));
    if (stage && !still) stage.tick = (now, dt) => { wind.uTime.value += dt; return wind.uWind.value > 0; };
  };
  slider.oninput = blow;
  blow();
  let which = 0;
  tabs($('seasons'), kinds.map(k => k[1]), i => { which = i; pick(i); });
  $('tree-code').innerHTML = ink(kinds[0][2]);
  near(box, () => pick(which));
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
    const pic = made[name] ??= el('img', { src: at(`img/${name}.webp`), width: 1920, height: 1080, className: name.endsWith('-tripo') ? 'twin' : 'plain' });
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
  shots.forEach(([, words], i) => { const b = el('button', { type: 'button', onclick: () => { on = i; draw(); } }); $('shots').append(b); b.textContent = T(words); });
  [['Forge alone', 'Forge seul'], ['Forge + Tripo', 'Forge + Tripo']].forEach((words, i) => { const b = el('button', { type: 'button', onclick: () => { tripo = !!i; draw(); } }); $('way').append(b); b.textContent = T(words); });
  draw();
}
