// The 3D views. One WebGL renderer serves every view of the page: it draws the ones on screen, each into its own flat canvas.
import * as THREE from 'three';
import { OrbitControls } from './lib/OrbitControls.js';
import { RoomEnvironment } from './lib/RoomEnvironment.js';

export { THREE };
export const still = document.documentElement.classList.contains('still');       // set in the page's head: the person's choice, or their system's
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const ease = x => { x = clamp(x); return x * x * (3 - 2 * x); };

/* ---- files ---- */
/** The address of a file of the site, with the stamp of this version (site/build.py): browsers keep files for hours. */
export const at = path => `/${path}?v=${document.documentElement.dataset.v}`;
const cache = new Map();
const once = (key, make) => {
  if (!cache.has(key)) cache.set(key, make().catch(e => { cache.delete(key); throw e; }));
  return cache.get(key);
};
export const json = name => once(name + '.json', async () => {
  const r = await fetch(at(`m/${name}.json`));
  if (!r.ok) throw new Error(name);
  return r.json();
});
export const model = name => once(name, async () => {
  const { data, wears = [['', Infinity]], shines = 0 } = await json(name);
  const b = Uint8Array.from(atob(data), c => c.charCodeAt(0)).buffer;
  const [n, count, size, hull] = new Uint32Array(b, 0, 4), [x, y, z, s] = new Float32Array(b, 16, 4);
  const g = new THREE.BufferGeometry(), q = new Uint16Array(b, 32, n * 8), p = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    p[i * 3] = x + q[i * 8] / 65535 * s; p[i * 3 + 1] = y + q[i * 8 + 1] / 65535 * s; p[i * 3 + 2] = z + q[i * 8 + 2] / 65535 * s;
  }
  g.setAttribute('position', new THREE.BufferAttribute(p, 3));
  g.setAttribute('uv', new THREE.InterleavedBufferAttribute(new THREE.InterleavedBuffer(q, 8), 2, 4, true));
  g.setAttribute('normal', new THREE.InterleavedBufferAttribute(new THREE.InterleavedBuffer(new Int8Array(b, 32, n * 16), 16), 3, 12, true));
  const from = 32 + n * 16, len = Math.ceil(count * size / 4) * 4;
  g.setIndex(new THREE.BufferAttribute(size === 2 ? new Uint16Array(b, from, count) : new Uint32Array(b, from, count), 1));
  g.computeBoundingBox();
  let col = null;
  if (hull) {
    col = new THREE.BufferGeometry();
    col.setAttribute('position', new THREE.BufferAttribute(new Float32Array(b, from + len, hull * 3), 3));
  }
  return { g, col, wears, shines };
});
const cards = name => once(name + ' cards', async () => {
  const t = await new THREE.TextureLoader().loadAsync(at(`m/${name}.webp`));
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
});
export const maps = (name, shines) => once(name + ' maps', async () => {
  const load = async (which, srgb) => {
    const t = await new THREE.TextureLoader().loadAsync(at(`m/${name}_${which}.webp`));
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 8;
    return t;
  };
  const [color, normal, orm, glow] = await Promise.all([load('color', true), load('normal'), load('orm'), shines ? load('glow', true) : null]);
  return { color, normal, orm, glow, shines };
});

/* ---- materials ---- */
// Adds GLSL to a standard material: `vW` is the place in the world, `glow` is added to the light that leaves the surface.
export function patch(m, key, uniforms, { head = '', color = '', rough = '', normal = '', end = '', bend = '' }) {
  m.userData.u = uniforms;
  m.customProgramCacheKey = () => key;
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, uniforms);
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>\nvarying vec3 vW;\n${bend && 'uniform float uWind,uTime;'}`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>\n${bend}`)
      .replace('#include <project_vertex>', '#include <project_vertex>\nvW=(modelMatrix*vec4(transformed,1.)).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 vW;
float hash3(vec3 p){p=fract(p*.3183+.1);p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
float bump(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);
return mix(mix(mix(hash3(i),hash3(i+vec3(1,0,0)),f.x),mix(hash3(i+vec3(0,1,0)),hash3(i+vec3(1,1,0)),f.x),f.y),mix(mix(hash3(i+vec3(0,0,1)),hash3(i+vec3(1,0,1)),f.x),mix(hash3(i+vec3(0,1,1)),hash3(i+vec3(1,1,1)),f.x),f.y),f.z);}
${head}`)
      .replace('#include <clipping_planes_fragment>', '#include <clipping_planes_fragment>\nvec3 glow=vec3(0.);')
      .replace('#include <map_fragment>', `#include <map_fragment>\n${color}`)
      .replace('#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>\n${rough}`)
      .replace('#include <normal_fragment_maps>', `vec3 bare=normal;\n${THREE.ShaderChunk.normal_fragment_maps}\n${normal}`)
      .replace('#include <opaque_fragment>', `${end}\noutgoingLight+=glow;\n#include <opaque_fragment>`);
  };
  return m;
}
export const HOT = 'vec3(6.,1.5,.18)';

// A material of which only the part under (side 1) or over (side -1) a moving line is drawn, with a hot rim.
function swept(m, key = '') {
  const u = { uFront: { value: 1e6 }, uSide: { value: 1 }, uSpan: { value: 1 } };
  return patch(m, 'swept' + key + m.type, { ...u, ...(m.userData.more || {}) }, {
    head: 'uniform float uFront,uSide,uSpan;' + (m.userData.head || ''),
    bend: m.userData.bend, color: (m.userData.color || '') + `
float dF=vW.y+(bump(vW/uSpan*22.)-.5)*uSpan*.07-uFront;if(dF*uSide>0.)discard;
glow+=${HOT}*smoothstep(uSpan*.035,0.,abs(dF));`
  });
}
const channel = (map, i) => {
  const m = new THREE.MeshBasicMaterial({ map, toneMapped: false });
  m.userData.color = `diffuseColor.rgb=vec3(pow(texture2D(map,vMapUv).${'rgb'[i]},2.2));`;
  return m;
};
export const grey = (color = 0xb9bcae) => new THREE.MeshStandardMaterial({ color, roughness: .75, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
export const edges = (g, color = 0x1b1e14, opacity = .5) => new THREE.LineSegments(new THREE.EdgesGeometry(g, 1), new THREE.LineBasicMaterial({ color, transparent: true, opacity }));
export function solid(col) {
  const o = new THREE.Group();
  o.add(new THREE.Mesh(col, new THREE.MeshBasicMaterial({ color: 0xff6a2b, transparent: true, opacity: .3, depthTest: false })), edges(col, 0xff7a35, 1));
  return o;
}
export const full = t => new THREE.MeshStandardMaterial({ map: t.color, normalMap: t.normal, aoMap: t.orm, roughnessMap: t.orm, metalnessMap: t.orm, roughness: 1, metalness: 1,
  ...(t.glow ? { emissiveMap: t.glow, emissive: new THREE.Color(1, 1, 1), emissiveIntensity: Math.min(t.shines, 2) } : {}) });
/** Clear where it is clean, stopping the light where its texture is rough: dirty. */
const pane = t => {
  const m = new THREE.MeshStandardMaterial({ map: t.color, normalMap: t.normal, roughnessMap: t.orm, roughness: .8, metalness: 0, transparent: true, depthWrite: false, side: THREE.DoubleSide });
  m.userData.color = 'diffuseColor.a=mix(.1,.7,smoothstep(.15,1.,texture2D(roughnessMap,vRoughnessMapUv).g));';
  return m;
};
/** The wind that moves the plants of the page: how strong (s&box: 40), and the time. */
export const wind = { uWind: { value: 0 }, uTime: { value: 0 } };
const sway = (m, leaf) => {                              // the trunk leans with the height, the leaves shiver on top of that
  m.userData.more = wind;
  m.userData.bend = `float lean=uWind*.00035*transformed.y*transformed.y*(.6+.4*sin(uTime*1.3)+.18*sin(uTime*3.1+transformed.y));transformed.xz+=vec2(.8,.6)*lean*.32;
${leaf ? 'vec3 pq=transformed*2.7;transformed+=vec3(sin(uTime*5.3+pq.x*3.+pq.y),.6*sin(uTime*6.1+pq.z*4.),sin(uTime*4.7+pq.y*3.))*uWind*.0008;' : ''}`;
  return m;
};

/** An object of the workshop, seen in one of its modes. */
export async function dressed(name, mode = 'full') {
  const { g, col, wears, shines } = await model(name), o = new THREE.Group();
  if (mode === 'wire') {
    o.add(new THREE.Mesh(g, swept(grey(0xe4e6da), 'g')), new THREE.LineSegments(new THREE.WireframeGeometry(g), new THREE.LineBasicMaterial({ color: 0x1b1e14, transparent: true, opacity: .45 })));
    return o;
  }
  const t = await maps(name, shines), plant = wears.some(w => w[0] === 'leaves');
  const flat = () => mode === 'color' ? new THREE.MeshBasicMaterial({ map: t.color, toneMapped: false })
    : mode === 'normal' ? new THREE.MeshStandardMaterial({ color: 0xb9bcae, roughness: .6, normalMap: t.normal })
    : mode === 'ao' ? channel(t.orm, 0) : mode === 'rough' ? channel(t.orm, 1) : mode === 'metal' ? channel(t.orm, 2) : full(t);
  let first = 0;
  for (const [wear, count] of wears) {
    const part = wears.length > 1 ? g.clone() : g;
    if (wears.length > 1) part.setDrawRange(first, count);
    first += count;
    let m;
    if (wear === 'leaves') m = sway(new THREE.MeshStandardMaterial({ map: await cards(name + '_leaves'), alphaTest: .4, roughness: .75, side: THREE.DoubleSide }), true);
    else if (wear === 'glass') { m = mode === 'full' || mode === 'collision' ? pane(t) : flat(); if (mode !== 'full') Object.assign(m, { transparent: true, opacity: .35 }); }
    else m = plant ? sway(flat()) : flat();
    const mesh = new THREE.Mesh(part, swept(m, mode + wear + plant));
    mesh.name = wear || 'main';
    o.add(mesh);
  }
  if (mode === 'collision' && col) o.add(solid(col));
  return o;
}

/** A model with bones: its object, its clips by name, and what plays them (three.js' own mixer). */
export async function rigged(name) {
  const { g, shines } = await model(name), [t, rig] = await Promise.all([maps(name, shines), json(name + '_rig')]);
  const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const pulled = (g, { who, much }) => {                                  // the geometry, with the bones that pull each point
    const shape = g.clone();
    shape.setAttribute('skinIndex', new THREE.BufferAttribute(bytes(who), 4));
    shape.setAttribute('skinWeight', new THREE.BufferAttribute(bytes(much), 4, true));
    return shape;
  };
  const bones = rig.bones.map(b => { const o = new THREE.Bone(); o.name = b.name; o.position.set(...b.at); return o; });
  const o = new THREE.Group(), skin = new THREE.SkinnedMesh(pulled(g, rig), full(t));
  rig.bones.forEach((b, i) => (b.up < 0 ? skin : bones[b.up]).add(bones[i]));
  o.add(skin);
  skin.updateMatrixWorld(true);
  skin.bind(new THREE.Skeleton(bones));
  skin.frustumCulled = false;
  if (rig.hair) {                                                         // cut-out strips, both faces already in the mesh
    const hair = new THREE.SkinnedMesh(pulled((await model(name + '_hair')).g, rig.hair), new THREE.MeshStandardMaterial({ map: await cards(name + '_hair'), alphaTest: .4, roughness: .75 }));
    hair.bind(skin.skeleton, skin.bindMatrix);
    hair.frustumCulled = false;
    o.add(hair);
  }
  const solids = Object.entries(rig.solids).map(([bone, points]) => {      // written where the model rests: brought into the bone, which then carries it
    const col = new THREE.BufferGeometry(), b = bones.find(x => x.name === bone);
    col.setAttribute('position', new THREE.BufferAttribute(new Float32Array(points), 3));
    const at = b.getWorldPosition(new THREE.Vector3());
    col.translate(-at.x, -at.y, -at.z);
    const s = solid(col);
    s.visible = false;
    b.add(s);
    return s;
  });
  const clips = Object.fromEntries(Object.entries(rig.clips).map(([n, c]) => [n, new THREE.AnimationClip(n, -1, Object.entries(c.bones).flatMap(([b, k]) => [
    k.position && new THREE.VectorKeyframeTrack(b + '.position', c.times, k.position), k.orientation && new THREE.QuaternionKeyframeTrack(b + '.quaternion', c.times, k.orientation)].filter(Boolean)))]));
  return { o, skin, bones, solids, clips, mixer: new THREE.AnimationMixer(skin) };
}

/* ---- the shared renderer ---- */
let R, env, quality = 'auto', slow = 16, sharp = 1, last = 0, judge = 0, raised = 0;
const stages = new Set();
/** auto: fewer pixels when the images come too slowly; high: all of them; light: few from the start. */
export function setQuality(to) {
  quality = to;
  sharp = to === 'light' ? .5 : 1; slow = 16; raised = 0; judge = performance.now() + 4000;
  for (const s of stages) s.size();
}
function renderer() {
  if (R) return R;
  R = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  R.setPixelRatio(1);
  R.toneMapping = THREE.ACESFilmicToneMapping;
  R.toneMappingExposure = 1.15;
  R.shadowMap.enabled = true;
  R.setScissorTest(true);
  env = new THREE.PMREMGenerator(R).fromScene(new RoomEnvironment(), .04).texture;
  judge = performance.now() + 6000;
  requestAnimationFrame(loop);
  return R;
}
function loop(now) {
  requestAnimationFrame(loop);
  const gap = now - last;
  last = now;
  let drew = false;
  for (const s of stages) if (s.seen) drew = s.frame(now, Math.min(gap, 60) / 1000) || drew;
  if (!drew || gap > 120) return;                     // a long gap is a file being read, not a weak graphics card
  slow += (gap - slow) * .02;
  if (now < judge || quality !== 'auto') return;
  // too slow for a while: fewer pixels rather than fewer images; quick again: the pixels come back, twice at most
  const to = slow > 36 && sharp > .55 ? sharp * .8 : slow < 19 && sharp < 1 && raised < 2 ? 1 : 0;
  if (!to) return;
  if (to > sharp) raised++;
  sharp = to; slow = 22; judge = now + 4000;
  for (const s of stages) s.size();
}

export class Stage {
  /** tick( now, dt ): moves things before an image, says whether anything moved. free: the view is steered by the tick, not by a finger. */
  constructor(box, { turn = false, from = [1, .55, 1.1], free = false, dark = false, tight = 1 } = {}) {
    renderer();
    Object.assign(this, { box, tight, free });
    const v = this.view = document.createElement('canvas');
    this.ctx = v.getContext('2d');
    box.append(v);
    v.setAttribute('role', 'img');
    this.name();
    const s = this.s = new THREE.Scene();
    s.environment = env;
    s.environmentIntensity = dark ? .55 : .75;
    this.sun = new THREE.DirectionalLight(0xfff2dc, dark ? 3 : 2.4);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(1024, 1024);
    this.sun.shadow.radius = 6;
    this.sun.shadow.normalBias = .004;
    this.floor = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShadowMaterial({ opacity: dark ? .55 : .3 }));
    this.floor.rotation.x = -Math.PI / 2;
    this.floor.receiveShadow = true;
    s.add(this.sun, this.sun.target, this.floor);
    this.cam = new THREE.PerspectiveCamera(28, 1, .01, 100);
    this.from = new THREE.Vector3(...from).normalize();
    if (!free) {
      const c = this.c = new OrbitControls(this.cam, v);
      c.enableZoom = c.enablePan = false;
      c.enableDamping = !still;
      c.maxPolarAngle = 1.55;
      c.autoRotate = turn && !still;
      c.autoRotateSpeed = 1.4;
      c.addEventListener('change', () => this.dirty = true);
      c.addEventListener('start', () => { c.autoRotate = false; this.touched = true; });
    }
    v.style.touchAction = 'pan-y';                     // the page still scrolls under a finger
    new ResizeObserver(() => this.size()).observe(box);
    new IntersectionObserver(e => { this.seen = e.at(-1).isIntersecting; this.dirty = true; }).observe(box);
    stages.add(this);
  }
  name() { this.view.setAttribute('aria-label', this.box.dataset.label || '3D'); }
  size() {
    const w = this.box.clientWidth, h = this.box.clientHeight, k = Math.min(devicePixelRatio, 2) * sharp;
    if (!w || !h) return;
    this.view.width = Math.round(w * k);
    this.view.height = Math.round(h * k);
    this.cam.aspect = w / h;
    this.cam.updateProjectionMatrix();
    if (!this.free) this.fit();
    this.dirty = true;
  }
  /** Shows an object, wiped in from the ground up over the one before; keeps the angle the person chose. */
  show(o, frame, wipe = !still) {
    const shade = x => x.traverse(m => { if (m.isMesh && !m.material.transparent) m.castShadow = m.receiveShadow = true; });
    shade(o);
    if (this.old) this.s.remove(this.old);
    this.old = null;
    const was = this.frameBox;
    this.frameBox = frame || new THREE.Box3().setFromObject(o);
    if (wipe) { this.old = this.o; this.wipe = 0; this.span = was ? was.clone().union(this.frameBox) : this.frameBox.clone(); }
    else if (this.o) this.s.remove(this.o);
    this.o = o;
    this.s.add(o);
    this.fit(this.placed && wipe);
    if (wipe) this.front(0);
    this.dirty = true;
  }
  front(k) {
    const { min, max } = this.span, tall = max.y - min.y, y = min.y - tall * .12 + tall * 1.24 * k;
    for (const [o, side] of [[this.o, 1], [this.old, -1]]) o?.traverse(m => {
      const u = m.material?.userData.u;
      if (u?.uFront) { u.uFront.value = y; u.uSide.value = side; u.uSpan.value = tall; }
      else if (m.material && side > 0) m.visible = k > .97;
      else if (m.material) m.visible = k < .03;
    });
  }
  fit(glide = false) {
    if (!this.frameBox) return;
    const b = this.frameBox, m = b.getCenter(new THREE.Vector3()), size = b.getSize(new THREE.Vector3()), d = size.length();
    const way = this.placed ? this.cam.position.clone().sub(this.c.target).normalize() : this.from;
    const round = Math.hypot(size.x, size.z) / 2, t = Math.tan(this.cam.fov * Math.PI / 360);
    const tall = size.y / 2 * Math.hypot(way.x, way.z) + round * Math.abs(way.y);      // room for it at every angle round its axis
    const far = (Math.max(tall / t, round / t / this.cam.aspect) * 1.04 + round * .75) * this.tight;
    this.placed = true;
    const to = { m, far };
    this.glide = glide ? { k: 0, a: { m: this.c.target.clone(), far: this.cam.position.distanceTo(this.c.target) }, b: to } : null;
    if (!glide) this.stand(m, far, way);
    this.cam.near = far / 30; this.cam.far = far * 8;
    this.cam.updateProjectionMatrix();
    this.light(m, d, b.min.y);
  }
  stand(m, far, way = this.cam.position.clone().sub(this.c.target).normalize()) {
    this.c.target.copy(m);
    this.cam.position.copy(m).addScaledVector(way, far);
    this.c.update();
    this.dirty = true;
  }
  light(m, d, ground) {
    this.sun.target.position.copy(m);
    this.sun.position.copy(m).add(new THREE.Vector3(.45, 1.7, .75).multiplyScalar(d * 1.5));
    Object.assign(this.sun.shadow.camera, { left: -d, right: d, top: d, bottom: -d, near: .01, far: d * 5 });
    this.sun.shadow.camera.updateProjectionMatrix();
    this.floor.scale.setScalar(d * 6);
    this.floor.position.set(m.x, ground - .0005, m.z);
  }
  frame(now, dt) {
    if (this.tick?.(now, dt)) this.dirty = true;
    if (this.wipe < 1) {
      this.wipe = Math.min(1, this.wipe + dt / 1.15);
      this.front(ease(this.wipe));
      if (this.wipe === 1) { this.front(9); if (this.old) this.s.remove(this.old); this.old = null; }
      this.dirty = true;
    }
    if (this.glide) {
      const g = this.glide, k = ease(g.k = Math.min(1, g.k + dt / .9));
      this.stand(g.a.m.clone().lerp(g.b.m, k), g.a.far + (g.b.far - g.a.far) * k);
      if (g.k === 1) this.glide = null;
    }
    this.c?.update(dt);
    if (!this.dirty) return false;
    this.dirty = false;
    this.draw();
    return true;
  }
  draw() {
    const w = this.view.width, h = this.view.height, c = R.domElement;
    if (!w || !h) return;
    if (c.width < w || c.height < h) R.setSize(Math.max(c.width, w), Math.max(c.height, h), false);
    R.setViewport(0, 0, w, h);
    R.setScissor(0, 0, w, h);
    R.render(this.s, this.cam);
    this.ctx.clearRect(0, 0, w, h);
    this.ctx.drawImage(c, 0, c.height - h, w, h, 0, 0, w, h);
    this.after?.();
  }
  /** Where a point of the scene falls, in pixels of the box. */
  place(p) {
    const q = p.clone().project(this.cam);
    return [(q.x + 1) / 2 * this.box.clientWidth, (1 - q.y) / 2 * this.box.clientHeight];
  }
}
