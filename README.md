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
