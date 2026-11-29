---
name: character-engineering
description: Inspect and evaluate character deformation, select a scoped candidate repair, or bind and transfer garment weights using CharacterForge. Use on mesh, rig, skinning and animation-deformation tasks; do not use for unrelated creative concepts.
---

From the CharacterForge checkout, select the case and client commit in
`docs/foundation/cases.json`. Supply the authorized local checkout at that
revision. Run `./cf inspect --case button-modular --client "$CLIENT"`
for geometry, joint and part inventory. Run `./cf evaluate --case button-modular --client "$CLIENT"`
for deformation, or substitute `birdsong-replacement` or `angler-replacement`.
Add `--cache "$REPORT_DIR"` for repeat work in a private directory outside the client.

Read the JSON even on nonzero exit. Report the case, report_id, missing inputs,
structural checks, measured failed gestures and transition steps. Distinguish
archived rows from exact replay and technical results from client approval.
Exit 0 means the requested operation passed, 2 a measured failure, 3 incomplete,
and 4 refusal. Without a local runner use a saved report and identify its origin.

## Candidate operations

Read [engineering tools](../../../docs/engineering-tools.md) before running a
repair. Use only on a trusted local asset with exact SHA-256 and explicit
authorized candidate scope. Choose clean-degenerate for exact zero-area faces;
choose reweight-region for a verified connectivity and weighting problem with
explicit vertex IDs and fixed seeds. Never use weight diffusion to fix fused
limbs. For an independent garment or unrigged template, the optional Blender
runner provides baseline transfer or binding; its runtime is not yet tested.
Do not claim Blender execution if no executable is available. No automatic
installation, credits, release or client edits. Candidate generation is not
validation; run the appropriate full client suite in a scratch workspace and
report observed failures and unknowns. See the engineering tools guide for
supported formats and limitations.
