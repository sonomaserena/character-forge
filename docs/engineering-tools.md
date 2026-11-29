# CharacterForge engineering tools

These are local, optional candidate-generation tools, not release automation. No paid service, external model, network operation or new dependency is needed for the native operations. Blender 4.2+ is an optional execution backend, not bundled. No live asset may be used as the destination. Work from a trusted source, with a SHA-256 pin and a new path in a separate staging directory. Existing client policy and owner approval apply.

## Native GLB operations (tested on a small synthetic fixture)

Run from the CharacterForge checkout:

    python -m characterforge.meshops clean-degenerate --source source.glb --sha256 SOURCE_DIGEST --plan clean.json --output staging/clean.glb
    python -m characterforge.meshops reweight-region --source source.glb --sha256 SOURCE_DIGEST --plan weights.json --output staging/weights.glb

Example clean.json:

    {"mesh":0,"primitive":0,"max_faces":5}

Remove only triangles that have exactly zero area in the rest geometry. The vertex and morph index order is unchanged; the index accessor is replaced. This cannot reconstruct a fused sleeve or guarantee absence of a hole under deformation. Do not remove rest-degenerate triangles that are intentional in a morph without examining those morphs.

Example weights.json (illustrative vertex and skin-palette IDs, not anatomical defaults):

    {"mesh":0,"primitive":0,"vertices":[10,11,12],"seeds":{"10":{"2":1},"12":{"3":1}}}

The operation uses the mesh's actual index adjacency to diffuse weights in the selected region with fixed seeds and untouched surrounding weights. It is a simple graph-harmonic baseline, not the published Robust Skin Weights Transfer method. It refuses isolated unanchored regions, non-convergence and large loss from reducing to four influences. Inspect the source connectivity and skin palette first. Near surfaces with separate indices are not automatically connected; seams with split indices are not implicitly welded. Do not apply this to a genuine unwanted mesh bridge. It has no automatic anatomical segmentation. Only dense FLOAT weights, dense unsigned joint IDs and indexed triangle primitives are supported. Sparse morph data is retained without edits. Other primitive attributes, existing accessor data and skeleton are not rewritten. Appending new buffers can increase candidate size; do not assume mobile budget compliance. An edited weight field still changes motion, including morph-plus-skin interactions.

The CLI reports source and candidate digests, operation, scope and status candidate-unvalidated. A new candidate needs full motion/transition and visual review, runtime parity, conformance and the applicable client release gates. The original case-pinned cf evaluate command is still for the original registered cases; it does not accept arbitrary candidate bytes. For a registered single-primitive body case, the new candidate adapter replays the pinned Workshop in scratch; see [advanced engineering operations](advanced-tools.md). Other profiles and multi-primitive assemblies still require authorized client-specific evaluation.

## Blender adapter (implementation only; no Blender runtime available in this build)

Use the optional background runner, not the user's live Blender scene:

    python -m characterforge.blender_runner --blender blender --source input.glb --sha256 SOURCE_DIGEST --plan job.json --output staging/candidate.glb

Use a trusted, self-contained GLB or BLEND file. The source is copied to temporary storage; external texture and file dependencies are not resolved. For inventory, supply a fresh unused output path; no candidate is written. Plans select only named operations, never arbitrary Python.

    {"operation":"inventory"}

    {"operation":"clean-unrigged","mesh":"Body","distance":0.0001,"max_removed_vertices":20}

    {"operation":"bind-template","mesh":"Body","bones":[
      {"name":"root","head":[0,0,0],"tail":[0,0,0.5]},
      {"name":"chest","parent":"root","head":[0,0,0.5],"tail":[0,0,1]}
    ]}

    {"operation":"transfer-garment","mesh":"Sweater","donor":"Body"}

Template bone coordinates are in the mesh's local Blender coordinate frame (not necessarily glTF's original axes); parents precede children. Blender's automatic bind is a baseline; inspect the weight distribution and movement. Garment transfer requires a separate garment and a skinned donor aligned in the same object frame in one file. It invokes Blender's nearest-face interpolated vertex-group transfer, then applies the donor armature. This is not robust weight inpainting or a solution for fused clothing. The cleanup is restricted to unrigged single-user mesh geometry, with a displacement-scale and removal budget. Use a fresh candidate and keep the source unchanged. The adapter exports the full assembly with animations disabled, and Blender may alter export attributes, node names or topology; don't assume parity. No new external package or model is admitted by this adapter.

## Evidence and next limits

The native fixture tests exercise zero-area face cleanup, region weight interpolation, fixed seeds, unanchored refusal, source digest refusal, budget refusal and overwrite protection. Run:

    python -m unittest discover -s tests -p test_meshops.py -v

Five tests passed in the regular ChatGPT sandbox. The Blender scripts passed Python syntax compilation; the runner's missing-executable refusal was exercised. No actual Blender import, bind, garment transfer or export was run. Before using the Blender operations on production candidates, execute controlled Blender fixtures and validate their exported GLBs and pose behavior. No real resident was changed or retested by this implementation.

[Advanced engineering operations](advanced-tools.md) provide scoped face patches, constrained transfer/inpainting, explicit-template binding, sparse corrective authoring, position-only IK, rotation-only retargeting, and candidate comparison/localization. Full fused-joint reconstruction, the published robust solver, automatic anatomy and corrective/driver generation, full contact-aware retargeting and remote activation remain unimplemented. Continue to consult the original research registry and the client protocol. Do not install anything or spend credits automatically.
