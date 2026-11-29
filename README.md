# CharacterForge

CharacterForge helps a technical artist answer three questions about a game character. Where does its movement break? Which change addresses that particular defect? What evidence would justify using the new asset in a game?

## Foundation for owner review · 29 November 2026

Start with the [architectural blueprint](docs/foundation/architecture.md). The first proposed build is a local, read-only report that combines asset inspection with the full motion suite. Mrs. Birdsong supplies a particularly good test. Her replacement meets the file budget and its manifest says `validated`, yet her knitting pose still stretches 35 edges beyond twice their rest length.

| Owner review | Document |
|---|---|
| What the Workshop already proves, where it fails, and which methods transfer | [Technical research and knowledge synthesis](docs/foundation/research.md) |
| How one engineering core serves several clients | [Architectural blueprint](docs/foundation/architecture.md) |
| Which exact upstream artifacts were studied and what reuse would require | [External resource and licensing registry](docs/foundation/resources.md) |
| What to build first, dependencies and exit criteria | [Phased implementation roadmap](docs/foundation/roadmap.md) |
| What passes, what blocks and how to reproduce the comparisons | [Benchmarking and acceptance standards](docs/foundation/acceptance.md) |
| How each assistant accesses knowledge and eventually runs tools | [ChatGPT, Codex and Claude Code integration](docs/foundation/integration.md) |
| Working agreement for agents in this repository | [Shared AGENTS.md](AGENTS.md) |

The [case index](docs/foundation/cases.json) is the first machine-readable engineering record. It points to original evidence in the client repository. The branch supplies documentation and fixtures for review. Commands prefixed `cf` in the design describe a future interface. Approval of this foundation would make the first read-only milestone ready to implement.
