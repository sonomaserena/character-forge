# CF-05B · Hybrid surface and articulation refinement

**Status: isolated feasibility experiment, 29 November 2026.** Not production and not approved. Candidate B and CF-04 are unchanged. Astral Bloom was read only. No Meshy credits, Blender, face, clothing, material or Studio work. This answers the [CF-05B assignment](../hybrid-surface-refinement.md). Full record: [hybrid-surface-refinement-2026-11-29.json](../evidence/hybrid-surface-refinement-2026-11-29.json).

## Answer

**C3 is the refined candidate.** It keeps B's 10,000 triangles and 365,372 bytes and passes the full pinned Birdsong suite: 24 motions, 7 transitions, nothing newly failed. Worst torn falls from 22 to 5. All five wrist proxies go to 0 torn. The armpits are clear at rest. Penetration in tea falls from 46 pairs to 1 and in glasses from 86 to 33. The silhouette is identical to B's to four decimals.

Shading is smoother over the body, and the face is not restored. Normals cannot put back the eyes, brows and mouth the reduction removed. Feeding the source's raw normals in (C1) made the face worse, so C3 uses a blended version (C1b).

## Stages

Each stage is a separate candidate, bound by the unchanged `characterforge.rigtools bind-template`, and kept as evidence.

| Stage | What changed from the previous stage | GLB SHA-256 | Replay report | Result |
|---|---|---|---|---|
| B (control) | | `f6cf6b8f…` | `b11e8caf…` | pass, worst torn 22 |
| C1 | Normals only: the source's stored normal at each retained source vertex | `a282dc1d…` | `ebc7cfcc…` | pass, but face smeared; **rejected** |
| C1b | The one bounded correction of C1: blend toward the reduced surface's normal where they disagree | `43c99253…` | `4376dd4d…` | pass, same counts as B |
| C2 | Armpit relaxation, 16 vertices | `bd08e15a…` | `8daf1325…` | pass, rest intersections 2 → 0 |
| **C3** | Forearm bands: elbow 0.75 → 1.0 tube radius, wrist 0.5 → 0.65 tube radius | **`851aae67…`** | **`cbaf347f…`** | **pass, worst torn 5** |

Full digests are in the evidence file. C1 and C1b have B's exact positions, indices, joints, weights, skeleton nodes and inverse binds; only `NORMAL` differs. The tests check this byte for byte.

### 1 · Shading

Every retained vertex is an exact source position: candidate vertex *i* is source vertex `used[i]`. The source has 67,684 distinct positions, so there are no duplicates and **no ambiguous normals**. Its stored normals agree with its own surface to within 0.4°. Normalization was a uniform scale plus a translation, so the normals needed only renormalizing. Against B's recomputed normals they differ by 4.3° on average (p95 14°, max 152°), with 55 vertices over 45°.

**C1, raw source normals, regressed.** The body shades smoother than B. The face picks up dark smears, because the source normals still describe engraved eye, brow and mouth grooves that the 10k geometry no longer has. The face changed from bland to dirty ([head-shading.png](head-shading.png)).

**C1b, the bounded correction.** The rule is N = normalize((1 − t)·N_source + t·N_reduced), with t = smoothstep from 10° to 30° of disagreement. It touches 374 of 5,002 vertices. The bands were chosen by eye on the head and torso: 5–15° brought B's lumpiness back, and 20–45° left smears. The face is clean but featureless; the torso, arms and legs keep the smoother source shading.

### 2 · Armpits

B's two intersecting triangle pairs sat in the concave fold where each arm meets the torso (x ±0.20, y 0.81). The fix is a masked Laplacian relaxation: radius 3.5 cm around each fold, falloff (1 − r/R)², step 0.1, both sides in the same pass, stopping on the first pass after which the whole surface is clear. Three passes moved **16 vertices** (7 left, 9 right), **max 1.6 mm, p95 1.5 mm**; their IDs are in the evidence.

The 39 normals around them were rotated by the change in the local surface normal, so shading stays continuous. Weights were unchanged. The whole surface was then rechecked:

- 0 intersecting pairs;
- Euler characteristic 2, one component;
- no boundary, non-manifold, duplicate, zero-area or mis-wound faces;
- 78 triangles under 5° (B has 79);
- deviation from the source 1.04 mm mean and 3.05 mm p95 (B: 1.04 and 3.04);
- silhouette IoU unchanged.

See [armpit-closeup.png](armpit-closeup.png).

### 3 · Articulation: one hypothesis, both arms

**Hypothesis.** Glasses, tea and the wrist proxies tear across bands that are narrow for the doll's short, 9.2 cm-radius forearm. This is the same diagnosis that fixed B's knee, so the same rule applies: blend half-width of about one limb radius.

**Method.** I used a weight refinement rather than a corrective. The Workshop evaluator applies linear-blend skinning only, so it could not evaluate a corrective morph, and nothing here relies on runtime support for one.

**Quick checks.** Before the full replay I ran local, Workshop-equivalent checks on a 4 × 3 grid of band widths. These counts were computed from re-read float32 positions, so they are slightly off from the build path (tea read 9 where B's replay reads 7):

| Elbow \ wrist (tube radii) | 0.5 | 0.65 | 0.8 |
|---|---|---|---|
| 0.75 (B) | glasses 22, tea 9, proxies 14/15 | proxies 0 | proxies 0 |
| 0.9 | glasses 5, tea 1 | proxies 0 | proxies 0 |
| **1.0** | glasses 1, tea 0 | **proxies 0** | proxies 0 |
| 1.2 | glasses 0, tea 0 | proxies 0 | proxies 0 |

**Choice.** I chose 1.0 and 0.65, the smallest setting that clears every priority pose. I rejected 1.2 because its band would be wider than the arm segment it blends.

**What changed.** Weights were recomputed on B's own geometry from B's parameters with only these two numbers changed. 732 rows changed, all on the six arm bones (max row difference 0.16). Leg, hip, shoulder, neck and head bands are B's, and the seated results are unchanged.

## Before and after

All Workshop numbers come from the unchanged `characterforge.candidate` runner against Astral Bloom `4ef6a30`. For every stage, the local predicates equal the Workshop's motion counts, and posing matches `geometry.pose` to 3.6 × 10⁻⁸.

| | B | **C3** |
|---|---|---|
| Suite | pass, 24/24, 7/7 | **pass, 24/24, 7/7, none newly failed** |
| Worst torn | 22 (glasses) | **5 (wave)** |
| Glasses / tea / wave (torn, crushed) | 22, 4 / 7, 1 / 6, 1 | **1, 1 / 0, 3 / 5, 0** |
| Seated family / telescope | 1, 5 / 3, 8 | 1, 5 / 3, 7 |
| Wrist proxies, torn: flex, extend, deviation, twist, sip | 14, 0, 0, 15, 12 | **0, 0, 0, 0, 0** |
| Wrist proxies, crushed | 2, 2, 0, 5, 2 | 0, 0, 0, 7, 7 |
| Rest intersections | 2 | **0** |
| Posed intersections: seated / glasses / tea / knitting / laughing / wave | 186 / 86 / 46 / 54 / 43 / 1 | 185 / **33** / **1** / 46 / **3** / 0 |
| Collapse proxy, min ratio: glasses elbow / tea elbow / wave shoulder / wrist flex | 0.711 / 0.773 / 0.774 / 0.848 | 0.711 / 0.767 / 0.761 / 0.837 |
| Silhouette IoU vs source (front, profile, back) | 0.996, 0.997, 0.996 | same |
| Triangles / bytes | 10,000 / 365,372 | 10,000 / 365,372 |

The remaining nonzero torn counts in C3 are wave 5, head turn 3 (neck), telescope 3 (back of hip), the seated family 1 (back of the right hip), and glasses, nod and glance 1 each. The only structure warning is the Workshop's facing heuristic. Its detail reads "the +Z end sits lower than the -Z end"; the renders show the face toward +Z. B and CF-04 carry the same warning.

**Contact versus penetration.** In C3's 33 glasses pairs and the seated family's roughly 185, the forearm and thigh pass into the belly; they do not rest against it. The renders show a real visible overlap, not a touching contact. Tea and laughing are essentially clear.

## Remaining defects

1. **No face.** Normals cannot recover it, and C1 showed that trying makes it worse. The face needs its own construction route, which is the next review's decision.
2. **Seated penetration is unchanged** (about 185 pairs): the thighs pass into the belly overhang. Glasses still has 33 pairs, and knitting 46.
3. **Small regressions from the wider forearm bands:**
   - crushed triangles in two wrist proxies, twist 5 → 7 and sip 2 → 7, though torn goes to 0 in both;
   - slightly more collapse at the tea elbow (0.773 → 0.767), the waving shoulder (0.774 → 0.761) and wrist flex (0.848 → 0.837).
4. **Not at zero torn:** wave 5, head turn 3, telescope 3.
5. **Shading is verified only in the software renderer.** It is not checked on a device or under the client shader. The blended normals are an authored attribute, not geometry.

## Files

| File | |
|---|---|
| [C3-body.glb](C3-body.glb) | **Refined candidate.** `851aae678e54837c40abf62a04cfee7eb17960121bdd9b201ea4a075acbb6c0d` |
| C1-, C1b-, C2-body.glb and the matching `-body-unrigged.glb` files | Staged and rejected evidence |
| [rest-source-B-C1-C3.png](rest-source-B-C1-C3.png) | Matched front, profile, back and three-quarter views: source, B, C1, C1b and C3 |
| [phone-scale.png](phone-scale.png), [head-shading.png](head-shading.png), [armpit-closeup.png](armpit-closeup.png) | Shading and armpit comparisons |
| [joint-closeups-B-vs-C3.png](joint-closeups-B-vs-C3.png) | Glasses, tea, wrist flex and twist, and seated; torn edges in red |

## Tests run and not run

**Run, on every stage:**

- the full pinned suite and the five wrist proxies;
- topology, through the native operation and locally;
- rest and posed intersections (8 poses);
- the collapse proxy;
- surface deviation and silhouette IoU;
- posing equivalence.

**Tests in the repository:**

- `library/test_hybrid_surface_refinement.py` checks the hashes, the normals-only identity with B, and the closed, clear final surface;
- with `CF_MESHY_SOURCE` and `CF_MESHOPT_LIB` set, it also rebuilds every stage byte for byte.

**Not run:**

- device or runtime shading, and the client felt shader;
- held props;
- garment fit;
- corrective morphs, since none were authored.

## Reproduce

```sh
python library/hybrid_surface_refinement.py --source ...felt-doll-master-untextured.glb --meshopt "$SCRATCH/libmeshopt_simplify.so" \
    --client "$ASTRAL_BLOOM_AT_4ef6a30" --out "$SCRATCH/cf05b" --assets library/hybrid-surface-refinement \
    --evidence library/evidence/hybrid-surface-refinement-2026-11-29.json
```

The meshoptimizer build is described in [the CF-05A record](../hybrid-master-body/README.md#reproduce). The full run takes about 3.5 minutes.
