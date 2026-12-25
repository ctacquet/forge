// The guided build: the water pump of recipes/water_pump.py, as a pure function of a time in seconds, so that it can be played, scrolled or scrubbed.
import { Stage, THREE, model, maps, json, patch, solid, clamp, ease, HOT } from './viewer.js';

const { Vector3, Group, Mesh } = THREE;
export const LENGTHS = [3.4, 3.4, 3.4, 3, 5, 3.2, 3, 3.6, 2.8, 3];
export const STARTS = LENGTHS.reduce((a, n) => [...a, a.at(-1) + n], [0]);
export const TOTAL = STARTS.at(-1);
const back = x => { x = clamp(x) - 1; return 1 + 2.2 * x * x * x + 1.2 * x * x; };      // goes a little too far, then settles
const fall = x => clamp(x) ** 2;
const mix = (a, b, k) => a + (b - a) * k;
const PIN = new Vector3(0, 1.175, -.062);              // the recipe's x, y, z are z, x, y here

// what the camera looks at in each step: turn, height, size of the view, target
const SHOTS = [
  [.75, .5, .42, [0, .12, 0]], [1.15, .26, .68, [0, .58, .05]], [1.2, .3, .36, [0, .84, .1]], [.62, -.06, .34, [0, .84, .16]], [1.05, .3, .72, [0, .62, -.06]],
  [1.5, .1, .5, [0, .98, -.12]], [1.0, .22, .74, [0, .62, -.06]], [.72, .2, .62, [0, .7, -.02]], [.5, .3, .78, [0, .62, -.08]], [.9, .2, .76, [0, .62, -.07]]
];

export async function pump(box) {
  const [whole, parts, t, tool, block, foot, column, spout, ...blends] = await Promise.all([model('water_pump'), json('water_pump_parts'), maps('water_pump'),
    ...['p_bore', 'p_slab', 'p_foot', 'p_column', 'p_spout', 'p_blend0', 'p_blend1', 'p_blend2', 'p_blend3', 'p_blend4'].map(n => model(n))]);
  const stage = new Stage(box, { free: true, dark: true }), s = stage.s;
  stage.light(new Vector3(0, .6, 0), 1.5, 0);
  stage.cam.near = .05; stage.cam.far = 30;

  const shared = { uPaint: { value: -9 }, uBake: { value: -9 }, uSeam: { value: 0 } };
  const material = (clay, flat, textured = true) => patch(new THREE.MeshStandardMaterial({ ...(textured ? { map: t.color, normalMap: t.normal, aoMap: t.orm, roughnessMap: t.orm, metalnessMap: t.orm, metalness: 1 } : {}), roughness: textured ? 1 : .62, side: THREE.DoubleSide }),
    'pump' + textured, { ...shared, uClay: { value: new THREE.Color(clay) }, uFlat: { value: new THREE.Color(flat) } }, {
      head: 'uniform float uPaint,uBake,uSeam;uniform vec3 uClay,uFlat;',
      color: `float edge=(bump(vW*26.)-.5)*.07+(bump(vW*90.)-.5)*.02;float dP=vW.y+edge-uPaint,dB=vW.y+edge-uBake;
${textured ? '' : 'dB=1.;'}
diffuseColor.rgb=dB<0.?diffuseColor.rgb:dP<0.?uFlat:uClay;
glow+=${HOT}*(smoothstep(.03,0.,abs(dP))*step(-.5,uPaint)+smoothstep(.035,0.,abs(dB))*step(-.5,uBake));
glow+=${HOT}*uSeam*(smoothstep(.055,0.,length(vW-vec3(0.,.9,.075))-.045)+smoothstep(.05,0.,abs(length(vW.xz)-.06)+abs(vW.y-.165)));`,
      rough: textured ? 'if(dB>=0.){roughnessFactor=dP<0.?.45:.7;metalnessFactor=0.;}' : '',
      normal: textured ? 'if(dB>=0.)normal=bare;' : ''
    });
  const CLAY = '#c9c6b4', RED = '#6d2119', looks = { slab: ['#a9aa9c', '#8b877b'], pebbles: ['#8f9082', '#5c574e'], nuts: ['#e0b64a', '#3d3d38'], rod: ['#e8e4d0', '#87877f'], pin: ['#e0b64a', '#3d3d38'], grip: ['#c98d4e', '#5a3a20'], cap: ['#d9d5bf', RED], fork: ['#d9d5bf', RED], lever: ['#e6e2cc', RED], body: [CLAY, RED] };
  const made = {}, pieces = {};
  for (const [name, start, count] of parts) {
    const g = new THREE.BufferGeometry();
    for (const a of ['position', 'normal', 'uv']) g.setAttribute(a, whole.g.attributes[a]);
    g.setIndex(new THREE.BufferAttribute(whole.g.index.array.slice(start, start + count), 1));
    const mid = new Vector3(), p = whole.g.attributes.position, at = new Vector3();
    for (let i = 0; i < count; i++) mid.addScaledVector(at.fromBufferAttribute(p, g.index.array[i]), 1 / count);
    g.boundingSphere = new THREE.Sphere(new Vector3(0, .6, 0), 4);
    const m = new Mesh(g, made[name] ??= material(...looks[name])), hold = new Group();
    m.position.copy(mid).negate();
    hold.add(m);
    hold.userData.home = mid;
    (pieces[name] ??= []).push(hold);
    s.add(hold);
  }
  pieces.pebbles.sort((a, b) => a.userData.home.x - b.userData.home.x);
  pieces.fork.sort((a, b) => a.userData.home.x - b.userData.home.x);
  const raw = (m, colour) => { const o = new Mesh(m.g, material(colour, colour, false)); s.add(o); return o; };
  const blockM = raw(block, looks.slab[0]), footM = raw(foot, '#f0b323'), columnM = raw(column, CLAY), spoutM = raw(spout, '#ff8a3c'), blend = blends.map(b => raw(b, CLAY));
  const toolM = new Mesh(tool.g, new THREE.MeshStandardMaterial({ color: 0xff5a1f, emissive: 0xff3a08, emissiveIntensity: .9, roughness: .4 }));
  s.add(toolM);

  // the lever turns on its pin, the grip with it; the rod follows
  const arm = new Group();
  arm.position.copy(PIN);
  s.add(arm);
  for (const n of ['lever', 'grip']) for (const p of pieces[n]) { arm.add(p); p.userData.home.sub(PIN); }
  const arc = new THREE.Line(new THREE.BufferGeometry().setFromPoints(Array.from({ length: 41 }, (_, i) => {
    const a = i / 40 * 35 * Math.PI / 180, v = new Vector3(0, .815, -.436).sub(PIN);
    return v.applyAxisAngle(new Vector3(1, 0, 0), a).add(PIN);
  })), new THREE.LineBasicMaterial({ color: 0xffc83a, transparent: true }));
  s.add(arc);

  const hulls = new Group(), boxes = whole.col.attributes.position, each = 36;
  for (let i = 0; i < boxes.count; i += each) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(boxes.array.slice(i * 3, (i + each) * 3), 3));
    hulls.add(solid(g));
  }
  s.add(hulls);

  // sparks: each burst is thrown at its own moment, and falls under gravity
  const bursts = [[1.0, 0, .12, 0, 26], [STARTS[1] + 2.0, 0, .16, 0, 50], [STARTS[1] + 2.4, 0, .9, .08, 60], [STARTS[3] + 1.25, 0, .81, .25, 70], [STARTS[4] + 1.6, 0, 1.05, 0, 60],
    ...[0, 1, 2, 3].map(i => [STARTS[4] + .55 + i * .18, i % 2 ? .105 : -.105, .165, i < 2 ? .105 : -.105, 16]), [STARTS[4] + 3.1, 0, 1.175, -.062, 34], [STARTS[4] + 4.1, 0, 1.19, -.05, 60]];
  const seeds = bursts.flatMap(([at, x, y, z, n], b) => Array.from({ length: n }, (_, i) => {
    const r = k => { const v = Math.sin((b * 91.7 + i * 12.9 + k * 78.2)) * 43758.5; return v - Math.floor(v); };
    const a = r(1) * 6.283, up = .5 + r(2) * 1.4, out = .25 + r(3) * .9;
    return { at, p: [x, y, z], v: [Math.cos(a) * out, up, Math.sin(a) * out], life: .25 + r(4) * .35 };
  }));
  const dots = new THREE.BufferGeometry(), where = new Float32Array(seeds.length * 6), light = new Float32Array(seeds.length * 6);
  dots.setAttribute('position', new THREE.BufferAttribute(where, 3));
  dots.setAttribute('color', new THREE.BufferAttribute(light, 3));
  const sparks = new THREE.LineSegments(dots, new THREE.LineBasicMaterial({ vertexColors: true, toneMapped: false }));
  sparks.frustumCulled = false;
  s.add(sparks);
  s.traverse(m => { if (m.isMesh && m !== stage.floor && !m.material.transparent) m.castShadow = m.receiveShadow = true; });

  const put = (o, x = 0, y = 0, z = 0) => o.position.copy(o.userData.home).add(new Vector3(x, y, z));
  const show = (o, on) => { o.visible = on; };
  let drag = 0, lift = 0, spin = 0;
  const v = stage.view;
  v.addEventListener('pointerdown', e => {
    v.setPointerCapture(e.pointerId);
    const x = e.clientX, y = e.clientY, a = drag, b = lift;
    v.onpointermove = m => { drag = a - (m.clientX - x) * .008; lift = clamp(b + (m.clientY - y) * .004, -.3, .8); stage.dirty = true; };
    v.onpointerup = v.onpointercancel = () => v.onpointermove = null;
  });

  function set(time, extra = 0) {
    const at = i => time - STARTS[i], k = (i, from, long) => clamp((at(i) - from) / long);
    spin = extra;
    // 0: slab and pebbles
    const slab = pieces.slab[0];
    put(slab);
    show(slab, at(1) >= 1.95);
    show(blockM, time > .2 && at(1) < 1.95);
    blockM.position.y = (1 - fall(k(0, .35, .65))) * .7;
    blockM.rotation.y = (1 - ease(k(0, .3, .8))) * .5;
    pieces.pebbles.forEach((p, i) => { const f = fall(k(0, 1.3 + i * .05, .35)); put(p, 0, (1 - f) * .6); show(p, f > 0); });
    // 1: three shapes
    const apart = at(1) >= 0 && at(2) < .7;
    for (const o of [footM, columnM, spoutM]) show(o, apart);
    const grow = back(k(1, .1, .9));
    columnM.scale.set(grow, Math.max(.001, ease(k(1, 0, .9))), grow);
    columnM.position.y = .13 * (1 - columnM.scale.y);
    footM.position.set(mix(.5, 0, ease(k(1, 1.1, .9))), 0, 0);
    show(footM, apart && at(1) > 1.05);
    spoutM.position.set(0, 0, mix(.45, 0, ease(k(1, 1.5, .9))));
    show(spoutM, apart && at(1) > 1.45);
    // 2: one casting
    const r = clamp((at(2) - .7) / 1.9), n = Math.min(4, Math.floor(r * 5));
    const cast = at(2) >= .7 && at(3) < 2.05;
    blend.forEach((o, i) => show(o, cast && i === n));
    shared.uSeam.value = at(2) > .2 && at(2) < 3.4 ? Math.sin(clamp((at(2) - .2) / 3.1) * Math.PI) * .75 : 0;
    // 3: the bore
    const drill = at(3);
    show(toolM, drill > .1 && drill < 2.9);
    const deep = ease((drill - .3) / 1.1), out = ease((drill - 1.95) / .8), slide = (1 - deep + out) * .42;
    toolM.position.set(0, -slide * .85, slide * .53);
    show(pieces.body[0], drill >= 2.05);
    put(pieces.body[0]);
    // 4: the parts
    pieces.nuts.forEach((p, i) => { const f = ease(k(4, .1 + i * .18, .5)); put(p, 0, (1 - f) * .35); p.rotation.y = (1 - f) * 14; show(p, f > 0); });
    const one = (name, from, x, y, z, how = ease) => pieces[name].forEach((p, i) => { const f = how(k(4, from, .75)); put(p, (name === 'fork' && !i ? -x : x) * (1 - f), y * (1 - f), z * (1 - f)); show(p, k(4, from, .75) > 0); });
    one('cap', .95, 0, .5, 0, fall);
    pieces.cap[0].rotation.y = (1 - ease(k(4, .95, .9))) * 4;
    one('rod', 1.6, 0, .4, 0);
    one('fork', 2.0, .4, 0, 0);
    one('pin', 2.6, .35, 0, 0);
    one('lever', 3.4, 0, .3, -.5);
    one('grip', 4.0, 0, -.3, -.15);
    // 5: the lever has room
    const turn = at(5) > .4 && at(5) < 2.9 ? Math.sin(clamp((at(5) - .4) / 2.5) * Math.PI) : 0, a = turn * 35 * Math.PI / 180;
    arm.rotation.x = a;
    const pull = -Math.sin(a) * .062 * .55;
    if (at(5) > 0) pieces.rod[0].position.y += pull;
    show(arc, at(5) > .4 && at(5) < 3.1);
    arc.geometry.setDrawRange(0, Math.round(41 * clamp((at(5) - .4) / 1.25)));
    // 6, 7: paint, then the baked textures
    shared.uPaint.value = at(6) < 0 ? -9 : mix(-.1, 1.4, ease(k(6, .15, 2.4)));
    shared.uBake.value = at(7) < 0 ? -9 : mix(-.1, 1.4, ease(k(7, .15, 2.8)));
    // 8: collision
    show(hulls, at(8) > 0 && at(9) < .8);
    hulls.children.forEach((h, i) => { const f = back(k(8, .1 + i * .35, .45)) * (1 - ease(at(9) / .8)); h.visible = f > .001; h.scale.setScalar(Math.max(.001, f)); h.position.y = (1 - h.scale.y) * .5; });

    seeds.forEach((d, i) => {
      const age = time - d.at, on = age > 0 && age < d.life, f = on ? 1 - age / d.life : 0;
      for (const [j, a] of [[0, age], [3, Math.max(0, age - .018)]]) {
        const o = i * 6 + j;
        if (!on) { where[o] = where[o + 1] = where[o + 2] = 0; continue; }
        where[o] = d.p[0] + d.v[0] * a; where[o + 1] = Math.max(.003, d.p[1] + d.v[1] * a - 4.9 * a * a); where[o + 2] = d.p[2] + d.v[2] * a;
        light[o] = 1; light[o + 1] = .25 + f * .65; light[o + 2] = f * f * .5;
      }
    });
    dots.attributes.position.needsUpdate = dots.attributes.color.needsUpdate = true;
    aim(time);
    stage.dirty = true;
  }
  function aim(time) {
    let i = Math.max(0, STARTS.findLastIndex(x => time >= x));
    i = Math.min(i, SHOTS.length - 1);
    const from = SHOTS[Math.max(0, i - 1)], to = SHOTS[i], k = ease((time - STARTS[i]) / 1.3), g = n => mix(from[n], to[n], k);
    const turn = g(0) + drag + spin + (time - STARTS[i]) * .03, high = clamp(g(1) + lift, -.12, 1.4), m = new Vector3(...from[3]).lerp(new Vector3(...to[3]), k);
    const t = Math.tan(stage.cam.fov * Math.PI / 360), far = g(2) / t * Math.max(1, .86 / stage.cam.aspect) * 1.06;
    stage.cam.position.set(Math.sin(turn) * Math.cos(high), Math.sin(high), Math.cos(turn) * Math.cos(high)).multiplyScalar(far).add(m);
    stage.cam.position.y = Math.max(.03, stage.cam.position.y);
    stage.cam.lookAt(m);
  }
  return { stage, set };
}
