import * as T from './three.js';
import {OrbitControls} from './OrbitControls.js';
import {GLTFLoader} from './GLTFLoader.js';

const $ = id => document.getElementById(id);
const digest = 'f4f1853ccfb03cbb709e52abd13a30c8b4b685076b16db5a001467f74ee59b84';
const scene = new T.Scene();
scene.background = new T.Color(0xe0e4dc);
scene.add(new T.HemisphereLight(0xfffaf0, 0xa9a79a, 1.15));
const key = new T.DirectionalLight(0xfff3e2, 1.25);
key.position.set(3, 5, 4);
scene.add(key);
const camera = new T.PerspectiveCamera(33, 1, .01, 100);
let renderer, orbit, poses, model, mixer, action, clips, bounds, known;
let dirty = true;
let rest = new Map(), ticket = 0, playing = false, view = 'Full';

function frame(name) {
    if (!model) return;
    dirty = true;
    view = name === 'Reset' ? 'Full' : name;
    const target = bounds.getCenter(new T.Vector3());
    const size = bounds.getSize(new T.Vector3());
    let height = size.y, width = size.x, depth = size.z;
    if (view === 'Face') {
        if (known) target.copy(model.getObjectByName('Head').localToWorld(new T.Vector3(0,.235,.07)));
        else target.y += height * .32;
        height *= .43;
        width = height;
        depth *= .6;
    }
    const distance = 1.09 * Math.max(height, width / camera.aspect, .001) /
        (2 * Math.tan(T.MathUtils.degToRad(camera.fov / 2))) + depth / 2;
    camera.near = Math.max(distance / 1000, .000001);
    camera.far = distance * 100;
    camera.updateProjectionMatrix();
    orbit.target.copy(target);
    orbit.minDistance = distance * .08;
    orbit.maxDistance = distance * 8;
    camera.position.copy(target);
    camera.position.z += view === 'Back' ? -distance : distance;
    orbit.update();
}

function applyPose() {
    if (!known) return;
    dirty = true;
    for (const [bone, q] of rest) bone.quaternion.copy(q);
    for (const [name, angles] of Object.entries(poses[$('pose').value])) {
        const rotation = new T.Euler(angles.x || 0, angles.y || 0, angles.z || 0, 'XYZ');
        model.getObjectByName(name).quaternion.multiply(new T.Quaternion().setFromEuler(rotation));
    }
    model.updateMatrixWorld(true);
    if (view === 'Face') frame(view);
}

function playback(active, mode) {
    playing = active;
    $('play').textContent = active ? 'Pause' : 'Play';
    $('mode').textContent = mode;
}
function seek(t) {
    dirty = true;
    action.time = t;
    action.paused = true;
    action.enabled = true;
    mixer.update(0);
    $('scrub').value = t;
    $('time').textContent = t.toFixed(2) + ' s';
}
function selectClip() {
    mixer.stopAllAction();
    if (known) model.traverse(node => node.morphTargetInfluences?.fill(0));
    const clip = clips[$('clip').selectedIndex];
    action = mixer.clipAction(clip).reset().setLoop(T.LoopOnce, 1).play();
    action.clampWhenFinished = true;
    $('scrub').max = clip.duration;
    const hold = known && ['Neutral','Happy','Surprise','Curious','Sleepy'].includes(clip.name);
    seek(hold ? clip.duration / 2 : 0);
    playback(false, hold ? 'Held expression · midpoint' : 'Paused');
}
function start(restart) {
    if (restart || action.time >= action.getClip().duration) seek(0);
    action.paused = false;
    playback(true, 'Playing');
}
function dispose(root) {
    root?.traverse(node => {
        node.geometry?.dispose();
        node.skeleton?.dispose();
        for (const mat of [].concat(node.material || [])) {
            for (const value of Object.values(mat)) if (value?.isTexture) {
                value.dispose();
                value.source.data?.close?.();
            }
            mat.dispose();
        }
    });
}

async function load(file) {
    const current = ++ticket;
    $('status').textContent = file ? 'Reading local file…' : 'Loading CF-06B…';
    try {
        let bytes;
        if (file) bytes = await file.arrayBuffer();
        else {
            const response = await fetch('./C3-face.glb');
            if (!response.ok) throw Error('Master body unavailable');
            bytes = await response.arrayBuffer();
        }
        const header = new DataView(bytes);
        if (bytes.byteLength < 20 || header.getUint32(0,true) !== 0x46546c67 ||
            header.getUint32(4,true) !== 2 || header.getUint32(8,true) !== bytes.byteLength)
            throw Error('Choose a binary glTF 2.0 (.glb) file');
        const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),
            n => n.toString(16).padStart(2,'0')).join('');
        if (!file && hash !== digest) throw Error('Master body checksum mismatch');
        const manager = new T.LoadingManager();
        manager.setURLModifier(url => {
            if (/^(blob:|data:)/.test(url)) return url;
            throw Error('Choose a self-contained GLB with embedded resources');
        });
        const gltf = await new GLTFLoader(manager).parseAsync(bytes, '');
        if (ticket !== current) { dispose(gltf.scene); return; }
        const box = new T.Box3().setFromObject(gltf.scene);
        if (box.isEmpty()) { dispose(gltf.scene); throw Error('No visible geometry in this file'); }
        mixer?.stopAllAction();
        if (model) { scene.remove(model); dispose(model); }
        model = gltf.scene;
        scene.add(model);
        known = hash === digest;
        if (known) {
            // C3 delegates felt colour to the client. Use controls.json's sRGB skin_preview.
            const skin = model.getObjectByName('master_body').material;
            skin.color.setHex(0xf7c796).convertSRGBToLinear();
            skin.metalness = 0;
        }
        bounds = box;
        mixer = new T.AnimationMixer(model);
        rest = new Map();
        model.traverse(node => { if (node.isBone) rest.set(node,node.quaternion.clone()); });
        $('pose').value = 'Rest';
        $('pose').disabled = !known;
        clips = gltf.animations;
        $('clip').replaceChildren(...clips.map((c,i) => new Option(c.name || 'Clip ' + (i+1),i)));
        $('animation').disabled = !clips.length;
        $('loop').checked = false;
        action = null;
        if (clips.length) selectClip();
        else { playback(false,'No embedded clips'); $('time').textContent = ''; $('scrub').value = 0; }
        $('title').textContent = known ? 'C3 master body' : file.name;
        $('status').textContent = known ? 'CF-06B · Face-equipped review candidate' : 'Local import · Unverified asset';
        $('facts').textContent = known ? '10,420 triangles · 416,520 bytes. Body-only replay passed 24 motions and 7 transitions. Posed overlaps and wrist crush remain. Felt shader and physical devices await review.' : bytes.byteLength + ' bytes · Local file only';
        $('hash').textContent = 'SHA-256 ' + hash;
        frame('Full');
    } catch (error) {
        if (ticket === current) $('status').textContent = 'Load failed: ' + error.message + (model ? '. Previous model retained.' : '');
    }
}

async function init() {
    renderer = new T.WebGLRenderer({antialias:true});
    renderer.outputEncoding = T.sRGBEncoding;
    renderer.setPixelRatio(Math.min(devicePixelRatio,2));
    $('viewport').append(renderer.domElement);
    orbit = new OrbitControls(camera,renderer.domElement);
    orbit.enablePan = false;
    orbit.addEventListener('change', () => { dirty = true; });
    new ResizeObserver(() => {
        const {width,height} = $('viewport').getBoundingClientRect();
        renderer.setSize(width,height,false);
        camera.aspect = width/height;
        camera.updateProjectionMatrix();
        frame(view);
    }).observe($('viewport'));
    poses = await (await fetch('./poses.json')).json();
    $('pose').replaceChildren(...Object.keys(poses).map(name => new Option(name,name)));
    $('pose').onchange = applyPose;
    for (const button of document.querySelectorAll('[data-view]')) button.onclick = () => frame(button.dataset.view);
    $('file').onchange = e => { const file = e.target.files[0]; if (file) load(file); e.target.value = ''; };
    $('clip').onchange = selectClip;
    $('replay').onclick = () => start(true);
    $('play').onclick = () => {
        if (playing) { action.paused = true; playback(false,'Paused'); }
        else start(false);
    };
    $('scrub').oninput = e => { seek(Number(e.target.value)); playback(false,'Paused'); };
    let previous;
    renderer.setAnimationLoop(now => {
        const dt = previous === undefined ? 0 : Math.min((now-previous)/1000,.1);
        previous = now;
        if (playing) {
            dirty = true;
            mixer.update(dt);
            if (action.paused) {
                if ($('loop').checked) start(true);
                else playback(false,'Finished');
            }
            $('scrub').value = action.time;
            $('time').textContent = action.time.toFixed(2) + ' s';
        }
        if (dirty) {
            renderer.render(scene,camera);
            dirty = false;
        }
    });
    await load(null);
}
init().catch(error => { $('status').textContent = 'Viewer unavailable: ' + error.message; });
