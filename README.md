# CharacterForge

CharacterForge helps a technical artist answer three questions about a game character. Where does its movement break? Which change addresses that particular defect? What evidence would justify using the new asset in a game?

## Read-only inspection and deformation replay

Run from this checkout with Python 3.10+ and Git. Select the client revision from the [case index](docs/foundation/cases.json). The CLI verifies the checkout and snapshots the registered Workshop functions and inputs before evaluating them.

```sh
./cf inspect --case button-modular --client "$BUTTON_CHECKOUT"
./cf evaluate --case birdsong-replacement --client "$HUMANOID_CHECKOUT" --cache "$REPORT_DIR"
./cf evaluate --case angler-replacement --client "$HUMANOID_CHECKOUT"
```

Each command emits report v1 as JSON. The optional private cache stores complete reports under their input key. The report ID is the SHA-256 of the sorted, compact JSON object with the report_id field omitted. See the [benchmark results](benchmarks/README.md) and the [shared Agent Skill](.agents/skills/character-engineering/SKILL.md).

## Candidate repair and authoring tools

The [engineering tools guide](docs/engineering-tools.md) documents two native GLB operations (degenerate-face cleanup and region-constrained weight diffusion) with five synthetic regression tests, plus an optional Blender background adapter for template binding, unrigged cleanup and garment weight transfer. Blender execution is not yet verified. Candidate outputs are unvalidated; no live asset changes are authorized by these tools.

## Advanced engineering operations

The [advanced tools guide](docs/advanced-tools.md) documents native topology analysis, explicit face patches, constrained weight transfer/inpainting, template binding, sparse corrective targets, two-bone IK, rotation-track retargeting, and candidate replay/defect localization. Twenty local synthetic tests passed. Real pinned-client replay and Blender runtime verification are pending. Candidate outputs require full client validation.

## Character Asset Library

The [asset library](library/README.md) pins 48 CC0 artifacts from KayKit, Quaternius, Mesh2Motion and Poly Haven (bodies, modular garments, hair, skeletons, clips and knit materials) by exact hash, with license evidence for each. It measures their skeletons, weights, topology and proportions, and records a donor garment experiment run with the existing transfer and retarget tools. Results and the recommended construction route for Mrs. Birdsong are in [library/acquisition-and-analysis.md](library/acquisition-and-analysis.md). Binaries stay in a private cache, and nothing in the library is production-approved.

## CF-08 Mrs. Birdsong reconstruction

The [CF-08 candidate](library/birdsong/README.md) dresses the retained C3 body and CF-06B face as Mrs. Birdsong with separate, refittable hair, glasses, face accents, sweater, trousers and boots. It passes the unchanged pinned Birdsong suite, has 14,659 triangles and awaits owner visual review. Nothing is integrated or approved.

## CF-04 master body feasibility

The [master-body milestone](library/master-body/README.md) builds an original, parametric Celestial Folkcraft humanoid from the owner-approved [CF-01-P turnaround](library/references/README.md), with the head adjusted to 2.76 heads. It is bound to the client's exact 24-bone rig, and a ten-slot clothed prototype sits on the same skeleton. Both pass the pinned Birdsong suite (24 motions, 7 transitions; the baseline replacement fails 11 motions). The milestone adds `attach-shells` ([guide](docs/advanced-tools.md#explicit-cross-shell-attachment-opt-in)), an opt-in, hash-bound weighting for detached cuffs and trims. Everything is an isolated candidate. Nothing is approved for production.

## Specialized agent skills

Six canonical workflows are available for explicit use through repository access or supported skill discovery. Read [shared operating rules and capability ledger](docs/skill-runtime.md).

| Skill | Use |
|---|---|
| [Character engineering](.agents/skills/character-engineering/SKILL.md) | Coordinate a complete engineering assignment |
| [Mesh topology](.agents/skills/mesh-topology/SKILL.md) | Diagnose connectivity, repair and retopology |
| [Rigging and skinning](.agents/skills/rigging-and-skinning/SKILL.md) | Fit skeletons and correct weights |
| [Garment deformation](.agents/skills/garment-deformation/SKILL.md) | Diagnose clothing and choose transfer methods |
| [Animation engineering](.agents/skills/animation-engineering/SKILL.md) | Correctives, contacts, retargeting and motion |
| [Character validation](.agents/skills/character-validation/SKILL.md) | Full motion suite, parts, export and runtime review |

Example: "Use CharacterForge's garment-deformation skill to diagnose this sleeve; do not change the live asset." An assistant with no runner must use stored evidence or describe the missing capability. No new host installation, backend or automatic activation is implied. [Frozen skill evaluation scenarios](tests/skills/scenarios.json).

## Approved foundation · 29 November 2026

Start with the [architectural blueprint](docs/foundation/architecture.md). Mrs. Birdsong supplies a particularly good test. Her replacement meets the file budget and its manifest says `validated`, yet her knitting pose still stretches 35 edges beyond twice their rest length.

| Topic | Document |
|---|---|
| What the Workshop already proves, where it fails, and which methods transfer | [Technical research and knowledge synthesis](docs/foundation/research.md) |
| How one engineering core serves several clients | [Architectural blueprint](docs/foundation/architecture.md) |
| Which exact upstream artifacts were studied and what reuse would require | [External resource and licensing registry](docs/foundation/resources.md) |
| What to build first, dependencies and exit criteria | [Phased implementation roadmap](docs/foundation/roadmap.md) |
| What passes, what blocks and how to reproduce the comparisons | [Benchmarking and acceptance standards](docs/foundation/acceptance.md) |
| How each assistant accesses knowledge and eventually runs tools | [ChatGPT, Codex and Claude Code integration](docs/foundation/integration.md) |
| Working agreement for agents in this repository | [Shared AGENTS.md](AGENTS.md) |

The [case index](docs/foundation/cases.json) is the first machine-readable engineering record. It points to original evidence in the client repository.

## CharacterForge Studio

[Launch the private CF-07A browser previewer](studio/README.md) to inspect the CF-06B master body, play its face clips and compare static Workshop poses.
