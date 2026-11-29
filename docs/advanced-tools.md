# Advanced engineering operations

Native Python 3.10+ tools; no Blender, paid API, GPU or new package required. Use explicit reviewed anatomy/geometry, a source SHA-256 and a fresh candidate path outside the client. Read [operating rules](skill-runtime.md) and client approval requirements. All outputs are candidates; the GLB reader is not a full specification validator. Run commands from the repository root. Plans below illustrate syntax, never real character indices or landmarks.

## Topology

    python -m characterforge.advanced topology --source source.glb --sha256 SOURCE_SHA --plan topology.json

    {"mesh":0,"primitive":0,"region_a":[10,11],"region_b":[20,21]}

Returns connected components, indexed boundary/nonmanifold edges, zero-area faces and cross-region face IDs. Nearby disconnected surfaces and split render seams are not inferred to be connected.

    python -m characterforge.advanced patch-faces --source source.glb --sha256 SOURCE_SHA --plan patch.json --output staging/patch.glb

    {"mesh":0,"primitive":0,"remove_faces":[42],"add_faces":[[11,20,21]],"protected_vertices":[0,1],"max_changed_faces":2}

Use verified face and vertex IDs. Preserves existing vertices and attributes; rejects protected changes, duplicate added faces, touched nonmanifold edges, winding conflicts and new unapproved boundaries. Open cuts need explicit allow_new_boundary:true. Does not discover a cut, generate caps/new vertices, remesh, resolve self-intersections or prove morph compatibility. Fused-joint reconstruction beyond this scope needs client/DCC-specific repair.

## Constrained surface weight transfer

    python -m characterforge.advanced transfer-weights --source assembly.glb --sha256 SOURCE_SHA --plan transfer.json --output staging/weighted.glb

    {"mesh":0,"primitive":1,"donor_primitive":0,"donor_faces":[0,1,2],"max_distance":0.025,"min_normal_dot":0.5,"min_component_coverage":0.6,"max_triangle_tests":2000000}

Separate indexed donor and target primitives within one skinned mesh share coordinates and palette; donor requires dense unsigned joint indices and FLOAT weights. Explicit anatomically matched donor-face selection is mandatory. BVH nearest triangle lookup filters distance and normal agreement; barycentric interpolation seeds reliable weights, graph-harmonic diffusion inpaints unmatched vertices inside connected components. Reports matches, distances, coverage, residual and discarded influence mass; rejects unseeded/low-coverage components, nonconvergence, budget exhaustion and >5% discarded mass. Replaces all target weights; donor attributes remain unchanged.

Original constrained-transfer baseline, not the published Robust Skin Weights Transfer solver. No automatic anatomy, cross-file/transformed-mesh transfer or fused garment separation. Verify correspondence and both inward/outward motions. Current Workshop body replay cannot validate a whole multi-primitive assembly; use appropriate client-specific checks.

## Explicit cross-shell attachment (opt-in)

    python -m characterforge.advanced attach-shells --source assembly.glb --sha256 SOURCE_SHA --plan attach.json --output staging/attached.glb

    {"mesh":0,"primitive":1,"side_axis":0,
     "parents":[{"id":"sleeve_l","side":"left","vertices":[...],"positions_sha256":"..."}],
     "protected":[{"id":"hand_l","side":"left","vertices":[...],"positions_sha256":"..."}],
     "shells":[{"id":"cuff_l","side":"left","parent":"sleeve_l","vertices":[...],"positions_sha256":"...",
                "parent_faces":[...],"allowed_joints":["lowerarm_l","hand_l"],"max_distance":0.02,"max_role_discard":0.05,
                "policy":"project","min_normal_dot":null,"normal_filter_note":"why the normal test is omitted for this shell"}]}

This operation weights a garment shell that is a separate connected piece, such as a cuff, a band or a trim, from the shell it belongs to. It is a separate operation from `transfer-weights`, whose behaviour is unchanged. Every vertex set is named by explicit IDs and bound to its rest positions by `positions_sha256` (SHA-256 of the float32 positions in the listed order; `advanced.positions_digest`). The tool refuses when:

- sets overlap;
- a set is empty, mixed-side or on the wrong side (sign of the `side_axis` coordinate, +X anatomical left);
- a shell shares a triangle with anything outside itself;
- parent faces lie outside the parent set;
- joints are unknown;
- parent weight outside the allowed roles exceeds `max_role_discard`;
- the normal filter is omitted without a recorded reason.

Parents and protected sets keep their rows. The tool checks every unlisted row against the decoded original before writing.

Two policies:

- **`project`**: closest barycentric projection of each shell vertex onto the explicitly paired parent faces, within `max_distance`, restricted to `allowed_joints`. Matched vertices become Dirichlet seeds, and harmonic diffusion runs only inside the shell. The diffusion graph is index adjacency plus coincident rest positions inside the shell, so UV seams cannot crack. Every piece of the shell must receive a seed (`min_piece_coverage`), and diffusion must converge, or the tool refuses. Proximity never crosses into a shell that the plan does not name.
- **`ring`**: a stiff band's weights depend only on its axial coordinate `t` between two named joints (`axis_joints`). The field starts at the parent's own distal end ring, which is measured from the parent's weights, and ends at the proximal ring of a named `ring_end_region`, which is also measured. In between it uses a smoothstep. Every shell that shares the parent and the end region therefore evaluates one continuous field across the wrist, and each ring of a band carries one weight, so it stays round.

Output keeps four normalized influences with the 5% pruning refusal, and reports per-shell seeds, coverage, maximum seed distance, role discard, maximum weight gradient and the normal-filter decision. Results so far are in [cross-shell-weighting-2026-11-29.json](../library/evidence/cross-shell-weighting-2026-11-29.json) and [the master-body cuff study](../library/master-body/README.md#cuff-weighting). On the CC0 donor, ring and projection-plus-ring added zero torn edges against the artist weights in all 30 matched samples. On the prototype's short cuff, projection beat ring under wrist twist. Neither result promotes a policy in general. Validate each garment in its own motions.

## Native skeletal binding

    python -m characterforge.rigtools bind-template --source unrigged.glb --sha256 SOURCE_SHA --plan bind.json --output staging/bound.glb

    {"mesh":0,"primitive":0,"bones":[{"name":"root","head":[0,0,0],"tail":[0,1,0],"radius":0.8},{"name":"arm","parent":"root","head":[0.4,0.8,0],"tail":[0.8,0.5,0],"radius":0.3}],"seeds":{"10":{"arm":1}}}

Explicit parent-first landmarks create named joint nodes, identity rest rotations, inverse bind matrices and normalized four-influence weights. Compact-support segment distances, optional per-bone vertices masks and explicit seed weights constrain influence. deform:false makes an attach-only joint. Refuses uncovered vertices, existing rig/animations, non-identity root transforms, and excess pruning. Single unrigged indexed primitive at identity scene root only. Tail/radius guide weight fields; do not define rotated local axes. No automatic landmark detection, Rigify, or heat/volumetric binding. Test ownership, rest transforms, axes and every gesture.

## Sparse corrective morphs

    python -m characterforge.advanced add-corrective --source source.glb --sha256 SOURCE_SHA --plan corrective.json --output staging/corrected.glb

    {"mesh":0,"primitive":0,"name":"bend_fix","max_displacement":0.03,"max_vertices":12,"deltas":{"10":[0.01,0,0],"11":{"skin_linear":[[1,0,0],[0,1,0],[0,0,1]],"posed_delta":[0,0.01,0]}}}

Writes a named sparse POSITION target with original vertex order. Supply reviewed rest deltas, or posed delta and verified blended skin linear matrix in compatible frames. Solves 3x3 inverse, rejects ill-conditioned transforms, bounds edits by count/displacement. Existing named target weights preserved with appended zero default. Single primitive only; existing weight animation and unnamed targets refused. No automatic desired shape, matrix extraction, normal corrective or runtime driver. Test target at actual driven stages and combinations.

## Two-bone IK

    python -m characterforge.advanced two-bone-ik --plan reach.json

    {"root":[0,0,0],"target":[1,0,0],"pole":[0,1,0],"lengths":[1,1]}

Analytic two-segment reach with pole vector, clamped reach and endpoint error. Coordinates share one frame. Ambiguous directions refused. Returns positions only, not rotations or a modified file. Joint limits, orientation, collision and runtime contact need further solving.

## Rotation-track retargeting

    python -m characterforge.rigtools retarget-rotations --source target.glb --sha256 TARGET_SHA --donor clip.glb --donor-sha256 DONOR_SHA --plan clip.json --output staging/animated.glb

    {"source_animation":0,"name":"wave","mapping":{"LeftArm":{"target":"LeftArm","basis":[0,0,0,1]}},"ignore_channels":[],"max_keys":100000}

Transfers LINEAR/STEP local joint rotations between named single-skin GLBs, respecting source and target rest rotations. Explicit one-to-one joint map and normalized XYZW basis quaternion maps source local deltas into target local basis. List any intentionally omitted channels as node/path pairs (e.g. [["root","translation"]]). Preserves target rig/geometry/clips; rejects duplicate names, ambiguous joints, unsupported/unmapped channels, cubic splines, unused mappings/omissions. No translation, scale, root motion, contact/IK, joint-limit correction, automatic role matching or client playback integration. Verify donor rights and playback.

## Candidate replay and pose localization

    python -m characterforge.candidate --case birdsong-replacement --client "$PINNED_CLIENT" --candidate staging/model.glb --sha256 CANDIDATE_SHA --pose "knitting" --pose "arm raise (shoulder)"

Exact pinned client checkout and registered case required; candidate is outside client. Snapshots pinned Workshop inputs, verifies baseline evidence and hashes, substitutes candidate only in scratch, removes stale original manifest/log, runs full suite. Compares samples, reports regressions and improvements, localizes named-pose stretch edges and crushed faces and checks counts against Workshop. One skinned body mesh/primitive/node and unchanged registered attachment files only. Visual/runtime/device/owner review remain separate. New clip/morph driver must be actually exercised in runtime. End-to-end real-client execution remains pending.

## Verification and limits

Regular ChatGPT sandbox ran 5 existing mesh-operation tests plus 15 new tests (8 advanced, 3 candidate helpers, 4 rig tools): 20/20 passed. Covers patch protections and boundaries, nearest barycentrics, filtered transfer and inpainting, coverage refusal, sparse displacement and bounds, two-bone reach, hash/overwrite safety, comparison/localization, skeleton construction and rotation mapping/refusal. Each committed source/test blob matched git hash-object from the locally tested files. No real pinned client checkout/mesh, Blender runtime, full conformance validator or physical device was available here; no production-quality or performance claim follows from these fixtures. Existing Codex baseline evidence is unchanged.

    python -m unittest discover -s tests -p test_meshops.py -v
    python -m unittest discover -s tests -p test_advanced.py -v
    python -m unittest discover -s tests -p test_candidate.py -v
    python -m unittest discover -s tests -p test_rigtools.py -v

Still missing: automatic anatomical detection, full topology reconstruction/retopology, native independent-mesh transfer, published robust solver/learned backends, fully automatic corrective solving/drivers, contact-aware full-body retargeting, integrated conformance/optimization, real client verification and remote MCP. No external service or dependency introduced.
