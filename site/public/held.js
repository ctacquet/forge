// The page of what a player holds: three objects to turn round, and their movements in the hands.
import { dressed, json, rigged, still, THREE } from './viewer.js';
import { $, el, films, icon, lang, near, shower, T, tabs } from './common.js';

/* ---- the objects ---- */
{
  const box = $('item'), show = shower(box, { from: [1, .3, .35], turn: true, tight: 1.05 }), act = $('item-act');
  const all = [
    { key: 'service_pistol', name: ['Service pistol', 'Pistolet de service'], text: ['Worn blued steel and walnut grips.', 'Acier bronzé usé et plaquettes en noyer.'], colour: '#ffb8d2', clips: ['fire', 'reload'], say: [['Fire, then reload', 'Tirer, puis recharger']] },
    { key: 'hatchet', name: ['Hatchet', 'Hachette'], text: ['A forged head, an ash handle bound in leather.', 'Une tête forgée, un manche en frêne gainé de cuir.'], colour: '#ff9466' },
    { key: 'canteen', name: ['Flask', 'Gourde'], text: ['Dented steel in a leather sleeve, a cap on a hinge.', 'De l\'acier cabossé dans un étui de cuir, un bouchon à charnière.'], colour: '#bcaaff', clips: ['open', 'close'], say: [['Open it', "L'ouvrir"], ['Close it', 'La fermer']] }
  ];
  const facts = json('faits').catch(() => ({}));
  let now = 0;
  const label = m => { act.hidden = !m.clips; if (m.clips) act.innerHTML = icon('lever') + `<span>${T(m.say[(m.next || 0) % m.say.length])}</span>`; };
  const pick = async i => {
    now = i;
    const m = all[i];
    $('item-name').textContent = T(m.name);
    $('item-text').textContent = T(m.text);
    $('rack').style.setProperty('--field', m.colour);
    box.dataset.label = `${T(m.name)}, 3D`;
    label(m);
    facts.then(f => { if (now === i && f[m.key]) $('item-figures').replaceChildren(...[[f[m.key].tris.toLocaleString(lang), ['triangles', 'triangles']], [f[m.key].size, ['cm (L × W × H)', 'cm (L × l × h)']]].map(([v, k]) => el('div', {}, el('dt', { textContent: T(k) }), el('dd', { textContent: v })))); });
    const stage = await show(async () => m.clips ? (m.rig ??= await rigged(m.key)).o : dressed(m.key));
    if (!stage || now !== i) return;
    stage.name();
    stage.tick = (t, dt) => { if (!m.on || m.on.paused) return false; m.rig.mixer.update(dt); return true; };
  };
  act.onclick = () => {
    const m = all[now];
    if (!m.rig) return;
    const to = m.rig.mixer.clipAction(m.rig.clips[m.clips[(m.next || 0) % m.clips.length]]);
    m.next = (m.next || 0) + 1;
    m.on?.stop();
    m.on = to.reset().setLoop(THREE.LoopOnce);
    to.clampWhenFinished = true;
    to.play();
    if (still) { m.rig.mixer.update(9); show.stage.dirty = true; }
    label(m);
  };
  tabs($('items'), all.map(m => m.name), pick);
  near(box, () => pick(now));
}

films($('film'), $('acts'), [['pistol', ['Pistol', 'Pistolet']], ['hatchet', ['Hatchet', 'Hachette']], ['canteen', ['Flask', 'Gourde']]], k => 'held-' + k);
