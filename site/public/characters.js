// The page of the characters: two machines and the boar with their movements, and the words that ask for another animal.
import { at, rigged, Stage, still, THREE } from './viewer.js';
import { $, el, load, near, note, press, safe, sorry, T, tabs, wiper } from './common.js';

/** A model with bones in its box: enter() brings it there, play(i) starts a movement; those of `once` stop at their end, then the first one comes back, unless it fell.
 *  follow: the bone the view goes with when the body falls forward. */
function actor(box, { name, moves, once, frame, options, light, follow, back }) {
  let rig, playing, which = 1, hips, rest;
  const at = new THREE.Vector3(), keep = () => {
    rig.o.position.z = 0;
    rig.o.updateMatrixWorld(true);
    if (playing.getClip().name === 'death_run') rig.o.position.z = rest - hips.getWorldPosition(at).z;      // or it would leave the frame
  };
  const play = i => {
    which = i;
    if (!rig) return;
    const clip = moves[i][0], to = rig.mixer.clipAction(rig.clips[clip]);
    to.reset().setLoop(once.includes(clip) ? THREE.LoopOnce : THREE.LoopRepeat, Infinity);
    to.clampWhenFinished = true;
    to.play();
    if (playing && playing !== to) playing.crossFadeTo(to, .2);
    playing = to;
    if (still) { rig.mixer.update(once.includes(clip) ? 9 : .3); keep(); }
    box.stage.dirty = true;
  };
  const got = load(box, async () => {
    const made = await rigged(name);
    box.stage ??= new Stage(box, options);
    hips = made.bones.find(b => b.name === follow);
    rest = hips.getWorldPosition(at).z;
    made.mixer.addEventListener('finished', e => { if (!e.action.getClip().name.startsWith('death')) back(); });
    return made;
  });
  const enter = async wanted => {
    rig = await got;
    if (!rig || !wanted()) return;
    light?.(box.stage);
    box.stage.show(rig.o, new THREE.Box3(new THREE.Vector3(...frame[0]), new THREE.Vector3(...frame[1])), false);
    box.stage.tick = (now, dt) => { if (still || playing.paused) return false; rig.mixer.update(dt); keep(); return true; };
    play(which);
  };
  return { play, enter };
}

/* ---- the two machines ---- */
{
  const box = $('machine'), LOOPS = ['idle', 'walk', 'run', 'walk_left'];
  const names = { idle: ['Stand', 'Debout'], walk: ['Walk', 'Marche'], run: ['Run', 'Course'], walk_left: ['Sidestep', 'De côté'], attack: ['Strike', 'Frapper'], greet: ['Greet', 'Saluer'], sample: ['Take a sample', 'Prélever'], death: ['Fall', 'Chute'], death_run: ['Fall at a run', 'Chute en course'] };
  const all = [
    { key: 'robot', name: ['Mine robot', 'Robot de mine'], text: ['Two legs, two arms, grippers and pistons.', 'Deux jambes, deux bras, des pinces et des vérins.'], own: 'greet', colour: '#bcaaff', frame: [[-.62, 0, -.62], [.62, 2.05, .62]] },
    { key: 'crawler', name: ['Survey machine', 'Machine de relevé'], text: ['Six legs that end in points, one arm, a turning eye.', 'Six pattes en pointe, un bras, un œil qui tourne.'], own: 'sample', colour: '#d8ff4a', frame: [[-.75, 0, -.75], [.75, .95, .75]] }
  ];
  let now;
  const pick = i => {
    const m = all[i], clips = ['idle', 'walk', 'run', 'walk_left', 'attack', m.own, 'death', 'death_run'];
    now = m;
    $('machine-name').textContent = T(m.name);
    $('machine-text').textContent = T(m.text);
    $('hangar').style.setProperty('--field', m.colour);
    box.dataset.label = `${T(m.name)}, 3D`;
    box.stage?.name();
    $('gestures').replaceChildren();
    m.buttons = tabs($('gestures'), clips.map(k => names[k]), k => m.actor.play(k), 1);
    m.actor ??= actor(box, { name: m.key, moves: clips.map(k => [k]), once: clips.filter(k => !LOOPS.includes(k)), frame: m.frame, follow: 'body', options: { from: [.62, .16, 1] }, back: () => m.buttons[0].click() });
    m.actor.play(1);
    m.actor.enter(() => now === m);
  };
  near(box, () => { tabs($('who'), all.map(m => m.name), pick); pick(0); });
}

/* ---- the boar: its sheet, its movements ---- */
{
  wiper($('sheetcmp'));
  const moves = [['idle', ['Stand', 'Debout']], ['walk', ['Walk', 'Marche']], ['run', ['Run', 'Course']], ['attack', ['Attack', 'Attaque']], ['death', ['Fall', 'Chute']], ['death_run', ['Fall at a run', 'Chute en course']]];
  let boar, which = 1;
  const buttons = tabs($('gaits'), moves.map(x => x[1]), i => { which = i; boar?.play(i); }, 1);
  near($('boar'), () => {
    boar = actor($('boar'), { name: 'boar', moves, once: ['attack', 'death', 'death_run'], frame: [[-.4, 0, -.85], [.4, 1, .85]], follow: 'hips', options: { from: [1, .22, .6], tight: .8 },
      light: stage => { stage.s.environmentIntensity = .42; stage.sun.intensity = 1.5; }, back: () => buttons[0].click() });      // a dark coat: less light, or it turns grey
    boar.play(which);
    boar.enter(() => true);
  });
}

/* ---- the words that ask for another animal ---- */
{
  const beast = $('beast'), sheets = [['The body', 'Le corps'], ['The head', 'La tête']];
  let asked = 0, texts = [];
  const write = () => {
    const what = beast.value.trim() || 'your animal';
    $('ask').innerHTML = safe(texts[asked] || '').replace(/\[[^\]]*\]/, () => `<span class="j">${safe(what)}</span>`).replace(/\[[^\]]*\]/g, m => `<span class="f">${m}</span>`);
  };
  beast.value = 'adult male European wild boar (Sus scrofa)';
  beast.oninput = write;
  sheets.forEach((words, i) => { const b = el('button', { type: 'button', onclick: () => { asked = i; press($('which'), b); write(); } }); $('which').append(b); b.textContent = T(words); });
  press($('which'), $('which').children[0]);
  near($('ask'), async () => {                                  // the same words as in the guide
    try { texts = (await (await fetch(at('animals.md'))).text()).match(/^> .+$/gm).map(x => x.slice(2)); write(); }
    catch { note($('ask'), sorry); }
  });
}
