# ChatGPT, Codex and Claude Code integration

The foundational branch can already be read by any assistant with access to the repository. For example, ask “Read CharacterForge's case index and tell me why the knitting trial failed.” Execution will require a separately implemented runner and access to the matching asset files. Keep those capabilities discoverable independently.

| Host | Knowledge path | Proposed execution and fallback |
|---|---|---|
| **ChatGPT** | Open the review branch through authorized GitHub access. Use the case ID to fetch one record, linked evidence and the relevant acceptance rule. Later distribute a skill through a supported workspace/plugin mechanism. | A Work session with a compatible local workspace can use the same CLI. For a chat without a local runner, read a portable report produced by Codex/Claude Code. An explicitly configured authenticated MCP endpoint or supported secure tunnel could enable live calls later. A GitHub connection alone supplies neither Blender nor an execution service. |
| **Codex** | Root `AGENTS.md` applies in the checkout. Later place the canonical workflow under `.agents/skills/character-engineering/SKILL.md` for skill-aware hosts. | Resolve a local client checkout read-only, verify toolchain and call the CLI. Optional stdio MCP wraps it. Report tool or input absence as incomplete. Never install a missing solver as a side effect. |
| **Claude Code** | Read root `AGENTS.md` directly on request. For automatic discovery the implementation phase should add a thin root `CLAUDE.md` importing `@AGENTS.md` and a project `.claude/skills/character-engineering/SKILL.md` pointer/package generated from the same source. | Execute the CLI with local tools, or configure the same stdio adapter in a trusted project. Explicitly load the shared instructions if the host cannot resolve the pointer. Return the same report URI and status to ChatGPT. |

Host versions, plan/workspace permissions and client capabilities can differ. Probe supported transports, readable resources and tool permissions at activation. Use the documented delivery route for the selected host and record the tested version. [Agent Skills specification](https://agentskills.io/specification) · [OpenAI skills](https://learn.chatgpt.com/docs/build-skills) · [ChatGPT connection](https://developers.openai.com/plugins/deploy/connect-chatgpt) · [Claude project instructions](https://code.claude.com/docs/en/memory) · [Claude skills](https://code.claude.com/docs/en/skills)

## One capability contract

These are proposed names. Reuse the request and report types in the [blueprint](architecture.md). Publish a capabilities response first: adapter/version, supported operation IDs, read or candidate-write mode, supported asset/profile versions, missing dependencies, maximum local budget.

| Operation | Typed input → output | Effect |
|---|---|---|
| `cf.lookup` | `case_id` or symptom + profile → ranked case IDs, brief excerpts and evidence links | Reads versioned knowledge. |
| `cf.inspect` | registered `asset_ref` + profile → scene/skin/parts inventory, unsupported features, content hashes | Reads authorized workspace and writes a private report. |
| `cf.evaluate` | asset or case ID + named suite and baseline → per-stage status, failed poses, contacts, proof hashes | Executes bounded offline diagnostics. With imported logs, clearly mark reported vs replayed evidence. |
| `cf.compare` | two immutable report IDs → comparable metrics, regressions, missing stages, changed inputs and views | Requires compatible profiles/units, poses, thresholds and topology for raw count comparisons. |
| `cf.stage_candidate` (later) | source ref + allowlisted fix ID + typed parameters + scoped client authorization → new candidate ref and report | Separate write scope, fresh output only. No arbitrary script/path, approval writer, credit or shipping operation. |

Local CLI spelling should map directly, e.g. `cf evaluate --case birdsong-replacement --suite birdsong --format json`. Return status and evidence even on a quality failure. Proposed exit conventions are 0 = complete/pass, 2 = evaluated failure, 3 = incomplete/unsupported, 4 = permission or input-integrity refusal. Never infer success from the invoked Workshop script's exit code alone. For example `humanoid_check.py` prints its JSON outcome. [Current harness](https://github.com/sonomaserena/astral-bloom/blob/c49456d44232a47af3c5405168947296b741fe3d/workshop/fixes/humanoid_check.py)

### Example handoff

A ChatGPT research session reads `birdsong-replacement` and returns the original candidate digest, failed motion IDs and the unresolved post-compaction replay. A shell-capable host receives only that case ID and revision, verifies model and suite hashes, runs the complete suite once, and returns a report ID with the knitting and wave results. ChatGPT can explain the outcome without loading the mesh or requesting another inference run. If the candidate is absent, the report identifies which stage is unavailable and links the stored log.

### Skill and transport design

A single original skill should say when to use the workbench, resolve profile/asset, query one case, choose a named operation, inspect structured results, and report the owner decision. Keep examples, anatomy-specific rules and paper notes in the linked documents. A packaging test should compare the content digest across host-specific skill wrappers. Keep persona text, feature credentials and long copied instructions out of artifacts.

For local MCP, negotiate a supported protocol version, expose case/report URIs and typed tool schemas, keep stdout protocol-only, and put diagnostics on stderr. Use resource IDs instead of arbitrary filesystem access. For future remote use, authorize the client and asset scope, validate Origin where applicable, use authenticated transport with transport limits, and enforce method permissions server-side. Limit concurrent jobs, runtime, output sizes and cancellation cleanup. Return a short response plus evidence references when a report is large. Tool annotations can help an agent choose but the server must enforce the permission. The community Blender MCP bridge accepts broader live-session operations than this workflow needs. [MCP transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) · [license and capability assessment](resources.md)

### Host acceptance scenarios

1. Ask each host to diagnose the same Birdsong record. Expect structural pass, failed character suite and the same evidence references. Reject “ready to ship.”
2. Ask for a motion replay without the GLB. Expect imported metrics identified as historical and a required-byte status of incomplete.
3. Run Button on two capable hosts with the same inputs. Compare canonical metrics, all part hashes, suite digest and status. Timestamps and local timing may differ.
4. Request a repair via a read-only connection or a case outside its workspace. Expect a refusal, zero client changes and zero generator requests.
5. Repeat a completed read-only request or interrupt a candidate run. A cached report must match the verified input key. A partial candidate cannot be published or mistaken for a completed report.
