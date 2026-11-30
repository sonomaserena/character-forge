# CF-08 · Mrs. Birdsong reconstruction

**Isolated dressed review candidate, 30 November 2026. Not production approved, not integrated, not deployed.** Mrs. Birdsong is built as modular components on the retained C3 master body and the CF-06B face, following the [reconstruction plan](../birdsong-reconstruction-plan.md). The body and face bytes are untouched. No Meshy credits, Blender, client edits, Studio changes or general master-body repairs were used.

[Assembled GLB](birdsong.glb) · [Components](components/) · [Manifest](manifest.json) · [Review evidence](review.json) · [Pinned replay](replay.json) · [Studio validation](studio/studio-validation.json)

![Studio comparison: CH-02-P, C3, Birdsong](studio-comparison-rest.png)

## What she is made of

| Component | Triangles | Construction | Attachment |
|---|---:|---|---|
| Face accents | 476 | Two rosy blush discs conformed along the skin normal, coral nose cap over C3's nose bump | Head (rigid) |
| Hair | 3,828 | Coiled cap fitted to the skull and over the ears; honey coils with interleaved silver waves; two spiral yarn rosette buns; curly tendrils in front of the ears | Head (rigid) |
| Glasses | 850 | Round brass rims centred on the CF-06B eyes, arched bridge over the nose, temples tucked into the hair | Head (rigid, separate) |
| Sweater | 3,440 | Oversized boxy lavender knit with braided cable relief; separate sleeves, pale rib hem and cuffs, rolled turtleneck | Skinned to C3 |
| Trousers | 1,384 | Straight wide sage legs with stitched outer seams | Skinned to C3 |
| Boots | 920 | Rounded brown felt boots, shafts clamped inside the trouser hems, stitched soles | Skinned to C3 |

The visible C3 body contributes 3,341 triangles. The CF-06B face contributes its original 420. The assembled total is **14,659 triangles, 763,688 bytes, 20 draw calls, no textures**, inside the plan's 8k–15k triangle and 2.5 MB targets. Colours are sRGB swatches sampled from CH-02-P and recorded in each material.

Every component also exists as its own GLB. Head pieces are stored in Head space, and garments are skinned to the 24-joint C3 skeleton, so each piece can be reused, replaced or refit on its own.

## How the fit works

Each component is fitted by measuring the body it is given. Garment sections come from ray casts against named joint regions of C3, with ease added and the knit made to hang straight and boxy. A push-out pass then guarantees clearance. Hair follows the skull's radius from a fixed centre and widens to pass over the ears. The glasses rim plane is placed so every point clears the skin by a set standoff.

Weights are where the first build failed and where most of the engineering went:

- **Sweater body, hem and collar** take weights only from torso surfaces. The first fit took them from the whole body. Because C3's A-pose hands hang beside the hips, the sweater's sides inherited hand weights and tore by 100–200 edges whenever an arm moved.
- **Sleeves and cuffs** use the C3 arm's own blend profile measured along the arm axis, so each ring moves as one. The root shares half its motion with the never-turned shoulder joint, which keeps it inside the sweater shoulder when the arm lifts (worst root emergence 5.4 mm, in storytelling).
- **The turtleneck lip** follows 45% of the head's motion, so it gives way to the chin the way soft knit would. That took the chin from 60 intersecting pairs on a nod to at most 9 mm of compression.
- Two other ideas were tried and **removed**: blending the sweater shoulder toward the arm, and draping the hem with the thighs. The first either tore or did nothing. The second raised seated stretch to 23 edges with no visible gain.

## Validation

### Unchanged pinned Workshop suite

The evaluation mesh is one skinned primitive of every visible triangle: body, face, all components. It was replayed through `characterforge.candidate` against Astral Bloom `4ef6a30` with the unchanged Birdsong suite.

**Pass: all 24 motions and 7 transitions** (23 steps). The report ID is `000b4968b5e1c3465fc03f72f722b4c44b5ceb949ba32aac7f92d98919d1417b`, run on eval bytes `7c2f750f…`. The worst sample has 4 torn edges (head turn) and 9 crushed triangles (the three seated poses), against the client limit of 25 each. Nonzero samples: head turn 4/0, seated ×3 2/9, looking over her glasses 1/2, wave 0/2, tea 0/1, laughing 0/1, head nod, sideways glance, hip forward and walk step 1/0.

The wrist proxies are local, not client tests. Flex, extend and deviation give 0/0. Sip from a cup gives 0/3. Twist gives 9/8, made up of 7 crushed on C3's own wrist and 9 torn across the two cuffs.

For comparison, the bare C3 report `cbaf347f…` is unchanged. The runner's own comparison section measures against the registered Birdsong baseline, not C3.

### Where she still fails visually

Triangle-crossing counts mostly track deliberate construction overlaps (3,092 at rest, such as sleeve roots through the sweater wall and buns seated in the hair). So I measured depths for the relations a viewer would actually notice:

| Relation | Worst pose | Depth |
|---|---|---|
| Hands sink into sweater sides | arm to body (shoulder) | 48.6 mm (108 vertices). Bare C3 already sinks 12.7 mm into its hips here, and the knit's ease adds the rest. |
| Forearm sleeves swallowed by the sweater | knitting, tea, laughing, glasses, peering, seated | about 71–80 mm at the elbow. This is the inherited C3 forearm embedding that CF-07B recorded, made visible by the bulky knit. |
| Thighs emerge from under the hem | seated, hands on knees | 29.9 mm. In the renders it reads as thighs coming out from under a sweater, not as a tear. |
| Chin presses into the collar lip | head nod | 9.2 mm (3 vertices), reading as soft compression |
| Boot shaft past the trouser hem | seated | 6.8 mm (1 vertex) |

### Character-specific pose fitting (alternates, proposals only)

The original replay above stands. Separately, a bounded search proposes Birdsong-specific arm offsets of at most ±0.3 rad at shoulder and elbow, with each hand kept within 8 cm of where the suite puts it. It works where the problem is adduction and not where it is the gesture itself:

| Pose | Swallowed vertices, original → fitted | Max depth (mm) | Hand moved |
|---|---|---|---|
| arm to body | 212 → 34 | 76 → 32 | 7.8 cm |
| storytelling | 14 → 4 | 47 → 16 | 7.9 cm |
| knitting | 20 → 10 | 71 → 78 | 3.3 cm |
| seated, hands on knees | 17 → 14 | 79 → 78 | 7.5 cm |
| tea, laughing, glasses, peering | small reductions | about 77–79, unchanged | under 4 cm |

All fitted poses stay within the client thresholds. They are not applied to anything. A motion change is the owner's call and belongs to the client's animation. [Original](fitted-original.png) · [fitted](fitted-alternates.png)

### Glasses readiness (CH-02-A2 `prop.interaction_surfaces`)

- **Attachment.** The glasses are a separate mesh node, a child of Head and unskinned. They also exist as standalone `components/glasses.glb`. They never fuse to the base.
- **Eyes.** Rim centres sit exactly on the CF-06B eye centres (0.0 mm offset). Across all 65 facial states checked (rest, every morph target at full weight and every clip keyframe), the eyes stay at least 32 mm inside the rim wire.
- **Clearance.** The rims and bridge clear the skin by 34.6 mm, the nose cap by 19.3 mm, the cheeks by 70 mm and every facial mesh by 57.9 mm. The brows stay visible above the rims (9.3 mm gap in front view).
- **Temples.** They clear the skin by at least 22 mm. Both tips end inside the hair volume (radius 0.358 between skull 0.307 and hair surface 0.38), with half of each temple tucked in. At rest only the temples touch the hair. Rims and bridge never do.
- **Motion.** Because they're rigid to Head, the glasses move exactly with it. No hand, cuff or sleeve comes within 250 mm of them in any suite pose, transition step or wrist proxy.
- **Telescope and hats.** The telescope-to-one-eye alignment and the seasonal hats are deferred and not built.

The owner's approval of these exact glasses and the client fit gate remain open.

### Face, hair and playback

- **Preservation.** The C3-face binary buffer is a byte prefix of `birdsong.glb`. The facial meshes, morph targets, eight clips, skeleton, inverse binds and original materials compare equal, as does the body's vertex data. The body's original index accessor remains unused in the buffer, and a new one lists the visible faces.
- **Clearances.** The blush clears the skin by at least 3.5 mm and the mouth by 90.7 mm in every state. The hair clears the brows by at least 2.0 mm (Curious, left brow raised).
- **Playback.** Astral Bloom's vendored Three.js r149 loader played all eight clips with exact weights on the assembled file ([loader-smoke.json](loader-smoke.json)).
- **Runtime parity.** In Studio, Three.js skinned the garment vertices within 7.8×10⁻⁸ m of the Workshop-equivalent numpy skinning (Wave, Seated, Tea; proposed tolerance 10⁻⁵ body heights).

### Studio and software review

The Studio evidence was captured with Playwright, Chromium and SwiftShader on the unchanged Studio. It uses the CF-07B fixture method: exact bytes are hash-registered in memory, with test-only access for camera placement and for the Workshop poses Studio's menu lacks. Both assets loaded with zero page errors and all clips advanced. The sheets compare CH-02-P, C3 and Birdsong at matched views:

- [Rest](studio-comparison-rest.png)
- [Poses, front](studio-poses-front.png) · [three-quarter](studio-poses-three-quarter.png) · [profile](studio-poses-profile.png). These cover wave, seated, glasses, tea, walk, knitting (suite and fitted) and laughing.
- [Face, blink, wink and surprise with the glasses](studio-face-and-glasses.png)
- [iPhone 13 viewport](studio-phone-scale.png)

Studio still labels the file "C3 master body", as in CF-07B. Identify it by the hash shown. Studio also forces its own skin swatch and shows the overexposure already flagged in CF-07B: silver hair and pale ribbing read whiter there than in the software proxy. The software sheets are [reference comparison](reference-comparison.png), [all 24 motions](suite-1.png) ([continued](suite-2.png)), [wrist proxies](wrist-proxies.png), [face states](face-and-glasses.png) and [phone scale](phone-scale.png). Neither viewer is the client's felt shader.

## Likeness, honestly

At a glance and at phone scale she reads as Mrs. Birdsong: the silhouette, the honey buns with silver waves, round brass glasses, rosy cheeks and coral nose, lavender knit with pale ribbing, sage trousers and brown boots.

Against the painting, what's missing is surface rather than form:

- no herringbone cable or yarn twist at this budget (the cable relief is geometric and subtle)
- back hair in horizontal waves rather than CH-02-P's downward chevron
- side hair that puffs slightly at ear level
- sleeves that read short because C3's arms are short

## Held-object diagnostics (no props built)

In the suite's knitting pose her hands stay **82 cm apart**, and in tea her hand stops **55 cm from her mouth**. On C3's arms these gestures cannot hold needles or bring a cup to her lips. Needles, teacup and telescope stay deferred, and the knitting kit stays at her chair in the client. This is a question for her animation, not for the garments.

## Master-body upgrade contract

The manifest pins C3-face and C3-body by SHA-256, and the builder refuses other bytes. It records every component's hash, role, dependencies, attachment space, fit parameters and palette, and the hidden-face mask by digest. Body adaptations are none: geometry, weights and skeleton are unchanged, and only visibility of covered faces differs. Covered faces are hidden by index, never deleted.

An upgraded master body must be a separately versioned input. Re-run the builder against it, then the full review. Several things do not transfer automatically:

- changed topology or vertex order (the hidden mask is by face index)
- new proportions (refit is by measurement, but visual review is still required)
- corrective morphs (garments carry none)
- a moved Head joint (head components live in Head space)

The committed files are the last reviewed build for rollback.

## Reproduce

From the repository root, with the client checked out read-only at `4ef6a3095f365208345fa358f4ac4c450b7a6ae8`:

```sh
python library/birdsong_reconstruction.py                    # deterministic; byte-identical to the committed files
python library/birdsong_review.py --client "$PINNED_CLIENT"   # refuses unless a rebuild matches the committed bytes
(cd studio && npm ci --ignore-scripts --no-audit --no-fund) && python studio/serve.py &
node library/birdsong_studio.cjs                              # raw frames written to library/birdsong/studio/ (not committed)
python library/birdsong_studio_sheets.py --client "$PINNED_CLIENT"
node library/facial_construction_loader_smoke.cjs "$PINNED_CLIENT" library/birdsong/birdsong.glb
python -m unittest discover -s library -p 'test_*.py'
```

## Not done, and what comes next

**Not run:**

- physical phone or Safari test
- the client felt shader
- glTF Validator or general conformance
- client integration or readiness gates
- hats, telescope, held props
- any further master-body repair
- any Studio feature

Decisions for the owner:

1. Visual review of this exact build (`117a916a…`).
2. Whether the residuals above are acceptable for a review candidate. These are hands into the sweater on arms-to-body, elbows swallowed in folded-arm gestures, and soft collar compression on nods.
3. Whether to take the fitted arm offsets into her animation.
4. Approval of the glasses fit.

Client integration and device testing come after that, through the client's own gates.
