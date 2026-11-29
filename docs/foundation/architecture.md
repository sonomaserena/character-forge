# CharacterForge architectural blueprint

**Proposed boundary.** CharacterForge is a local engineering workbench. It reads a client profile, a versioned asset and an intended motion, runs the relevant checks, then gives the artist a reproducible diagnosis or a new candidate file. The game owns its runtime and release decisions. Software Foundry owns general software discovery. Maintaining these boundaries lets another game use CharacterForge with different skeleton conventions, art direction and budgets.

## One operation from end to end

Suppose Serena asks, “Would this version of Mrs. Birdsong knit cleanly?” The read-only inspector resolves the exact GLB, the Workshop revision, its character-specific pose suite and the structural manifest. It enumerates both sides of every failed edge at knitting and during the transition into it. It overlays them on her sleeve and torso, compares arm raise to knitting, and returns the worst pose, counts, unknowns and a link to the rejected smoothing trial. A result assembled only from the manifest must return `incomplete`. A current failed test returns `fail` even when other evidence is missing. An approved later repair creates a sibling candidate and repeats the same evaluation.

| Layer | Owns | Boundary and first implementation |
|---|---|---|
| Knowledge | Reviewed resource decisions, case records, source anchors and applicability | Git Markdown and JSON. Exact IDs, paths and failure terms are enough for initial retrieval. Reuse Foundry links and record format. |
| Client profile | Axes, role-to-joint map, unit conventions, motion sets, protected geometry, runtime features, material contracts, approvals and budgets | Read from a pinned client workspace. Place only adapter policy in Forge. Read original Workshop manifests, readiness and specs through a small adapter. |
| Local runner | Resolve IDs, hash inputs, inspect, evaluate, compare, optionally stage a candidate | One CLI with a versioned JSON result. Prefer Workshop Python functions or subprocesses running in an isolated working directory. Avoid editing a client's registry to run a comparison. |
| Tool adapters | Translate approved typed operations into freely replaceable backends | Start with the existing offline checks. Later adapters can invoke Validator, Blender background jobs, Trimesh or a weight-transfer solver. They return source-index maps and flags for what data they preserve. |
| Evidence and review | Metrics, pose/render evidence, expected and observed status, owner decisions | Immutable reports, private client artifact references, and a side-by-side comparison. A passing candidate is eligible for client review only. |
| Assistant access | Tool discovery, case retrieval, short explanations and handoff | All three assistants address the same runner or consume its exported report. Skills load a workflow. MCP can expose a bounded operation later. |

### Input and output contracts

These are proposed v1 interfaces. The fixture [cases.json](cases.json) already supplies source revisions and example expected results.

| Record | Required fields | Invariant |
|---|---|---|
| `ClientProfile` | `id, revision, asset_roots, unit_scale, up, forward, roles, loader, allowed_features, budgets, required_suites, evidence_policy` | Each rule identifies its source and scope, including whether it applies to the body, a part or the assembled asset. Resolve the profile before interpreting distances. |
| `AssetRef` | client ID and commit, asset ID, role, repo-relative path, byte length, SHA-256, paired parts, spec and reference/digest pointers | Verify file bytes and all named parts on read. Paths are resolved under approved roots. A missing artifact has an explicit unavailable result. |
| `RunRequest` | schema version, operation and version, immutable inputs, profile version, intended suite, parameters, resource allowance, optional comparison/purpose | Inspection defaults to local CPU and no credit use. A write operation also needs a candidate workspace and applicable authorization. |
| `RunReport` | run ID, input/tool/suite digests, environment, status per stage, observed/expected values with units, failed sample IDs, warnings, elapsed time, evidence URIs, output digests, unfinished stages | Report every required stage even when skipped. Capture evidence type: measured here, imported measurement, visual observation, upstream claim or hypothesis. |
| `EngineeringCase` | symptom and context, IDs/hashes, cause with confidence and alternatives, intervention, counterexample, decision, evidence links, test coverage, transfer limits, supersedes | Version with Git. A new conclusion links its predecessor. A failed method stays searchable. |
| `ReviewDecision` | asset and parts digests, report digest, review scope, reviewer, date, outcome, evidence pointer | Only the client's approval path grants client approval. Forge can record a reference to the decision. |

Example request, to be resolved by a future CLI from the case index. Here `suite` names a profile-owned suite and `case_id` resolves the exact hashes.

```json
{
  "schema_version": 1,
  "operation": "evaluate",
  "profile": "astral-bloom/residents",
  "case_id": "birdsong-replacement",
  "suite": "birdsong",
  "mode": "read-only",
  "resources": {"network": false, "credits": 0, "gpu": false}
}
```

**Run behavior.** Compute the cache key from content hashes of every input and part plus canonical request parameters, profile, solver version, pose suite and any render settings. Exclude volatile timestamps. Run in a fresh temporary workspace, publish evidence and outputs atomically by hash, then publish the report last. Concurrent requests for the same key may reuse one completed verified run. A canceled job retains diagnostic status only. Failed, partial or stale output cannot satisfy another request. Any randomized backend must record seed and supported determinism class. Compare equivalent numeric results when byte-identical output is unavailable.

**Status rules.** Use `pass`, `fail`, `incomplete` and `not_applicable` at the check level. Require a profile reason for the last state. A proven hard failure takes precedence. Otherwise missing required evidence makes the engineering result incomplete. Keep technical result, visual verdict, rights/authority and client release status in separate fields. Record provenance conflicts alongside the original values instead of rewriting an upstream status. Never synthesize a signed decision from a boolean.

## Engineering operations

| Capability | Processing and outputs | Required proof and fallback |
|---|---|---|
| Geometry and topology analysis | Read scene/primitives, rest-space transforms, skin, component/index ranges and attributes. Inventory faces, degeneracy, boundaries, nonmanifold edges, seam duplicates, disconnected islands, near contacts and section gaps. Track original primitive/vertex/face IDs through temporary welded adjacency. | Report exact regions and rendered views. Label a probable bridge only if connected faces cross an intended boundary. Intentional openings, overlapping attachments and UV/normal seams require part context. |
| Automated mesh repair | Admit one operation at a time, such as fixing winding on an identified shell, removing a degenerate face or recapping a confirmed cut. Specify region, maximum displacement and attribute mapping. | Measure before/after open boundaries, changed vertex set, rest silhouette and motion. Ambiguous shell, nonconvex hole or cross-layer projection returns for manual inspection. |
| Retopology | For authorized topology edits preserve the source as projection target. Direct edge loops around shoulder, groin or cuff. Try a masked, guided remesh before global replacement. Pin landmarks, seams and material boundaries. Triangulate for the target before judging bends. | Surface distance both directions, silhouette and seam preservation, landmark drift, full reprojection of skin and morphs. Reject missing correspondence on a protected part. |
| Skeleton fitting | Resolve root, hinge centers, side and parent semantics. Fit a known template using landmarks, symmetry where appropriate, segment lengths and joint axes. Build inverse bind matrices from the final hierarchy. | Check parent order, handedness, determinant, finite matrices, bind-pose reconstruction and identity rest rotations when the client requires them. Export a reviewed role map or return unresolved. |
| Weights | Start with existing regions or donor weights. Limit interpolation to connected anatomical regions, flag islands without anchors, enforce nonnegative finite weights and top-four normalized influences for this profile. | Compare maximum discarded mass, ownership/drag maps and bend tests. Freeze protected vertices. Distant or fused garments can invalidate nearest-surface transfer. |
| Garments and correctives | Separate fixed relief, independently moving pieces and skin-following garments. Drive selected rest-space morph samples from clamped joint parameters. Prefer pairwise interpolation in the client's staged schemes. | Pose opposing movements, compound gestures and intermediate fractions. Check penetration, contour and continuity through stage boundaries. Topology, weights or bind changes invalidate dependent correctives. |
| Animation and retargeting | Map roles, reconcile rest axes and scale, solve endpoint targets in a common frame, retarget local rotations and bake supported transforms when exporting DCC controls. Preserve intentional asymmetry. | Compare grip, feet, gaze and socket trajectories. Test Angler's lift at 0 and 1 plus between them. A matching joint name does not ensure matching reach. |
| Procedural materials | Preserve game-authored color regions, bind-space felt, normals, nap and moving outlines. Carry palette/part semantics separately from neutral source geometry. | Render actual shader in day/dusk and primary gestures. Reject swimming knit detail, changing contact silhouettes, face/hair identity drift or copied concept pixels. |
| Visual QA | Match camera, lens, lighting, pose, framing and scale across builds. Save neutral views, colored runtime views, contact details and phone-scale crops or motion loops. | Log visible defects with asset, action, view and severity. Silhouette/difference maps locate changes. The owner judges visual identity and gameplay readability. |
| Game optimization | Profile GLB bytes by accessor, material usage, draw calls, skin/morph count, load/decode time and memory where measurable. Remove only verified dead data, then test render equivalence. | Preserve extras, inverse binds, attribute semantics, morph names/order, attachment nodes and runtime features. Budget the assembled character as well as the body. |
| Persistent evidence | Index by symptom, anatomy, stage, affected operation and status. Link the original failing run, proposed treatment, comparison, counterexample and review. | Retrieve by exact ID/keyword before a new trial. Promote only a repeatable result with declared applicability. Mark stale when inputs, solver, threshold, runtime or rights change. |

### Export and adapter boundary

glTF 2.0/GLB is the runtime exchange format. The original file remains authoritative. A temporary analysis mesh may omit unsupported data only if a correspondence back to the original is retained and the job is read-only. For an edit, inventory every scene, primitive, material, accessor including sparse rows, skin, animation channel, required extension and semantic `extras`. A multi-primitive or normalized-integer file can be valid glTF even when the current Workshop helper cannot interpret it. Mark an unsupported case with the feature and path. Do not flatten it through a single-mesh reader or silently pass unevaluated primitives.

For this client, assess +Y up, +Z facing, +X character-left, local radians and the client's turn composition. Audit the normalized humanoid's 1.70-unit height and ground contact. Button has a distinct bind-space origin and runtime placement. Maintain the humanoid's known 24-name palette and Button's ten named joints including his two attach-only wing roots. Preserve the resident loader's separate `wing.L` and `wing.R` pieces, `wrap_1…6`, and the three four-stage lower-body target groups. Prefer the plain loader-compatible GLB. Match the game's `morphStage` and `humanCorrectives` implementations, including the zero and unit endpoints. [Runtime]( https://github.com/sonomaserena/astral-bloom/blob/c49456d44232a47af3c5405168947296b741fe3d/prototype/world/world.js ) · [client GLB inspector]( https://github.com/sonomaserena/astral-bloom/blob/c49456d44232a47af3c5405168947296b741fe3d/workshop/geometry.py )

### Persistence, privilege and cost

Keep compact decisions and tests in Git. Large meshes, original production sheets, environment paths and credentials stay under the client's control. References use repo, commit, relative path, byte hash and optional line/pose ID. Strip incidental absolute paths from imported manifests. Reuse Software Foundry's engineering assessment and freshness rules for external libraries. CharacterForge adds only art-specific applicability, runtime contracts and observed outcomes. A package review is required before a new adapter executes a third-party binary. [Foundry]( https://github.com/sonomaserena/software-foundry/blob/8102727c0f4fc5bf4c50e037527a28a3d1952d9a/docs/licensing-and-security.md )

The first runner needs no remote service, paid generator, neural model or vector database. A deterministic report is reusable by all assistants. For a new repair choose one discriminating experiment, its comparison set, stop condition and resource ceiling first. If it shifts damage elsewhere or changes the wrong region, retain the failure, discard the candidate and return the alternatives with cost and owner decisions. Prevent speculative loops by making previous case IDs part of the work request.
