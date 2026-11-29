# Character Asset Library

Owner-approved direction, 2026-11-29. The library extends the engineering tools on d305acc. It does not replace their contracts or alter Astral Bloom. No Blender installation, Meshy credits, GPU or new dependency is assumed or used. Any assistant with Python 3.10+ can run every command here. Network access is needed only for acquisition.

**Status, 2026-11-29 (second milestone).** All 48 cataloged artifacts were acquired, verified and measured. The results, the donor experiment and the recommended construction route for Mrs. Birdsong are in [acquisition-and-analysis.md](acquisition-and-analysis.md). The [first checkpoint](donor-checkpoint.md) records the earlier blocked attempt.

## What exists

| File | Purpose |
|---|---|
| [catalog.json](catalog.json) | Schema 2. Nine sources, three pinned archives and 48 artifacts covering 137 files. Every file has a Git blob SHA-1 or a SHA-256. Rights, license evidence and exclusions sit next to each source. |
| [components.json](components.json) | Generated measurements for each acquired artifact: skeleton, roles, bind/rest agreement, skinned bounds, proportions, welded topology, weights summary, materials and clips. It also groups artifacts into skeleton families. It holds no local paths and no binaries. |
| [role-maps.json](role-maps.json) | Role map from each skeleton family to the Workshop's 24-bone humanoid runtime, with caveats. |
| [evidence/](evidence/) | Portable experiment records (hashes, plans and results). |
| [asset_library.py](asset_library.py) | Catalog, acquisition, receipts, analysis and comparison commands. |
| [gltf_inspect.py](gltf_inspect.py) | Deep read-only glTF/GLB inspector. Reuses `characterforge.advanced` topology helpers. |
| [meshopt.py](meshopt.py) | Pure-Python `EXT_meshopt_compression` decoder for the compressed Mesh2Motion clips. |
| [assemble.py](assemble.py) | Normalizes any readable glTF into the plain GLB CharacterForge's tools accept, and assembles modular parts into one skinned mesh. |
| [garment_eval.py](garment_eval.py) | Garment weighting evaluation under explicit poses or sampled clip frames. |

## Commands

Run from the repository root. Keep the cache outside every client and repository tree.

```sh
python library/asset_library.py list
python library/asset_library.py search sleeve
python library/asset_library.py acquire kaykit-knight --cache "$CF_CACHE"
python library/asset_library.py acquire-all --cache "$CF_CACHE" --archives "$CF_ARCHIVES"
python library/asset_library.py analyze --cache "$CF_CACHE"          # rewrites library/components.json
python library/asset_library.py compare quaternius-superhero-female-fullbody m2m-human-base --cache "$CF_CACHE"
python library/asset_library.py inspect kaykit-knight Knight.glb --deep
python library/assemble.py out.glb BODY.gltf::Superhero_Female GARMENT.gltf
python library/garment_eval.py donor-faces out.glb --output plan.json
python library/garment_eval.py compare reference.glb candidate.glb --clip-frames 8
python -m unittest discover -s library -p 'test_*.py'
```

`acquire` fetches Git-pinned and URL-pinned files itself. It verifies every file before writing anything, and it refuses on a hash or size mismatch, an unsafe file name, non-CC0 or research rights, or an external URI that no pinned file covers. Archive artifacts are extracted only from a local copy of the pinned archive, by exact member name. The cache is content-addressed (`objects/<sha256>`), with each artifact folder hard-linked to it. Shared texture sheets are stored once: 451 MB of artifact files occupy 141 MB.

### Obtaining the pinned archives

Quaternius serves its free tiers through itch.io's name-your-own-price flow. The catalog pins the SHA-256 observed on 2026-11-29, and `acquire-all` refuses any other bytes. To fetch one, open the pack's itch.io page, choose **Download Now** and then **No thanks, just take me to the downloads**, and download the `[Standard]` zip. A scripted equivalent is to POST the page's `csrf_token` to `https://quaternius.itch.io/<slug>/file/<upload_id>?source=view_game&as_props=1&after_download_lightbox=true`, which returns a short-lived signed URL. The upload IDs are in each archive's `retrieval` field. If Quaternius re-uploads a pack, the hash will change. The library will then refuse it, and the new archive needs a fresh license review and pin.

## Contracts

- **Never approved by acquisition.** Every artifact has `rights: evaluation_only` and `production_approved: false`. A license, a measurement or a passing experiment is one input to the owner's decision, never the decision itself.
- **Committed copies (2026-11-29, owner direction).** All 137 CC0 files are committed under [assets/](assets/README.md) with a verified manifest, receipts and license texts. The private cache remains the working store for acquisition.
- **Four separate states:** source bytes (the private cache), receipts (the private cache), normalized candidates (the private scratch area, produced by `assemble.py` and the `characterforge` tools), and client-approved assets (the client repository only, through its own gates). Nothing here writes to the third or fourth state of a client.
- **Excluded on purpose:** Mesh2Motion's Sophia (CC-SA 4.0), Jay, Sintel and Bunny (CC-BY), the third-party PSX variations, the `CC-SA` folder of the source-art repository, and the research references RaBit and StdGEN. None of them is acquired.
- **Measurements are bound to bytes.** Each component record carries its SHA-256. Role maps are name-pattern heuristics and must be reviewed. Basis quaternions for retargeting between families are not derived automatically.

## Exit status

**Done:** acquisition, provenance and license review of every cataloged artifact; deep inspection; skeleton families; role maps; one donor garment experiment with real clips. Real pinned-client replay and the 11 client-isolation tests also ran for the first time (see the report).

**Open:** an original Celestial Folkcraft master body, garment authoring for Mrs. Birdsong, a client replay path for multi-primitive assemblies, cross-component seeding in `transfer-weights`, UV/material tests on a UV-capable sample, visual and device review.
