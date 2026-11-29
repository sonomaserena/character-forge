---
name: garment-deformation
description: "Diagnose clothing deformation, sleeves dragging torsos, collapsing cardigan hems and garment-to-body weight transfer. Use when a garment needs independent movement or reliable weights from a skinned donor. Exclude ordinary body rig fitting, unrelated concept clothing design and cosmetic color edits."
---

# Garment deformation

Read [shared operating rules](../../../docs/skill-runtime.md), [research](../../../docs/foundation/research.md) and [engineering tools](../../../docs/engineering-tools.md).

## Determine the construction

Classify the clothing: integrated body surface with legitimate joint continuity, unintended fused bridge, independent garment with a donor, independently hinged accessory, or deep fold needing a pose corrective. Inspect exact connectivity before assuming that two adjacent surfaces share triangles. If a true bridge prevents motion, defer to [mesh topology](../mesh-topology/SKILL.md); stronger or smoother weights alone cannot separate it.

For an independent garment:
1. Confirm a trustworthy donor in the same bind space, skeleton and object frame; check matching limb labels and garment components.
2. Inspect nearest correspondences, normal agreement, distance, opposite-side crossing and ambiguous areas. Report how many points can be confidently matched by component and whether any islands lack seed constraints.
3. For separate donor/target primitives in one shared skinned mesh and frame, [native transfer-weights](../../../docs/advanced-tools.md) performs normal/distance-filtered nearest-triangle barycentric seeding, explicit donor masks and graph-harmonic inpainting. It refuses insufficient coverage and excessive weight pruning. Inspect correspondence IDs and coverage; it replaces all target weights and does not validate multi-primitive assembly motion. If the authorized local Blender runtime exists, the optional transfer-garment operation performs nearest-face interpolated vertex-group transfer and attaches the donor armature. Example job: {"operation":"transfer-garment","mesh":"Sweater","donor":"Body"}. Use exact object names and the documented runner with source digest and fresh candidate output. The adapter is implemented but not runtime-tested; establish a controlled fixture first.
4. Robust Skin Weights Transfer is a research method. The native filtered transfer is a separately implemented baseline, not the published solver; plain Blender transfer and native region diffusion are distinct. Review source/licensing registry and acquire separate implementation authorization before incorporating it. Do not claim it is installed.
5. Inspect normalization, top-four truncation, unseeded islands, unwanted cross-limb weights, rest fit, and both visible surfaces during movement. For a deep fold after base skin passes, consult [animation engineering](../animation-engineering/SKILL.md).

## Recorded lessons

Birdsong's rejected smoothing experiment improved arm raise from 47 to 23 stretched edges but worsened knitting from 35 to 71. Review [case records](../../../docs/foundation/cases.json) and [benchmarks](../../../benchmarks/README.md). This is a counterexample to optimizing only outward motions; it does not authorize a new cut or a paid retry. For Angler, counts within threshold still coexisted with visible cardigan shards/hem issues.

Test lift, wave, reach inward, crossed arms, knitting or other actual tasks, laugh, seated posture, transitions and held accessories at phone scale. Preserve original garment volume, approved material appearance, cuffs, hands, hems and the body's silhouette. Fine knit relief can move into original runtime materials when authorized and compatible. Do not substitute concept pixels or new textures into the game. Report the classification, evidence, proposed bounded intervention, protected gestures and any unknowns.
