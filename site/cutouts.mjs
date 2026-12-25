// Pictures of the props without a background, for the coloured tiles: img/cut-<name>.webp. Run: node site/cutouts.mjs (needs playwright), then stamp.py.
import { createRequire } from 'module';
import http from 'http';
import fs from 'fs';
import path from 'path';
const { chromium } = createRequire(process.env.NODE_PATH ? process.env.NODE_PATH + '/' : '/opt/node22/lib/node_modules/')('playwright');
const root = path.join(path.dirname(new URL(import.meta.url).pathname), 'public'), T = { js: 'text/javascript', webp: 'image/webp', json: 'application/json' };
const names = ['weapon_crate', 'water_pump', 'water_pump_green', 'jerrycan', 'barrel', 'barrel_old', 'sandbag_wall', 'basket', 'covered_crate', 'jerrycan_rusty', 'chest', 'boar'];
const page = '<html data-v="x"><script type="importmap">{"imports":{"three":"./lib/three.module.min.js"}}</script><body></body></html>';
const s = http.createServer((q, r) => { const u = q.url.split('?')[0]; if (u === '/') return r.writeHead(200, { 'content-type': 'text/html' }).end(page); fs.readFile(root + u, (e, d) => { r.writeHead(e ? 404 : 200, { 'content-type': T[u.split('.').pop()] || 'text/plain' }); r.end(e ? '' : d); }); }).listen(0);
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage();
p.on('pageerror', e => console.log(e.message));
await p.goto(`http://localhost:${s.address().port}/`);
for (const name of names) {
  const data = await p.evaluate(async name => {
    const V = await import('./viewer.js'), { THREE } = V, { RoomEnvironment } = await import('./lib/RoomEnvironment.js'), W = 800, H = 640;
    const R = window.R ??= new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
    R.setSize(W, H); R.toneMapping = THREE.ACESFilmicToneMapping; R.toneMappingExposure = 1.15; R.shadowMap.enabled = true;
    const s = new THREE.Scene(); s.environment = window.E ??= new THREE.PMREMGenerator(R).fromScene(new RoomEnvironment(), .04).texture; s.environmentIntensity = name === 'boar' ? .5 : .75;
    let o;
    if (['chest', 'boar'].includes(name)) { const g = await V.rigged(name); o = g.o; const a = g.mixer.clipAction(g.clips[name === 'chest' ? 'open' : 'walk']); a.setLoop(THREE.LoopOnce); a.clampWhenFinished = true; a.play(); g.mixer.update(name === 'chest' ? 5 : .3); }
    else o = await V.dressed(name);
    s.add(o); o.updateMatrixWorld(true); o.traverse(m => { if (m.isMesh) m.castShadow = m.receiveShadow = !m.material.transparent; });
    const box = name === 'chest' ? new THREE.Box3(new THREE.Vector3(-.48, 0, -.5), new THREE.Vector3(.48, .84, .3)) : name === 'boar' ? new THREE.Box3(new THREE.Vector3(-.25, 0, -.78), new THREE.Vector3(.25, .95, .78)) : new THREE.Box3().setFromObject(o);
    const m = box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3()), d = size.length();
    const sun = new THREE.DirectionalLight(0xfff2dc, 2.4); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.radius = 6; sun.shadow.normalBias = .004;
    sun.target.position.copy(m); sun.position.copy(m).add(new THREE.Vector3(.45, 1.7, .75).multiplyScalar(d * 1.5)); Object.assign(sun.shadow.camera, { left: -d, right: d, top: d, bottom: -d, far: d * 5 });
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(d * 6, d * 6), new THREE.ShadowMaterial({ opacity: .32 })); floor.rotation.x = -Math.PI / 2; floor.position.set(m.x, -.0005, m.z); floor.receiveShadow = true;
    s.add(sun, sun.target, floor);
    const c = new THREE.PerspectiveCamera(24, W / H, .01, 100), way = new THREE.Vector3(1, name === 'boar' ? .25 : .5, name === 'boar' ? .55 : .9).normalize(), corners = [];
    for (const x of ['min', 'max']) for (const y of ['min', 'max']) for (const z of ['min', 'max']) corners.push(new THREE.Vector3(box[x].x, box[y].y, box[z].z));
    let far = d;
    for (; far < d * 9; far *= 1.02) { c.position.copy(m).addScaledVector(way, far); c.lookAt(m); c.updateMatrixWorld(); if (corners.every(k => { const q = k.clone().project(c); return Math.abs(q.x) < .9 && Math.abs(q.y) < .9; })) break; }
    R.render(s, c);
    return R.domElement.toDataURL('image/webp', .86);
  }, name);
  fs.writeFileSync(`${root}/img/cut-${name}.webp`, Buffer.from(data.split(',')[1], 'base64'));
}
await b.close();
s.close();
