// CF-08 Studio captures. Existing Studio, separately hash-registered in-memory test fixture; no Studio source change.
// Run with Studio on 8765 (python studio/serve.py): node library/birdsong_studio.cjs
// Writes library/birdsong/studio/*.png and studio-validation.json (compose sheets with birdsong_studio_sheets.py).
const fs = require('fs'), path = require('path'), assert = require('assert/strict');
const {createHash} = require('crypto'), {chromium, devices} = require('playwright');
const root = path.resolve(__dirname, '..'), out = path.join(__dirname, 'birdsong', 'studio');
const pin = 'f4f1853ccfb03cbb709e52abd13a30c8b4b685076b16db5a001467f74ee59b84';
const sha = b => createHash('sha256').update(b).digest('hex');
const poses = JSON.parse(fs.readFileSync(path.join(root, 'studio/poses.json')));
const review = JSON.parse(fs.readFileSync(path.join(__dirname, 'birdsong/review.json')));
const workshop = {
  'Walk step': {LeftUpLeg: {x: -0.35}, LeftLeg: {x: 0.25}, RightUpLeg: {x: 0.3}, LeftArm: {x: 0.3}, RightArm: {x: -0.3}},
  'Knitting (suite)': {LeftArm: {x: -0.5, z: -0.15}, RightArm: {x: -0.5, z: 0.15}, LeftForeArm: {x: -1.0}, RightForeArm: {x: -1.0}, Head: {x: 0.2}},
  'Knitting (Birdsong fit)': review.fitted_alternates.poses.knitting.fitted_turns,
  'Laughing (suite)': {LeftArm: {x: -0.4}, RightArm: {x: -0.4}, LeftForeArm: {x: -1.2}, RightForeArm: {x: -1.2}},
};
const views = [['front', 0], ['profile', Math.PI / 2], ['back', Math.PI], ['three-quarter', Math.PI / 4]];
const launch = () => chromium.launch({headless: true, args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});

async function open(browser, bytes, context) {
  const hash = sha(bytes);
  const page = await (context || browser).newPage(context ? undefined : {viewport: {width: 1280, height: 900}});
  const errors = []; page.on('pageerror', e => errors.push(String(e)));
  const source = fs.readFileSync(path.join(root, 'studio/viewer.js'), 'utf8'); assert(source.includes(pin));
  // Register the exact fixture bytes as the known asset; unknown-file checks and the light/material path stay as shipped.
  const fixture = source.replace(pin, hash) + `
window.cfTest = () => ({model, scene, camera, orbit, renderer, mixer, clips, T});
window.cfPose = turns => { for (const [bone, q] of rest) bone.quaternion.copy(q);
  for (const [name, a] of Object.entries(turns)) model.getObjectByName(name).quaternion.multiply(new T.Quaternion().setFromEuler(new T.Euler(a.x || 0, a.y || 0, a.z || 0, 'XYZ')));
  model.updateMatrixWorld(true); dirty = true; };`;
  await page.route('**/viewer.js', r => r.fulfill({contentType: 'text/javascript', body: fixture}));
  await page.route('**/C3-face.glb', r => r.fulfill({contentType: 'model/gltf-binary', body: bytes}));
  await page.goto('http://127.0.0.1:8765/');
  await page.waitForFunction(() => document.querySelector('#status').textContent.includes('review candidate'));
  assert((await page.locator('#hash').textContent()).includes(hash));
  return {page, errors, hash, fixture_sha256: sha(Buffer.from(fixture))};
}

async function orbitTo(page, angle, elevation = 0) {
  await page.evaluate(([angle, el]) => { const {camera, orbit} = cfTest(); const r = camera.position.clone().sub(orbit.target).length();
    camera.position.set(orbit.target.x + r * Math.sin(angle) * Math.cos(el), orbit.target.y + r * Math.sin(el), orbit.target.z + r * Math.cos(angle) * Math.cos(el)); orbit.update(); }, [angle, elevation]);
  await page.waitForTimeout(120);
}

(async () => {
  fs.mkdirSync(out, {recursive: true});
  const browser = await launch();
  const records = [];
  const assets = [['C3', 'library/facial-construction/C3-face.glb'], ['Birdsong', 'library/birdsong/birdsong.glb']];
  for (const [name, file] of assets) {
    const bytes = fs.readFileSync(path.join(root, file));
    const {page, errors, hash, fixture_sha256} = await open(browser, bytes);
    const clips = await page.locator('#clip option').allTextContents(); assert.equal(clips.length, 8);
    const samples = [];
    for (const clip of clips) {
      await page.selectOption('#clip', {label: clip}); await page.click('#replay'); await page.waitForTimeout(100);
      assert(Number(await page.locator('#scrub').inputValue()) > 0, clip + ' did not advance');
      await page.click('#play');
      const t = clip === 'Blink' ? .35 : clip === 'Wink' ? .4 : .5;
      await page.locator('#scrub').evaluate((e, t) => { e.value = t; e.dispatchEvent(new Event('input')); }, t);
      const values = await page.evaluate(() => { const m = cfTest().model; return Object.fromEntries(['eyeLeft', 'eyeRight', 'mouth', 'browLeft', 'browRight'].map(n => [n, Array.from(m.getObjectByName(n).morphTargetInfluences)])); });
      if (clip === 'Blink') { assert(Math.abs(values.eyeLeft[0] - 1) < 1e-6); assert(Math.abs(values.eyeRight[0] - 1) < 1e-6); }
      if (clip === 'Wink') { assert.equal(values.eyeLeft[0], 0); assert(Math.abs(values.eyeRight[0] - 1) < 1e-6); }
      samples.push({clip, time: t, values});
    }
    await page.selectOption('#clip', {label: 'Neutral'});
    const shots = [];
    for (const pose of Object.keys(poses)) {
      await page.selectOption('#pose', {label: pose});
      for (const [view, angle] of views) {
        if (pose !== 'Rest' && view === 'back') continue;
        await page.click('[data-view="Full"]'); await orbitTo(page, angle);
        const f = `${name}-${pose}-${view}.png`; await page.locator('#viewport').screenshot({path: path.join(out, f)}); shots.push(f);
      }
    }
    for (const [pose, turns] of Object.entries(workshop)) {
      await page.selectOption('#pose', {label: 'Rest'}); await page.evaluate(t => cfPose(t), turns);
      for (const [view, angle] of [['front', 0], ['three-quarter', Math.PI / 4], ['profile', Math.PI / 2]]) {
        await page.click('[data-view="Full"]'); await orbitTo(page, angle);
        const f = `${name}-${pose.replace(/[ ()]+/g, '-').replace(/-$/, '')}-${view}.png`;
        await page.locator('#viewport').screenshot({path: path.join(out, f)}); shots.push(f);
      }
    }
    await page.selectOption('#pose', {label: 'Rest'}); await page.evaluate(() => cfPose({}));
    // face: neutral, blink, wink, surprise (brows lifted) with the glasses
    for (const [clip, t] of [['Neutral', .5], ['Blink', .35], ['Wink', .4], ['Surprise', .5], ['Happy', .5]]) {
      await page.click('[data-view="Face"]'); await page.selectOption('#clip', {label: clip});
      await page.locator('#scrub').evaluate((e, t) => { e.value = t; e.dispatchEvent(new Event('input')); }, t);
      for (const [view, angle] of [['front', 0], ['three-quarter', Math.PI / 4]]) {
        await page.click('[data-view="Face"]'); await orbitTo(page, angle); await page.waitForTimeout(80);
        const f = `${name}-face-${clip}-${view}.png`; await page.locator('#viewport').screenshot({path: path.join(out, f)}); shots.push(f);
      }
    }
    await page.selectOption('#clip', {label: 'Neutral'});
    let parity = null;
    if (name === 'Birdsong') {
      // runtime skinning parity: Three.js r149 SkinnedMesh.boneTransform on garment vertices in the Wave and Seated poses
      parity = {};
      for (const pose of ['Wave', 'Seated', 'Tea']) {
        await page.selectOption('#pose', {label: pose});
        parity[pose] = await page.evaluate(() => {
          const {model, T} = cfTest(); const rows = [];
          model.traverse(o => { if (!o.isSkinnedMesh || o.name === 'master_body') return;
            const pos = o.geometry.attributes.position; const step = Math.max(1, Math.floor(pos.count / 60));
            for (let i = 0; i < pos.count; i += step) { const v = new T.Vector3().fromBufferAttribute(pos, i); o.boneTransform(i, v); o.localToWorld(v);
              rows.push({mesh: o.parent?.name || o.name, rest: [pos.getX(i), pos.getY(i), pos.getZ(i)], posed: [v.x, v.y, v.z]}); } });
          return rows; });
      }
      const struct = await page.evaluate(() => { const {model} = cfTest(); const s = {skinned: [], head_children: []};
        model.traverse(o => { if (o.isSkinnedMesh) s.skinned.push(o.parent?.name || o.name); });
        model.getObjectByName('Head').children.forEach(c => s.head_children.push(c.name)); return s; });
      parity.structure = struct;
    }
    records.push({name, path: file, sha256: hash, fixture_viewer_sha256: fixture_sha256, clips, samples, shots, errors, parity});
    assert.deepEqual(errors, []);
    await page.close();
  }
  // phone scale: iPhone-class viewport, figure about one fifth of the screen height
  const phone = await browser.newContext({...devices['iPhone 13']});
  const phoneShots = [];
  for (const [name, file] of assets) {
    const bytes = fs.readFileSync(path.join(root, file));
    const {page, errors} = await open(browser, bytes, phone);
    await page.click('[data-view="Full"]');
    await page.evaluate(() => { const {camera, orbit} = cfTest(); const d = camera.position.clone().sub(orbit.target); camera.position.copy(orbit.target).add(d.multiplyScalar(3.2)); orbit.update(); });
    for (const [view, angle] of [['front', 0], ['three-quarter', Math.PI / 4]]) {
      await orbitTo(page, angle, 0.18);
      const f = `phone-${name}-${view}.png`; await page.locator('#viewport').screenshot({path: path.join(out, f)}); phoneShots.push(f);
    }
    const box = await page.locator('#viewport').boundingBox();
    phoneShots.push({name, viewport_css: [box.width, box.height], dpr: devices['iPhone 13'].deviceScaleFactor, camera_distance_factor: 3.2});
    assert.deepEqual(errors, []); await page.close();
  }
  fs.writeFileSync(path.join(out, 'studio-validation.json'), JSON.stringify({
    method: 'Playwright Chromium (SwiftShader WebGL) on the unchanged Studio; exact-byte hash-registered test fixture; test-only access for camera and Workshop poses not in poses.json',
    studio_viewer_sha256: sha(fs.readFileSync(path.join(root, 'studio/viewer.js'))), records, phone: phoneShots}, null, 1) + '\n');
  await browser.close();
})().catch(e => { console.error(e); process.exitCode = 1; });
