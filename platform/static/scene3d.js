// 3D bench preview for the managed-run task step. Units: cm. Table x: -w/2..w/2 (left-right), y: -d/2..d/2 (back-front).
// window.BenchScene.mount(el, layout, {onChange}) -> {setLayout, setRandom, dispose}
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const C = { table: 0x2a1a31, edge: 0x3e2b47, pad: 0x8f7aa8, rose: 0xff8fa3, arm: 0xe9e3ee, joint: 0x8f7aa8, bowl: 0xf4f1f6 };

function mulberry(seed) { return () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

export function trialPositions(layout) {
  const cube = layout.objects.find(o => o.type === 'cube'); const r = layout.random || {};
  if (!cube || !r.on) return [];
  const rnd = mulberry(r.seed || 1), out = [];
  for (let i = 0; i < (r.trials || 10); i++) {
    const a = rnd() * Math.PI * 2, d = Math.sqrt(rnd()) * (r.radius || 4);
    out.push({ x: cube.x + Math.cos(a) * d, y: cube.y + Math.sin(a) * d });
  }
  return out;
}

function label(text) {
  const c = document.createElement('canvas'); c.width = 256; c.height = 64; const g = c.getContext('2d');
  g.font = '600 30px Inter, sans-serif'; g.fillStyle = 'rgba(247,238,245,.92)'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(text, 128, 32);
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c), depthTest: false, transparent: true }));
  s.scale.set(12, 3, 1); return s;
}

function makeArm() {
  const g = new THREE.Group(), m = new THREE.MeshStandardMaterial({ color: C.arm, roughness: .45, metalness: .1 }), j = new THREE.MeshStandardMaterial({ color: C.joint, roughness: .5 });
  const base = new THREE.Mesh(new THREE.CylinderGeometry(5, 6, 4, 32), m); base.position.y = 2; g.add(base);
  const shoulder = new THREE.Group(); shoulder.position.y = 4; g.add(shoulder);
  const l1 = new THREE.Mesh(new THREE.BoxGeometry(3.2, 20, 3.2), m); l1.position.y = 10; shoulder.add(l1);
  const elbow = new THREE.Group(); elbow.position.y = 20; shoulder.add(elbow);
  elbow.add(new THREE.Mesh(new THREE.SphereGeometry(2.6, 24, 16), j));
  const l2 = new THREE.Mesh(new THREE.BoxGeometry(2.6, 2.6, 18), m); l2.position.z = 9; elbow.add(l2);
  const wrist = new THREE.Group(); wrist.position.z = 18; elbow.add(wrist);
  wrist.add(new THREE.Mesh(new THREE.SphereGeometry(2, 20, 14), j));
  const f1 = new THREE.Mesh(new THREE.BoxGeometry(.8, 5, 1.6), m), f2 = f1.clone(); f1.position.set(-1.4, -3, 0); f2.position.set(1.4, -3, 0); wrist.add(f1, f2);
  const cam = new THREE.Mesh(new THREE.BoxGeometry(2.4, 1.4, 1.4), new THREE.MeshStandardMaterial({ color: C.rose })); cam.position.set(0, 1.4, -1.6); wrist.add(cam);
  shoulder.rotation.x = .45; elbow.rotation.x = .95; g.rotation.y = -.55;
  return g;
}

function makeBowl() {
  const pts = []; for (let i = 0; i <= 12; i++) { const t = i / 12; pts.push(new THREE.Vector2(3.5 + 3.5 * Math.sin(t * Math.PI / 2), t * 4)); }
  const b = new THREE.Mesh(new THREE.LatheGeometry(pts, 48), new THREE.MeshStandardMaterial({ color: C.bowl, roughness: .35, side: THREE.DoubleSide }));
  b.castShadow = true; b.scale.setScalar(.72);
  const floor = new THREE.Mesh(new THREE.CircleGeometry(3.5, 40), new THREE.MeshStandardMaterial({ color: 0xdcd6e0, roughness: .5 })); floor.rotation.x = -Math.PI / 2; floor.position.y = .05; b.add(floor);
  return b;
}

function makeCube(color) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(4, 4, 4), new THREE.MeshStandardMaterial({ color, roughness: .5 }));
  m.castShadow = true; m.position.y = 2;
  const tag = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.MeshBasicMaterial({ color: 0x111111 })); tag.rotation.x = -Math.PI / 2; tag.position.y = 2.01; m.add(tag);
  return m;
}

export function mount(el, layout, opts = {}) {
  const W = () => el.clientWidth, H = () => el.clientHeight;
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); renderer.setSize(W(), H()); renderer.shadowMap.enabled = true;
  el.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, W() / H(), 1, 1000); camera.position.set(0, 60, 58);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(0, 3, -1); controls.enableDamping = true; controls.enablePan = false; controls.maxPolarAngle = 1.2; controls.minDistance = 70; controls.maxDistance = 140;
  scene.add(new THREE.HemisphereLight(0xffffff, 0x2a1a31, 1.1));
  const sun = new THREE.DirectionalLight(0xffffff, 1.6); sun.position.set(-30, 60, 30); sun.castShadow = true;
  Object.assign(sun.shadow.camera, { left: -45, right: 45, top: 45, bottom: -45 }); sun.shadow.mapSize.set(1024, 1024); scene.add(sun);

  const tw = layout.table?.w || 60, td = layout.table?.d || 40;
  const table = new THREE.Mesh(new THREE.BoxGeometry(tw, 2, td), new THREE.MeshStandardMaterial({ color: C.table, roughness: .9 }));
  table.position.y = -1; table.receiveShadow = true; scene.add(table);
  const edgeM = new THREE.MeshStandardMaterial({ color: C.edge });
  for (const [w, d, x, z] of [[tw, 1, 0, -td / 2], [tw, 1, 0, td / 2], [1, td, -tw / 2, 0], [1, td, tw / 2, 0]]) {
    const e = new THREE.Mesh(new THREE.BoxGeometry(w, 3, d), edgeM); e.position.set(x, 1.5, z); scene.add(e);
  }
  const arm = makeArm(); arm.scale.setScalar(.8); arm.position.set(0, 0, -td / 2 + 6); scene.add(arm);
  const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
  const dyn = new THREE.Group(); scene.add(dyn);
  let state = JSON.parse(JSON.stringify(layout)); const meshes = new Map(); let ghosts = new THREE.Group(); scene.add(ghosts);
  const toWorld = p => new THREE.Vector3(p.x, 0, p.y);
  let drops = [];
  const tags = document.createElement('div'); tags.className = 'slottags'; el.appendChild(tags); let labels = [];

  function build(animate) {
    dyn.clear(); meshes.clear(); drops = []; tags.innerHTML = ''; labels = [];
    for (const [k, s] of Object.entries(state.slots || {})) {
      const disc = new THREE.Mesh(new THREE.CircleGeometry(4.4, 40), new THREE.MeshBasicMaterial({ color: C.pad, transparent: true, opacity: .14 }));
      disc.rotation.x = -Math.PI / 2; disc.position.set(s.x, .01, s.y); dyn.add(disc);
      const ring = new THREE.Mesh(new THREE.RingGeometry(4.2, 4.5, 48), new THREE.MeshBasicMaterial({ color: C.pad, transparent: true, opacity: .9 }));
      ring.rotation.x = -Math.PI / 2; ring.position.set(s.x, .02, s.y); dyn.add(ring);
      const d = document.createElement('div'); d.className = 'slotlbl'; d.textContent = `${k} · ${s.label}`; tags.appendChild(d);
      labels.push({ el: d, p: new THREE.Vector3(s.x + (s.y > 10 ? 9.5 : 0), 0, s.y + (s.y > 10 ? -1 : 6.5)) });
    }
    for (const o of state.objects) {
      const m = o.type === 'bowl' ? makeBowl() : makeCube(o.color || '#e5484d');
      m.position.x = o.x; m.position.z = o.y; m.userData.id = o.id; dyn.add(m); meshes.set(o.id, m);
      if (animate) { const y0 = m.position.y; m.position.y = y0 + 28; drops.push({ m, y0, t0: performance.now() + drops.length * 180 }); }
    }
    drawGhosts();
  }
  function drawGhosts() {
    scene.remove(ghosts); ghosts = new THREE.Group(); scene.add(ghosts);
    const eg = new THREE.EdgesGeometry(new THREE.BoxGeometry(4, 4, 4)), lm = new THREE.LineBasicMaterial({ color: C.rose, transparent: true, opacity: .55 });
    trialPositions(state).forEach(p => { const g = new THREE.LineSegments(eg, lm); g.position.set(p.x, 2, p.y); ghosts.add(g); });
    const r = state.random, cube = state.objects.find(o => o.type === 'cube');
    if (r?.on && cube) {
      const ring = new THREE.Mesh(new THREE.RingGeometry(r.radius - .15, r.radius + .15, 64), new THREE.MeshBasicMaterial({ color: C.rose, transparent: true, opacity: .7 }));
      ring.rotation.x = -Math.PI / 2; ring.position.set(cube.x, .03, cube.y); ghosts.add(ring);
    }
  }
  build(true);

  // drag objects on the table; snap to a taught slot when released close to it
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(); let drag = null;
  const setNdc = e => { const r = renderer.domElement.getBoundingClientRect(); ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1); ray.setFromCamera(ndc, camera); };
  renderer.domElement.addEventListener('pointerdown', e => {
    setNdc(e); const hit = ray.intersectObjects([meshes.get('cube')].filter(Boolean), true)[0];
    if (!hit) return; let o = hit.object; while (o && !o.userData.id) o = o.parent;
    drag = o; controls.enabled = false; renderer.domElement.setPointerCapture(e.pointerId); el.style.cursor = 'grabbing';
  });
  renderer.domElement.addEventListener('pointermove', e => {
    if (!drag) { setNdc(e); el.style.cursor = ray.intersectObjects([meshes.get('cube')].filter(Boolean), true).length ? 'grab' : ''; return; }
    setNdc(e); const p = new THREE.Vector3(); if (!ray.ray.intersectPlane(plane, p)) return;
    drag.position.x = Math.max(-tw / 2 + 4, Math.min(tw / 2 - 4, p.x)); drag.position.z = Math.max(-td / 2 + 4, Math.min(td / 2 - 4, p.z));
    const o = state.objects.find(x => x.id === drag.userData.id); o.x = drag.position.x; o.y = drag.position.z; drawGhosts();
  });
  renderer.domElement.addEventListener('pointerup', () => {
    if (!drag) return; const o = state.objects.find(x => x.id === drag.userData.id);
    const bowlSlot = state.objects.find(x => x.type === 'bowl')?.slot;
    let best = null, bd = Infinity; for (const [k, s] of Object.entries(state.slots || {})) { if (k === bowlSlot && opts.target === bowlSlot) continue; const d = Math.hypot(s.x - o.x, s.y - o.y); if (d < bd) { bd = d; best = k; } }
    if (best) { o.x = state.slots[best].x; o.y = state.slots[best].y; drag.position.x = o.x; drag.position.z = o.y; }
    o.slot = best; drag = null; controls.enabled = true; el.style.cursor = ''; drawGhosts();
    opts.onChange?.(JSON.parse(JSON.stringify(state)));
  });

  const ro = new ResizeObserver(() => { renderer.setSize(W(), H()); camera.aspect = W() / H(); camera.updateProjectionMatrix(); }); ro.observe(el);
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let raf;
  (function loop() {
    raf = requestAnimationFrame(loop); const now = performance.now();
    drops = drops.filter(d => { const t = Math.min(1, Math.max(0, (now - d.t0) / 650)); const e = 1 - Math.pow(1 - t, 3); d.m.position.y = reduce ? d.y0 : d.y0 + 28 * (1 - e); return t < 1; });
    controls.update(); renderer.render(scene, camera);
    for (const l of labels) { const v = l.p.clone().project(camera); l.el.style.transform = `translate(-50%,0) translate(${(v.x + 1) / 2 * W()}px, ${(1 - v.y) / 2 * H()}px)`; }
  })();

  return {
    setLayout(l, animate = true) { state = JSON.parse(JSON.stringify(l)); build(animate); },
    setRandom(r) { state.random = { ...(state.random || {}), ...r }; drawGhosts(); opts.onChange?.(JSON.parse(JSON.stringify(state))); },
    get layout() { return JSON.parse(JSON.stringify(state)); },
    dispose() { cancelAnimationFrame(raf); ro.disconnect(); renderer.dispose(); el.innerHTML = ''; },
  };
}

window.BenchScene = { mount, trialPositions };
window.dispatchEvent(new Event('benchscene-ready'));
