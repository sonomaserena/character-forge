---
name: animation-engineering
description: "Engineer pose-dependent corrective morphs, animation retargeting, inverse kinematics and prop contacts, motion transitions, wing wraps and seated deformation. Use when a skeleton must reach a target or bend through a pose sequence. Exclude pure topology repair, base skin weighting and narrative animation ideas."
---

# Animation engineering

Read [shared operating rules](../../../docs/skill-runtime.md), [research](../../../docs/foundation/research.md) and [acceptance](../../../docs/foundation/acceptance.md).

## Select the failure mechanism

- Establish current rest/bind pose, bone roles and source/target skeleton frames, joint lengths, limits, intended contact and exact runtime motion. Distinguish a target miss caused by proportions from a skin tear caused by geometry or weights. Send the latter to the relevant specialist before adding compensatory animation.
- For retargeting or prop interactions, map role names and axes, convert positions into a common frame, fit target hand/foot/beak/wing positions and evaluate joint limits, end-effector error, collisions and trajectory. A simple shoulder angle offset may be insufficient when segment lengths differ. Keep sockets and attached prop transforms consistent. An IK solve is an authoring option, not a guarantee of a contact in the shipped runtime.
- The Angler case records a passing deformation suite with a remaining rod grip and seated-cardigan concern. Compare against the actual shipped fishing pose and both lift endpoints; validate intermediate steps and gameplay-scale appearance. Establish grip tolerance from an approved baseline, not from the measured miss.
- For persistent fold collapse after base skin passes, define driving joints and stage positions, solve/sculpt local examples, map corrective offsets into rest space and interpolate across stages. Preserve unrelated regions and mesh topology. If vertex order, topology or bind pose changed, refuse direct reuse of old sparse targets; regenerate or prove exact correspondence first.

## Existing client implementations

Astral Bloom's humanoid_seat_correctives.py writes sparse seat/stride targets in groups of four stages; runtime blending uses hip rotations. Button's separate wings use staged wrap and named sockets. These are client-specific methods; inspect pinned Workshop code, spec and runtime before using or extending them. Check combined morph-plus-skin positions, outline parity, props, endpoints, half-stages, asymmetric stride, opposing gestures and transitions.

The [advanced operations guide](../../../docs/advanced-tools.md) includes two-bone-ik (joint/end positions and error only), add-corrective (sparse POSITION deltas or inverse-solved supplied skin matrices), and retarget-rotations (mapped local quaternion tracks with basis transforms). These bounded tools do not infer landmarks, desired corrective geometry, runtime drivers, full-body rotations/contact or automatically retarget translation, scale or root motion. Explicitly omit unsupported donor channels. Use client functions within scope; do not invent an execution or pose. Blender import/export adapter disables animations, so it is unsuitable as an animation-preserving round-trip without additional proof.

Return named motion and target, source and destination coordinate frames, role map, contact error/units, correction hypothesis, affected and protected stages, tested transitions, visual/runtime gaps and authorization needed.
