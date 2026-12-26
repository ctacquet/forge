// The page of the checks: the botched box, the photo as judge, the drawing.
import { at, clamp, ease, Stage, still, THREE } from './viewer.js';
import { $, icon, lang, load, lump, near, note, safe, sorry, T, visible } from './common.js';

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
  label();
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
  $('faults').innerHTML = faults.map(([i, a, b]) => `<li>${icon(i)}<div><b>${T(a)}</b><span>${T(b)}</span></div></li>`).join('');
}

/* ---- the drawing: its lines grow when it comes on screen ---- */
near($('sheet'), async () => {
  try {
    const r = await fetch(at('img/pump-plan.svg'));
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
  draw();
  visible(box, on => {
    if (!on || !auto) return;
    const from = performance.now(), run = now => { if (!auto) return; const k = (now - from - 500) / 2600; s.value = 100 * ease(k); draw(); if (k < 1) requestAnimationFrame(run); else auto = false; };
    requestAnimationFrame(run);
  }, .5);
}
