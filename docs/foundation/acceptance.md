# Benchmarking and acceptance standards

The benchmark evaluates an asset doing its job. There are distinct outcomes for file conformance, deformation, appearance, runtime fit and owner acceptance. Keep the stage verdicts even when a single hard failure blocks the candidate. “Technical pass, visible seated-cardigan defect, owner review pending” is a valid result.

## Benchmark set at the foundation cut

Full model and part SHA-256 values, source paths, failing motion names, transition counts and evidence classifications are in the [case index](cases.json). Each row refers to a distinct version. An imported measurement cannot substitute for a replay required on new bytes.

| Candidate | Comparison | Expected result for the first runner |
|---|---|---|
| **Mrs. Birdsong CH-02-P** · `71e595fe…` | Review-branch compacted replacement versus the original integrated body `a0693e60…` and rejected smoothing experiment | File 2,299,028 bytes, 12,051 triangles, 24 joints. The candidate's structural manifest passes. Archived final log fails 11/24 motions and 4/7 transitions, including wave 70/0 and knitting 35/1 torn/crushed. The smoothing trial documents knitting 71/0. Report the content-hash gap between full log and compacted file. Keep replacement blocked. |
| **The Angler CH-01-P2** · `f7d24390…` | Review-branch replacement versus integrated `9377f6f6…` | 1,654,748 bytes, 12,450 triangles. Archived final log passes 23/23 motions and 6/6 transitions, including seated fishing 10/1. Side and front views retain hem/chest defects. Check rod grip with the shipped fishing pose and both lift endpoints. Technical pass alone cannot promote this candidate. |
| **Button CH-03** · `7b48588e…` + wings `6b6c1558…` | Run-3 modular wings versus tuned fused `9d5c4160…` and prior modular `baseline-v1` | 8,349 body triangles, two wings of 2,736 each. Reproduce 22 motions, seven transitions and 47 rest/pose/step evaluations for wing checks. Five held samples. Full flight 1/0 body and 6/5 left/right clipping points. Preserve model/wing pair and all joint/prop names. |

### Evidence produced for this review

In a scratch copy of the pinned Workshop, using Python 3.12.14 and the existing environment, the selected `SkeletonTests`, `BirdTests` and `ProceduralWingTests` completed **11/11**. These cover invalid specs, backward-compatible turn forms, fused-wing failure, attach-only behavior, staged targets, a sunken wing and a floating pebble. The original Button body and wings were separately hashed. Calling `articulation.validate` on those files with the committed spec and the attachment directory produced **10 passing checks**. The entire returned detail object matched `manifest.json["motions"]`, including the transition steps, attachments and ownership.

For both humanoids, the final JSON rows were recounted and compared to the candidate manifests, correction scripts and gray review sheets. The compacted Birdsong and Angler binary motion suites were not rerun in this review. The retrieved candidate logs do not embed their GLB digest. There was no current phone playtest, ML inference, DCC run or external validator run. Distinguish those outstanding tests from the existing client evidence. [Synthetic tests](https://github.com/sonomaserena/astral-bloom/blob/c49456d44232a47af3c5405168947296b741fe3d/workshop/tests/test_articulation.py) · [Button oracle](https://github.com/sonomaserena/astral-bloom/blob/c49456d44232a47af3c5405168947296b741fe3d/workshop/staging/resident-button/manifest.json) · [Birdsong log](https://github.com/sonomaserena/astral-bloom/blob/4ef6a3095f365208345fa358f4ac4c450b7a6ae8/workshop/staging/resident-birdsong-p/check-final.txt) · [Angler log](https://github.com/sonomaserena/astral-bloom/blob/4ef6a3095f365208345fa358f4ac4c450b7a6ae8/workshop/staging/resident-angler-p2/check-final.txt)

## Required gates for the Astral Bloom adapter

| Gate | Metric or procedure | Decision |
|---|---|---|
| Identity and scope | Hash exact source/candidate, parts, spec, required poses, runner and runtime. Check approved readiness digest, crop/shape/part approval and legacy baseline at the applicable client boundary. | Read-only diagnosis may report missing production permissions. Refuse production, edits or release when their applicable gates are absent. Exact permission never propagates to a new candidate. |
| GLB and structural integrity | Original and exported scenes parse. No missing accessors or dangling indices. Finite bounded positions, valid primitive/skin indices, matching morph counts, valid bind transforms and weights. Pinned Validator later: zero errors, warning codes reviewed and linked. | Unsupported required extension, missing scene/part/sparse target or invalid skin is a failure or an explicit unsupported result. Record facing warnings for human review. |
| Geometry budgets | Existing default `8,000–15,000` triangles, ≥20 bones and ≤2,500,000 bytes per inspected body. Button body overrides to `6,000–10,000` and ≥10 bones. Budget body and wing file individually where specified, and separately report assembled bytes, vertices, draw calls and triangles. | Read limits from the current profile/registry. Button is 13,821 triangles assembled. Applying his body-only 10,000 ceiling to that number would reject a functioning assembly. |
| Bone/weight contract | Preserve named hierarchy, bone order as required, side, inverse binds and bind pose. Client expects identity rest rotations. Four influences max in current profile, finite/nonnegative, valid palette indices, sum one within encoding tolerance. Test mirror and rest invariance. | Use exact names/maps when required. For new code propose 1e-5 absolute error for float weight sums, with a separately documented quantization tolerance for integer weights and a parity test against the real loader. |
| Skin deformation | For each motion and every declared transition step count edges stretched **>2×** rest length, triangles crushed **<0.1×** rest area. Each count ≤25. Preserve Workshop indexing and near-zero rest exclusions. The leak check counts vertices dominated outside the turned subtree that move >0.02 model units, max 30 on marked poses. | Any single failing step fails the suite. Keep timestamp/fraction, individual counts and offending primitives, faces or edges. Orientation flips, self-intersection and visible sheets can escape these metrics and need additional evidence. |
| Region ownership and sockets | For the local rig test at least 20 dominated vertices per tested non-root skinned joint; attach-only joints lead none. Socket is on a named joint and within the Workshop's 0.2-unit surface tolerance. | Report root ownership separately. Keep mirror and root positions in model space. Validate the socket in motion as well as at rest. |
| Button's independent pieces | At each pose/step wing roots ≤0.06 model units from body. Per wing ≤25 sampled points deeper than 0.03. On held samples holder gap ≤0.03, ≤25 points penetrating beyond 0.03. | Check both sides and target-held transitions at the designated held step. Include six wrap stages, letter at beak and stone between wings. A missing wing/prop check yields incomplete. |
| Runtime compatibility | Load in the vendored Three.js/GLTFLoader r149 and actual resident material. Compare CPU Workshop and runtime positions/landmarks in a common frame, names/extras, stage weights, attachments and outline at rest, stage boundaries, half-stages and full gestures. | Proposed exact-export parity tolerance for sampled positions: 1e-5 normalized body heights for unchanged geometry/transform semantics. Record maximum error, failing vertex and scale. For intentional geometry edits measure against the declared regional change budget instead. |
| Visual, interaction and mobile | Record matched camera, viewport, asset screen height, DPR, light, pose and material. Review front/side/back, normal phone camera, enlarged diagnostic view and short motion clips. Check Angler's fishing and cardigan, Birdsong's glasses/hats/buns and inward gestures, Button's folded/flight silhouette and grip. | Persistent visible tear, detached part, clipping through eyes or broken essential contact blocks visual acceptance. Minor surface artifacts need an explicit owner disposition where required. A gray thumbnail or emulated viewport does not establish physical-device acceptance. |
| Owner review and release | Human reviews exact bytes, parts, playtest and any accepted visual limitations. Client `workshop.py check` compares release assets with registry and approvals. | CharacterForge reports evidence and returns the decision to the client. Keep the current live hashes recoverable until client playtest and release checks pass. |

Metric definitions come from the pinned implementation. It compares reverse-directed index edges to avoid counting both sides on normally wound triangles. Duplicated seams, reversed winding, zero-area triangles and new topology can change raw counts. Add counts per 1,000 eligible edges/faces, max and percentile stretch, spatial clusters and bidirectional sampled surface distance for diagnosis across retopology. Retain the client thresholds for eligibility and compare the actual image and contact trajectory. Radial point-depth checks on Button are sampled proxies and can miss concavities. [Deformation kernel](https://github.com/sonomaserena/astral-bloom/blob/c49456d44232a47af3c5405168947296b741fe3d/workshop/geometry.py) · [parts and transitions](https://github.com/sonomaserena/astral-bloom/blob/c49456d44232a47af3c5405168947296b741fe3d/workshop/articulation.py) · [readiness and visual review](https://github.com/sonomaserena/astral-bloom/blob/c49456d44232a47af3c5405168947296b741fe3d/workshop/PRODUCTION-READINESS.md)

## Reproducing the baseline

Use a read-only checkout at the revision in the case index. For the two human candidates, run from the review-branch checkout. No paid command or live account is required. The final JSON line of each character check includes `ok`, per-pose and per-transition rows. Inspect it even if the shell exits normally. Run the Button checks from the specified main snapshot.

```sh
python workshop/fixes/humanoid_check.py workshop/staging/resident-birdsong-p/model.glb --character birdsong
python workshop/fixes/humanoid_check.py workshop/staging/resident-angler-p2/model.glb --character angler
```

```sh
(cd workshop/tests && python -m unittest test_articulation.SkeletonTests test_articulation.BirdTests test_articulation.ProceduralWingTests)
```

For the real Button pose comparison, run from the client root with the committed body/wing files present.

```python
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, "workshop")
import articulation

staged = Path("workshop/staging/resident-button")
manifest = json.loads((staged / "manifest.json").read_text())
spec = json.loads((staged / "spec.json").read_text())
for file, expected in [
    ("model.glb", manifest["file"]["sha256"]),
    ("wings.glb", manifest["procedural"]["wings"]["sha256"]),
]:
    assert hashlib.sha256((staged / file).read_bytes()).hexdigest() == expected
checks, detail = articulation.validate(str(staged / "model.glb"), spec, str(staged))
assert all(check["pass"] for check in checks)
assert detail == manifest["motions"]
```

## Comparing future methods

Freeze the input/hash, target pose/contact, allowed topology changes, hardware and time/credit ceiling before an A/B run. Use the current Workshop as baseline. Keep an unseen gesture or body as a holdout when tuning. Log all attempts including failed configurations, peak RAM/VRAM where available, wall time, manual minutes, AI calls and paid credits. For runtime changes compare cold load, warmed median/p95 frame times, draw calls and memory on the same scene/device. Report sample count, device, OS/browser and exact viewport; mark unavailable measurements explicitly. Establish performance and endpoint targets from accepted device/prop baselines before a claim of improvement. Use an already accepted physical baseline for Angler grip tolerances, since the existing 8–12 cm residual is a measurement of the problem, not an acceptable threshold.

Reject stage-set omissions, changed thresholds, shorter flight range, proxy removal, stale logs, identity drift or an improved mean that hides a newly broken essential gesture. Negative controls for the first implementation should include a stale hash, a missing wings file, a shifted pebble, and the Birdsong manifest read without the motion log. A failure fixture passes its regression test when the engineering system correctly refuses the asset.
