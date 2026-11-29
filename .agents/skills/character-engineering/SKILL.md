---
name: character-engineering
description: "Coordinate a multi-stage character engineering assignment, choose the relevant CharacterForge specialists, and hand off a bounded diagnosis, candidate repair and validation plan. Use for whole-character rigging or deformation recovery spanning multiple specialties. Exclude single-specialty tasks and creative character concepts."
---

# Character engineering coordinator

Read [shared operating rules](../../../docs/skill-runtime.md). Resolve the client, exact asset/parts and intended gameplay motions. Load only relevant specialist instructions; do not require all six skills for one task.

| Primary problem | Specialist |
|---|---|
| Fused limbs, shared faces, mesh cleanup, retopology | [Mesh topology](../mesh-topology/SKILL.md) |
| Joint placement, bind transforms, wrong-bone influence | [Rigging and skinning](../rigging-and-skinning/SKILL.md) |
| Sweaters, coats, garment transfer, sleeve deformation | [Garment deformation](../garment-deformation/SKILL.md) |
| Contact targets, corrective shapes, motion, retargeting | [Animation engineering](../animation-engineering/SKILL.md) |
| Pass/fail, full suite, exports, budgets, runtime parity | [Character validation](../character-validation/SKILL.md) |

## Coordinate a case

1. Resolve one named client and revision. Read the current client rules and relevant [case index](../../../docs/foundation/cases.json), [research decision table](../../../docs/foundation/research.md) and [acceptance standard](../../../docs/foundation/acceptance.md). For a new body, check approved production references, movement plan and separate parts before any production.
2. Establish the failure at rest, in a named pose or transition, or in the live runtime. Read the exact benchmark report if available. Distinguish topology, weight, skeleton, morph, contact and export defects. Run the cheapest discriminating check first.
3. Use a specialist to propose one bounded intervention. Preserve the source, identify allowed changes and protected areas, and stop when the hypothesis is contradicted. Do not iterate blindly. If a needed tool is unavailable, use the recorded evidence and report the next necessary operation instead of fabricating execution.
4. Where edits are authorized, generate a separate candidate using a supported operation. Never infer approval from this skill. Ask for only genuinely missing input; continue non-mutating analysis independently.
5. Validate the complete character and opposing motions with the validation specialist. Technical, appearance, runtime and owner approval are distinct. Record failures and relevant digests so another assistant can resume without repeating research.

## Existing case replay

From the CharacterForge checkout, use the case ID and matching authorized client checkout:

```sh
./cf inspect --case button-modular --client "$CLIENT"
./cf evaluate --case button-modular --client "$CLIENT"
```

Substitute birdsong-replacement or angler-replacement as appropriate; optionally add --cache "$REPORT_DIR" outside the client. Read JSON even on nonzero exit: 0 pass, 2 fail, 3 incomplete, 4 refused. See [tool guide](../../../docs/engineering-tools.md) and [advanced operations](../../../docs/advanced-tools.md) for candidate creation. For a supported registered single-primitive body, use python -m characterforge.candidate with pinned client, candidate path and SHA-256 to compare with recorded baseline. Real-client end-to-end execution remains pending. The original cf commands still target pinned original bytes.

## Return

Give the exact case/revision, evidence provenance, primary diagnosis, selected specialist and next action, actual candidate/report ID if any, regression/unknowns, and owner decision required. Provide a short Development Anchor for Where Stars Hatch. No new service, purchase, dependency or live integration by default.
