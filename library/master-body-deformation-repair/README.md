# CF-07B · Bounded repair closeout

**STOP — retain C3. D2 is a partially improved experimental candidate, not a successful overall repair.** One regional weight strategy and one correction were executed. Seated intersection counts and wrist twist improved, but visible overlap remains, knee collapse worsened, and wrist flex/extension each gained one crushed triangle. No further repair pass is authorized by this closeout.

Base: latest main `b79fbef` (CF-07B plan), Studio baseline `b54477b6d0355cea1b27d186caf816c3c08e3754`. Pinned read-only Astral Bloom suite `4ef6a3095f365208345fa358f4ac4c450b7a6ae8`. Original body and face files and Studio default are unchanged. No Blender, Meshy, paid resources, client edits, reconstruction or Studio feature work.

## Method and diagnosed regression

Native `characterforge.meshops.stage(..., reweight-region)` receives explicit fixed seeds. Existing nonzero influences are raised to an exponent and renormalized; no bone influence is introduced. D1 sharpens the anterior leg/trunk blend (power 1.4) and forearm/hand blend (1.15). It worsens seated penetration and wrist twist, so it is rejected. The single correction D2 softens the same rows with powers 0.8 and 0.85. Elbow, shoulder, neck and head weights are not deliberately retuned. No optimizer, new solver, remeshing, corrective or motion change was introduced.

**Mask audit:** the anterior leg/trunk selection tests `0 < sum(leg weights) < 1` without a tolerance. Float32 weights on some lower-leg and foot rows sum just below one, so the mask also includes those rows. The changed region therefore reaches the foot, not just the hip. This explains why the knee can change despite the intended hip scope; attribution is not a separate ablation test. This defect is preserved and disclosed rather than silently launching a third trial. A future reauthorized pass must constrain anatomical height and use a tolerance before any new evaluation.

939 rows change: 516 anterior leg-mask rows and 423 wrist rows. Positions, normals, indices, topology and rest silhouette are exactly equal; max/p95 vertex movement and geometry deviation are **0 m**, hence rest silhouette IoU against C3 is **1** in every view. Weight changes and exact vertex IDs are in each plan and evidence.json.

## Unchanged motion evidence

All three body exports pass the unchanged 24-motion, 7-transition / 23-step replay. All required samples match, no motion or transition newly fails relative to C3. Raw runner comparison sections compare against the registered Birdsong replacement, not C3; use the three replay files or evidence.local_suite for C3 deltas. All local motion counts equal the authoritative runner counts.

| Pose | C3 torn/crushed | D2 torn/crushed | C3 intersections | D2 intersections |
| --- | --- | --- | --- | --- |
| knitting | 0/0 | 0/0 | 46 | 46 |
| laughing, hands to chest | 0/2 | 0/2 | 3 | 3 |
| looking over her glasses | 1/1 | 1/1 | 33 | 33 |
| proxy: sip from a cup | 0/7 | 0/7 | 2 | 2 |
| proxy: wrist deviation | 0/0 | 0/0 | 0 | 0 |
| proxy: wrist extend | 0/0 | 0/1 | 1 | 2 |
| proxy: wrist flex | 0/0 | 0/1 | 1 | 1 |
| proxy: wrist twist | 0/7 | 0/0 | 5 | 2 |
| raising a teacup | 0/3 | 0/3 | 1 | 1 |
| rest | 0/0 | 0/0 | 0 | 0 |
| seated, hands on knees | 1/5 | 1/4 | 185 | 152 |
| sit on bench | 1/5 | 1/4 | 184 | 151 |
| wave | 5/0 | 5/0 | 0 | 0 |

Residual tears unchanged: wave 5; head turn and telescope 3 each; seated, glasses, head nod and sideways glance 1 each. See full sample map for transition counts.

Intersection counts are non-adjacent triangle crossings, not penetration volume or a clearance guarantee. Matched renders show the belly/thigh overlap persists. Glasses and knitting forearms remain embedded in the torso. These poses conflict with the master body’s proportions; coupling the belly to the forearm would sacrifice independent control. Character-specific pose/prop fitting is a future option for Birdsong, not implemented here and not substituted for this replay.

| Collapse proxy (higher is less radial collapse) | C3 min / p5 | D2 min / p5 |
| --- | --- | --- |
| elbow in looking over her glasses | 0.710606 / 0.756661 | 0.710606 / 0.756661 |
| elbow in raising a teacup | 0.767176 / 0.810662 | 0.767176 / 0.810662 |
| hip in sit on bench | 0.784136 / 0.790343 | 0.784136 / 0.790343 |
| knee in sit on bench | 0.776145 / 0.793798 | 0.724949 / 0.793798 |
| shoulder in wave | 0.761436 / 0.861082 | 0.761436 / 0.861082 |
| wrist in proxy: sip from a cup | 0.725204 / 0.875239 | 0.725204 / 0.875239 |
| wrist in proxy: wrist flex | 0.836568 / 0.937430 | 0.836568 / 0.937430 |
| wrist in proxy: wrist twist | 0.900821 / 0.903485 | 0.900718 / 0.903272 |

The knee minimum falls from 0.776145 to 0.724949 (about 6.6% relative); its p5 is unchanged. Hip minimum and tea elbow, wave shoulder, wrist flex and sip collapse are unchanged. Twist radial collapse changes slightly despite its crushed-triangle improvement: these metrics measure different defects. D2 fails the requested no-meaningful-regression gate.

## Asset and preservation evidence

| Asset | Triangles | Bytes | SHA-256 |
| --- | --- | --- | --- |
| C3 body | 10000 | 365372 | `851aae678e54837c40abf62a04cfee7eb17960121bdd9b201ea4a075acbb6c0d` |
| C3 face | 10420 | 416520 | `f4f1853ccfb03cbb709e52abd13a30c8b4b685076b16db5a001467f74ee59b84` |
| D1 body | 10000 | 485684 | `98453438f3f043f4745009bd13cc70d30e443037bc0442b75578c6eb23b8a5c0` |
| D1 face | 10420 | 536840 | `27a6c9a71f39b26b2e48c69dec08d1c066adddf4eba746902208bf2d632dd615` |
| D2 body | 10000 | 485684 | `46f72d83fe2ed4bef548c97dde5171354ee9c0f0bc1947bf53fbdb3682fb7c50` |
| D2 face | 10420 | 536840 | `f6f3f0ca2a1ce2a1eeb56be8d5b829184d6c5bb47438da8fdfb687c4cded615d` |

All candidates retain 5,002 body vertices, 10,000 body / 10,420 assembled triangles, the 24-bone hierarchy, transforms, inverse binds and continuous closed body topology (one component, Euler 2, zero boundary/nonmanifold/duplicate/zero-area faces). Rest intersections remain zero. Byte growth comes from the existing append-only native weight writer; all assets remain below 2.5 MB.

Preservation checks compare every original binary byte as a prefix, all nodes/skin/animations/materials, all seven face meshes and morph data, body position/normal/index accessors, head weights and nonzero influence support. The two exports receive the same seed plan, so the face-equipped body and bare-body weights agree. All eight clips, Head-local coordinates, attachment transforms and facial clearance are unchanged by construction and decoded checks.

## Visual and runtime scope

[Studio seated comparison](studio-comparison-Seated.png) · [rest](studio-comparison-Rest.png) · [glasses](studio-comparison-Glasses.png) · [tea](studio-comparison-Tea.png) · [wave](studio-comparison-Wave.png) · [joint closeups](joint-closeups.png). Software front/profile/three-quarter sheets also cover knitting and wrist twist. Both viewers use matched lighting and framing within their own before/after comparisons. Original Meshy and CF-01-P controls remain in CF-05A/B evidence; they were not regenerated or acquired here.

Playwright used installed Chromium and SwiftShader on the existing Studio. A separately hash-registered in-memory test fixture serves each exact face GLB and replaces only the expected asset hash in the viewer module. Test-only object access permits fixed camera positioning. Unknown-file checks and the entire original lighting/material path remain active. Studio source and default asset are unchanged; its displayed “C3 / CF-06B” label remains the original UI, so identify D2 captures by filename and studio-validation.json hash, not that label.

Both actual assets loaded with zero page exceptions; all eight clips advanced and scrubbed. Blink closed both eyes, wink closed only the right eye, and the existing client-vendored GLTFLoader smoke passed on D2. Body poses and Head attachments rendered in Studio. **Suspected overexposure remains visible in both baseline and candidate** and was not adjusted. Software rendering is a separate review proxy, not a claim about the client felt shader.

## Tests and continuation

Run and recorded: full pinned body replays (C3/D1/D2); five wrist proxies each; rest and 12 posed intersection checks each; collapse and topology; decoded preservation and byte-identical export reproduction; original facial-construction regression tests; existing loader smoke; Studio playback and matched captures. No physical phone/Safari, held props, garment fitting, client felt shader or general glTF conformance validation was run. Full replay is body-only; face-equipped preservation and playback use separate checks.

Reproduce from repository root with the client pinned to the revision above:

```sh
python library/master_body_deformation_repair.py --client /path/to/pinned-client --out /tmp/cf07b-fresh
python library/master_body_deformation_repair_review.py  # rebuild recorded sheets/report
python -m unittest discover -s library -p test_master_body_deformation_repair.py -v
node library/facial_construction_loader_smoke.cjs /path/to/pinned-client library/master-body-deformation-repair/D2-face.glb
python studio/serve.py  # after the existing locked npm installation
node library/master_body_deformation_repair_studio.cjs
```

The experiment refuses existing output GLBs. Stop condition reached: one strategy and its single correction are exhausted; no safe net improvement was established. **C3 remains the retained baseline.** D2 is available for inspection only, with the numeric tradeoffs above. No second major pass, reconstruction or Studio expansion has started.
