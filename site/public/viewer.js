// The 3D views: small binary models written by site/data.py, drawn only while they are on screen.
import * as THREE from 'three';
import { OrbitControls } from './lib/OrbitControls.js';
import { RoomEnvironment } from './lib/RoomEnvironment.js';

const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const cache = new Map();
const once = (key, make) => {
  if (!cache.has(key)) cache.set(key, make().catch(e => { cache.delete(key); throw e; }));
  return cache.get(key);
};

export const model = name => once(name, async () => {
  const r = await fetch(`m/${name}.json`);
  if (!r.ok) throw new Error(name);
  const b = Uint8Array.from(atob((await r.json()).data), c => c.charCodeAt(0)).buffer;
  const [n, count, size, hull] = new Uint32Array(b, 0, 4), [x, y, z, s] = new Float32Array(b, 16, 4);
  const g = new THREE.BufferGeometry(), q = new Uint16Array(b, 32, n * 8), p = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    p[i * 3] = x + q[i * 8] / 65535 * s; p[i * 3 + 1] = y + q[i * 8 + 1] / 65535 * s; p[i * 3 + 2] = z + q[i * 8 + 2] / 65535 * s;
  }
  g.setAttribute('position', new THREE.BufferAttribute(p, 3));
  g.setAttribute('uv', new THREE.InterleavedBufferAttribute(new THREE.InterleavedBuffer(q, 8), 2, 4, true));
  g.setAttribute('normal', new THREE.InterleavedBufferAttribute(new THREE.InterleavedBuffer(new Int8Array(b, 32, n * 16), 16), 3, 12, true));
  const at = 32 + n * 16, len = Math.ceil(count * size / 4) * 4;
  g.setIndex(new THREE.BufferAttribute(size === 2 ? new Uint16Array(b, at, count) : new Uint32Array(b, at, count), 1));
  g.computeBoundingBox();
  let col = null;
  if (hull) {
    col = new THREE.BufferGeometry();
    col.setAttribute('position', new THREE.BufferAttribute(new Float32Array(b, at + len, hull * 3), 3));
  }
  return { g, col };
});

const maps = name => once(name + ' maps', async () => {
  const load = async (which, srgb) => {
    const t = await new THREE.TextureLoader().loadAsync(`m/${name}_${which}.webp`);
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 8;
    return t;
  };
  const [color, normal, orm] = await Promise.all([load('color', true), load('normal'), load('orm')]);
  return { color, normal, orm };
});

// one channel of a map, shown as grey
const channel = (map, i) => new THREE.ShaderMaterial({
  uniforms: { map: { value: map }, pick: { value: new THREE.Vector3(+(i === 0), +(i === 1), +(i === 2)) } },
  vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader: 'uniform sampler2D map;uniform vec3 pick;varying vec2 u;void main(){gl_FragColor=vec4(vec3(dot(texture2D(map,u).rgb,pick)),1.);}'
});

export const grey = (color = 0xb9bcae) => new THREE.MeshStandardMaterial({ color, roughness: .75, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
export const edges = (g, color = 0x1b1e14, opacity = .5) => new THREE.LineSegments(new THREE.EdgesGeometry(g, 1), new THREE.LineBasicMaterial({ color, transparent: true, opacity }));

export function solid(col) {
  const o = new THREE.Group();
  o.add(new THREE.Mesh(col, new THREE.MeshBasicMaterial({ color: 0xff6a2b, transparent: true, opacity: .3, depthTest: false })), edges(col, 0xe04a10, 1));
  return o;
}

export async function dressed(name, mode = 'rendu') {
  const { g, col } = await model(name), o = new THREE.Group();
  if (mode === 'aretes') {
    o.add(new THREE.Mesh(g, grey(0xe4e6da)), new THREE.LineSegments(new THREE.WireframeGeometry(g), new THREE.LineBasicMaterial({ color: 0x1b1e14, transparent: true, opacity: .4 })));
    return o;
  }
  const t = await maps(name);
  const full = () => new THREE.MeshStandardMaterial({ map: t.color, normalMap: t.normal, aoMap: t.orm, roughnessMap: t.orm, metalnessMap: t.orm, roughness: 1, metalness: 1 });
  o.add(new THREE.Mesh(g, mode === 'couleur' ? new THREE.MeshBasicMaterial({ map: t.color, toneMapped: false })
    : mode === 'relief' ? new THREE.MeshStandardMaterial({ color: 0xb9bcae, roughness: .6, normalMap: t.normal })
    : mode === 'creux' ? channel(t.orm, 0) : mode === 'rugosite' ? channel(t.orm, 1) : mode === 'metal' ? channel(t.orm, 2) : full()));
  if (mode === 'collision' && col) o.add(solid(col));
  return o;
}

export class Stage {
  constructor(box, { turn = false, from = [1, .55, 1.1] } = {}) {
    this.box = box;
    const r = this.r = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    r.setPixelRatio(Math.min(devicePixelRatio, 2));
    r.toneMapping = THREE.ACESFilmicToneMapping;
    r.toneMappingExposure = 1.15;
    r.shadowMap.enabled = true;
    box.append(r.domElement);
    r.domElement.setAttribute('role', 'img');
    r.domElement.setAttribute('aria-label', box.dataset.label || 'Objet en 3D');
    const s = this.s = new THREE.Scene(), pm = new THREE.PMREMGenerator(r);
    s.environment = pm.fromScene(new RoomEnvironment(), .04).texture;
    s.environmentIntensity = .75;
    this.sun = new THREE.DirectionalLight(0xfff2dc, 2.4);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(1024, 1024);
    this.sun.shadow.radius = 6;
    this.sun.shadow.normalBias = .004;
    this.floor = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShadowMaterial({ opacity: .3 }));
    this.floor.rotation.x = -Math.PI / 2;
    this.floor.receiveShadow = true;
    s.add(this.sun, this.sun.target, this.floor);
    this.cam = new THREE.PerspectiveCamera(28, 1, .01, 100);
    this.from = new THREE.Vector3(...from).normalize();
    const c = this.c = new OrbitControls(this.cam, r.domElement);
    r.domElement.style.touchAction = 'pan-y';        // the page still scrolls under a finger
    c.enableZoom = c.enablePan = false;
    c.maxPolarAngle = 1.55;
    c.autoRotate = turn && !still;
    c.autoRotateSpeed = 1.4;
    c.addEventListener('change', () => this.dirty = true);
    c.addEventListener('start', () => c.autoRotate = false);
    this.ro = new ResizeObserver(() => this.size());
    this.ro.observe(box);
    this.io = new IntersectionObserver(e => { this.seen = e.at(-1).isIntersecting; this.loop(); });
    this.io.observe(box);
  }
  size() {
    const w = this.box.clientWidth, h = this.box.clientHeight;
    if (!w || !h) return;
    this.r.setSize(w, h, false);
    this.cam.aspect = w / h;
    this.fit();
  }
  /** Shows objects; keeps the angle the person chose. frame: a box to fit when it is not the objects' own. */
  show(o, frame) {
    if (this.o) this.s.remove(this.o);
    this.o = o;
    o.traverse(m => { if (m.isMesh && !m.material.transparent) m.castShadow = m.receiveShadow = true; });
    this.s.add(o);
    this.frame = frame || new THREE.Box3().setFromObject(o);
    this.fit();
  }
  fit() {
    if (!this.frame) return;
    const m = this.frame.getCenter(new THREE.Vector3()), d = this.frame.getSize(new THREE.Vector3()).length();
    const way = this.placed ? this.cam.position.clone().sub(this.c.target).normalize() : this.from;
    // room for the object at every angle round its axis
    const size = this.frame.getSize(new THREE.Vector3()), round = Math.hypot(size.x, size.z) / 2, t = Math.tan(this.cam.fov * Math.PI / 360);
    const tall = size.y / 2 * Math.hypot(way.x, way.z) + round * Math.abs(way.y);
    const far = Math.max(tall / t, round / t / this.cam.aspect) * 1.04 + round * .75;
    this.placed = true;
    this.c.target.copy(m);
    this.cam.position.copy(m).addScaledVector(way, far);
    this.cam.near = far / 20; this.cam.far = far * 6;
    this.cam.updateProjectionMatrix();
    this.sun.target.position.copy(m);
    this.sun.position.copy(m).add(new THREE.Vector3(.45, 1.7, .75).multiplyScalar(d * 1.5));
    Object.assign(this.sun.shadow.camera, { left: -d, right: d, top: d, bottom: -d, near: .01, far: d * 5 });
    this.sun.shadow.camera.updateProjectionMatrix();
    this.floor.scale.setScalar(d * 6);
    this.floor.position.set(m.x, this.frame.min.y - .0005, m.z);
    this.c.update();
    this.dirty = true;
  }
  loop() {
    if (this.on || !this.seen) return;
    this.on = true;
    const step = () => {
      if (!this.seen) { this.on = false; return; }
      this.c.update();
      if (this.dirty) { this.dirty = false; this.r.render(this.s, this.cam); }
      requestAnimationFrame(step);
    };
    step();
  }
}
export { THREE };
