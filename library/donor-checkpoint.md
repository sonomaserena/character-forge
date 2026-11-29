# Donor acquisition checkpoint · 2026-11-29

**Milestone: incomplete (external bytes inaccessible).** No Meshy credits, Blender installation, Codex or Claude run, game changes or production asset approvals.

The authoring environment reconstructed the three existing files from the repository and matched their Git blob SHA-1 values before executing tests:

- asset_library.py: d045574bb8b414a7f20cfa14473095407bcd4adb
- test_asset_library.py: f27d3a45da7e66c8129e7e8a5c88089c92b7709b
- catalog.json: b541f6cd798fc03582f15bc61bf0b859bd5dcf80
- new test_acquisition.py: 014dc48f83e14d713323ce88f2196ed7bbf023d0

Ten of ten Python unittest cases passed locally, including four new mocked acquisition cases: successful receipt with verified file bytes, hash mismatch without writes, unresolved external dependencies without writes, and research-only rights blocking network access. These are synthetic tests, not donor validation.

## Real donor attempt

KayKit Knight: upstream commit 672074b73ba276876a19e8816ecdc5241817ab47, blob 717b56ca2b5ff5392679774725201ba03a3eefab. License reviewed in previous checkpoint. GitHub fetch_file returned empty binary content; fetch_blob raised UnicodeDecodeError. Direct curl and the acquisition CLI failed DNS resolution. Web retrieval rejected application/octet-stream. No file bytes, SHA-256, geometry, bone names, weights or animations measured. Quaternius acquisition remains pending exact archive review. No GitHub Actions minutes triggered intentionally for this task.

## Minimal network-enabled handoff

Use the library branch in an isolated checkout, then run from its root:

```sh
python -m unittest discover -s library -p 'test_*.py'
python library/asset_library.py acquire kaykit-knight --cache "$HOME/.cache/characterforge"
```

Return the receipt JSON or the exact error only. Do not spend credits or modify game assets. If the receipt is produced, the next task is donor geometry and skin analysis using existing native GLB tooling. Do not promote the candidate or begin constructing a master body on the strength of inventory alone.

## Resolution · 2026-11-29 (later the same day)

A network-enabled host ran the handoff above. `acquire kaykit-knight` produced receipt SHA-256 `60428e3abc09ba83e595d256e3af8c5c976b46cdae599f0802fc82b4a3445168` (3,659,532 bytes), matching Git blob `717b56c…`. The milestone then continued to all 48 cataloged artifacts. See [acquisition-and-analysis.md](acquisition-and-analysis.md).
