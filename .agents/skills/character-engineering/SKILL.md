---
name: character-engineering
description: Inspect a registered Astral Bloom character or replay its full deformation suite and interpret the hash-bound CharacterForge report.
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
