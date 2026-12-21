/* MEME – مختبر افتراضي ثلاثي الأبعاد (عارض فقط).
 * كل القيم العلمية تأتي من window.LAB (حزمة محسوبة بمحرك Python). هذا الملف لا يحسب أي قيمة علمية:
 * يعرض السلاسل المحسوبة ويستوفي خطياً بين نقاط مسح محسوبة مسبقاً عند تغيير عناصر التحكم داخل المشهد.
 * الحركة البصرية (فقاعات، دوران، ألوان) مربوطة بهذه القيم، وتُوسم الأجزاء التوضيحية صراحة. */
(function () {
'use strict';
const L = window.LAB, S = L.stages, NS = S.length;
const $ = (id) => document.getElementById(id);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const lerp = (a, b, f) => a + (b - a) * f;
const sample = (arr, u) => { if (!arr || !arr.length) return null; const f = clamp(u, 0, 1) * (arr.length - 1), i = Math.floor(f), j = Math.min(arr.length - 1, i + 1);
  const a = arr[i], b = arr[j]; if (a == null || b == null) return null; return a + (b - a) * (f - i); };
const interpGrid = (grid, v) => { if (!grid || grid.length < 2) return [0, 0, 0]; if (v <= grid[0]) return [0, 0, 0]; if (v >= grid[grid.length - 1]) return [grid.length - 1, grid.length - 1, 0];
  for (let i = 1; i < grid.length; i++) if (grid[i] >= v) return [i - 1, i, (v - grid[i - 1]) / (grid[i] - grid[i - 1])]; return [0, 0, 0]; };
const blendSeries = (sets, idx) => { const [i, j, f] = idx; const A = sets[i], B = sets[j]; return A.map((a, k) => (a == null || B[k] == null) ? null : a + (B[k] - a) * f); };
const rowsInterp = (rows, v) => { const xs = rows.map((r) => r.x); const [i, j, f] = interpGrid(xs, v); const o = {}; for (const k in rows[i]) o[k] = typeof rows[i][k] === 'number' ? lerp(rows[i][k], rows[j][k], f) : rows[i][k]; return o; };

// ============================================================ الحالة
const ST = {
  si: 0, u: 0, run: false, speed: 1, free: false, auto: false, level: 'macro', done: {}, logged: {}, finished: false,
  sp: {}, // نقاط الضبط (حرارة لكل مفتاح)
  stir: {}, valve: {}, lid: {}, measure: {}, added: {}, // حالة المعدات
  flow: { mode: L.stages.find((s) => s.id === 'spin').flow.base.mode, Q: null, T: null, P: null, last: 'none' },
  disp: { T: null }, sel: null, tClock: 0,
};
S.forEach((s) => { if (s.T && s.T.key) ST.sp[s.T.key] = s.T.base; });

// ============================================================ واجهة المستخدم
function logEv(txt, kind) {
  const d = document.createElement('div'); d.className = 'ev ' + (kind || '');
  const b = document.createElement('b'); b.textContent = `[${String(Math.floor(ST.tClock / 60)).padStart(2, '0')}:${String(Math.floor(ST.tClock % 60)).padStart(2, '0')}] `;
  d.append(b, document.createTextNode(txt)); $('log').prepend(d);
}
function stageList() {
  $('stages').innerHTML = S.map((s, i) => `<button class="stg" id="sg${i}" data-i="${i}"><span class="n">${i + 1}</span><span class="t">${esc(s.title)}</span><i></i></button>`).join('');
  document.querySelectorAll('.stg').forEach((b) => b.onclick = () => { const i = +b.dataset.i; if (ST.free || i <= ST.si) gotoStage(i); else toast('أكمل المرحلة الحالية أولاً، أو فعّل «التجربة الحرة».'); });
}
let toastT = 0;
function toast(t) { const el = $('toast'); el.textContent = t; el.classList.add('show'); clearTimeout(toastT); toastT = setTimeout(() => el.classList.remove('show'), 2600); }
const ACT_LABEL = { add: 'أضف', stir: 'شغّل التحريك في', heat: 'اضبط الحرارة في', measure: 'شغّل جهاز القياس في', valve: 'افتح الصمام', pump: 'شغّل مضخة القياس', run: 'شغّل', inspect: 'افحص' };
function actText(a) { const eqn = EQ[a.eq] ? EQ[a.eq].name : a.eq; return a.a === 'add' ? `أضف «${L.materials[a.mat].name}» إلى ${eqn}` : `${ACT_LABEL[a.a]} ${eqn}`; }
function actKey(a) { return ST.si + ':' + a.a + ':' + a.eq + ':' + (a.mat || ''); }
function stageCard() {
  const s = S[ST.si];
  const acts = s.actions.map((a) => `<li class="${ST.done[actKey(a)] ? 'ok' : ''}" data-eq="${esc(a.eq)}">${ST.done[actKey(a)] ? '✓' : '○'} ${esc(actText(a))}</li>`).join('');
  const haz = s.haz.map((h) => `<div class="haz">⚠️ ${esc(L.hazards[h])}</div>`).join('');
  $('card').innerHTML = `<h3>${ST.si + 1}. ${esc(s.title)}</h3><div class="sub">${esc(s.sub)}</div>
   <div class="ba"><div><span>قبل</span>${esc(s.before)}</div><div><span>التغير</span>${esc(s.change)}</div><div><span>بعد</span>${esc(s.after)}</div></div>
   <p class="why">${esc(s.why)}</p><h4>خطوات التجربة ${ST.free ? '<small>(التجربة الحرة: غير إلزامية)</small>' : ''}</h4><ul class="acts">${acts}</ul>
   <h4>المعادلات</h4><div class="eqs">${s.eqs.map((e) => `<div>${esc(e)}</div>`).join('')}</div>${haz}`;
  $('card').querySelectorAll('.acts li').forEach((li) => li.onclick = () => selectEq(li.dataset.eq, true));
  for (let i = 0; i < NS; i++) { const b = $('sg' + i); b.classList.toggle('on', i === ST.si); b.classList.toggle('ok', i < ST.si || (i === ST.si && ST.finished)); }
}
function ready() { const s = S[ST.si]; return ST.free || s.actions.filter((a) => a.a !== 'run' && a.a !== 'measure').every((a) => ST.done[actKey(a)]); }
function markAction(type, eq, mat) {
  const s = S[ST.si]; let hit = false;
  s.actions.forEach((a) => { if (a.a === type && a.eq === eq && (!a.mat || a.mat === mat) && !ST.done[actKey(a)]) { ST.done[actKey(a)] = 1; hit = true; } });
  if (hit) { stageCard(); if (ready() && !ST.run && !ST.finished) { ST.run = true; logEv('بدأت مرحلة: ' + s.title, 'st'); setRunUI(); } }
  return hit;
}

// ============================================================ المشهد ثلاثي الأبعاد
const view = $('view');
let R, scene, cam, ok3d = true;
try {
  R = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance' });
} catch (e) { ok3d = false; }
if (!ok3d || !window.THREE) { view.innerHTML = '<div class="no3d">تعذّر تشغيل WebGL في هذا المتصفح – استخدم المستويات المجهرية والجزيئية والمجهر.</div>'; }
const EQ = {}; // معدات قابلة للنقر
const clickables = [];
const anim = []; // دوال تحديث لكل إطار
let W = 10, H = 10;
if (ok3d) {
  R.setPixelRatio(Math.min(2, devicePixelRatio || 1));
  R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFSoftShadowMap;
  R.outputEncoding = THREE.sRGBEncoding; R.toneMapping = THREE.ACESFilmicToneMapping; R.toneMappingExposure = 0.95;
  view.appendChild(R.domElement);
  scene = new THREE.Scene(); scene.background = new THREE.Color(0x060c1f); scene.fog = new THREE.Fog(0x050a1a, 16, 40);
  cam = new THREE.PerspectiveCamera(42, 1, 0.05, 120);
  // بيئة انعكاس بسيطة لمواد الزجاج والمعدن
  const pm = new THREE.PMREMGenerator(R); const es = new THREE.Scene();
  const ebox = new THREE.Mesh(new THREE.BoxGeometry(30, 12, 30), new THREE.MeshBasicMaterial({ color: 0x0a1330, side: THREE.BackSide })); es.add(ebox);
  [[0, 5.9, 0, 12, 0.2, 4, 0xe6f1ff], [-14.9, 2, 0, 0.2, 6, 20, 0x2ee6d6], [14.9, 2, 0, 0.2, 6, 20, 0x3b82f6], [0, 3, -14.9, 20, 4, 0.2, 0xc9d8ff]].forEach(([x, y, z, w, h, d, c]) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color: c })); m.position.set(x, y, z); es.add(m); });
  scene.environment = pm.fromScene(es, 0.04).texture;
  window.__ST = ST; window.__goto = (i) => gotoStage(i); window.__lvl = (l) => setLevel(l);
  scene.add(new THREE.HemisphereLight(0x8fb4ff, 0x050a1a, 0.35));
  const sun = new THREE.DirectionalLight(0xfff4e6, 0.85); sun.position.set(6, 12, 8); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -14, right: 14, top: 10, bottom: -10, near: 1, far: 40 }); sun.shadow.bias = -0.0004; scene.add(sun);
  [[-4, 4.5, -2, 0x2ee6d6], [3, 4.5, 2, 0x3b82f6], [8, 4, -1, 0xe8c26a]].forEach(([x, y, z, c]) => { const pl = new THREE.PointLight(c, 0.9, 9); pl.position.set(x, y, z); scene.add(pl); });
  // الأرضية والجدران
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 40), new THREE.MeshStandardMaterial({ color: 0x070d22, roughness: 0.35, metalness: 0.4, envMapIntensity: 0.25 }));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  const grid = new THREE.GridHelper(60, 60, 0x1e3a6e, 0x12224a); grid.position.y = 0.002; grid.material.opacity = 0.35; grid.material.transparent = true; scene.add(grid);
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(60, 9), new THREE.MeshStandardMaterial({ color: 0x040817, roughness: 0.95, envMapIntensity: 0.05 })); wall.position.set(0, 4.5, -6); scene.add(wall);
  for (let i = -5; i <= 5; i++) { const strip = new THREE.Mesh(new THREE.BoxGeometry(0.04, 7, 0.04), new THREE.MeshBasicMaterial({ color: i % 2 ? 0x2ee6d6 : 0x3b82f6 }));
    strip.position.set(i * 4.5, 3.6, -5.95); strip.material.transparent = true; strip.material.opacity = 0.35; scene.add(strip); }
}

// ---------------------------------------------------------------- مواد
const MAT = ok3d ? {
  glass: new THREE.MeshPhysicalMaterial({ color: 0xdff7ff, metalness: 0.1, roughness: 0.03, transparent: true, opacity: 0.3, clearcoat: 1, clearcoatRoughness: 0.05, side: THREE.DoubleSide, depthWrite: false, envMapIntensity: 1.6 }),
  steel: new THREE.MeshStandardMaterial({ color: 0xc8d2e0, metalness: 0.95, roughness: 0.28 }),
  dark: new THREE.MeshStandardMaterial({ color: 0x1b2742, metalness: 0.6, roughness: 0.4, envMapIntensity: 0.5 }),
  bench: new THREE.MeshStandardMaterial({ color: 0x141b2e, metalness: 0.2, roughness: 0.6, envMapIntensity: 0.2 }),
  benchTop: new THREE.MeshStandardMaterial({ color: 0x1c2438, metalness: 0.1, roughness: 0.25, envMapIntensity: 0.35 }),
  accent: new THREE.MeshStandardMaterial({ color: 0x2ee6d6, emissive: 0x2ee6d6, emissiveIntensity: 0.6 }),
} : {};
function mesh(geo, mat, x, y, z, parent) { const m = new THREE.Mesh(geo, mat); m.position.set(x || 0, y || 0, z || 0); m.castShadow = true; m.receiveShadow = true; (parent || scene).add(m); return m; }

// ---------------------------------------------------------------- شاشات الأجهزة (نسيج كانفس)
function screen(parent, w, h, x, y, z, ry) {
  const cv = document.createElement('canvas'); cv.width = 320; cv.height = Math.round(320 * h / w); const tx = new THREE.CanvasTexture(cv); tx.encoding = THREE.sRGBEncoding;
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tx, toneMapped: false })); m.position.set(x, y, z); m.rotation.y = ry || 0; parent.add(m);
  const o = { cv, tx, last: '' };
  o.draw = (title, value, unit, on, sub) => { const key = title + value + unit + on + sub; if (key === o.last) return; o.last = key; const c = cv.getContext('2d');
    c.fillStyle = on ? '#031024' : '#0a0f1c'; c.fillRect(0, 0, cv.width, cv.height); c.strokeStyle = on ? '#2ee6d6' : '#334155'; c.lineWidth = 6; c.strokeRect(3, 3, cv.width - 6, cv.height - 6);
    c.direction = 'rtl'; c.textAlign = 'center'; c.fillStyle = '#8aa4c8'; c.font = '22px Cairo, sans-serif'; c.fillText(title, cv.width / 2, 34);
    c.fillStyle = on ? '#e6fffb' : '#475569'; c.font = 'bold 54px Cairo, sans-serif'; c.direction = 'ltr'; c.fillText(on ? value : '— — —', cv.width / 2, cv.height / 2 + 22);
    c.font = '22px Cairo, sans-serif'; c.fillStyle = on ? '#2ee6d6' : '#334155'; c.fillText(unit, cv.width / 2, cv.height - 22);
    if (sub) { c.direction = 'rtl'; c.fillStyle = '#fcd34d'; c.font = '18px Cairo'; c.fillText(sub, cv.width / 2, cv.height - 50); }
    tx.needsUpdate = true; };
  o.draw('', '', '', false); return o;
}
function dial(parent, r, x, y, z, ry, title, max) {
  const cv = document.createElement('canvas'); cv.width = cv.height = 256; const tx = new THREE.CanvasTexture(cv); tx.encoding = THREE.sRGBEncoding;
  const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.y = ry || 0; parent.add(g);
  mesh(new THREE.CylinderGeometry(r * 1.08, r * 1.08, 0.05, 40), MAT.steel, 0, 0, -0.02, g).rotation.x = Math.PI / 2;
  const face = new THREE.Mesh(new THREE.CircleGeometry(r, 48), new THREE.MeshBasicMaterial({ map: tx, toneMapped: false })); face.position.z = 0.008; g.add(face);
  const o = { last: '' };
  o.draw = (v, on) => { const key = (on ? v.toFixed(3) : 'off'); if (key === o.last) return; o.last = key; const c = cv.getContext('2d');
    c.fillStyle = '#f1f5f9'; c.beginPath(); c.arc(128, 128, 126, 0, 7); c.fill(); c.strokeStyle = '#0f172a'; c.lineWidth = 3;
    for (let k = 0; k <= 10; k++) { const a = Math.PI * 0.75 + Math.PI * 1.5 * k / 10; c.beginPath(); c.moveTo(128 + 100 * Math.cos(a), 128 + 100 * Math.sin(a)); c.lineTo(128 + 118 * Math.cos(a), 128 + 118 * Math.sin(a)); c.stroke();
      c.fillStyle = '#0f172a'; c.font = '16px Cairo'; c.textAlign = 'center'; c.fillText((max * k / 10).toPrecision(2).replace(/\.0+$/, ''), 128 + 84 * Math.cos(a), 134 + 84 * Math.sin(a)); }
    c.fillStyle = '#334155'; c.font = '18px Cairo'; c.fillText(title, 128, 190);
    if (on) { const a = Math.PI * 0.75 + Math.PI * 1.5 * clamp(v / max, 0, 1); c.strokeStyle = '#dc2626'; c.lineWidth = 5; c.beginPath(); c.moveTo(128, 128); c.lineTo(128 + 98 * Math.cos(a), 128 + 98 * Math.sin(a)); c.stroke();
      c.fillStyle = '#0f172a'; c.font = 'bold 20px Cairo'; c.fillText(v.toFixed(3), 128, 225); }
    c.fillStyle = '#0f172a'; c.beginPath(); c.arc(128, 128, 9, 0, 7); c.fill(); tx.needsUpdate = true; };
  o.draw(0, false); return o;
}

// ---------------------------------------------------------------- بناة المعدات
function bench(x0, x1, z, d) {
  const w = x1 - x0, cx = (x0 + x1) / 2;
  mesh(new THREE.BoxGeometry(w, 0.08, d), MAT.benchTop, cx, 0.92, z);
  mesh(new THREE.BoxGeometry(w - 0.1, 0.82, d - 0.12), MAT.bench, cx, 0.45, z);
  const edge = mesh(new THREE.BoxGeometry(w, 0.015, 0.02), MAT.accent, cx, 0.88, z + d / 2 + 0.005); edge.castShadow = false;
}
function vessel(id, name, x, z, r, h, opts) {
  opts = opts || {}; const g = new THREE.Group(); g.position.set(x, 0.96, z); scene.add(g);
  const pts = [new THREE.Vector2(0, 0), new THREE.Vector2(r * 0.96, 0), new THREE.Vector2(r, 0.04), new THREE.Vector2(r, h), new THREE.Vector2(r * 1.06, h + 0.02)];
  const glass = new THREE.Mesh(new THREE.LatheGeometry(pts, 48), MAT.glass); glass.renderOrder = 2; g.add(glass);
  const rimM = new THREE.MeshBasicMaterial({ color: 0x9ff3ff, transparent: true, opacity: 0.55 });
  const rb = new THREE.Mesh(new THREE.TorusGeometry(r * 0.98, 0.008, 6, 48), rimM); rb.rotation.x = Math.PI / 2; rb.position.y = 0.02; g.add(rb);
  [0.35, -0.6].forEach((a) => { const hl = new THREE.Mesh(new THREE.PlaneGeometry(0.03, h * 0.85), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.12, side: THREE.DoubleSide, depthWrite: false }));
    hl.position.set(Math.sin(a) * r * 1.005, h * 0.5, Math.cos(a) * r * 1.005); hl.rotation.y = a; g.add(hl); });
  const liqMat = new THREE.MeshPhysicalMaterial({ color: 0xdbeafe, transparent: true, opacity: 0.78, roughness: 0.15, metalness: 0, clearcoat: 0.6, transmission: 0 });
  const liq = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.93, r * 0.93, 1, 40), liqMat); liq.position.y = 0.5; liq.scale.y = 0.001; liq.visible = false; g.add(liq);
  const foam = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.92, r * 0.92, 0.03, 40), new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 1, transparent: true, opacity: 0 })); g.add(foam);
  // فقاعات/جسيمات داخل السائل
  const NB = 90, bp = new Float32Array(NB * 3), seed = []; for (let i = 0; i < NB; i++) { const a = Math.random() * 6.28, rr = Math.sqrt(Math.random()) * r * 0.85; seed.push([a, rr, Math.random()]); }
  const bg = new THREE.BufferGeometry(); bg.setAttribute('position', new THREE.BufferAttribute(bp, 3));
  const bubbles = new THREE.Points(bg, new THREE.PointsMaterial({ color: 0xffffff, size: 0.035, transparent: true, opacity: 0.8, depthWrite: false })); g.add(bubbles);
  // حلقات معدنية + غطاء
  mesh(new THREE.TorusGeometry(r * 1.05, 0.02, 8, 48), MAT.steel, 0, h + 0.02, 0, g).rotation.x = Math.PI / 2;
  const lidPivot = new THREE.Group(); lidPivot.position.set(-r * 1.05, h + 0.04, 0); g.add(lidPivot);
  const lid = mesh(new THREE.CylinderGeometry(r * 1.08, r * 1.08, 0.04, 40), MAT.steel, r * 1.05, 0, 0, lidPivot);
  let stirrer = null, heater = null, imp = null;
  if (opts.stirrer) { stirrer = new THREE.Group(); g.add(stirrer); mesh(new THREE.BoxGeometry(0.22, 0.24, 0.22), MAT.dark, 0, h + 0.22, 0, g);
    mesh(new THREE.CylinderGeometry(0.018, 0.018, h, 10), MAT.steel, 0, h / 2 + 0.08, 0, stirrer); imp = new THREE.Group(); imp.position.y = 0.18; stirrer.add(imp);
    for (let k = 0; k < 3; k++) { const b = mesh(new THREE.BoxGeometry(r * 1.1, 0.03, 0.08), MAT.steel, 0, 0, 0, imp); b.rotation.y = k * Math.PI / 3; b.rotation.x = 0.35; } }
  if (opts.heater) { heater = mesh(new THREE.CylinderGeometry(r * 1.15, r * 1.2, 0.08, 40), new THREE.MeshStandardMaterial({ color: 0x2a3550, metalness: 0.5, roughness: 0.4, emissive: 0xff5a1f, emissiveIntensity: 0 }), 0, -0.03, 0, g); }
  const scr = screen(g, 0.5, 0.28, r + 0.38, 0.35, 0.0, -Math.PI / 2 + 0.0);
  scr.cv && (scr.draw(name, '', '', false));
  const stand = mesh(new THREE.BoxGeometry(0.06, 0.5, 0.06), MAT.steel, r + 0.38, 0.12, 0, g);
  const o = { id, name, g, r, h, liq, foam, bubbles, bp, seed, stirrer, imp, heater, lidPivot, scr, level: 0, tlevel: 0, color: new THREE.Color(0xdbeafe), tcolor: new THREE.Color(0xdbeafe), nb: 0, stirW: 0, heat: 0, kind: 'vessel' };
  regEq(o, [glass, lid, liq]);
  anim.push((dt, t) => {
    o.level += (o.tlevel - o.level) * (reduce ? 1 : 1 - Math.exp(-dt * 1.6)); o.liq.visible = o.level > 0.01; o.liq.scale.y = Math.max(0.001, o.level * h * 0.92); o.liq.position.y = 0.04 + o.liq.scale.y / 2;
    o.color.lerp(o.tcolor, 1 - Math.exp(-dt * 1.2)); o.liq.material.color.copy(o.color);
    o.foam.position.y = 0.04 + o.liq.scale.y + 0.015; o.foam.material.opacity += ((o.foamT || 0) - o.foam.material.opacity) * (1 - Math.exp(-dt * 2));
    const op = ST.lid[id] ? -1.9 : 0; o.lidPivot.rotation.z += (op - o.lidPivot.rotation.z) * (1 - Math.exp(-dt * 4));
    if (o.imp) { o.imp.rotation.y += o.stirW * dt; o.stirrer.position.y = 0; }
    if (o.heater) o.heater.material.emissiveIntensity += (o.heat - o.heater.material.emissiveIntensity) * (1 - Math.exp(-dt * 1.5));
    const top = o.liq.scale.y + 0.04, nb = Math.round(o.nb);
    for (let i = 0; i < NB; i++) { const sd = seed[i]; if (i < nb && o.level > 0.02) { sd[2] = (sd[2] + dt * (0.15 + 0.1 * (i % 3)) * (o.bubbleSp || 1)) % 1;
        const a = sd[0] + (o.swirl || 0) * t * (0.6 + sd[1]); bp[i * 3] = Math.cos(a) * sd[1]; bp[i * 3 + 1] = 0.05 + sd[2] * (top - 0.06); bp[i * 3 + 2] = Math.sin(a) * sd[1]; }
      else { bp[i * 3 + 1] = -10; } }
    o.bubbles.geometry.attributes.position.needsUpdate = true;
  });
  return o;
}
function box(id, name, x, z, w, h, d, mat, extra) { const g = new THREE.Group(); g.position.set(x, 0.96, z); scene.add(g); const b = mesh(new THREE.BoxGeometry(w, h, d), mat || MAT.dark, 0, h / 2, 0, g);
  const o = Object.assign({ id, name, g, kind: 'box', parts: [b] }, extra || {}); regEq(o, [b]); return o; }
function regEq(o, meshes) { EQ[o.id] = o; meshes.forEach((m) => { m.userData.eq = o.id; clickables.push(m); }); }
function pipe(id, pts, r, color) {
  const curve = new THREE.CatmullRomCurve3(pts.map((p) => new THREE.Vector3(p[0], p[1], p[2])), false, 'catmullrom', 0.1);
  const cv = document.createElement('canvas'); cv.width = 64; cv.height = 8; const c = cv.getContext('2d'); c.fillStyle = '#ffffff'; c.fillRect(0, 0, 64, 8); c.fillStyle = 'rgba(0,0,0,.55)'; c.fillRect(0, 0, 22, 8);
  const tx = new THREE.CanvasTexture(cv); tx.wrapS = tx.wrapT = THREE.RepeatWrapping; tx.repeat.set(curve.getLength() * 6, 1);
  const m = mesh(new THREE.TubeGeometry(curve, 80, r, 12, false), new THREE.MeshStandardMaterial({ color: color || 0x93c5fd, map: tx, metalness: 0.2, roughness: 0.3, emissive: color || 0x0, emissiveIntensity: 0.15 }), 0, 0, 0);
  const shell = mesh(new THREE.TubeGeometry(curve, 80, r * 1.35, 12, false), MAT.glass); shell.renderOrder = 3;
  const o = { id, m, tx, speed: 0, curve }; anim.push((dt) => { tx.offset.x -= o.speed * dt; }); return o;
}
function valve(id, name, x, y, z) { const g = new THREE.Group(); g.position.set(x, y, z); scene.add(g);
  const body = mesh(new THREE.SphereGeometry(0.09, 16, 12), MAT.steel, 0, 0, 0, g); const stem = mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.16, 8), MAT.steel, 0, 0.1, 0, g);
  const wheel = mesh(new THREE.TorusGeometry(0.09, 0.015, 8, 24), new THREE.MeshStandardMaterial({ color: 0xdc2626, metalness: 0.3, roughness: 0.4, emissive: 0x7f1d1d, emissiveIntensity: 0.4 }), 0, 0.19, 0, g); wheel.rotation.x = Math.PI / 2;
  const o = { id, name, g, wheel, kind: 'valve' }; regEq(o, [body, wheel, stem]);
  anim.push((dt) => { const on = !!ST.valve[id]; o.wheel.material.color.setHex(on ? 0x16a34a : 0xdc2626); o.wheel.material.emissive.setHex(on ? 0x14532d : 0x7f1d1d); o.wheel.rotation.z += ((on ? Math.PI * 2 : 0) - o.wheel.rotation.z) * (1 - Math.exp(-dt * 3)); });
  return o; }
function bottle(mat, x, z, idx) { const info = L.materials[mat]; const g = new THREE.Group(); g.position.set(x, 0.96, z); scene.add(g);
  const pts = [new THREE.Vector2(0, 0), new THREE.Vector2(0.09, 0), new THREE.Vector2(0.1, 0.03), new THREE.Vector2(0.1, 0.24), new THREE.Vector2(0.05, 0.3), new THREE.Vector2(0.045, 0.36)];
  const gl = new THREE.Mesh(new THREE.LatheGeometry(pts, 24), MAT.glass); g.add(gl); const lq = mesh(new THREE.CylinderGeometry(0.085, 0.085, 0.2, 20), new THREE.MeshStandardMaterial({ color: new THREE.Color(info.color), transparent: true, opacity: 0.85 }), 0, 0.12, 0, g);
  if (info.haz) { const cv = document.createElement('canvas'); cv.width = cv.height = 64; const c = cv.getContext('2d'); c.translate(32, 32); c.rotate(Math.PI / 4); c.fillStyle = '#fff'; c.fillRect(-20, -20, 40, 40); c.strokeStyle = '#dc2626'; c.lineWidth = 6; c.strokeRect(-20, -20, 40, 40);
    c.rotate(-Math.PI / 4); c.fillStyle = '#111'; c.font = 'bold 30px sans-serif'; c.textAlign = 'center'; c.fillText('!', 0, 11);
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(cv), depthTest: true })); sp.scale.set(0.12, 0.12, 1); sp.position.set(0, 0.44, 0); g.add(sp); }
  const o = { id: 'bottle_' + mat, name: info.name, g, kind: 'bottle', mat }; regEq(o, [gl, lq]); return o; }

// ---------------------------------------------------------------- تخطيط المختبر حسب الطريقة
const V = L.process === 'viscose';
const dope = new THREE.Color(`rgb(${L.dope_rgb.join(',')})`);
let P = {}; // كائنات مسماة
if (ok3d) {
  bench(-8, 4.6, -2.2, 1.3); bench(-4.4, 8.4, 1.8, 1.6); bench(-8, -5.2, 1.8, 1.2);
  // رف المواد
  const mats = Object.keys(L.materials); mats.forEach((m, i) => bottle(m, -7.7 + (i % 6) * 0.42, 1.5 + Math.floor(i / 6) * 0.4, i));
  P.pulp = box('pulp', V ? 'صفائح لب السليلوز' : 'زغب القطن', -7, -2.2, 0.7, 0.25, 0.5, new THREE.MeshStandardMaterial({ color: 0xefe9dc, roughness: 0.9 }));
  for (let k = 0; k < 6; k++) mesh(new THREE.BoxGeometry(0.66, 0.012, 0.46), new THREE.MeshStandardMaterial({ color: 0xd8d0c0 }), 0, 0.04 * k + 0.03, 0, P.pulp.g);
  if (V) {
    P.steep = vessel('steep', 'حوض القلونة', -5.6, -2.2, 0.42, 0.75, { heater: true });
    P.press = box('press', 'مكبس ومفتت', -4.2, -2.2, 0.8, 0.5, 0.55, MAT.dark);
    P.pressRolls = [0, 1].map((k) => { const m = mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.5, 20), MAT.steel, -0.18 + k * 0.36, 0.62, 0, P.press.g); m.rotation.x = Math.PI / 2; return m; });
    P.aging = box('aging', 'خزانة التعتيق', -2.9, -2.2, 0.75, 1.0, 0.6, new THREE.MeshStandardMaterial({ color: 0x24324f, metalness: 0.6, roughness: 0.35, envMapIntensity: 0.5 }));
    P.agingScr = screen(P.aging.g, 0.5, 0.26, 0, 0.75, 0.31, 0); P.agingGlow = mesh(new THREE.BoxGeometry(0.6, 0.45, 0.02), new THREE.MeshStandardMaterial({ color: 0x111827, emissive: 0xff7a1a, emissiveIntensity: 0 }), 0, 0.32, 0.305, P.aging.g);
    // وعاء الزانثنة الدوّار
    const cg = new THREE.Group(); cg.position.set(-1.5, 0.96, -2.2); scene.add(cg); P.churn = { id: 'churn', name: 'وعاء الزانثنة الدوّار (مغلق)', g: cg, kind: 'churn', w: 0, crumbs: [] };
    mesh(new THREE.BoxGeometry(0.1, 0.7, 0.1), MAT.steel, -0.5, 0.35, 0, cg); mesh(new THREE.BoxGeometry(0.1, 0.7, 0.1), MAT.steel, 0.5, 0.35, 0, cg);
    const drum = new THREE.Group(); drum.position.y = 0.72; cg.add(drum); P.churn.drum = drum;
    const shell = mesh(new THREE.CylinderGeometry(0.36, 0.36, 0.86, 32, 1, true), new THREE.MeshPhysicalMaterial({ color: 0xc8d2e0, metalness: 0.9, roughness: 0.25, side: THREE.DoubleSide, transparent: true, opacity: 0.55 }), 0, 0, 0, drum); shell.rotation.z = Math.PI / 2;
    for (let k = 0; k < 40; k++) { const c = mesh(new THREE.SphereGeometry(0.035 + (k % 3) * 0.01, 8, 6), new THREE.MeshStandardMaterial({ color: 0xf1ead8, roughness: 0.8 }), (Math.random() - 0.5) * 0.7, (Math.random() - 0.5) * 0.4, (Math.random() - 0.5) * 0.4, drum); P.churn.crumbs.push(c); }
    P.churnScr = screen(cg, 0.5, 0.26, 0, 1.35, 0.1, 0); regEq(P.churn, [shell]);
  } else {
    P.reagent = vessel('reagent', 'وعاء كاشف شفايتزر', -5.2, -2.2, 0.42, 0.75, { stirrer: true });
  }
  P.dissolver = vessel('dissolver', V ? 'خزان الإذابة' : 'خزان الإذابة (مغلق)', V ? 0.1 : -3.0, -2.2, 0.5, 0.95, { stirrer: true, heater: true });
  P.visco = box('visco', 'مقياس اللزوجة الدوراني', V ? 1.2 : -1.8, -2.4, 0.42, 0.55, 0.4, new THREE.MeshStandardMaterial({ color: 0xdfe6f0, metalness: 0.3, roughness: 0.4 }));
  P.viscoScr = screen(P.visco.g, 0.36, 0.2, 0, 0.42, 0.205, 0); P.viscoSpindle = mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.4, 8), MAT.steel, 0.12, 0.85, 0.12, P.visco.g);
  P.deaer = vessel('deaer', 'مرشح ووعاء إزالة الفقاعات', V ? 2.6 : 0.2, -2.2, 0.38, 0.9, {});
  P.filterHousing = mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.5, 20), MAT.steel, (V ? 2.6 : 0.2) - 0.75, 1.25, -2.2);
  P.vFilter = valve('v_filter', 'صمام المرشح', (V ? 0.1 : -3.0) + 0.9, 1.25, -2.2);
  pipe('p1', [[(V ? 0.1 : -3.0) + 0.5, 1.1, -2.2], [(V ? 0.1 : -3.0) + 0.9, 1.25, -2.2], [(V ? 2.6 : 0.2) - 0.75, 1.25, -2.2], [(V ? 2.6 : 0.2) - 0.4, 1.6, -2.2]], 0.035, 0xffffff);
  P.p1 = null;
  // خط الغزل
  const xs = -3.6; // المضخة
  P.pump = box('pump', 'مضخة القياس (Gear pump)', xs, 1.8, 0.5, 0.35, 0.4, new THREE.MeshStandardMaterial({ color: 0x1d4ed8, metalness: 0.6, roughness: 0.35 }));
  P.gear = mesh(new THREE.CylinderGeometry(0.14, 0.14, 0.06, 12), MAT.steel, 0, 0.22, 0.22, P.pump.g); P.gear.rotation.x = Math.PI / 2;
  P.vSpin = valve('v_spin', 'صمام التغذية', xs - 0.6, 1.5, 1.8);
  P.feed = pipe('feed', [[V ? 2.6 : 0.2, 1.05, -1.75], [V ? 2.6 : 0.2, 0.3, -0.6], [xs - 0.6, 0.3, 0.6], [xs - 0.6, 1.5, 1.8], [xs - 0.25, 1.15, 1.8]], 0.04, 0xffffff);
  P.spinPipe = pipe('sp', [[xs + 0.25, 1.15, 1.8], [xs + 0.6, 1.7, 1.8], [-2.35, 1.7, 1.8], [-2.3, 1.45, 1.8]], 0.035, 0xffffff);
  P.gauge = { id: 'gauge', name: 'مقياس الضغط قبل الفوهة', kind: 'gauge' }; P.gaugeDial = dial(scene, 0.2, -2.9, 2.05, 1.8, 0, 'bar (مطلق)', Math.ceil(L.ranges.P[1]));
  const gaugeHit = mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.06, 20), MAT.steel, -2.9, 2.05, 1.76); gaugeHit.rotation.x = Math.PI / 2; regEq(P.gauge, [gaugeHit]);
  pipe('gpipe', [[-2.9, 1.72, 1.8], [-2.9, 1.86, 1.8]], 0.015, 0x94a3b8);
  // رأس الغزل
  const sg = new THREE.Group(); sg.position.set(-2.3, 1.38, 1.8); scene.add(sg);
  const head = mesh(new THREE.CylinderGeometry(0.11, 0.13, 0.12, 32), MAT.steel, 0, 0, 0, sg); const plate = mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.012, 32), new THREE.MeshStandardMaterial({ color: 0xe8c26a, metalness: 1, roughness: 0.2 }), 0, -0.065, 0, sg);
  P.spinneret = { id: 'spinneret', name: 'رأس الغزل (Spinneret)', g: sg, kind: 'spinneret' }; regEq(P.spinneret, [head, plate]);
  // حمام التخثير / قمع الغزل
  const bx0 = -2.1, bx1 = 1.6, bz = 1.8;
  if (V) {
    const bath = mesh(new THREE.BoxGeometry(bx1 - bx0 + 0.6, 0.35, 0.55), MAT.glass, (bx0 + bx1) / 2 - 0.3, 1.14, bz); bath.renderOrder = 2;
    P.bathLiq = mesh(new THREE.BoxGeometry(bx1 - bx0 + 0.55, 0.28, 0.5), new THREE.MeshPhysicalMaterial({ color: 0xbae6fd, transparent: true, opacity: 0.0, roughness: 0.1 }), (bx0 + bx1) / 2 - 0.3, 1.11, bz);
    const be = new THREE.LineSegments(new THREE.EdgesGeometry(bath.geometry), new THREE.LineBasicMaterial({ color: 0x9ff3ff, transparent: true, opacity: 0.7 })); be.position.copy(bath.position); scene.add(be);
    P.bath = { id: 'bath', name: 'حمام التخثير والتجديد', kind: 'bath' }; regEq(P.bath, [bath, P.bathLiq]);
  } else {
    const fpts = [new THREE.Vector2(0.03, 0), new THREE.Vector2(0.05, 0.05), new THREE.Vector2(0.35, 0.9), new THREE.Vector2(0.38, 0.95)];
    const fun = new THREE.Mesh(new THREE.LatheGeometry(fpts, 40), MAT.glass); fun.position.set(-2.3, 0.4, bz); scene.add(fun); fun.renderOrder = 2;
    const fr2 = new THREE.Mesh(new THREE.TorusGeometry(0.38, 0.01, 6, 48), new THREE.MeshBasicMaterial({ color: 0x9ff3ff })); fr2.rotation.x = Math.PI / 2; fr2.position.set(-2.3, 1.35, bz); scene.add(fr2);
    P.bathLiq = new THREE.Mesh(new THREE.LatheGeometry([new THREE.Vector2(0.025, 0.02), new THREE.Vector2(0.045, 0.06), new THREE.Vector2(0.32, 0.86)], 40), new THREE.MeshPhysicalMaterial({ color: 0xa5f3fc, transparent: true, opacity: 0.0, side: THREE.DoubleSide }));
    P.bathLiq.position.copy(fun.position); scene.add(P.bathLiq); mesh(new THREE.BoxGeometry(0.06, 0.9, 0.06), MAT.steel, -2.75, 0.85, bz);
    P.bath = { id: 'bath', name: 'قمع الغزل (ماء دافئ – غزل مع الشد)', kind: 'bath' }; regEq(P.bath, [fun]);
  }
  P.bathScr = screen(scene, 0.5, 0.26, V ? 1.2 : -1.6, 1.75, bz - 0.55, 0);
  // الخيوط: مسار من رأس الغزل عبر الحمام/القمع إلى بكرات السحب
  const NF = 12; P.fil = []; const NSEG = 70;
  for (let k = 0; k < NF; k++) {
    const pts = []; for (let i = 0; i <= NSEG; i++) { const f = i / NSEG; let x, y, z = bz - 0.06 + (k % 4) * 0.04, xo = ((k / 4) | 0) * 0.04 - 0.04;
      if (V) { x = -2.3 + xo + f * (bx1 + 0.85 - (-2.3)); y = f < 0.08 ? 1.31 - f / 0.08 * 0.3 : (f < 0.85 ? 1.01 + Math.sin((f - 0.08) / 0.77 * Math.PI) * 0.0 : 1.01 + (f - 0.85) / 0.15 * 0.45); }
      else { x = -2.3 + xo * (1 - Math.min(1, f * 2)) + (f > 0.5 ? (f - 0.5) / 0.5 * (bx1 + 0.85 + 2.3) : 0); y = f <= 0.5 ? 1.31 - f / 0.5 * 0.9 : 0.41 + (f - 0.5) / 0.5 * 1.05; z = bz + (k % 4 - 1.5) * 0.04 * (1 - Math.min(1, f * 2)); }
      pts.push(x, y, z); }
    const vv = []; for (let i = 0; i < pts.length; i += 3) vv.push(new THREE.Vector3(pts[i], pts[i + 1], pts[i + 2]));
    const RAD = 4, geo = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(vv), NSEG, 0.0065, RAD, false);
    const cols = new Float32Array(geo.attributes.position.count * 3); geo.setAttribute('color', new THREE.BufferAttribute(cols, 3));
    const line = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.35, metalness: 0.1, emissive: 0x2ee6d6, emissiveIntensity: 0.12 }));
    line.visible = false; scene.add(line); P.fil.push({ line, cols, n: NSEG + 1, rad: RAD + 1 });
  }
  // البكرات والغسل والتجفيف واللف
  P.godets = [bx1 + 0.85, bx1 + 1.55].map((x, k) => { const m = mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.36, 32), MAT.steel, x, 1.46, bz); m.rotation.x = Math.PI / 2; return m; });
  const gHit = { id: 'godets', name: 'بكرات السحب (Godets)', kind: 'godets' }; regEq(gHit, P.godets);
  P.wash = vessel('wash', V ? 'حوض الغسل' : 'حمام حمضي مخفف ثم غسل', bx1 + 2.4, bz, 0.34, 0.4, {});
  P.dryer = box('dryer', 'المجفف', bx1 + 3.4, bz, 0.7, 0.6, 0.6, new THREE.MeshStandardMaterial({ color: 0x3a2a24, metalness: 0.5, roughness: 0.4, emissive: 0xff6a1a, emissiveIntensity: 0 }));
  P.winderG = new THREE.Group(); P.winderG.position.set(bx1 + 4.5, 1.46, bz); scene.add(P.winderG);
  P.bobbin = mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.34, 24), new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.5 }), 0, 0, 0, P.winderG); P.bobbin.rotation.x = Math.PI / 2;
  mesh(new THREE.BoxGeometry(0.4, 0.5, 0.5), MAT.dark, 0, -0.27, -0.05, P.winderG);
  P.winder = { id: 'winder', name: 'بكرة اللف', kind: 'winder' }; regEq(P.winder, [P.bobbin]);
  P.yarn = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(bx1 + 1.55, 1.46, bz), new THREE.Vector3(bx1 + 2.4, 1.3, bz), new THREE.Vector3(bx1 + 3.4, 1.4, bz), new THREE.Vector3(bx1 + 4.5, 1.46, bz)]),
    new THREE.LineBasicMaterial({ color: 0xe6f1ff })); P.yarn.visible = false; scene.add(P.yarn);
  // المجهر
  const mg = new THREE.Group(); mg.position.set(bx1 + 5.6, 0.96, bz - 0.2); scene.add(mg);
  const mb = mesh(new THREE.BoxGeometry(0.4, 0.06, 0.5), MAT.dark, 0, 0.03, 0, mg); const arm = mesh(new THREE.BoxGeometry(0.08, 0.6, 0.12), MAT.dark, 0, 0.33, -0.15, mg);
  const tube = mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.35, 16), new THREE.MeshStandardMaterial({ color: 0xf1f5f9, metalness: 0.4, roughness: 0.3 }), 0, 0.55, 0, mg); tube.rotation.x = 0.35;
  mesh(new THREE.BoxGeometry(0.3, 0.02, 0.25), MAT.steel, 0, 0.3, 0, mg);
  P.scope = { id: 'scope', name: 'المجهر الضوئي', kind: 'scope' }; regEq(P.scope, [mb, arm, tube]);
}

// ============================================================ الكاميرا والتحكم
const CAMS = {
  overview: [[0.6, 9.5, 11.5], [0.3, 0.8, 0]], chem: [[-3.6, 3.0, 2.2], [-3.4, 1.1, -2.2]], dope: [[V ? 1.4 : -1.4, 2.6, 0.9], [V ? 1.3 : -1.4, 1.3, -2.2]],
  spin: [[-1.6, 1.9, 3.3], [-2.4, 1.3, 1.8]], bath: [[0.6, 2.9, 5.0], [-0.5, 1.05, 1.8]], fiber: [[3.6, 2.2, 4.0], [3.7, 1.3, 1.8]],
};
const CTL = { tgt: new THREE.Vector3(), r: 12, th: 0.2, ph: 1.0, tween: null };
function setCam(key, instant) { const [p, t] = CAMS[key] || CAMS.overview; const pos = new THREE.Vector3(...p), tg = new THREE.Vector3(...t);
  const off = pos.clone().sub(tg), r = off.length(), th = Math.atan2(off.x, off.z), ph = Math.acos(clamp(off.y / r, -1, 1));
  if (instant || reduce) { CTL.tgt.copy(tg); CTL.r = r; CTL.th = th; CTL.ph = ph; CTL.tween = null; }
  else CTL.tween = { t: 0, from: { tg: CTL.tgt.clone(), r: CTL.r, th: CTL.th, ph: CTL.ph }, to: { tg, r, th, ph } };
  document.querySelectorAll('.cam').forEach((b) => b.classList.toggle('on', b.dataset.c === key)); }
function applyCam() { const s = Math.sin(CTL.ph); cam.position.set(CTL.tgt.x + CTL.r * s * Math.sin(CTL.th), CTL.tgt.y + CTL.r * Math.cos(CTL.ph), CTL.tgt.z + CTL.r * s * Math.cos(CTL.th)); cam.lookAt(CTL.tgt); }
if (ok3d) {
  setCam('overview', true);
  const el = R.domElement; let drag = null, pinch = null, moved = 0;
  el.addEventListener('contextmenu', (e) => e.preventDefault());
  el.addEventListener('pointerdown', (e) => { drag = { x: e.clientX, y: e.clientY, b: e.button, sh: e.shiftKey }; moved = 0; el.setPointerCapture(e.pointerId); CTL.tween = null; });
  el.addEventListener('pointermove', (e) => { if (!drag || pinch) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.x = e.clientX; drag.y = e.clientY; moved += Math.abs(dx) + Math.abs(dy);
    if (drag.b === 2 || drag.sh) { const right = new THREE.Vector3().subVectors(cam.position, CTL.tgt).cross(cam.up).normalize(); CTL.tgt.addScaledVector(right, dx * 0.004 * CTL.r / 6); CTL.tgt.y += dy * 0.004 * CTL.r / 6; }
    else { CTL.th -= dx * 0.006; CTL.ph = clamp(CTL.ph - dy * 0.006, 0.15, 1.5); } });
  el.addEventListener('pointerup', (e) => { if (drag && moved < 6) pick(e); drag = null; });
  el.addEventListener('wheel', (e) => { e.preventDefault(); CTL.r = clamp(CTL.r * Math.exp(e.deltaY * 0.0012), 0.8, 24); CTL.tween = null; }, { passive: false });
  el.addEventListener('touchstart', (e) => { if (e.touches.length === 2) pinch = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY); }, { passive: true });
  el.addEventListener('touchmove', (e) => { if (e.touches.length === 2 && pinch) { const d = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY); CTL.r = clamp(CTL.r * pinch / d, 0.8, 24); pinch = d; } }, { passive: true });
  el.addEventListener('touchend', () => { pinch = null; });
}
const ray = ok3d ? new THREE.Raycaster() : null;
function pick(e) { const rc = R.domElement.getBoundingClientRect(); const m = new THREE.Vector2(((e.clientX - rc.left) / rc.width) * 2 - 1, -((e.clientY - rc.top) / rc.height) * 2 + 1);
  ray.setFromCamera(m, cam); const hit = ray.intersectObjects(clickables, false)[0]; if (hit) selectEq(hit.object.userData.eq, false); }

// ============================================================ لوحة الجهاز المختار
function selectEq(id, focus) {
  ST.sel = id; const o = EQ[id]; if (!o) return; const s = S[ST.si], box = $('eqp'); $('eqwrap').classList.remove('hide'); markAction('inspect', id);
  if (focus && ok3d && o.g) { const p = new THREE.Vector3(); o.g.getWorldPosition(p); CTL.tween = { t: 0, from: { tg: CTL.tgt.clone(), r: CTL.r, th: CTL.th, ph: CTL.ph }, to: { tg: p.clone().add(new THREE.Vector3(0, 0.5, 0)), r: 3.2, th: CTL.th, ph: 1.1 } }; }
  let h = `<h3>${esc(o.name)}</h3>`;
  const need = s.actions.filter((a) => a.eq === id);
  if (o.kind === 'bottle') { const info = L.materials[o.mat]; h += `<p>${info.haz ? '⚠️ ' + esc(L.hazards[info.haz]) : 'مادة غير خطرة في هذا السياق.'}</p><p class="mut">اختر الوعاء ثم «إضافة مادة» لنقلها.</p>`; }
  if (o.kind === 'vessel' || o.kind === 'churn' || o.kind === 'bath') {
    h += `<div class="row"><button data-act="lid">${ST.lid[id] ? 'إغلاق الغطاء' : 'فتح الغطاء'}</button></div>`;
    h += `<label>إضافة مادة<select id="matSel">${Object.entries(L.materials).map(([k, m]) => `<option value="${k}">${esc(m.name)}</option>`).join('')}</select></label><button data-act="add">⤵ إضافة إلى الوعاء</button>`;
  }
  if (EQ[id] && (EQ[id].stirrer || o.kind === 'churn')) h += `<div class="row"><button data-act="stir">${ST.stir[id] ? '⏹ إيقاف التحريك' : '⟳ تشغيل التحريك'}</button></div>`;
  const tk = tempKeyFor(id);
  if (tk) { const sp = ST.sp[tk.key]; h += `<label>درجة الحرارة المضبوطة: <b id="tv">${sp.toFixed(1)}</b> °C<input type="range" id="tset" min="${tk.min}" max="${tk.max}" step="0.5" value="${sp}"></label>
     <p class="mut">القيم ضمن النطاق المحسوب مسبقاً (${tk.min.toFixed(0)}–${tk.max.toFixed(0)} °C) تُستوفى خطياً بين نقاط محسوبة.</p><button data-act="heat">✓ تطبيق الحرارة</button>`; }
  if (o.kind === 'valve') h += `<div class="row"><button data-act="valve">${ST.valve[id] ? 'إغلاق الصمام' : 'فتح الصمام'}</button></div>`;
  if (id === 'pump' || id === 'gauge' || id === 'spinneret') {
    const sp = S.find((x) => x.id === 'spin').flow; const fr = sp.flow.rows, pr = sp.press.rows, tr = sp.temp.rows;
    h += `<div class="seg"><button data-fm="flow" class="${ST.flow.mode === 'flow' ? 'on' : ''}">تحكم بالتدفق</button><button data-fm="pressure" class="${ST.flow.mode === 'pressure' ? 'on' : ''}">تحكم بالضغط</button></div>`;
    if (ST.flow.mode === 'flow') h += `<label>التدفق لكل ثقب: <b id="qv">${(ST.flow.Q ?? sp.base.Q).toFixed(4)}</b> mL/min<input type="range" id="qset" min="${fr[0].x}" max="${fr[fr.length - 1].x}" step="0.001" value="${ST.flow.Q ?? sp.base.Q}"></label>`;
    else h += `<label>ضغط التغذية (مقاس): <b id="pv">${(ST.flow.P ?? sp.base.Pg).toFixed(2)}</b> bar<input type="range" id="pset" min="${pr[0].x}" max="${pr[pr.length - 1].x}" step="0.01" value="${ST.flow.P ?? sp.base.Pg}"></label>`;
    h += `<label>حرارة المحلول: <b id="dtv">${(ST.flow.T ?? S.find((x) => x.id === 'spin').T.base).toFixed(1)}</b> °C<input type="range" id="dtset" min="${tr[0].x}" max="${tr[tr.length - 1].x}" step="0.5" value="${ST.flow.T ?? S.find((x) => x.id === 'spin').T.base}"></label>`;
    h += `<button data-act="pump">${ST.measure.pump ? '⏹ إيقاف المضخة' : '▶ تشغيل المضخة'}</button>`;
  }
  if (['steep', 'dissolver', 'deaer', 'visco', 'gauge', 'churn', 'aging', 'scope', 'reagent'].includes(id)) h += `<div class="row"><button data-act="measure">${ST.measure[id] ? 'إيقاف القياس' : '📟 تشغيل جهاز القياس'}</button></div>`;
  if (id === 'scope') h += `<div class="row"><button data-act="openscope">🔬 فتح المجهر</button></div>`;
  if (['press', 'aging', 'bath', 'winder', 'wash'].includes(id) || need.some((a) => a.a === 'run')) h += `<div class="row"><button data-act="run">▶ تشغيل الجهاز</button></div>`;
  if (o.kind === 'bottle') h += '';
  h += need.length ? `<div class="need">مطلوب في هذه المرحلة: ${need.map((a) => esc(actText(a))).join('، ')}</div>` : `<div class="mut">لا يوجد إجراء مطلوب على هذا الجهاز في المرحلة الحالية.</div>`;
  box.innerHTML = h;
  box.querySelectorAll('[data-act]').forEach((b) => b.onclick = () => doAct(b.dataset.act, id));
  box.querySelectorAll('[data-fm]').forEach((b) => b.onclick = () => { ST.flow.mode = b.dataset.fm; ST.flow.last = b.dataset.fm; logEv('نمط التحكم: ' + b.textContent); selectEq(id); });
  const ts = $('tset'); if (ts) ts.oninput = () => { $('tv').textContent = (+ts.value).toFixed(1); };
  const qs = $('qset'); if (qs) qs.oninput = () => { ST.flow.Q = +qs.value; ST.flow.last = 'flow'; $('qv').textContent = ST.flow.Q.toFixed(4); };
  const ps = $('pset'); if (ps) ps.oninput = () => { ST.flow.P = +ps.value; ST.flow.last = 'pressure'; $('pv').textContent = ST.flow.P.toFixed(2); };
  const ds = $('dtset'); if (ds) ds.oninput = () => { ST.flow.T = +ds.value; ST.flow.last = 'temp'; $('dtv').textContent = ST.flow.T.toFixed(1); };
}
function tempKeyFor(id) { // يبحث عن مرحلة تستخدم هذا الجهاز ولها مسح حرارة محسوب
  const s = S[ST.si]; const cands = [s, ...S].filter((x) => x.T && x.T.key && (x.eq === id || (id === 'churn' && x.id === 'xanth') || (id === 'aging' && x.id === 'aging')));
  for (const x of cands) { const g = x.sweep && x.sweep.key === x.T.key ? x.sweep.grid : (x.V && x.V.grid && x.V.grid.length > 1 ? x.V.grid : null);
    if (g) return { key: x.T.key, min: g[0], max: g[g.length - 1] }; }
  return null;
}
function doAct(act, id) {
  const o = EQ[id];
  if (act === 'lid') { ST.lid[id] = !ST.lid[id]; logEv(`${ST.lid[id] ? 'فتح' : 'إغلاق'} غطاء ${o.name}`); selectEq(id); return; }
  if (act === 'add') { const mat = $('matSel').value; const info = L.materials[mat];
    if (o.kind !== 'churn' && o.kind !== 'bath' && !ST.lid[id]) { toast('افتح الغطاء أولاً.'); return; }
    const need = S[ST.si].actions.find((a) => a.a === 'add' && a.eq === id && a.mat === mat);
    if (!need && !ST.free) { toast(`«${info.name}» ليست مطلوبة في ${o.name} في هذه المرحلة.`); logEv(`محاولة إضافة ${info.name} إلى ${o.name} – غير مطلوبة الآن`, 'warn'); return; }
    if (info.haz) toast('⚠️ ' + L.hazards[info.haz]);
    pour(id, mat); ST.added[id + ':' + mat] = 1; logEv(`إضافة ${info.name} إلى ${o.name}`); markAction('add', id, mat); selectEq(id); return; }
  if (act === 'stir') { ST.stir[id] = !ST.stir[id]; logEv(`${ST.stir[id] ? 'تشغيل' : 'إيقاف'} التحريك في ${o.name}`); if (ST.stir[id]) markAction('stir', id); selectEq(id); return; }
  if (act === 'heat') { const tk = tempKeyFor(id); const v = +$('tset').value; ST.sp[tk.key] = v; logEv(`ضبط حرارة ${o.name} على ${v.toFixed(1)} °C`); markAction('heat', id); selectEq(id); return; }
  if (act === 'valve') { ST.valve[id] = !ST.valve[id]; logEv(`${ST.valve[id] ? 'فتح' : 'إغلاق'} ${o.name}`); if (ST.valve[id]) markAction('valve', id); selectEq(id); return; }
  if (act === 'pump') { ST.measure.pump = !ST.measure.pump; logEv(`${ST.measure.pump ? 'تشغيل' : 'إيقاف'} مضخة القياس`); if (ST.measure.pump) markAction('pump', 'pump'); selectEq(id); return; }
  if (act === 'measure') { ST.measure[id] = !ST.measure[id]; logEv(`${ST.measure[id] ? 'تشغيل' : 'إيقاف'} القياس: ${o.name}`); if (ST.measure[id]) markAction('measure', id); selectEq(id); return; }
  if (act === 'run') { logEv('تشغيل ' + o.name); markAction('run', id); if (ready()) { ST.run = true; setRunUI(); } return; }
  if (act === 'openscope') { setLevel('scope'); markAction('measure', 'scope'); }
}
function pour(id, mat) { const o = EQ[id]; if (!o || !o.liq) return; const info = L.materials[mat];
  if (info.kind === 'liquid') { o.tlevel = Math.min(0.92, (o.tlevel || 0) + 0.45); if (o.tlevel < 0.3) o.tlevel = 0.45; o.tcolor.set(info.color); }
  else { o.tlevel = Math.max(o.tlevel, 0.5); }
  o.nb = 60; setTimeout(() => { o.nb = 8; }, 1600);
}

// ============================================================ ربط القيم المحسوبة بالمشهد
function cur() { // القيم الحالية للمرحلة (من السلاسل المحسوبة أو مسوحاتها)
  const s = S[ST.si], u = ST.u; let X = s.X ? sample(s.X.s, u) : null, chartY = s.chart ? s.chart.y : null, T = null, P = null, Vv = null, extra = {};
  if (s.T) { T = s.T.key ? ST.sp[s.T.key] : s.T.base; }
  if (s.sweep && s.T && s.T.key === s.sweep.key) { const idx = interpGrid(s.sweep.grid, ST.sp[s.sweep.key]); X = sample(blendSeries(s.sweep.X, idx), u); chartY = blendSeries(s.sweep.chart, idx); }
  if (s.P != null && typeof s.P === 'number') P = s.P;
  if (s.V) { Vv = s.V.base; if (s.V.grid && s.V.grid.length > 1 && s.T && s.T.key) { const idx = interpGrid(s.V.grid, ST.sp[s.T.key]); Vv = lerp(s.V.vals[idx[0]], s.V.vals[idx[1]], idx[2]); } }
  if (s.id === 'spin') { const F = s.flow; let row = F.base, note = '';
    if (ST.flow.last === 'flow' && ST.flow.Q != null) row = rowsInterp(F.flow.rows, ST.flow.Q);
    else if (ST.flow.last === 'pressure' && ST.flow.P != null) row = rowsInterp(F.press.rows, ST.flow.P);
    else if (ST.flow.last === 'temp' && ST.flow.T != null) row = rowsInterp(F.temp.rows, ST.flow.T);
    if ([ST.flow.Q, ST.flow.P, ST.flow.T].filter((v) => v != null).length > 1) note = 'تُعرض نتيجة آخر عنصر تم تغييره فقط (مسوحات أحادية المتغير). للجمع أعد الحساب من لوحة التحكم.';
    const ru = clamp(u * 3, 0, 1) * (ST.measure.pump || ST.free ? 1 : 0);
    P = 1.01325 + (row.Pb - 1.01325) * ru; Vv = row.eta; X = row.v0 * ru; T = ST.flow.T ?? s.T.base; extra = { row, note, ru };
    chartY = F.flow.rows.map((r) => r.Pb); }
  if (s.id === 'regen' && s.reg) extra.reg = sample(s.reg, u);
  return { s, u, X, T, P, V: Vv, chartY, extra };
}
let tDisp = null;
function applyScene(c, dt, t) {
  if (!ok3d) return; const s = c.s, id = s.id;
  // الحرارة المعروضة: استجابة من الدرجة الأولى نحو نقطة الضبط (تأخر المبادل الحراري – توضيحي)
  if (c.T != null) { tDisp = tDisp == null ? 20 : tDisp + (c.T - tDisp) * (reduce ? 1 : 1 - Math.exp(-dt / 2.5)); } else tDisp = null;
  const heatOn = (eq) => (eq.heater ? (eq.heat = c.T != null && s.eq === eq.id ? clamp((tDisp - 20) / 40, 0, 1) * 2.2 : 0) : 0);
  ['steep', 'dissolver', 'reagent', 'deaer', 'wash'].forEach((k) => { const e = EQ[k]; if (!e) return; heatOn(e); e.stirW = ST.stir[k] ? (k === 'dissolver' && c.V ? 9 / Math.pow(Math.max(c.V, 0.01), 0.3) : 7) : 0; e.swirl = ST.stir[k] ? e.stirW * 0.12 : 0; });
  // ألوان وحالات السوائل حسب المرحلة (مرتبطة بالقيم المحسوبة)
  if (V) {
    if (id === 'alkali' && P.steep) { const conv = (c.X || 0) / 100; P.steep.nb = ST.run ? 10 + 30 * (1 - conv) : P.steep.nb; }
    if ((id === 'xanth' || id === 'xcell') && P.churn) { const gmax = S.find((x) => x.id === 'xanth').gmax || 50; const g = id === 'xanth' ? (c.X || 0) : sample(S.find((x) => x.id === 'xanth').X.s, 1);
      const col = new THREE.Color(0xf1ead8).lerp(new THREE.Color(0xe8861e), clamp(g / gmax, 0, 1)); P.churn.crumbs.forEach((m) => m.material.color.copy(col)); }
    if (id === 'aging' && P.agingGlow) P.agingGlow.material.emissiveIntensity = ST.run ? clamp(((ST.sp.aging_temp || 28) - 15) / 40, 0, 1) : 0;
    if (P.churn) { const w = ST.stir.churn ? 1.6 : 0; P.churn.w += (w - P.churn.w) * (1 - Math.exp(-dt * 2)); P.churn.drum.rotation.x += P.churn.w * dt; }
    if (P.pressRolls) P.pressRolls.forEach((m, k) => { m.rotation.y += (id === 'press' && ST.run ? 3 : 0) * dt * (k ? -1 : 1); });
  }
  if (P.dissolver && (id === 'dope' || id === 'dissolve')) { P.dissolver.tcolor.copy(V ? new THREE.Color(0xd97706) : new THREE.Color(0x1e40af)).lerp(new THREE.Color(0xf5f5f4), 1 - clamp((c.X || 0) / 100, 0, 1) * 0.85);
    P.dissolver.foamT = ST.stir.dissolver ? 0.55 : 0.2; P.dissolver.nb = ST.stir.dissolver ? 40 : 10; }
  if (!V && P.reagent && id === 'reagent') { P.reagent.tcolor.copy(new THREE.Color(0x7dd3fc).lerp(new THREE.Color(0x1e3a8a), clamp((c.X || 0) / 100, 0, 1))); }
  if (P.deaer && id === 'filter') { const on = ST.valve.v_filter; if (on) { P.deaer.tlevel = 0.8; P.deaer.tcolor.copy(V ? new THREE.Color(0xd97706) : new THREE.Color(0x1e3a8a)); }
    P.deaer.nb = on ? 70 * (1 - ST.u) : 0; P.deaer.foamT = on ? 0.6 * (1 - ST.u) : 0; P.deaer.bubbleSp = 1.6; }
  // الأنابيب: سرعة الشريط ∝ التدفق المحسوب (مقياس عرض)
  const pumpOn = (id === 'spin' && (ST.measure.pump || ST.free)) || ST.si > S.findIndex((x) => x.id === 'spin');
  const qRel = c.extra.row ? c.extra.row.Q / S.find((x) => x.id === 'spin').flow.base.Q : 1;
  if (P.feed) P.feed.speed = (pumpOn && (ST.valve.v_spin || ST.free || ST.si > S.findIndex((x) => x.id === 'spin'))) ? 0.6 * qRel : 0;
  if (P.spinPipe) P.spinPipe.speed = pumpOn ? 0.8 * qRel : 0;
  if (P.gear) P.gear.rotation.y += (pumpOn ? 6 * qRel : 0) * dt;
  if (P.gaugeDial) P.gaugeDial.draw(id === 'spin' ? c.P : (ST.si > S.findIndex((x) => x.id === 'spin') ? S.find((x) => x.id === 'spin').P : 1.01325), ST.measure.gauge || ST.si >= S.findIndex((x) => x.id === 'spin'));
  // الحمام والخيوط: ألوان على طول الخيط من ملف التخثر المحسوب
  const iSpin = S.findIndex((x) => x.id === 'spin'), iReg = S.findIndex((x) => x.id === 'regen');
  const showF = ST.si > iSpin || (ST.si === iSpin && pumpOn);
  if (P.bathLiq) P.bathLiq.material.opacity += ((ST.added['bath:bath'] || ST.added['bath:water_warm'] || ST.si > iReg || ST.free ? 0.22 : 0) - P.bathLiq.material.opacity) * (1 - Math.exp(-dt * 2));
  const coagS = S[iReg].sweep && S[iReg].T ? blendSeries(S[iReg].sweep.X, interpGrid(S[iReg].sweep.grid, ST.sp.bath_temp ?? S[iReg].T.base)) : S[iReg].X.s;
  const reach = ST.si < iReg ? (ST.si === iSpin ? clamp(ST.u * 1.5, 0, 0.1) : 0) : (ST.si === iReg ? 0.1 + 0.9 * ST.u : 1);
  P.fil.forEach((f) => { f.line.visible = showF; if (!showF) return; for (let i = 0; i < f.n; i++) { const fr = i / (f.n - 1); let col;
      if (fr > reach) { col = [0.01, 0.02, 0.05]; }
      else { const cc = clamp((sample(coagS, clamp(fr / 0.85, 0, 1)) || 0) / 100, 0, 1); const a = [L.dope_rgb[0] / 255, L.dope_rgb[1] / 255, L.dope_rgb[2] / 255];
        const end = (!V && ST.si < S.findIndex((x) => x.id === 'decopper')) ? [0.55, 0.7, 1] : [0.92, 0.97, 1]; col = [lerp(a[0], end[0], cc), lerp(a[1], end[1], cc), lerp(a[2], end[2], cc)]; }
      for (let j = 0; j < f.rad; j++) { const q = (i * f.rad + j) * 3; f.cols[q] = col[0]; f.cols[q + 1] = col[1]; f.cols[q + 2] = col[2]; } } f.line.geometry.attributes.color.needsUpdate = true; });
  const vt = ST.si >= iReg ? 1 : 0; P.godets.forEach((g, k) => { g.rotation.y += vt * (k ? 3.2 : 2.4) * dt; });
  const iFin = S.findIndex((x) => x.id === 'finish'); P.yarn.visible = ST.si >= iFin - (V ? 0 : 1);
  if (ST.si === iFin) { P.bobbin.scale.set(1 + ST.u * 1.6, 1, 1 + ST.u * 1.6); P.bobbin.rotation.y += 8 * dt; P.dryer.parts[0].material.emissiveIntensity = 0.35; P.wash.tlevel = 0.7; P.wash.nb = 30; }
  // الشاشات
  const fmt = (v, d) => v == null ? '—' : (Math.abs(v) >= 100 ? v.toFixed(0) : v.toFixed(d));
  if (P.steep) P.steep.scr.draw('حرارة / تحويل', id === 'alkali' ? `${fmt(tDisp, 1)}° · ${fmt(c.X, 0)}%` : fmt(tDisp, 1), id === 'alkali' ? '°C · التحويل' : '°C', ST.measure.steep && id === 'alkali');
  if (P.agingScr) P.agingScr.draw('DP / حرارة', id === 'aging' ? `${fmt(c.X, 0)}` : '', `DP @ ${fmt(ST.sp.aging_temp, 0)} °C`, id === 'aging' && ST.run);
  if (P.churnScr) P.churnScr.draw('قيمة γ', (id === 'xanth' || id === 'xcell') ? fmt(id === 'xanth' ? c.X : sample(S.find((x) => x.id === 'xanth').X.s, 1), 1) : '', 'زانثات / 100 AGU', (id === 'xanth' || id === 'xcell'));
  if (P.dissolver) P.dissolver.scr.draw('الحرارة', fmt(tDisp, 1), '°C', ST.measure.dissolver);
  if (P.reagent) P.reagent.scr.draw('تكوّن المعقد', fmt(c.X, 0), '% (تمثيل)', id === 'reagent');
  if (P.viscoScr) P.viscoScr.draw('η₀', fmt(c.V ?? S.find((x) => x.id === 'spin').V.base, 2), 'Pa·s', ST.measure.visco || ST.measure.dissolver && (id === 'dope' || id === 'dissolve'));
  if (P.viscoSpindle) P.viscoSpindle.rotation.y += (ST.measure.visco ? 4 : 0) * dt;
  if (P.deaer) P.deaer.scr.draw(V ? 'النضج' : 'DP', id === 'filter' ? fmt(c.X, 0) : '', V ? '%' : 'DP', ST.measure.deaer && id === 'filter');
  if (P.bathScr) P.bathScr.draw('التخثر · الحرارة', id === 'regen' ? `${fmt(c.X, 0)}% · ${fmt(tDisp, 0)}°` : '', '% · °C', id === 'regen');
}

// ============================================================ الشريط السفلي: المؤشرات والمنحنى
function Gauge(cv, conf) { this.cv = cv; this.ctx = cv.getContext('2d'); this.c = conf; this.v = conf.min; this.tg = null; }
Gauge.prototype.draw = function () {
  const c = this.ctx, W2 = this.cv.width, H2 = this.cv.height, cx = W2 / 2, cy = H2 * 0.58, Rr = Math.min(W2, H2 * 1.25) * 0.4, a0 = Math.PI * 0.75, sw = Math.PI * 1.5;
  c.clearRect(0, 0, W2, H2); const g = this.c, rng = g.max - g.min || 1, f = clamp((this.v - g.min) / rng, 0, 1), idle = this.tg === null;
  c.lineCap = 'round'; c.lineWidth = 9; c.strokeStyle = 'rgba(255,255,255,.07)'; c.beginPath(); c.arc(cx, cy, Rr, a0, a0 + sw); c.stroke();
  for (let k = 0; k <= 20; k++) { const a = a0 + sw * k / 20, big = k % 5 === 0; c.strokeStyle = big ? 'rgba(230,241,255,.6)' : 'rgba(230,241,255,.2)'; c.lineWidth = big ? 2 : 1;
    c.beginPath(); c.moveTo(cx + (Rr - 11) * Math.cos(a), cy + (Rr - 11) * Math.sin(a)); c.lineTo(cx + (Rr - (big ? 21 : 16)) * Math.cos(a), cy + (Rr - (big ? 21 : 16)) * Math.sin(a)); c.stroke(); }
  if (!idle) { const gr = c.createLinearGradient(cx - Rr, cy, cx + Rr, cy); gr.addColorStop(0, '#2ee6d6'); gr.addColorStop(0.6, '#3b82f6'); gr.addColorStop(1, '#a78bfa');
    c.strokeStyle = gr; c.lineWidth = 9; c.shadowColor = '#2ee6d6'; c.shadowBlur = 14; c.beginPath(); c.arc(cx, cy, Rr, a0, a0 + sw * f); c.stroke(); c.shadowBlur = 0;
    const a = a0 + sw * f; c.strokeStyle = '#ff4d6d'; c.lineWidth = 3; c.shadowColor = '#ff4d6d'; c.shadowBlur = 10; c.beginPath(); c.moveTo(cx, cy); c.lineTo(cx + (Rr - 6) * Math.cos(a), cy + (Rr - 6) * Math.sin(a)); c.stroke(); c.shadowBlur = 0; }
  c.fillStyle = '#0b1736'; c.beginPath(); c.arc(cx, cy, 7, 0, 7); c.fill();
  c.textAlign = 'center'; c.fillStyle = idle ? 'rgba(138,164,200,.6)' : '#fff'; c.font = '800 22px Cairo,sans-serif';
  c.fillText(idle ? '—' : (Math.abs(this.v) >= 100 ? this.v.toFixed(0) : Math.abs(this.v) >= 10 ? this.v.toFixed(1) : this.v.toFixed(Math.abs(this.v) < 1 ? 3 : 2)), cx, cy + Rr * 0.66);
  c.font = '11px Cairo,sans-serif'; c.fillStyle = '#8aa4c8'; c.fillText(g.unit, cx, cy + Rr * 0.66 + 15); };
Gauge.prototype.step = function (dt) { if (this.tg !== null) this.v += (this.tg - this.v) * (reduce ? 1 : 1 - Math.exp(-dt * 5)); this.draw(); };
const GT = new Gauge($('gT'), { min: L.ranges.T[0], max: L.ranges.T[1], unit: '°C' }), GP = new Gauge($('gP'), { min: L.ranges.P[0], max: L.ranges.P[1], unit: 'bar (مطلق)' }),
  GV = new Gauge($('gV'), { min: L.ranges.V[0], max: L.ranges.V[1], unit: 'Pa·s' }), GX = new Gauge($('gX'), { min: 0, max: 100, unit: '' });
function drawChart(c) {
  const cv = $('chart'), dpr = Math.min(2, devicePixelRatio || 1), w = cv.clientWidth, h = cv.clientHeight; if (!w) return; cv.width = w * dpr; cv.height = h * dpr; const x = cv.getContext('2d'); x.scale(dpr, dpr);
  const s = c.s, ch = s.chart; if (!ch || !c.chartY) { x.fillStyle = '#8aa4c8'; x.font = '13px Cairo'; x.textAlign = 'center'; x.fillText('لا يوجد منحنى محسوب لهذه المرحلة (وصف نوعي فقط)', w / 2, h / 2); $('chL').textContent = '—'; return; }
  $('chL').textContent = ch.label; const ys = c.chartY.filter((v) => v != null), xs = ch.x; if (!ys.length) return;
  const y0 = Math.min(...ys), y1 = Math.max(...ys), pad = (y1 - y0) * 0.12 || Math.abs(y1) * 0.1 || 1, lo = y0 - pad, hi = y1 + pad, Lm = 46, Rm = w - 10, T = 10, B = h - 24;
  x.strokeStyle = 'rgba(148,163,184,.15)'; x.fillStyle = '#8aa4c8'; x.font = '11px Cairo'; x.textAlign = 'right';
  for (let k = 0; k <= 3; k++) { const yy = T + (B - T) * k / 3; x.beginPath(); x.moveTo(Lm, yy); x.lineTo(Rm, yy); x.stroke(); x.fillText((+(hi - (hi - lo) * k / 3).toPrecision(3)).toString(), Lm - 4, yy + 4); }
  x.textAlign = 'center'; x.fillText(`${+(+xs[0]).toPrecision(3)} … ${+(+xs[xs.length - 1]).toPrecision(3)} ${ch.xl}`, (Lm + Rm) / 2, h - 6);
  const n = s.id === 'spin' ? c.chartY.length : Math.max(1, Math.round(c.u * (c.chartY.length - 1)) + 1), px = (i) => Lm + (Rm - Lm) * i / (c.chartY.length - 1), py = (v) => B - (B - T) * (v - lo) / (hi - lo);
  const gr = x.createLinearGradient(0, T, 0, B); gr.addColorStop(0, 'rgba(46,230,214,.3)'); gr.addColorStop(1, 'rgba(46,230,214,0)');
  x.beginPath(); x.moveTo(px(0), B); for (let i = 0; i < n; i++) x.lineTo(px(i), py(c.chartY[i])); x.lineTo(px(n - 1), B); x.fillStyle = gr; x.fill();
  x.beginPath(); for (let i = 0; i < n; i++) { i ? x.lineTo(px(i), py(c.chartY[i])) : x.moveTo(px(i), py(c.chartY[i])); } x.strokeStyle = '#2ee6d6'; x.lineWidth = 2.2; x.stroke();
  if (s.id === 'spin' && c.extra.row) { const qs = s.flow.flow.rows.map((r) => r.Q); const xi = interpGrid(qs, c.extra.row.Q); const ix = xi[0] + xi[2]; x.fillStyle = '#ff4d6d'; x.beginPath(); x.arc(px(ix), py(c.extra.row.Pb), 5, 0, 7); x.fill(); }
}

// ============================================================ المستويات: المجهري والجزيئي والمجهر (رسوم توضيحية مرتبطة بالقيم)
const LV = $('lv'), LX = LV.getContext('2d');
function lvSize() { const dpr = Math.min(2, devicePixelRatio || 1); LV.width = LV.clientWidth * dpr; LV.height = LV.clientHeight * dpr; LX.setTransform(dpr, 0, 0, dpr, 0, 0); }
function tag(text, x, y, col, size, al) { LX.fillStyle = col || '#cfe3ff'; LX.font = `${size || 14}px Cairo,sans-serif`; LX.textAlign = al || 'center'; LX.direction = 'rtl'; LX.fillText(text, x, y); }
function chainPath(x0, y0, len, segs, wob, t, k) { LX.beginPath(); for (let i = 0; i <= segs; i++) { const x = x0 + len * i / segs, y = y0 + Math.sin(i * 0.9 + t * 0.001 + k) * wob; i ? LX.lineTo(x, y) : LX.moveTo(x, y); } }
function drawMicro(c, t) {
  const w = LV.clientWidth, h = LV.clientHeight, s = c.s; LX.clearRect(0, 0, w, h);
  tag('المستوى المجهري – رسم توضيحي؛ الكميات المرتبطة (DP، γ، التخثر، التوجه…) من النموذج', w / 2, 22, '#fcd34d', 13);
  const k = s.micro, u = c.u, cx = w / 2, cy = h / 2 + 10;
  if (k === 'fibrils' || k === 'swelling' || k === 'crumbs') { const sw = k === 'swelling' ? 1 + ((S.find((x) => x.id === 'press') || {}).X ? 0 : 0) + ((c.X || 0) / 100) * 1.4 : (k === 'crumbs' ? 2.2 : 1);
    for (let i = 0; i < 14; i++) { const y = cy - 120 + i * 18 * sw * 0.6; LX.strokeStyle = 'rgba(241,245,249,.85)'; LX.lineWidth = 5; chainPath(cx - 260, y, 520, 30, 2 + sw, t, i); LX.stroke(); }
    if (k !== 'fibrils') for (let i = 0; i < 60; i++) { const x = cx - 250 + (i * 83 % 500), y = cy - 120 + (i * 47 % 260); LX.fillStyle = 'rgba(96,165,250,.8)'; LX.beginPath(); LX.arc(x + Math.sin(t * 0.002 + i) * 3, y, 3, 0, 7); LX.fill(); }
    tag(k === 'fibrils' ? 'ليفات دقيقة متراصة (روابط هيدروجينية كثيفة)' : k === 'swelling' ? `انتفاخ: تباعد الليفات مع دخول Na⁺/OH⁻ – التحويل ${(c.X || 0).toFixed(0)}%` : 'فتات منتفخة بعد العصر', cx, h - 20, '#b9fff8', 15); }
  else if (k === 'scission' || k === 'xanthate') { const dp0 = S[0].X ? S[0].X.s[S[0].X.s.length - 1] : 800; const dp = k === 'scission' ? (c.X || dp0) : sample(S.find((x) => x.id === 'aging').X.s, 1);
    const segs = Math.max(2, Math.round(10 * dp / dp0)); const g = k === 'xanthate' ? (s.id === 'xanth' ? c.X || 0 : sample(S.find((x) => x.id === 'xanth').X.s, 1)) : 0;
    for (let r = 0; r < 8; r++) { let x = cx - 300; const y = cy - 110 + r * 30; while (x < cx + 300) { const len = 600 / Math.max(segs, 1) * (0.7 + ((r * 7 + x) % 5) * 0.1); LX.strokeStyle = 'rgba(147,197,253,.9)'; LX.lineWidth = 3; chainPath(x, y, len - 12, 8, 2, t, r); LX.stroke();
        for (let q = 0; q < len / 22; q++) if (((r * 13 + q * 7 + Math.round(x)) % 100) < g) { LX.fillStyle = '#f59e0b'; LX.beginPath(); LX.arc(x + q * 22, y - 7, 4, 0, 7); LX.fill(); } x += len; } }
    tag(k === 'scission' ? `قِطع السلاسل تقصر: DP ≈ ${(c.X || 0).toFixed(0)}` : `مجموعات الزانثات (برتقالي) ≈ γ = ${g.toFixed(1)} لكل 100 وحدة`, cx, h - 20, '#b9fff8', 15); }
  else if (k === 'coils' || k === 'filter' || k === 'dissolving' || k === 'complex') { const n = k === 'filter' ? 18 : 26;
    for (let i = 0; i < n; i++) { const x = cx - 260 + (i * 97 % 520), y = cy - 100 + (i * 61 % 200); LX.strokeStyle = V ? 'rgba(251,191,36,.85)' : 'rgba(96,165,250,.9)'; LX.lineWidth = 2.2; LX.beginPath();
      for (let a = 0; a < 14; a++) { const rr = 14 + 6 * Math.sin(a * 1.7 + i); const xx = x + Math.cos(a * 1.3 + t * 0.0006) * rr, yy = y + Math.sin(a * 1.1 + i) * rr; a ? LX.lineTo(xx, yy) : LX.moveTo(xx, yy); } LX.stroke(); }
    if (k === 'filter') { LX.strokeStyle = '#94a3b8'; LX.setLineDash([6, 6]); LX.beginPath(); LX.moveTo(cx + 150, cy - 140); LX.lineTo(cx + 150, cy + 140); LX.stroke(); LX.setLineDash([]);
      for (let i = 0; i < 12; i++) { const ph = ((t * 0.0003 + i * 0.13) % 1) * (1 - u); LX.fillStyle = 'rgba(255,255,255,.75)'; LX.beginPath(); LX.arc(cx - 250 + i * 30, cy + 120 - ph * 260, 5, 0, 7); LX.fill(); }
      tag('المرشح يحجز الجسيمات الهلامية؛ الفقاعات تُزال (تمثيل)', cx, h - 20, '#b9fff8', 15); }
    else if (k === 'complex') { for (let i = 0; i < 20; i++) { const x = cx - 240 + (i * 59 % 480), y = cy - 90 + (i * 37 % 180); LX.fillStyle = '#3b82f6'; LX.beginPath(); LX.arc(x, y, 6, 0, 7); LX.fill(); tag('Cu', x, y + 4, '#fff', 9); }
      tag('معقدات [Cu(NH₃)₄]²⁺ في المحلول', cx, h - 20, '#b9fff8', 15); }
    else tag(k === 'dissolving' ? `السلاسل تنفصل وتذوب: ${(c.X || 0).toFixed(0)}%` : 'سلاسل ذائبة متشابكة في المحلول (لزوجة عالية)', cx, h - 20, '#b9fff8', 15); }
  else if (k === 'nozzle') { const row = c.extra.row || S.find((x) => x.id === 'spin').flow.base; LX.fillStyle = 'rgba(148,163,184,.35)'; LX.fillRect(cx - 280, cy - 90, 400, 20); LX.fillRect(cx - 280, cy + 70, 400, 20);
    for (let i = 0; i < 60; i++) { const yy = -1 + (i % 15) / 7; const v = 1 - Math.pow(Math.abs(yy), 2.8); const ph = ((t * 0.0004 * (0.3 + v) + i * 0.071) % 1); LX.fillStyle = `hsl(${200 - 150 * v},90%,62%)`; LX.beginPath(); LX.arc(cx - 270 + ph * 380, cy + yy * 68, 3, 0, 7); LX.fill(); }
    tag(`داخل الثقب: جريان صفحي (Re = ${(+row.Re).toExponential(1)}) – مقطع سرعة مسطح نسبياً بسبب ترقق القص`, cx, h - 40, '#b9fff8', 14); tag(`τ_w = ${(+row.tau).toFixed(1)} kPa  ·  Q = ${(+row.Q).toFixed(4)} mL/min`, cx, h - 18, '#fff', 14); }
  else if (k === 'coag' || k === 'decopper') { const R0 = Math.min(w, h) * 0.3, cc = clamp((c.X || 0) / 100, 0, 1), rf = R0 * Math.sqrt(Math.max(0, 1 - cc));
    LX.fillStyle = k === 'decopper' ? `rgba(59,130,246,${0.8 * (1 - u)})` : `rgb(${L.dope_rgb.join(',')})`; LX.beginPath(); LX.arc(cx, cy, R0, 0, 7); LX.fill();
    if (k === 'coag') { LX.fillStyle = 'rgba(230,252,255,.92)'; LX.beginPath(); LX.arc(cx, cy, R0, 0, 7); LX.arc(cx, cy, rf, 0, 7, true); LX.fill(); LX.strokeStyle = '#2ee6d6'; LX.lineWidth = 2; LX.beginPath(); LX.arc(cx, cy, rf, 0, 7); LX.stroke();
      tag(`مقطع عرضي للخيط: الجبهة المتخثرة تتقدم نحو المركز – تخثر ${(cc * 100).toFixed(0)}%`, cx, h - 20, '#b9fff8', 15); }
    else { LX.strokeStyle = '#e6f1ff'; LX.lineWidth = 3; LX.beginPath(); LX.arc(cx, cy, R0, 0, 7); LX.stroke(); for (let i = 0; i < 26; i++) { const a = i * 0.7, rr = R0 * (0.2 + (i % 5) * 0.15) + u * R0 * 1.2; LX.fillStyle = 'rgba(59,130,246,.9)'; LX.beginPath(); LX.arc(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr, 4, 0, 7); LX.fill(); }
      tag('أيونات النحاس تغادر الليف في الحمض المخفف (تمثيل)', cx, h - 20, '#b9fff8', 15); } }
  else if (k === 'drawn') { const f = (L.scope[0] || {}).orient || 0.5, spread = (1 - f) * 0.9 * (1 - 0.5 * u);
    for (let i = 0; i < 40; i++) { const y = cy - 120 + i * 6, a = Math.sin(i * 12.9898) * spread; LX.strokeStyle = 'rgba(185,255,248,.8)'; LX.lineWidth = 2; LX.beginPath(); LX.moveTo(cx - 200 - Math.cos(a) * 60, y - Math.sin(a) * 60); LX.lineTo(cx + 200 + Math.cos(a) * 60, y + Math.sin(a) * 60); LX.stroke(); }
    tag(`توجه السلاسل على محور الليف: f = ${f.toFixed(2)} (من النموذج)`, cx, h - 20, '#b9fff8', 15); }
}
function ring(x, y, r, lab, col) { LX.strokeStyle = col || '#2ee6d6'; LX.lineWidth = 2.5; LX.beginPath(); for (let i = 0; i <= 6; i++) { const a = Math.PI / 6 + i * Math.PI / 3; const xx = x + r * Math.cos(a), yy = y + r * Math.sin(a) * 0.62; i ? LX.lineTo(xx, yy) : LX.moveTo(xx, yy); } LX.stroke(); if (lab) tag(lab, x, y + 4, '#8aa4c8', 11); }
function drawMol(c, t) {
  const w = LV.clientWidth, h = LV.clientHeight, s = c.s, k = s.mol; LX.clearRect(0, 0, w, h);
  tag('المستوى الجزيئي – تمثيل تعليمي للمجموعات الكيميائية (ليس نموذجاً جزيئياً محسوباً)', w / 2, 22, '#fcd34d', 13);
  const n = 4, r = Math.min(56, w / 12), y = h * 0.48, x0 = w / 2 - (n - 1) * r * 1.6;
  const gX = S.find((x) => x.id === 'xanth'); const gam = gX ? (s.id === 'xanth' ? (c.X || 0) : (ST.si > S.indexOf(gX) ? sample(gX.X.s, 1) : 0)) : 0;
  for (let i = 0; i < n; i++) { const x = x0 + i * r * 3.2; ring(x, y, r, 'AGU'); if (i < n - 1) { LX.strokeStyle = (k === 'scission' && i === 1 && c.u > 0.4) ? 'rgba(248,113,113,.3)' : '#93c5fd'; LX.lineWidth = 2; LX.beginPath(); LX.moveTo(x + r, y); LX.lineTo(x + r * 2.2, y); LX.stroke(); tag('O', x + r * 1.6, y - 6, '#f87171', 13); }
    let g2 = 'OH', g3 = 'OH', g6 = 'CH₂OH';
    if (k === 'alkali') { g2 = (i % 2 === 0 && c.u > 0.3) ? 'O⁻Na⁺' : 'OH'; }
    if (k === 'xanthate' || k === 'solution' || k === 'ripening') { if ((i * 25) < gam) g6 = 'CH₂O–CS₂⁻Na⁺'; }
    if (k === 'cu_cell') { g2 = 'O'; g3 = 'O'; }
    if (k === 'regen' || k === 'final' || k === 'regen_cu') { g2 = 'OH'; g3 = 'OH'; g6 = 'CH₂OH'; }
    tag(g6, x, y - r * 0.95, g6.length > 5 ? '#f59e0b' : '#e6f1ff', 13); tag(g2, x - r * 0.7, y + r * 0.95, g2 !== 'OH' ? '#60a5fa' : '#e6f1ff', 13); tag(g3, x + r * 0.7, y + r * 0.95, '#e6f1ff', 13);
    if (k === 'cu_cell' && i % 2 === 0) { LX.fillStyle = '#3b82f6'; LX.beginPath(); LX.arc(x, y + r * 1.45, 12, 0, 7); LX.fill(); tag('Cu', x, y + r * 1.45 + 4, '#fff', 11); }
  }
  const cap = { cellulose: 'وحدات β-D-غلوكوز مرتبطة بروابط β-1,4 (C2/C3: OH، C6: CH₂OH)', alkali: 'تكوّن Cell–O⁻Na⁺ (سليلوز قلوي) – مبسّط', scission: 'تكسير تأكسدي للرابطة الغليكوسيدية يخفض DP',
    xanthate: `زانثات على C6 (وأيضاً C2/C3) – عدد المجموعات المعروضة يتبع γ ≈ ${gam.toFixed(1)} من النموذج`, solution: 'زانثات ذائبة في NaOH المخفف', ripening: 'النضج: إعادة توزيع وفقد تدريجي لمجموعات الزانثات (γ تنخفض)',
    regen: V ? 'H⁺ يحلل الزانثات: Cell–OH + CS₂ (السليلوز II)' : 'تفكك معقد النحاس وعودة مجموعات OH', final: 'سليلوز II: سلاسل متوازية معاكسة مع روابط هيدروجينية جديدة',
    complex: '[Cu(NH₃)₄]²⁺ – معقد رباعي أمين النحاس', cu_cell: 'ارتباط Cu بأكسجيني C2/C3 (تمثيل تعليمي مبسط)', regen_cu: 'إزالة النحاس واستعادة مجموعات OH' }[k] || '';
  if (k === 'complex') { LX.clearRect(0, 40, w, h - 80); const x = w / 2; LX.fillStyle = '#3b82f6'; LX.beginPath(); LX.arc(x, y, 26, 0, 7); LX.fill(); tag('Cu²⁺', x, y + 5, '#fff', 14);
    for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2 + t * 0.0003; const xx = x + Math.cos(a) * 110, yy = y + Math.sin(a) * 70; LX.strokeStyle = '#93c5fd'; LX.beginPath(); LX.moveTo(x, y); LX.lineTo(xx, yy); LX.stroke(); tag('NH₃', xx, yy + 5, '#e6f1ff', 15); } }
  if (k === 'regen' && V) { for (let i = 0; i < 6; i++) { const ph = (t * 0.0003 + i / 6) % 1; tag('CS₂', w / 2 - 200 + i * 80, y - r * 1.4 - ph * 80, `rgba(253,224,71,${1 - ph})`, 14); tag('H⁺', w / 2 - 230 + i * 85, y + r * 2.2 - ph * 30, '#f87171', 13); } }
  tag(cap, w / 2, h - 24, '#b9fff8', 15);
}
// المجهر
const SCOPE = { zoom: 600, mode: 'section', cmp: false };
function drawScope(t) {
  const w = LV.clientWidth, h = LV.clientHeight; LX.clearRect(0, 0, w, h); LX.fillStyle = '#000'; LX.fillRect(0, 0, w, h);
  const list = SCOPE.cmp ? L.scope : [L.scope[0]]; const cols = list.length, cw = w / cols;
  list.forEach((sp, j) => { const cxx = cw * j + cw / 2, cyy = h / 2; const R0 = Math.min(cw, h) * 0.46;
    LX.save(); LX.beginPath(); LX.arc(cxx, cyy, R0, 0, 7); LX.clip(); const bg = LX.createRadialGradient(cxx, cyy, 10, cxx, cyy, R0); bg.addColorStop(0, '#f8fafc'); bg.addColorStop(1, '#94a3b8'); LX.fillStyle = bg; LX.fillRect(cxx - R0, cyy - R0, 2 * R0, 2 * R0);
    const pxPerUm = SCOPE.zoom / 100 * 0.9; const rf = sp.dia / 2 * pxPerUm; const visc = sp.proc === 'viscose';
    if (SCOPE.mode === 'section') { for (let q = 0; q < 7; q++) { const ox = cxx + ((q * 73) % 5 - 2) * rf * 2.3, oy = cyy + ((q * 41) % 3 - 1) * rf * 2.3;
        const outline = (a) => rf * (visc ? (1 + 0.08 * Math.sin(a * 11 + q) + 0.04 * Math.sin(a * 5 + q * 2)) : (1 + 0.015 * Math.sin(a * 3 + q)));
        LX.beginPath(); for (let i = 0; i <= 90; i++) { const a = i / 90 * 6.283; const rr = outline(a); i ? LX.lineTo(ox + rr * Math.cos(a), oy + rr * Math.sin(a)) : LX.moveTo(ox + rr * Math.cos(a), oy + rr * Math.sin(a)); }
        LX.fillStyle = '#e2e8f0'; LX.fill(); LX.strokeStyle = '#334155'; LX.lineWidth = 1.5; LX.stroke();
        if (sp.skin > 0.05) { LX.beginPath(); for (let i = 0; i <= 90; i++) { const a = i / 90 * 6.283; const rr = outline(a) * (1 - sp.skin); i ? LX.lineTo(ox + rr * Math.cos(a), oy + rr * Math.sin(a)) : LX.moveTo(ox + rr * Math.cos(a), oy + rr * Math.sin(a)); } LX.fillStyle = '#cbd5e1'; LX.fill(); } } }
    else { for (let q = -2; q <= 2; q++) { const yy = cyy + q * rf * 2.6; LX.fillStyle = '#e2e8f0'; LX.fillRect(cxx - R0, yy - rf, 2 * R0, 2 * rf); LX.strokeStyle = '#475569'; LX.lineWidth = 1.2; LX.strokeRect(cxx - R0, yy - rf, 2 * R0, 2 * rf);
        if (visc) for (let i = 1; i < 5; i++) { LX.strokeStyle = 'rgba(71,85,105,.5)'; LX.beginPath(); LX.moveTo(cxx - R0, yy - rf + i * rf * 0.4); LX.lineTo(cxx + R0, yy - rf + i * rf * 0.4); LX.stroke(); }
        const nd = Math.round(sp.gel * 400); for (let i = 0; i < nd; i++) { LX.fillStyle = 'rgba(30,41,59,.6)'; LX.beginPath(); LX.arc(cxx - R0 + ((i * 97 + q * 31) % 100) / 100 * 2 * R0, yy + ((i * 13) % 7 - 3) / 4 * rf, 1.6, 0, 7); LX.fill(); } } }
    const um = Math.pow(10, Math.floor(Math.log10(R0 / pxPerUm))); const bar = um * pxPerUm; LX.fillStyle = '#0f172a'; LX.fillRect(cxx - bar / 2, cyy + R0 * 0.78, bar, 5); LX.font = '13px Cairo'; LX.textAlign = 'center'; LX.fillText(`${um} µm`, cxx, cyy + R0 * 0.78 - 6);
    LX.restore(); LX.strokeStyle = '#1e293b'; LX.lineWidth = 8; LX.beginPath(); LX.arc(cxx, cyy, R0, 0, 7); LX.stroke();
    tag(`${sp.proc === 'viscose' ? 'فسكوز' : 'كوبرو'} – ${sp.label}`, cxx, 22, '#e6f1ff', 14);
    tag(`Ø ${sp.dia.toFixed(1)} µm · قشرة ${(sp.skin * 100).toFixed(0)}% · تبلور ${(sp.cryst * 100).toFixed(0)}% · توجه f=${sp.orient.toFixed(2)}`, cxx, h - 30, '#b9fff8', 13);
    tag(`عيوب متوقعة (جسيمات هلامية): ${sp.gel > 0.01 ? 'مرتفعة' : sp.gel > 0.002 ? 'متوسطة' : 'منخفضة'} – التجانس: غير محسوب`, cxx, h - 12, '#fcd34d', 12); });
  tag(`صورة مولّدة بالمحاكاة – ليست صورة مجهرية حقيقية · تكبير ${SCOPE.zoom}×`, w / 2, 44, '#fcd34d', 12);
}

// ============================================================ التحكم في المراحل والحلقة
function setLevel(lv) { ST.level = lv; document.querySelectorAll('.lvb').forEach((b) => b.classList.toggle('on', b.dataset.l === lv)); $('lvwrap').style.display = lv === 'macro' ? 'none' : 'block'; $('scopeCtl').style.display = lv === 'scope' ? 'flex' : 'none'; if (lv !== 'macro') lvSize(); }
function prefill(i) { // حالة المعدات المتوقعة بعد المراحل السابقة (عند القفز بين المراحل)
  for (let k = 0; k < i; k++) S[k].actions.forEach((a) => { if (a.a === 'add' && EQ[a.eq] && EQ[a.eq].liq) { const o = EQ[a.eq], m = L.materials[a.mat];
    if (o.tlevel < 0.3) o.tlevel = m.kind === 'liquid' ? 0.7 : 0.5; if (m.kind === 'liquid') o.tcolor.set(m.color); }
    if (a.a === 'add') ST.added[a.eq + ':' + a.mat] = 1; if (a.a === 'valve') ST.valve[a.eq] = true; if (a.a === 'pump') ST.measure.pump = true; if (a.a === 'stir') ST.stir[a.eq] = true; });
  const dis = EQ.dissolver; const iD = S.findIndex((x) => x.eq === 'dissolver'); if (dis && i > iD) { dis.tlevel = 0.75; dis.tcolor.set(V ? 0xd97706 : 0x1e3a8a); }
  const rg = EQ.reagent; if (rg && i > 1) { rg.tlevel = 0.7; rg.tcolor.set(0x1e3a8a); }
}
function gotoStage(i) { prefill(i); ST.si = i; ST.u = 0; ST.run = false; ST.finished = false; tDisp = null; const s = S[i]; stageCard(); setCam(s.cam); logEv('المرحلة ' + (i + 1) + ': ' + s.title, 'st');
  GX.c = { min: s.X ? s.X.min : 0, max: s.X ? s.X.max : 100, unit: s.X ? s.X.unit : '' }; $('gXl').textContent = s.X ? s.X.label + (s.kinds && s.kinds.X === 'illustrative' ? ' (تمثيل)' : '') : '—';
  if (ready() && s.actions.every((a) => a.a === 'run' || a.a === 'measure' || a.a === 'inspect') && ST.auto) ST.run = true; setRunUI(); if (s.eq) selectEq(s.eq, false); }
function setRunUI() { $('runst').className = 'pill ' + (ST.finished ? 'done' : ST.run ? 'run' : 'idle'); $('runst').lastChild.textContent = ST.finished ? 'اكتملت المرحلة' : ST.run ? 'المرحلة تعمل' : (ready() ? 'جاهزة للتشغيل' : 'بانتظار خطوات التجربة'); $('next').disabled = !ST.finished && !ST.free; }
let autoT = 0;
function autoStep(dt) { if (!ST.auto) return; autoT += dt; if (autoT < 1.1 / ST.speed) return; autoT = 0; const s = S[ST.si];
  const a = s.actions.find((x) => !ST.done[actKey(x)]); if (a) { if (a.a === 'add') { ST.lid[a.eq] = true; pour(a.eq, a.mat); ST.added[a.eq + ':' + a.mat] = 1; logEv(`(تلقائي) إضافة ${L.materials[a.mat].name} إلى ${EQ[a.eq] ? EQ[a.eq].name : a.eq}`); markAction('add', a.eq, a.mat); }
    else if (a.a === 'stir') { ST.stir[a.eq] = true; logEv('(تلقائي) تشغيل التحريك'); markAction('stir', a.eq); } else if (a.a === 'valve') { ST.valve[a.eq] = true; logEv('(تلقائي) فتح ' + (EQ[a.eq] || {}).name); markAction('valve', a.eq); }
    else if (a.a === 'pump') { ST.measure.pump = true; logEv('(تلقائي) تشغيل المضخة'); markAction('pump', 'pump'); } else if (a.a === 'measure') { ST.measure[a.eq] = true; markAction('measure', a.eq); }
    else { markAction(a.a, a.eq); } if (ready()) { ST.run = true; setRunUI(); } return; }
  if (!ST.run && !ST.finished) { ST.run = true; setRunUI(); }
  if (ST.finished) { if (ST.si < NS - 1) gotoStage(ST.si + 1); else { ST.auto = false; $('auto').classList.remove('on'); } } }
function summary() { const F = L.final; $('sum').innerHTML = `<h3>✓ اكتملت التجربة</h3><div class="kp">${[['المتانة', F.tenacity.toFixed(2) + ' cN/dtex'], ['الاستطالة', F.elongation.toFixed(1) + ' %'], ['الكثافة الطولية', F.dtex.toFixed(2) + ' dtex'],
  ['القطر', F.dia.toFixed(1) + ' µm'], ['استعادة الرطوبة', F.regain.toFixed(1) + ' %'], ['الاستقرار', F.score.toFixed(0) + ' (' + esc(F.label) + ')']].map(([a, b]) => `<div><span>${a}</span><b>${b}</b></div>`).join('')}</div>
  <p class="mut">نتائج حسابية من نماذج MEME – ليست قياسات مخبرية.</p><button id="sumx">إغلاق</button>`; $('sum').classList.add('show'); $('sumx').onclick = () => $('sum').classList.remove('show'); }
let last = 0;
function frame(ts) {
  const dt = Math.min(0.1, (ts - (last || ts)) / 1000); last = ts; ST.tClock += dt;
  autoStep(dt);
  if (ST.run && !ST.finished) { ST.u = Math.min(1, ST.u + dt * ST.speed / 9); if (ST.u >= 1) { ST.finished = true; ST.run = false; logEv('اكتملت: ' + S[ST.si].title, 'ok'); stageCard(); setRunUI(); if (ST.si === NS - 1) summary(); } }
  const c = cur();
  S[ST.si].events.forEach((e, k) => { const key = ST.si + '_' + k; if ((ST.run || ST.finished) && ST.u >= e[0] && !ST.logged[key]) { ST.logged[key] = 1; logEv(e[1], 'calc'); } });
  GT.tg = c.T != null ? (tDisp ?? c.T) : null; GP.tg = c.P; GV.tg = c.V; GX.tg = c.X; if (GT.tg === null) GT.v = GT.c.min; if (GP.tg === null) GP.v = GP.c.min; if (GV.tg === null) GV.v = GV.c.min;
  [GT, GP, GV, GX].forEach((g) => g.step(dt));
  $('prog').style.width = ((ST.si + ST.u) / NS * 100).toFixed(1) + '%'; $('stu').textContent = `${Math.round(ST.u * 100)}%`;
  if (c.extra && c.extra.row) { const r = c.extra.row; $('flowbox').innerHTML = `<b>الغزل (محسوب):</b> Q ${(+r.Q).toFixed(4)} mL/min · P قبل ${(+r.Pb).toFixed(3)} bar(a) / ${(+r.Pb - 1.01325).toFixed(3)} bar(g) · بعد ${(+r.Pa).toFixed(3)} bar(a) · ΔP ${(+r.dP).toFixed(3)} bar · η₀ ${(+r.eta).toPrecision(3)} Pa·s · τ_w ${(+r.tau).toFixed(1)} kPa · v₀ ${(+r.v0).toFixed(1)} m/min ${c.extra.note ? '<br><span class="warn">' + esc(c.extra.note) + '</span>' : ''}`; $('flowbox').style.display = 'block'; }
  else $('flowbox').style.display = 'none';
  if (Math.round(ts / 120) !== frame.k) { frame.k = Math.round(ts / 120); drawChart(c); }
  if (ST.level === 'macro' && ok3d) {
    if (CTL.tween) { CTL.tween.t = Math.min(1, CTL.tween.t + dt / 1.3); const e = 1 - Math.pow(1 - CTL.tween.t, 3), A = CTL.tween.from, B = CTL.tween.to; CTL.tgt.lerpVectors(A.tg, B.tg, e); CTL.r = lerp(A.r, B.r, e); CTL.th = lerp(A.th, B.th, e); CTL.ph = lerp(A.ph, B.ph, e); if (CTL.tween.t >= 1) CTL.tween = null; }
    applyCam(); applyScene(c, dt, ts); anim.forEach((f) => f(dt * (reduce ? 0.3 : 1), ts / 1000)); R.render(scene, cam);
  } else if (ST.level === 'micro') drawMicro(c, ts); else if (ST.level === 'mol') drawMol(c, ts); else if (ST.level === 'scope') drawScope(ts);
  requestAnimationFrame(frame);
}
function resize() { if (ok3d) { const w = view.clientWidth, h = view.clientHeight; R.setSize(w, h, false); R.domElement.style.width = '100%'; R.domElement.style.height = '100%'; cam.aspect = w / Math.max(1, h); cam.updateProjectionMatrix(); } if (ST.level !== 'macro') lvSize(); }
new ResizeObserver(resize).observe(view);

// ============================================================ الربط
$('proc').textContent = L.proc_label;
$('mass').innerHTML = `<b>ميزان الكتلة (محسوب):</b> محلول ${L.mass.dope_kg_h.toFixed(2)} kg/h × ${L.mass.conc.toFixed(1)}% ⟵ سليلوز ${L.mass.cell_kg_h.toFixed(3)} kg/h ⟵ ${L.mass.holes} شعيرة × ${(L.mass.fiber_g_km / L.mass.holes).toFixed(3)} g/km عند ${L.mass.v_final.toFixed(0)} m/min`;
document.querySelectorAll('.cam').forEach((b) => b.onclick = () => setCam(b.dataset.c));
document.querySelectorAll('.lvb').forEach((b) => b.onclick = () => setLevel(b.dataset.l));
$('spd').onchange = (e) => { ST.speed = +e.target.value; };
$('free').onchange = (e) => { ST.free = e.target.checked; logEv(ST.free ? 'تفعيل التجربة الحرة: كل المراحل والخطوات متاحة' : 'العودة إلى التجربة الموجّهة'); stageCard(); setRunUI(); };
$('auto').onclick = () => { ST.auto = !ST.auto; $('auto').classList.toggle('on', ST.auto); logEv(ST.auto ? 'التشغيل التلقائي للخطوات' : 'إيقاف التشغيل التلقائي'); };
$('runb').onclick = () => { if (!ready()) { toast('أكمل خطوات التجربة المطلوبة (القائمة في البطاقة) أو فعّل «التجربة الحرة».'); return; } if (ST.finished) { ST.u = 0; ST.finished = false; } ST.run = !ST.run; logEv(ST.run ? 'تشغيل' : 'إيقاف مؤقت'); setRunUI(); };
$('next').onclick = () => { if (ST.si < NS - 1) gotoStage(ST.si + 1); };
$('reset').onclick = () => { Object.assign(ST, { si: 0, u: 0, run: false, done: {}, logged: {}, finished: false, stir: {}, valve: {}, lid: {}, measure: {}, added: {} });
  Object.values(EQ).forEach((o) => { if (o.liq) { o.tlevel = 0; o.nb = 0; o.foamT = 0; o.tcolor.set(0xdbeafe); } }); $('log').innerHTML = ''; logEv('إعادة التجربة'); gotoStage(0); };
$('zoom').oninput = (e) => { SCOPE.zoom = +e.target.value; $('zv').textContent = SCOPE.zoom + '×'; };
$('smode').onchange = (e) => { SCOPE.mode = e.target.value; }; $('scmp').onchange = (e) => { SCOPE.cmp = e.target.checked; };
$('eqx').onclick = () => $('eqwrap').classList.add('hide');
stageList(); setLevel('macro'); gotoStage(0); logEv('مرحباً في مختبر MEME الافتراضي – انقر على المعدات للتفاعل معها.');
requestAnimationFrame(frame);
})();
