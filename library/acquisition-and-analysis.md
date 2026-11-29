# Asset acquisition and analysis · 2026-11-29

**Milestone: complete for acquisition, provenance and analysis; construction not started.** All 48 cataloged artifacts (137 files) were acquired and verified, and all were measured. No Blender, no Meshy credits, no change to Astral Bloom, no production approval, and nothing research-restricted was acquired. Binaries stay in a private cache. The repository holds only pins, measurements and evidence.

## What was acquired

Every file below is pinned in [catalog.json](catalog.json) and was fetched, verified against its pin and receipted. Licenses were read from the files themselves, not only from the store pages.

| Source | Exact provenance | License evidence | What it contributes |
|---|---|---|---|
| KayKit Adventurers 1.0 | GitHub commit `672074b`, Git blobs for Knight, Mage, Rogue, Rogue_Hooded, Barbarian and the mug prop (glTF, bin, texture) | `LICENSE.txt` at that commit: CC0 1.0 | Chibi comparator bodies, 76 clips each, rigid props on hand slots |
| Quaternius Universal Base Characters, Standard | itch.io upload 15861669, zip SHA-256 `fdbf1804…` | `License_Standard.txt` in the zip: CC0 1.0. The store page declares CC0. | Superhero female and male bodies, hair buns, long hair, simple-parted hair and female eyebrows |
| Quaternius Modular Character Outfits – Fantasy, Standard | itch.io upload 16289385, zip SHA-256 `c3468b18…` | `License_Standard.txt`: CC0 1.0 | Female peasant and ranger outfits, whole and as separate arms, body, legs, feet, hood and pauldrons |
| Quaternius Universal Animation Library, Standard | itch.io upload 17958403, zip SHA-256 `cc73fc4e…` | `License.txt` and `README.txt`: CC0 1.0 | 43 clips on the mannequin (the store's 120+ includes the paid tier) |
| Mesh2Motion app | GitHub commit `2609e03`, Git blobs for the human model, skeleton, base and mannequin-female variations, and 17 clips | `LICENSE-CC0.MD`, plus per-variation licenses in `src/lib/RigConfig.ts` | Sitting enter/idle/talking/writing, greeting, consume (drink), clapping, head nod, idle talking and listening, pickup, tired, two walks, fishing cast and reel, rest pose |
| Poly Haven Knitted Fleece, Wool Boucle | `dl.polyhaven.org` 1k JPG diffuse, OpenGL normal, roughness, ARM and displacement, with SHA-256 pins. The MD5s match Poly Haven's API. | polyhaven.com/license: CC0. Credits: colormass (photography), Rico Cilliers (processing). | Tiling knit material sets for a later UV-capable material test |

**Deliberately not acquired.** Mesh2Motion's Sophia (CC-SA 4.0); Jay, Sintel and Bunny (Blender Studio, CC-BY); the 23 PSX variations, which are credited to a third party with no separate license statement; and the `CC-SA` folder of the source-art repository. The source-art repository is otherwise `.blend`-only and unreadable without Blender. RaBit and StdGEN remain reference-only.

**Upstream defects recorded, not hidden.** Both Superhero body glTFs reference textures missing from Quaternius's own zip (`T_Eye_Normal_png.png`, and also `T_Hair_1_Normal_png.png` for the male). The catalog lists them under `missing_upstream_dependencies`, so acquisition can tell a known gap from a changed archive.

## What the measurements say

### Three skeleton families, and one of them is a working modular system

[components.json](components.json) groups every skinned artifact by comparing joint names, parents and rest-pose joint positions.

**Quaternius, 65 joints** (19 members), Unreal-mannequin layout: `root, pelvis, spine_01–03, neck_01, Head`, clavicles and full five-finger chains. Both bodies, every hair part, all ten female garment parts, both assembled outfits and the animation library are bound to it. Each garment part matches the female body joint for joint, at the same rest pose, with inverse-bind matrices that agree exactly (difference 0.0). This is the Sims-style arrangement in miniature: interchangeable arms, torso, legs, feet, head and accessory slots on one rig. Each garment part also carries the patch of skin it covers, and the pack's readme says to hide the body under clothing. That is how they avoid interpenetration. The male body and the animation library share the hierarchy at a different rest pose.

**Mesh2Motion, 66 joints** (21 members). This is the same mannequin layout as Quaternius: 64 joint names are identical, and the only differences are `head` against `Head` plus an extra `head_leaf`. The clips are rotation-led, as the project's animator guide promises: no joint below the hips moves its translation in any of the 17 clips. All 21 Workshop roles map.

**KayKit, 41 joints** (5 members). There is no neck and no clavicle: the arms and head hang straight off `chest`. Hand and foot IK controls are part of the skin's joint list. Bodies are a mix of skinned limbs and rigid pieces parented to `head`, `chest` and hand slots (helmets, capes, weapons). Eighteen of the 21 Workshop roles map, and neck and both shoulders have no source.

[role-maps.json](role-maps.json) gives each family's mapping onto the Workshop's 24 bones. Mrs. Birdsong's own replacement (`71e595fe…`) maps 21 of 21 with the same inspector, with bind matching rest.

### No donor body has Mrs. Birdsong's proportions

Measured on skinned geometry at rest. Head length runs from the neck joint (KayKit: the head joint) to the top, so hair and helmets count.

| Body | Heads tall | Shoulder width ÷ height | Hip height ÷ height | Triangles |
|---|---|---|---|---|
| Mrs. Birdsong replacement (Workshop) | 2.76 | 0.264 | 0.421 | 12,051 |
| KayKit (five bodies) | 2.16–2.31 | 0.18–0.19 | 0.18–0.19 | 5,683–6,952 |
| Mesh2Motion base / female mannequin | 4.85 / 5.08 | 0.190 / 0.156 | 0.50 / 0.52 | 13,757 / 14,244 |
| Quaternius Superhero female / male | 6.30 / 6.28 | 0.171 / 0.233 | 0.53 / 0.53 | 15,060 / 14,318 |

KayKit gets the head roughly right but puts the hips at under a fifth of the body's height. The realistic bodies have her hip height but a head a third the size, and every donor is narrower in the shoulder. She sits between the families, so a donor body would need re-proportioning severe enough that little of its topology would survive. Donors should supply conventions, garment construction, weights and motion, not her body.

### Materials

Quaternius garments use full PBR sets (base colour, normal, ORM) on shared atlases, with UVs. KayKit uses one unlit-style atlas, no normal maps, with UVs. Mesh2Motion's figures are untextured. The Workshop's felt shading does not read UVs or tangents, so none of these material setups transfers as-is. The Poly Haven knit maps can be judged only on a UV-capable sample under the client's shader, which remains a separate, owner-gated test.

## Tooling added and changed

- **Catalog schema 2 and acquisition** ([asset_library.py](asset_library.py)). Per-file pins (Git blob or SHA-256), pinned archives with exact-member extraction, content-addressed storage, receipts with per-file hashes, `acquire-all`, `analyze` and `compare`. It refuses on any mismatch, unsafe name, uncovered external URI or uncleared rights before writing anything. Schema-1 artifacts and all ten original tests still pass.
- **Deep inspector** ([gltf_inspect.py](gltf_inspect.py)). Reads GLB and glTF with sibling files and refuses path traversal. It reports skeleton hierarchy, rest heads, bind-versus-rest agreement, canonical role mapping, skin-weight statistics, linear-blend rest bounds, proportions, welded topology (reusing `characterforge.advanced` adjacency, components and edge-use helpers), materials, morph targets, and clips with genuinely moving translation channels.
- **Meshopt decoder** ([meshopt.py](meshopt.py)). The Mesh2Motion clips are compressed with `EXT_meshopt_compression`, which neither the inspector nor CharacterForge's GLB reader could open. The decoder's verification is recorded in [resources.md](../docs/foundation/resources.md#meshoptimizer).
- **Normalize and assemble** ([assemble.py](assemble.py)). This bridges library assets to the existing tools. Any readable glTF becomes the plain single-buffer GLB that `characterforge.meshops.GLB` accepts. Parts on an identical bind pose become one skinned mesh, and the tool refuses when any joint's inverse bind differs.
- **Garment evaluation** ([garment_eval.py](garment_eval.py)). Explicit, data-derived poses and sampled clip frames, with two weightings of the same garment scored against each other.
- **Tests.** Eleven new offline tests in [test_pipeline.py](test_pipeline.py); 21 of 21 library tests pass. The repository's 33 tests pass. With pinned Astral Bloom worktrees at `4ef6a30` and `c49456d`, the 11 client-isolation tests ran for the first time and passed (96.7 s).

## The donor experiment: one sleeve-to-torso boundary

Full record: [evidence/donor-sleeve-transfer-2026-11-29.json](evidence/donor-sleeve-transfer-2026-11-29.json).

The Quaternius peasant sleeve arrives with weights painted by an artist, which makes an honest ground truth. I assembled it with the female body into one skinned mesh, regenerated the sleeve's weights from the body's arm faces with the unmodified `characterforge.advanced transfer-weights`, and compared the two weightings. The comparison used six explicit poses and eight frames each of three real Mesh2Motion clips (greeting, sitting idle, consume), retargeted onto both assemblies by the unmodified `characterforge.rigtools retarget-rotations`.

**Only pure nearest matching passes.** The transfer succeeds at an 8 cm reach with the normal filter off, matching all 5,436 vertices: the peasant sleeve stands up to 6.6 cm off the arm. Every normal-filtered or tighter configuration refuses, because separate cuff and trim shells get no seeds at all, and the tool's inpainting cannot cross from one connected piece into another. This is a real limitation for garments built from separate shells.

**It deforms almost like the artist's version, except at the wrist.** Mean posed deviation is under half a millimetre. The 95th percentile is 3.6 mm or less in the explicit poses and 5.6 mm or less in the clips. Drag onto torso joints is negligible: 5 of 5,409 arm vertices carry more than 10% torso weight. The transferred sleeve does add torn edges by the Workshop's own criterion (longer than twice rest length): 2 in "hands to chest", 1 in "wave", and up to 15 more per frame than the artist's in the drinking clip. Localized by dominant joint, the extra tears sit on `hand`, `lowerarm` and `thumb_02`, which is the wrist and cuff boundary. The artist's own weights also tear 5–18 edges under the greeting, but only in the finger roots, where retargeted finger curls stretch tiny web edges in the bare-hand skin.

**Verdict.** On its own, `transfer-weights` is not good enough to weight a cuffed sleeve. That is the same region where Mrs. Birdsong fails today (knitting 35 torn edges, raising a teacup 30, wave 70). Artist-authored or template weights remain the baseline.

**Real-client baseline replay.** The pinned Birdsong case now replays here: report `9297402b…` at client `4ef6a30` reproduces the archived failure rows exactly, with 11 failed motions. Any donor-built candidate must beat this.

## Recommended construction route for Mrs. Birdsong

The owner should treat this as a recommendation, not an authorization. Each step gates the next.

1. **Body: original, not donated.** Build a Celestial Folkcraft doll master body to her measured landmarks (2.76 heads, shoulders 0.26 of height, hips at 0.42), using the Workshop's 24 bone names so the runtime and the replay suite apply unchanged. Bind it with the existing `bind-template` from explicit landmarks, which are the rest heads already measured on the replacement. Keep a second role map to the mannequin family so Quaternius and Mesh2Motion clips retarget through the existing tool.
2. **Garments: follow the Quaternius slot convention.** Split her into separate skinned parts on that one skeleton: sweater body with turtleneck, sleeves with cuffs, trousers, boots, hair, plus rigid accessories (glasses, teacup) on hand and head attachment points the way KayKit uses hand slots. Each part carries the skin it covers and the body is hidden underneath, which removes interpenetration by construction.
3. **Weights: start from templates, not bare transfer.** Use the measured Quaternius parts as weight templates: the sleeve for her sleeves, the torso for her sweater body, the feet for her boots. The buns should be rigid on `Head`, exactly as the Quaternius buns are (all nine shells weighted 100% to the head). Before trusting transfer on her cuffs, add one capability to `transfer-weights`: explicit cross-component seeding, so a floating cuff inherits from the sleeve it belongs to. Then re-run this experiment and require zero added torn edges.
4. **Motion: the clips she needs already exist under CC0.** Sitting enter/idle/talking, greeting, consume, clapping, head nod, idle talking and listening, and pickup all map 21 of 21 roles onto the Workshop. Joint-axis basis quaternions between families must be measured, not assumed, before retargeting onto the Workshop rig.
5. **Validate with the gates that already exist.** Run the full Birdsong replay (all 24 motions and 7 transitions), not just the poses that improve. Add a client path for multi-primitive assemblies, since the replay accepts one body primitive today. Then do visual review at phone scale and device checks. Material work (knit maps) waits for a UV-capable sample and the client shader test.

## Limits of this evidence

Measured locally: hashes, structure, rest-pose geometry, weights, topology, and posed geometry under linear-blend skinning. Not measured: the client motion suite on a garment assembly, runtime collision, visual quality, device performance. The penetration counts in the experiment are relative only, because the Quaternius convention places garment skin over a body that is meant to be hidden. Role maps are name-based and need review. Archive pins are the bytes observed on 2026-11-29. A later re-upload by Quaternius will be refused until it is reviewed and pinned afresh.

## Handoff

The next host needs Python, this branch and the private cache, or network access plus the three archives to rebuild it with `acquire-all`. The next discriminating operations are cross-component seeding for `transfer-weights`, re-scored against `evidence/donor-sleeve-transfer-2026-11-29.json`, and an owner decision on authoring the original master body to the landmarks above.
