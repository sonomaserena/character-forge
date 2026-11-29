---
name: rigging-and-skinning
description: "Fit a deform skeleton, verify joint axes and bind matrices, diagnose wrong-bone influence, or compute bounded regional skin weights. Use for skeletal rigs, bone hierarchy, skin weights and automatic binding on intact geometry. Exclude garment-specific donor transfer, confirmed fused topology and animation contact retargeting."
---

# Rigging and skinning

Read [shared operating rules](../../../docs/skill-runtime.md), [tool guide](../../../docs/engineering-tools.md) and [research interventions](../../../docs/foundation/research.md).

## Choose the smallest change

1. For an existing rig, inspect the hierarchy, side and parent semantics, rest transforms, inverse bind matrices, named deform/attachment roles, normalized weights and intended movement. Verify bind-pose reconstruction and dominant-bone regions. Do not rebuild a skeleton merely because one garment fails.
2. For an unrigged familiar anatomy, use the approved client template/landmarks. Record joint centers, endpoints, axis conventions, parent order and expected range. Separate authoring control bones from game deform bones and preserve attachment-only roles. Where appropriate, the existing Astral Bloom articulation uses soft ellipsoid regions and directional gates; inspect its actual profile rather than applying humanoid conventions to Button or hatchlings.
3. For intact topology and localized leakage, identify editable vertex IDs, correct palette indices, fixed seed weights, surrounding constraints and protected morph regions. Do not guess numerical IDs. With an authorized candidate, use the native graph-harmonic baseline. It works only with supported dense FLOAT weights, unsigned joint IDs, indexed triangles, and four influences. It cannot resolve a fused sleeve or automatically segment anatomy.

```json
{"mesh":0,"primitive":0,"vertices":[10,11,12],"seeds":{"10":{"2":1},"12":{"3":1}}}
```
```sh
python -m characterforge.meshops reweight-region --source "$SOURCE" --sha256 "$DIGEST" --plan weights.json --output "$NEW_CANDIDATE"
```

The illustrated IDs are not defaults. Reject unanchored components, nonconvergence and discarded influence mass above the tool limit. Check normalized weights, no out-of-palette indices, outside-region equality, and changed buffer size. Re-run every gesture and transition, including inward/outward movements and morph combinations.

## Skeleton binding

The optional Blender runner accepts bind-template with an explicit parent-first list of bone names, heads and tails in mesh-local Blender coordinates, on an unrigged independent mesh. Read its documented plan and command; the Blender backend has not passed runtime tests. Verify availability and use controlled fixtures first. If Blender is unavailable, [native bind-template](../../../docs/advanced-tools.md) supports an unrigged identity-root single-primitive mesh with explicit parent-first landmarks, masked segment weights and seeds. It constructs the rig and inverse bind matrices without Blender. It is not a heat solver or anatomy detector. If unsupported, consider an authorized compatible Workshop articulation method; otherwise report the missing backend. No automatic installation or unexecuted binding claim.

Rigify, Mesh2Motion, bounded biharmonic weights/libigl, UniRig and Make-It-Animatable are research candidates. Learned skeleton proposals and weights require reviewed rights, runtime/hardware, role mapping, export and a held-out comparison; no learned backend or BBW is currently integrated. Prefer a known template on familiar anatomy.

Return bone map, exact editable region, seed/constraint rationale, candidate digest, before/after motion results and any bind, weight, socket or visual failures.
