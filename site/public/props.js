// The page of the props: layers, ages, lantern, chest, markings, shapes.
import { at, clamp, dressed, ease, full, json, maps, model, patch, rigged, Stage, still, THREE } from './viewer.js';
import { $, el, icon, ink, lang, load, lump, near, press, safe, shower, T, visible, wiper } from './common.js';
import glyphs from './glyphs.js';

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
  draw();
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
    ['lantern', ['Lantern', 'Lanterne'], ['Dirty glass, a lit flame, a wire guard bent round it.', 'Du verre sale, une flamme allumée, une cage en fil de fer autour.']],
    ['basket', ['Basket', 'Panier'], ['A real weave: <code>f.basket</code> passes each strand in front, then behind.', "Un vrai tressage : <code>f.basket</code> passe chaque brin d'un côté puis de l'autre."]],
    ['covered_crate', ['Covered crate', 'Caisse bâchée'], ['<code>f.cover</code> lays the tarp and works out its folds.', 'La bâche est posée par <code>f.cover</code>, qui calcule ses plis.']]
  ];
  const fields = {'weapon_crate': '#bcaaff', 'water_pump': '#ffb8d2', 'water_pump_green': '#ff5a26', 'jerrycan': '#d8ff4a', 'barrel': '#bcaaff', 'barrel_old': '#ff9466', 'sandbag_wall': '#ff5a26', 'lantern': '#d8ff4a', 'basket': '#bcaaff', 'covered_crate': '#ffb8d2'};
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
    text.textContent = T(name);
  });
  things.forEach(([key, name], i) => {
    const text = el('span'), b = el('button', { type: 'button', style: `--c:${fields[key]}`, onclick: () => { thing = i; if (tour) mode = 0; draw(); } }, el('img', { src: at(`img/cut-${key}.webp`), alt: '', loading: 'lazy', width: 800, height: 640 }), text);
    $('picks').append(b);
    text.textContent = T(name);
  });
  $('tour').onclick = () => { touring(!tour); clock = LONG; };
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

/* ---- the lantern: lit or not, new or left outside ---- */
{
  const box = $('lamp'), show = shower(box, { from: [1, .35, 1.1], dark: true, tight: .95 }), wick = $('wick'), mossy = $('mossy');
  let lit = true, old = false, made, flame;
  const light = () => {
    wick.innerHTML = icon('sun') + `<span>${T(lit ? ['Blow it out', "L'éteindre"] : ['Light it', "L'allumer"])}</span>`;
    wick.disabled = old;                                       // that one has no flame left
    mossy.setAttribute('aria-pressed', old);
    if (!made || !show.stage) return;
    made.traverse(m => { if (m.material?.emissiveMap) m.material.emissiveIntensity = lit ? 2 : 0; });
    flame.intensity = lit && !old ? .5 : 0;
    show.stage.s.environmentIntensity = lit && !old ? .28 : .6;
    show.stage.sun.intensity = lit && !old ? 1.1 : 2.6;
    show.stage.dirty = true;
  };
  const draw = async () => {
    light();
    await show(async () => {
      made = await dressed(old ? 'lantern_mossy' : 'lantern');
      flame = new THREE.PointLight(0xffb060, 0, 3);
      flame.position.set(0, .125, 0);
      made.add(flame);
      return made;
    });
    light();
  };
  wick.onclick = () => { lit = !lit; light(); };
  mossy.onclick = () => { old = !old; draw(); };
  light();
  near(box, draw);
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
  words();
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

/* ---- toolbox ---- */
glyphs.forEach(([call, a, b, art]) => {
  const words = el('p'), card = el('button', { type: 'button', className: 'tool up', innerHTML: `<svg viewBox="0 0 170 116" aria-hidden="true">${art}</svg><code>${safe(call)}</code>` }, words);
  const again = () => { if (still) return; card.classList.remove('go'); void card.offsetWidth; card.classList.add('go'); };
  card.onclick = card.onpointerenter = again;
  near(card, () => setTimeout(again, 250), '0px 0px -12% 0px');
  $('tools').append(card);
  words.textContent = T([a, b]);
});

/* ---- pipeline: the five real textures of the pump ---- */
$('maps').innerHTML = [['color', 'Colour', 'Couleur'], ['normal', 'Relief', 'Relief'], ['rough', 'Roughness', 'Rugosité'], ['metal', 'Metal', 'Métal'], ['ao', 'Shaded recesses', 'Creux ombrés']]
  .map(([k, a, b], i) => `<figure style="--i:${i}"><img src="${at(`img/map-${k}.webp`)}" width="300" height="300" loading="lazy" alt=""><figcaption>${T([a, b])}</figcaption></figure>`).join('');

wiper($('faraway'));
