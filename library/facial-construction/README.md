# CF-06B · C3 facial polish

**Review candidate.** The wink now uses a gentle closed-mouth smile, resting brows and forward gaze. The right eye closes over 100 ms, holds for 40 ms and reopens over 140 ms. The bilateral blink keeps its CF-06A timing, eye geometry and glint morphs. The brow and mouth fit changes are confined to depth and shading.

[Download the GLB](C3-face.glb) · [Updated animation study](expression-study.gif) · [Blink, gaze and wink comparisons](movement.png) · [Expression comparisons](expressions.png) · [Head turn and gesture](turn-and-gesture.png)

## Selectable clips

The GLB opens at neutral and contains eight named glTF animations. Select a clip by name in a GLB animation player. The existing morph targets and [control contract](controls.json) remain available.

| Clip | Duration | Playback |
|---|---:|---|
| Expression study | 4.80 s | Neutral, happy with bilateral blink, surprise, neutral, playful wink, curious, sleepy, neutral |
| Blink | 0.75 s | Bilateral close and reopen on the happy pose |
| Wink | 0.90 s | Gentle smile, right-eye wink, return to rest |
| Neutral | 1.00 s | Rest |
| Happy, Surprise, Curious, Sleepy | 1.25 s each | Blend into the existing pose, hold, then return to rest |

The GIF samples the study from the exported weight tracks at 20 frames per second. The separate right wink uses 42% of the existing smile target. The study returns to rest after surprise before beginning the wink.

## Surface fit

The CF-06A export at commit [f45d86a](https://github.com/sonomaserena/character-forge/commit/f45d86aef6d1ba759bb54bd38f34b958f5a9b4d0) is the comparison baseline. The revised brow and mouth meshes retain their exact XY positions, triangle indices and target displacements in XY. The exporter measures depth over projected triangle overlaps and lifts only vertices incident to a triangle that falls below the clearance margin. Applying the same correction at rest and at each morph target carries the fit through interpolation. Normals are regenerated from the corrected vertices. The original CF-01-P and textured Meshy proportions and the starting fit are documented in the [CF-06A reference comparison](reference-comparison.png).

| Part | CF-06A minimum | CF-06B minimum | Clipping poses in CF-06B |
|---|---:|---:|---:|
| Right brow | −4.281 mm | +0.585 mm | 0 of 50 |
| Left brow | −5.514 mm | +0.459 mm | 0 of 50 |
| Mouth | −3.817 mm | +0.592 mm | 0 of 1,275 |

These are exact triangle-plane extrema for each tested blend. The verification sampled the brow lift and the full smile/open weight simplex on a denser grid than the fitting pass. Clearance is measured along Head-local +Z. The sampled maximum forward gap is 12.03 mm at the left brow. The profile and three-quarter renders show continuous brow and mouth strokes. Raised brows still reveal some of C3’s original surface shading underneath. [Numerical comparison](surface-clearance.json)

## Protected body and validation

- The GLB is **416,520 bytes** with **10,420 triangles** across eight primitives. Facial geometry contributes 420 triangles, with zero texture bytes.
- Candidate SHA-256 is `f4f1853ccfb03cbb709e52abd13a30c8b4b685076b16db5a001467f74ee59b84`. The reproducible export preserves the original C3 binary buffer as a prefix, including positions, indices, normals, weights and inverse binds. All 24 original joints and transforms compare equal. The face stays rigidly attached to Head. [Structural validation](validation.json)
- The body replay on Astral Bloom `4ef6a3095f365208345fa358f4ac4c450b7a6ae8` passed all **24 motions and seven transitions**. It reproduced report ID `cbaf347f53d5f37904e94562c9f51686ab96a11514babcf46dab2dd38b5c811d`. The earlier wave tear count, wrist crush and posed penetration still apply. [Pinned body replay](body-replay.json)
- The vendored Three.js r149 loader and animation mixer selected each standalone clip by name and produced the expected face weights. Gameplay rendering, the felt shader and device performance remain outside this check. [Loader smoke results](loader-smoke.json)

## Reproduce

From the repository root with NumPy and Pillow available:

```sh
git show f45d86a:library/facial-construction/C3-face.glb >/tmp/CF-06A-face.glb
python library/facial_construction.py
OPENBLAS_NUM_THREADS=1 python library/facial_construction_review.py
python library/facial_construction_contact.py --baseline /tmp/CF-06A-face.glb
PYTHONPATH=library:. python -m unittest test_facial_construction test_hybrid_surface_refinement
node library/facial_construction_loader_smoke.cjs "$ASTRAL_BLOOM" library/facial-construction/C3-face.glb
python -B -m characterforge.candidate --case birdsong-replacement --client "$PINNED_CLIENT" --candidate library/hybrid-surface-refinement/C3-body.glb --sha256 851aae678e54837c40abf62a04cfee7eb17960121bdd9b201ea4a075acbb6c0d
```
