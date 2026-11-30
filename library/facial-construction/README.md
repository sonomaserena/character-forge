# CF-06A • C3 facial feasibility

**Stage verdict — review candidate, placement gate open.** C3 can carry independent blinks, bounded lateral gaze and distinct animated expressions within the trial budget. The neutral stitch ends and lifted brows show local clipping. The single alignment correction is spent. Owner visual review is the stopping point.

[Neutral GLB](C3-face.glb) · [Reference comparison](reference-comparison.png) · [Expression views](expressions.png) · [Blink, gaze and wink](movement.png) · [Animated GLB sampler playback](expression-study.gif) · [Head turn with arm gesture](turn-and-gesture.png)

## Construction and likeness

Built on CharacterForge main 6bb2f327bb4eb431940d2cdbba61a1b64e9c53b3. CF-01-P matches its registered SHA-256, 6c68b5ee7b7d7c189590bf8351743d65ed44cc2268fbadc0dd661777cc0ea8ab. The reference comparison pairs its approved front view with the owner's textured Meshy front render and the candidate. The rounded ovals, light pinpoints, arched brows, short smile and existing nose follow both inputs. The C3 face has more angular shading around the nose, thinner brow ends and less warmth in the cheeks. Blush was deferred to avoid a hard opaque disk on alternate skin tones. The skin preview uses the CF-05B colour. The GLB retains the client's original body material slot.

Astral Bloom visual and runtime references came from 363728d90e2acae2f17d35a534fc8fa5656eb6f9. The concept brief specifies dark highlighted eyes and simple mouths. The visual blueprint calls for matte felt and embroidered detail at mobile distance. Paths and digests are recorded in [reference hashes](astral-reference-sha256.txt).

The first fit estimated landmark proportions from CF-01-P and the source views. The [initial neutral](initial-neutral.png) left a shading ridge outside the brow. One correction used dark base-colour samples from the original Meshy GLB, read at its UV vertices and scaled to the 1.7 m C3 height. On the +X half the eyes occupied roughly x 0.105–0.174, y 1.31–1.43, brows x 0.12–0.194, y 1.46–1.51, and the mouth x 0–0.067, y 1.21–1.25. This moved the neutral centers outward and aligned the mouth and brow arcs. No texture entered the candidate. The eye, glint, brow and mouth reuse one triangulated shallow disk topology. Each vertex uses the foremost C3 triangle at its x,y and a small forward relief. Projected rest and target positions are stored relative to Head. The +X eye is the doll's left. The nose tip around y 1.31 stands forward of the mouth, whose neutral upper edge stays below y 1.25. See [local anchor positions and tangent frames](validation.json).

## Controls and evidence

[Controls](controls.json) contains authoring ranges, matte colour slots, channel limits and presets. The exporter converts those channels to standard per-mesh glTF POSITION and NORMAL morphs. Eye and glint meshes each expose closed, left and right. The brow meshes expose lift. The mouth exposes smile and open. Skin tone, static spacing, width, aspect and arch are authoring or client material settings. The named presets and combination logic live in the JSON and Python sampler. The GLB itself opens at neutral and carries the 3.1-second Expression study clip with seven weight tracks. GLB linear interpolation blends stable vertices between key poses. Glints move under the skin at full closure. The GIF samples that exported clip every 50 ms.

The close crops show happy opening into a broader smile, surprise with a round mouth and raised brows, curious asymmetry and sleepy narrowed eyes. The blink sequence closes to a dark stitch and reopens. The wink holds one eye open at surprise. At 192 px full-body height, blink and surprise read more clearly than gaze. Lateral eye motion is visible side by side in the close views, but isolated phone frames give a weak directional cue. Sad remains schema-only.

**Contact limit.** No obvious detached silhouette appears in the profile stills. The close render shows small breaks at stitch ends and residual ridges around moved features. Sampling every face vertex and triangle centroid against the front skin finds five of 101 left-brow samples beneath the skin at neutral, 26 at happy, and two mouth samples at neutral. Local happy brow penetration reaches 3.10 mm on the right. Mixed half-blink and gaze also put seven samples on each eye below the surface. This explains potential flicker during interpolation. The sampled distances run along +Z. They do not certify continuous collision clearance or device depth behavior. Full closure hides both glints, and the rendered closed pose has no open oval. [Clearance samples](surface-clearance.json)

## Preservation, budget and runtime

| Measure | Result |
|---|---|
| C3 face candidate SHA-256 | 17311e671c85cbc247770d41493acc887aa9446012e51967f3fd489574eaa4bf |
| Body + face triangles | 10,000 + 420 = 10,420 |
| Size | 401,912 bytes, increase of 36,540 |
| Primitives / expected opaque draws per single pass | 8 total, 7 added |
| Texture memory | 0 added |
| Skeleton | Original 24 joints, seven rigid mesh children added under Head |

The byte-repeatable export preserves the entire original binary buffer as a prefix. Original mesh, accessor and view descriptions, joint transforms, joint lists and inverse binds compare equal. The three facial regression tests passed, along with three existing C3 tests. The optional upstream Meshy simplification rebuild skipped because its build inputs were unset. The GLB parsed with the repository inspector. Control checks cover exported keys, normalization, target lengths, rigid head rotation and independent closure. The gesture image uses a local synthetic arm raise and head turn.

The pinned Workshop replay ran on the preserved C3 body at Astral Bloom 4ef6a3095f365208345fa358f4ac4c450b7a6ae8. Its report ID exactly reproduces CF-05B, cbaf347f53d5f37904e94562c9f51686ab96a11514babcf46dab2dd38b5c811d. All 24 motions and 7 transitions passed. Worst torn remains five on wave. Prior wrist crush and posed body penetrations carry forward. Facial evidence comes from separate local morph and attachment checks. [Body replay](body-replay.json)

The r149 GLTFLoader has morph handling. The resident code selects a skinned body, applies its own tint and felt shader, creates an outline and calls addResidentFace. Using this GLB there could duplicate features and requires a separate integration decision. Device performance, shader appearance and runtime playback are untested.

## Reproduce

From the repository root, using the existing NumPy and Pillow environment:

```sh
python library/facial_construction.py
OPENBLAS_NUM_THREADS=1 python library/facial_construction_review.py
python library/facial_construction_contact.py
PYTHONPATH=library:. python -m unittest test_facial_construction test_hybrid_surface_refinement
python -B -m characterforge.candidate --case birdsong-replacement --client "$PINNED_CLIENT" --candidate library/hybrid-surface-refinement/C3-body.glb --sha256 851aae678e54837c40abf62a04cfee7eb17960121bdd9b201ea4a075acbb6c0d
```
