# Approved visual references

Reference imagery lives here as documentation only. Nothing in this folder is a runtime texture, and no reference pixels are copied into any mesh.

## CF-01-P · Humanoid master body production turnaround

| Field | Value |
|---|---|
| File | [CF-01-P-Humanoid-Master-Body-Production-Turnaround.jpeg](CF-01-P-Humanoid-Master-Body-Production-Turnaround.jpeg) |
| Approval | Owner-approved in ChatGPT, 29 November 2026, for the reusable master-body visual target and isolated feasibility construction only. It does not approve a Birdsong production model or release. |
| Pixels | 1536 × 768, JPEG |
| Bytes | 169,503 |
| SHA-256 | `6c68b5ee7b7d7c189590bf8351743d65ed44cc2268fbadc0dd661777cc0ea8ab` |
| Git blob SHA-1 | `8d3558bef4f11f8bb5f5d60b2202f78ce29f36f2` |
| Registered | 29 November 2026 by Claude Code. The owner supplied the attachment in the session, and all four fingerprints matched the record in [master-body-and-garment-spec.md](../master-body-and-garment-spec.md) before the file was committed. |

The sheet shows three equally scaled views: front, a profile facing image-left (the character's left side, +X, toward the camera), and rear. It governs blockout silhouette. The specification governs numbers. Facial features are illustrative. The owner's assessment puts it at about 2.88 heads tall, with the profile mitten about 5 px lower than in the front and rear views. The template enlarges the head to 2.76 heads at fixed height and places the mittens symmetrically.

[reference-measurements.json](../master-body/reference-measurements.json) holds the reproducible silhouette rows the generator's torso table was read from (`library/master_body_eval.py reference_measurements`). These are approximate 2D measurements, not 3D landmarks.

To verify the file:

```sh
sha256sum library/references/CF-01-P-Humanoid-Master-Body-Production-Turnaround.jpeg
git hash-object library/references/CF-01-P-Humanoid-Master-Body-Production-Turnaround.jpeg
```
