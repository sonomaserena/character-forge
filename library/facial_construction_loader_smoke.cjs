const fs = require('node:fs');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {resolve} = require('node:path');
// Use the client's vendored loader without running the game.
const vendor = resolve(process.argv[2], 'prototype/hatch/vendor');
const THREE = global.THREE = require(vendor + '/three-0.149.0.min.js');
global.self = global;
require(vendor + '/GLTFLoader-0.149.0.js');
const bytes = fs.readFileSync(process.argv[3]);
const data = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
new THREE.GLTFLoader().parse(data, '', ({scene, animations}) => {
    assert.deepEqual(animations.map(clip => clip.name), [
        'Expression study', 'Blink', 'Wink', 'Neutral', 'Happy', 'Surprise', 'Curious', 'Sleepy'
    ]);
    const mixer = new THREE.AnimationMixer(scene);
    const expected = {
        Blink: [.35, {eyeLeft: [1, 0, 0], eyeRight: [1, 0, 0], mouth: [1, 0]}],
        Wink: [.4, {eyeLeft: [0, 0, 0], eyeRight: [1, 0, 0], mouth: [.42, 0],
                    browLeft: [0], browRight: [0]}],
        Neutral: [.5, {mouth: [0, 0], eyeLeft: [0, 0, 0], eyeRight: [0, 0, 0]}],
        Happy: [.5, {mouth: [1, 0], browLeft: [.25], browRight: [.25]}],
        Surprise: [.5, {mouth: [0, 1], browLeft: [1], browRight: [1]}],
        Curious: [.5, {eyeLeft: [0, .65, 0], browLeft: [.8], browRight: [0]}],
        Sleepy: [.5, {eyeLeft: [.76, 0, 0], eyeRight: [.76, 0, 0]}],
    };
    const samples = [];
    for (const [name, [time, expectedWeights]] of Object.entries(expected)) {
        const clip = THREE.AnimationClip.findByName(animations, name);
        mixer.clipAction(clip).play();
        mixer.setTime(time);
        const measured = {};
        for (const [part, weights] of Object.entries(expectedWeights)) {
            const actual = scene.getObjectByName(part).morphTargetInfluences;
            assert.equal(actual.length, weights.length);
            actual.forEach((value, i) => assert.ok(Math.abs(value - weights[i]) < 1e-6,
                `${name} ${part} weight ${i}: ${value}`));
            measured[part] = actual.map(value => Number(value.toFixed(6)));
        }
        samples.push({clip: name, time, weights: measured});
        mixer.stopAllAction();
    }
    const candidate_sha256 = createHash('sha256').update(bytes).digest('hex');
    console.log(JSON.stringify({candidate_sha256, three_revision: THREE.REVISION,
        clips: animations.map(c => c.name), samples}, null, 2));
}, error => { console.error(error); process.exitCode = 1; });
