# CF-05A · Hybrid master body: reduced Meshy surface on the CF-04 rig

**Status: isolated feasibility experiment, 29 November 2026.** Not production and not approved. Nothing was written to Astral Bloom. No Blender, no Meshy credits, no new generation, no face, garment or material work. This answers the [CF-05A assignment](../hybrid-master-body-experiment.md). Full record: [hybrid-master-body-2026-11-29.json](../evidence/hybrid-master-body-2026-11-29.json).

## Answer

Mostly yes, with one important qualification. Candidate B is a reduced copy of the owner's continuous Meshy surface (10,000 triangles, 365 KB). It is bound to the client's exact 24-bone rig, and it **passes the full pinned Birdsong suite**: 24 motions, 7 transitions, no failed sample, and nothing newly failed against the baseline. Its silhouette is almost indistinguishable from the Meshy source, and it is closer to CF-01-P than the procedural CF-04 control in all three views.

The qualification is the surface inside the silhouette. At 10,000 triangles the baked eyes, brows and smile disappear, the head and torso shade lumpy, the nose becomes a point and the ears lose their cup. Anything that looks better than CF-04 here is the outline and the proportions, not the face. The face never came from geometry that will survive a mobile budget, and the next decision should treat it that way.

It also does not reach CF-04's zero-torn parity. The worst sample is 22 torn edges at the right inner elbow, in "looking over her glasses". That is under the Workshop's limit of 25, but it is not zero.

## Files

| File | What it is |
|---|---|
| [B-body.glb](B-body.glb) | **Candidate B**, the one targeted correction. One mesh, one primitive, one skin, 10,000 triangles, 5,002 vertices. SHA-256 `f6cf6b8f63e5ecf9518ed1b9dd819f32b49815846de3c07dff422a8982bdb030`. |
| [A-body.glb](A-body.glb) | **Candidate A**, the initial candidate. Same geometry and joints. It fails the seated family and is kept as rejected evidence. SHA-256 `befe886c5a9c40b5fa772a15ff1c23cdd36bc70cd8f44115adcec0e951d3d83a`. |
| [A-body-unrigged.glb](A-body-unrigged.glb), [B-body-unrigged.glb](B-body-unrigged.glb) | Reduced surface before binding. The two are identical bytes (`76d5c9b2…`). |
| [A-build-record.json](A-build-record.json), [B-build-record.json](B-build-record.json) | Parameters, measured landmarks, joint heads, reduction record, bind report, counts and hashes. |
| Renders | [Silhouettes at the CF-01-P scale](silhouette-reference-source-control-candidates.png), [neutral four views](neutral-source-control-candidates.png), [phone scale](phone-scale-comparison.png), [head detail](head-detail-source-vs-candidates.png), [poses with torn edges in red](poses-control-vs-candidates.png), [seated and tea in profile](seated-and-tea-profile.png), [dominant-influence map](weight-map.png). |

The reference sheet is used only for silhouette masks and side-by-side review. It stays in this documentation.

## How it was made

**Inputs, confirmed.** The untextured export at Astral Bloom `363728d` (`86c80274…`) has 135,364 triangles and 67,684 positions. It is one closed surface: Euler characteristic 2, no boundary or non-manifold edges, and no self-intersecting triangle pairs. Intake was confirmed by hash and by measurement. The textured export (`bae4560b…`) was not read; it remains the appearance reference. The CF-04 control `body.glb` (`17384da6…`) is unchanged.

**Normalization.** One uniform scale (0.89338) and a floor shift give height 1.70 with the floor at y = 0. The source already faces +Z with +X as the character's left, so nothing was rotated.

**Measured landmarks, not imposed ones.** Every joint was placed from the surface's own cross-sections:

| Landmark | Measured | CF-04 for comparison |
|---|---|---|
| Crotch | y 0.475 | about 0.42 |
| Armpit | y 0.80 | |
| Arm, pivot to wrist | 0.265 long, 46° below horizontal, tube radius 0.092 | 0.39 long, 45°, radius 0.064–0.082 |
| Leg | centre x ±0.162, half-width 0.131 | radius 0.098–0.124 |
| Chin / top | 1.106 / 1.70: **2.86 heads tall** | 2.76 (owner-adjusted); CF-01-P 2.88 |
| Foot top | y 0.17 | |

The doll's arms are short and thick: about two-thirds of CF-04's length at about 1.3 times its radius. That drives the elbow results below. The head ratio was measured, not altered.

The 24 names, the parent tree and the identity rest rotations are the client's, exactly. Inverse binds are the negated joint heads, written by the unchanged `characterforge.rigtools bind-template`, with every vertex seeded. There are four normalized influences, and no new bones; thumbs ride `Hand`. `headfront` follows the CF-04 convention: at `Head` height, on the face surface. No corrective morph was copied.

**Reduction.** The reducer is meshoptimizer's attribute-aware edge-collapse simplifier, at the upstream snapshot already in the [resource registry](../../docs/foundation/resources.md#meshoptimizer) (`2111560`, MIT). Its four source files were fetched by exact path and hash, then compiled with g++ into a scratch shared library and called through `ctypes`. Nothing was installed, nothing is vendored and nothing ships. Because it collapses toward existing vertices, every candidate vertex is an exact source position.

Protection is an extra attribute channel equal to position × (factor − 1). It raises the cost of collapses at the shoulders and hips (×3), elbows, wrists, hands, knees and neck (×2.5), the face front and ears (×2) and the feet (×1.8).

Two settings were rejected on measured topology, before any rig existed. A normal-based protection channel left a duplicate flap triangle and a non-manifold edge (χ = 3), because it chased the engraved grooves. `RegularizeLight` did the same at several weights. The adopted setting, `Regularize` at attribute weight 2.0, gives:

- a closed surface: χ 2, one component, no boundary, non-manifold, duplicate, zero-area or mis-wound faces;
- 79 triangles under 5°, against 266 in the 135k source;
- deviation from 4,000 source samples to the candidate surface of 1.0 mm mean, 3.0 mm p95 and 6.8 mm maximum.

The build asserts that topology and refuses otherwise.

**Weights.** The weights are analytic and use explicit regions:

- **Trunk:** a height chain (Hips, Spine02, Spine01, Spine, neck), with a small clavicle share on the shoulder shelf.
- **Head:** rigid above the chin, rising smoothly to rigid on the jaw and occiput overhang.
- **Limbs:** graded chains along each limb. The elbow blend is 0.75 tube radius, the wrist 0.5 tube radius, and the knee 0.08 in A.
- **Shoulder and hip shares:** the arm share and leg share are each solved as a converged cotangent-harmonic field, by conjugate gradient to 10⁻¹⁰. Each field is fixed to 1 on the limb and to 0 on the trunk beyond a radius around the pivot, so the blend across the armpit and the groin is the smoothest the surface allows.

Three defects were found and fixed on the way to A. In each one, the weights did not do what the design said.

1. The arm mask reached the outer feet below the mittens.
2. Above the armpit, arm membership used distance along the arm alone. Because the arm points slightly forward, a patch of front chest became full arm right beside pure torso. A radial gate about the arm axis now limits it.
3. The first blend solver ran 80 Jacobi steps of a uniform graph Laplacian. That never converged, and on a mesh made deliberately denser at the bends it put the steepest gradients exactly there.

Before these fixes the local predicates showed up to 354 torn edges in one sample. Those builds were never candidates, and the record keeps their cause.

## Results

All Workshop numbers come from the unchanged `characterforge.candidate` runner against Astral Bloom `4ef6a30`, Birdsong suite, with no threshold changes. Two cross-checks support the local numbers:

- The local vectorized predicates equal the Workshop's motion counts exactly, for both candidates.
- The numpy posing matches the Workshop's own `geometry.pose` to 3.6 × 10⁻⁸ (knitting).

| | Baseline replacement `71e595fe…` | CF-04 control | **A** | **B** |
|---|---|---|---|---|
| Report | `9297402b…` (archived) | `d9117ed0…` | `4733cf2b…` | **`b11e8caf…`** |
| Status | fail | pass | fail | **pass** |
| Failed motions / transitions | 11 / 4 | 0 / 0 | 3 / 3 (the seated family) | **0 / 0** |
| Worst torn edges | 70 (wave) | 0 | 92 (seated) | 22 (glasses, inner elbow) |
| Worst crushed triangles | 2 | 5 | 9 (telescope) | 8 (telescope) |
| Newly failed versus baseline | | none | sit on bench, sitting at her chair, and their steps | **none** |
| Triangles / bytes | 12,051 / 2.30 MB | 11,252 / 411 KB | 10,000 / 365 KB | 10,000 / 365 KB |

The only structure warning, on both candidates, is the Workshop's facing heuristic. Its detail reads "the +Z end sits lower than the -Z end"; the renders show the face toward +Z. CF-04 carries the same warning.

**B's non-zero samples, by place:**

| Motion | Torn / crushed | Where |
|---|---|---|
| Looking over her glasses | 22 / 4 | right inner elbow |
| Raising a teacup | 7 / 1 | right inner elbow |
| Wave | 6 / 1 | right elbow |
| Laughing, hands to chest | 3 / 2 | inner elbows |
| Telescope | 3 / 8 | back of hip |
| Head turn | 3 / 0 | neck |
| Seated family | 1 / 5 | back of the right hip |
| Knitting, storytelling, nod, glance | 1 each | |

Everything else is zero torn. The elbow tears are the short, thick doll arm folding past 1.2 rad. The forearm also passes into the belly in tea and glasses, which the Workshop does not measure.

**Wrist proxies.** These are local, labelled poses, not client results; no client pose turns a `Hand`. Flex gives 14 torn, extend 0, deviation 0, twist 15 and a two-handed sip 12, each with at most 5 crushed. CF-04 is 0 on all of them.

**The correction, A → B.** A failed only the seated family: 92 torn, split between the back of the hip (buttock) and the front of the knee at 1.35 rad. The hypothesis, recorded in the code before B was built, was linear-blend stretch across bend bands narrower than the measured 13 cm leg radius. B changes only the leg bands:

- the knee blend goes from 0.08 to one leg radius (0.131);
- the hip harmonic region goes from 0.21 to 0.28;
- the leg is fixed from 0.14 below the crotch instead of 0.09.

Geometry, joints and every other band are identical. The seated family fell from 92 to 1 torn, and no sample that passed in A failed in B. The stop rule was met, so no further correction was attempted.

**Silhouette.** These are masks at the CF-01-P sheet's pixel scale, figure height matched, as intersection over union (IoU):

| | Front | Profile | Back |
|---|---|---|---|
| Meshy source vs CF-01-P | 0.966 | 0.970 | 0.972 |
| CF-04 vs CF-01-P | 0.892 | 0.913 | 0.895 |
| **B vs CF-01-P** | **0.968** | **0.971** | **0.974** |
| B vs Meshy source | 0.996 | 0.997 | 0.996 |

These numbers do not depend on facial detail. The [head close-up](head-detail-source-vs-candidates.png) shows what does.

**Region-restricted transfer from CF-04, compared on B's geometry.** CF-04 rows were copied by normalized limb, trunk and foot coordinates inside matched regions only. The shoulder and hip junction bands kept native rows, since CF-04's rigid ball sockets have no counterpart on a continuous surface. The transfer is worse:

| | Transfer | Native |
|---|---|---|
| Failed samples | 1 | 0 |
| Worst torn | 31 (glasses) | 22 |
| Teacup | 20 | 7 |
| Worst wrist proxy | 219 | 15 |

CF-04's elbow and wrist blends scale with arm length, and on this shorter, thicker arm they become too narrow. The native, radius-derived bands are kept.

**Self-intersection and collapse.** Both are local proxies.

- **At rest:** the reduction introduced **2 intersecting triangle pairs** where the source has none. Both sit in the tight armpit fold, at x ±0.20, y 0.81.
- **Posed:** the limbs meet the body, which the Workshop never checks. Seated poses give 186 pairs in B (324 in A), as the thighs press into the belly. Glasses gives 86, as the forearm meets the chest. Tea and knitting give about 50; wave gives 1.
- **Joint collapse:** the minimum posed-to-rest distance from a joint to its surrounding skin is 0.71 at the elbow in glasses, 0.77–0.78 at the knee, hip and shoulder, and 0.90 at the wrist under twist.

## Remaining defects

1. **The face and the surface quality are lost at 10k.** The eyes, brows and smile are erased. The nose sharpens, the ears flatten, and the head and torso shade lumpy, because the normals are recomputed on the reduced mesh. The silhouette carries the likeness; the surface does not.
2. **Not at zero-torn parity.** There are 22 torn edges at the right inner elbow in glasses, plus smaller counts at the elbows, neck and hip. The wrist proxies reach 15.
3. **Two rest self-intersections in the armpit fold, caused by the reduction**, and heavy contact between limbs and body in seated, tea and glasses poses.
4. **The neck is short:** chin 1.106, narrowest neck 1.10. Head turns put 3 torn edges there.
5. **Not measured:** the client shader and color, device performance, held props and glasses, clothing fit on this body, and runtime integration.

## Next smallest experiments (owner's choice)

- **Surface quality without spending triangles.** Write the source's own normals at the kept vertices; every kept vertex is an exact source position, so this is free. Then decide whether the face belongs to a separate decal or texture layer rather than to geometry. This changes bytes, so it would be a new candidate under the same suite.
- **The elbow.** Add one sparse corrective on `ForeArm` flexion for the inner elbow, or direct an edge loop around the elbow, and retest glasses and tea.
- **The armpit fold.** Use a locally lower protection there, or a single masked relaxation, and recheck the 2 rest intersections.

Refining the continuous topology and switching to region-wise fitting with CF-04 remain the open choice from the assignment. This evidence favors refining the continuous surface for the body. It also shows that the face needs its own route.

## Reproduce

```sh
# the reducer: meshoptimizer 2111560, four files, hashes in the evidence file (tools.meshoptimizer)
g++ -O2 -shared -fPIC -o "$SCRATCH/libmeshopt_simplify.so" simplifier.cpp allocator.cpp indexgenerator.cpp
python library/hybrid_master_body.py --source "$ASTRAL_BLOOM_AT_363728d/workshop/staging/felt-doll-master/felt-doll-master-untextured.glb" \
    --meshopt "$SCRATCH/libmeshopt_simplify.so" --out "$SCRATCH/hmb" --variant B
python library/hybrid_master_body_eval.py --source ...untextured.glb --meshopt "$SCRATCH/libmeshopt_simplify.so" \
    --client "$ASTRAL_BLOOM_AT_4ef6a30" --out "$SCRATCH/hmb-eval" --assets library/hybrid-master-body \
    --evidence library/evidence/hybrid-master-body-2026-11-29.json --variants A B
CF_MESHY_SOURCE=...untextured.glb CF_MESHOPT_LIB="$SCRATCH/libmeshopt_simplify.so" python -m unittest library/test_hybrid_master_body.py
```

The build is deterministic, and the byte-exact rebuild test passes. The full evaluation takes about 3.5 minutes on one CPU.
