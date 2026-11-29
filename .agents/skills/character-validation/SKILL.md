---
name: character-validation
description: "Validate a character's geometry, full deformation suite, transitions, independent parts, held props, mobile performance and glTF export; interpret pass/fail or release readiness and compare candidates. Use when asked to test, approve, optimize or verify a model. Exclude creative review without engineering evidence and actual release authorization."
---

# Character validation

Read [shared operating rules](../../../docs/skill-runtime.md), [acceptance standard](../../../docs/foundation/acceptance.md), [benchmark reports](../../../benchmarks/README.md) and [case index](../../../docs/foundation/cases.json).

## Run and interpret

For a registered case at the exact client revision:

```sh
./cf inspect --case birdsong-replacement --client "$CLIENT"
./cf evaluate --case birdsong-replacement --client "$CLIENT" --cache "$REPORT_DIR"
```

Other cases: angler-replacement and button-modular. Cache is optional, outside client. Read JSON even on nonzero exit. Interpret the operation, report ID, input digests, missing inputs, stage status and replay details. 0 pass, 2 fail, 3 incomplete, 4 refused. A manifest alone cannot establish a full motion pass. Missing required evidence is incomplete unless a proven hard failure already blocks the candidate. The original CLI only accepts pinned original cases. For new single-primitive body bytes against a registered case, use [candidate replay](../../../docs/advanced-tools.md) with exact pinned checkout, candidate SHA-256 and optional named poses. It compares sample sets, localizes stretch/crush IDs and keeps the live client untouched. Helper tests passed; full real-client replay remains pending. Multi-primitive bodies, changed parts and new profiles still need client-specific validation; drive new morphs or clips in the actual runtime.

## Required acceptance

- Resolve applicable client thresholds and actual asset role. In Astral Bloom the default body budget is 8,000–15,000 triangles, at least 20 bones and at most 2,500,000 bytes; Button's body override differs (6,000–10,000, at least 10 bones). Report separate part and assembled totals, never apply the body ceiling to the whole assembly.
- Check structural integrity, finite transforms/positions, valid bind matrices and weights, sparse morphs, skeleton/socket names and allowed extensions. Khronos glTF Validator, glTF Transform and meshoptimizer are reference-only here; no integrated command. Never equate parser success to full specification conformance. Optimize only a measured bottleneck and preserve runtime attributes, targets, palette, extras and required decoder behavior.
- Check every required pose and transition. Astral Bloom's current client thresholds include stretched edges >2x rest, crushed triangle area <0.1x rest, each count at most 25. Use actual per-asset exceptions and existing kernel semantics. Report individual worst failures, not only an average. For Button include both wings, wrap stages, socket and held-prop samples; missing wings means incomplete, never silently pass the body as assembled.
- Review matched front/side/back, gameplay-scale views, contact motion, clipping, tears, silhouette and actual material/shader. Keep visual, runtime, device and owner status separate from numeric pass. Emulation is not physical phone testing.
- Compare against an immutable baseline; confirm identical pose sets, thresholds, scale and intended semantics. For retopology use surface distance and normalized counts in addition to raw counts. Track file size, timing, manual effort and spend only if actually measured.

## Evidence to remember

The Codex exact-byte benchmark reproduced Birdsong's 11/24 failed motions and 4/7 failed transitions despite a validated manifest; this blocks the replacement. Angler passed 23 motions and six transitions but retained visual/contact review needs. Button passed the full paired body/wing checks. Read the stored reports for actual hashes; do not extrapolate to newer assets.

Return stage-by-stage verdict, exact report and input digests, failed motions and steps, missing checks, visible defects, proposed next decision and remaining approval. Never write the client's approval or release status without its authorized process.
