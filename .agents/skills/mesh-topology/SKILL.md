---
name: mesh-topology
description: "Diagnose mesh connectivity, fused limbs, unwanted bridges, nonmanifold geometry, degenerate faces and topology-changing repairs or retopology. Use when a mesh shape or connected surfaces prevent independent movement. Exclude isolated skin-weight defects, generic creative concepts and material-only edits."
---

# Mesh topology

Read [shared operating rules](../../../docs/skill-runtime.md), [research interventions](../../../docs/foundation/research.md) and [implemented tools](../../../docs/engineering-tools.md).

## Inspect before changing geometry

- Resolve mesh/primitive IDs, rest positions, triangle indices, anatomical region labels, protected silhouette/parts, morphs and skin data. Inventory topology using original indices, boundary edges, incident faces, components, nonmanifold edges and zero-area faces; distinguish actual source indices from a temporary seam-aware analysis graph.
- For a sleeve, cuff, wing or hand, trace incident faces across the intended independent movement boundary and inspect sections at multiple heights. Close surfaces may be disconnected; UV or normal splits may duplicate positions; a natural shoulder is supposed to join the torso. A stretched sheet in a render is a symptom, not proof of a particular connection.
- If a bridge is confirmed, select a scoped cut/cap, separate component or cleaner approved reference. A shared vertex has one trajectory. Weight diffusion cannot separate it. If not confirmed, investigate weights with [rigging and skinning](../rigging-and-skinning/SKILL.md) rather than cutting a healthy surface.
- If fine relief disrupts the hinge, assess a localized shape simplification while protecting the approved silhouette and felt character. Retopology is a separate intervention: directed loops around hinge, local surface reprojection, explicit masks for close layers, final triangulation, weight transfer and corrective rebuilding. QuadriFlow/Instant Meshes/Trimesh are researched references, not installed or integrated operations.

## Available operations

The standard-library candidate tool removes all exact zero-area triangles in one explicitly selected indexed primitive, up to a maximum count. It preserves vertex order, but a rest-degenerate face may intentionally open during a morph: inspect every removed face before authorization; if any is protected, do not invoke this blanket operation. Example plan and actual invocation:

```json
{"mesh":0,"primitive":0,"max_faces":2}
```
```sh
python -m characterforge.meshops clean-degenerate --source "$SOURCE" --sha256 "$DIGEST" --plan clean.json --output "$NEW_CANDIDATE"
```

IDs and budget are examples, not anatomical defaults. The optional Blender clean-unrigged job merges nearby vertices only on an independent unrigged mesh; it is not runtime-tested and can collapse intentionally separated close surfaces. Verify the intended scope before considering it. The [advanced operations guide](../../../docs/advanced-tools.md) provides topology (indexed components, edges, cross-region faces) and patch-faces (explicit triangle removal/addition with protected region, boundary and winding checks). Use topology first and derive authorized changes from actual IDs. Patches use existing vertices only; no automatic cut/cap, fused-joint reconstruction or retopology solver. The existing Astral Bloom humanoid_free_hands.py remains a client-specific precedent. Candidate replay can localize named poses when supported; real-client integration is pending.

## Accept or stop

Preserve component boundaries, surface distance in both directions, landmarks and silhouette, named sockets, morph correspondence and all unaffected regions. For topology-changing work, rebuild or verify transfer of weights and targets before full motion/transition and gameplay-camera review. Report confirmed/ambiguous connectivity, exact face/vertex IDs when observed, allowed region, repair decision, proof and remaining defects. Escalate to one approved regeneration if reconstruction exceeds the client's resource policy.
