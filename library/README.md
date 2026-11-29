# Character Asset Library — first milestone

Owner-approved direction, 2026-11-29. This extends the existing engineering tools on d305acc; it does not replace their contracts or alter Astral Bloom. The owner uses ChatGPT, Claude, Claude Code and limited Codex. Meshy runs through Claude Code. No Blender installation is assumed, required or requested. Any assistant can use the same catalog, and a host with Python and network access can run the same acquisition script. Do not assign work by fixed assistant identity.

## What exists

- [Catalog](catalog.json): seven potential CC0 asset sources and two research-only references, with independent rights, availability, compatibility and production status.
- [Library CLI](asset_library.py): Python 3.10+, standard library only. Lists and searches catalog; acquires a single pinned CC0 donor on explicit invocation; verifies Git blob identity and records SHA-256; inventories GLB JSON. No Blender, paid credits, GPU, or new dependency.
- No external binary is checked in. No donor has been animation-validated. The first exact donor's Git blob metadata and license were checked; binary retrieval was unavailable in the authoring chat.

Run from repository root:
```sh
python library/asset_library.py list
python library/asset_library.py search garment
python library/asset_library.py acquire kaykit-knight --cache /path/to/private/cache
python library/asset_library.py inspect kaykit-knight /path/to/Knight.glb
python -m unittest discover -s library -p 'test_*.py'
```

Only acquisition makes a network request; inspection and search are local. Choose a private cache outside client or repository trees. Acquisition is limited to the pinned URL and 64 MiB; no arbitrary URL or ZIP extraction. The report is an inventory, not a conformance or deformation pass. A hash mismatch or external dependency blocks import. Preserve source provenance and do not ship a donor without client approval.

## Component contract (next implementation)

Register immutable asset IDs and versions with source/revision, exact artifact and dependency hashes, license/rights evidence, type, anatomy/role, format, bounds and units, up/forward axes, topology/primitive IDs, skeleton role mapping, skin and morph compatibility, attachment landmarks, required material inputs, known limitations, validation report IDs, and permitted client scope. Do not infer unknown dimensions or compatibility from a provider description. Separate source files, local receipts, normalized candidates, and client-approved assets. Keep licenses and notices alongside the relevant receipt. Research assets and weights are reference-only until cleared for their exact use.

## First production experiment

1. Acquire the KayKit comparator and one Quaternius base with an exact artifact receipt. Inspect bones, multi-primitive topology, skin attributes, proportions, and animations. Add a separately licensed garment from the matching Quaternius pack, after matching its skeleton. No assumption that either donor matches the existing 24-bone runtime.
2. Use existing native GLB template binding and transfer tools; choose the smallest useful experiment: one sleeve/torso boundary on a separate garment. Compare baseline and inpainting, measure unintended drag in inward and outward poses. Do not change the live residents.
3. Create one original Celestial Folkcraft master body only after the donor experiment. Define consistent shoulder/hip landmarks, separated garments and rigid attachments, editable proportions, simple material semantics. Use Birdsong's approved illustration as visual identity reference, not geometry truth. Existing felt shading does not read UVs/tangents; new texture maps require explicit material compatibility tests.
4. Fit original garment, hair, head and other components; validate walking, waving, sitting, knitting, laughing, telescope and all existing pose/transition gates. Compare identity at phone scale and validate assembled asset budget and runtime compatibility. Reject fused sleeves, missing correspondence and visual regression.
5. Expand only after this one body/garment benchmark succeeds. Meshy may provide distinctive individual components via Claude Code when the owner authorizes credits; no credits in this milestone.

## Exit status

Catalog and first acquisition command implemented; local fixture tests included. Real donor acquisition, complete glTF validation, license review of other exact downloads, fitting and motion testing remain open. Never mark a source catalog entry as production-ready on the basis of a license alone. No fixed division of labor; record the next operation and evidence ID for whichever assistant has the required access and resources.
