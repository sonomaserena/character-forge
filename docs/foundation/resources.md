# External resource and licensing registry

**Assessment date · 29 November 2026.** These are research decisions for a commercially intended game. Every entry's current allowed use in CharacterForge is **reference only**. “Preferred” identifies what to evaluate first. The linked commits identify the code reviewed, not approved installation versions. No dependency, checkpoint, data or upstream source is included in this branch.

## Reuse decisions

| First use | Candidates | Evidence required before activation |
|---|---|---|
| Offline conformance | glTF Validator | Exact release and notices, supported extensions, known-valid and malformed controls, structured output on the client GLB |
| Local authoring and diagnosis | Blender/Rigify, Trimesh | Confirm an existing approved installation or review proposed dependency, record the specific operation and export/identity preservation |
| Separate garment transfer | Author's robust transfer code or Blender add-on, libigl | Donor and target rights, correspondence, seeded component map, top-four error, full motion comparison |
| New topology and retargeting | QuadriFlow, Instant Meshes, Mesh2Motion | Build/solver and per-asset terms, functional gain against the current workflow, manual time |
| Packaging | glTF Transform, meshoptimizer | Original loader, attribute and morph equivalence, decoder/notice cost, device measurement |
| Host access | Agent Skills, MCP, optional Python SDK | A host parity fixture, scoped permissions, identical outcomes and evidence |
| Research alternatives | UniRig, Make-It-Animatable, Blender MCP | Named gap that warrants their compute or privilege, exact components, owner scope |

Each entry considers the method's evidence quality, client fit, compute, rights and a practical next decision. Sparse-solve memory, GPU throughput, browser performance and artist time have not been measured for these upstream candidates here. Follow Software Foundry's identity, rights, security, relevance, project fit, freshness and authority gates before integration. Refresh stale assessments (Foundry uses 90 days) and recheck any changed artifact, distribution route, entitlement or dependency. A private authoring binary, a redistributed add-on, a model checkpoint, a commissioned character and an in-game decoder can all have different obligations. Record notices, source obligations, relevant patents/attribution, restricted components and commercial/service rights for the actual route. Unresolved scope defers that route. [Foundry licensing standard](https://github.com/sonomaserena/software-foundry/blob/8102727c0f4fc5bf4c50e037527a28a3d1952d9a/docs/licensing-and-security.md)

### Blender

Established authoring environment, background scripting, shape keys, armatures and glTF exporter. Local CPU/RAM for mesh operations, GPU optional for rendering. Use only when a DCC operation or visual inspection earns its cost.

**Commercial scope.** GPL application. Blender permits commercial artwork use. Distribution of the program, add-ons and embedded third-party assets has separate obligations. Choose a supported binary/version, test importer/exporter and record build.

**Disposition.** Preferred optional desktop authoring backend. [Upstream snapshot](https://github.com/blender/blender/tree/bad613fc4c0956156bbbf44d406b576859bc228c) · [COPYING](https://github.com/blender/blender/blob/bad613fc4c0956156bbbf44d406b576859bc228c/COPYING)

### Rigify

Fit a metarig, generate controls, animate or bake onto a mapped deform rig. CPU authoring in Blender. Humanoids fit the template more readily than Button. Generated control hierarchies need explicit export filtering and retargeting.

**Commercial scope.** Inspected module declares GPL-2.0-or-later. Check extra rig sets, generated scripts and redistributed add-on code separately. Export only needed deform data for the game.

**Disposition.** Compare with the existing normalized humanoid rig. [Upstream snapshot](https://github.com/blender/blender/tree/bad613fc4c0956156bbbf44d406b576859bc228c) · [scripts/addons_core/rigify/__init__.py](https://github.com/blender/blender/blob/bad613fc4c0956156bbbf44d406b576859bc228c/scripts/addons_core/rigify/__init__.py)

### Robust Skin Weights Transfer

Author implementation and worked example. Closest source triangle supplies barycentric normals/weights. Distance and normal rejection make a known subset. Sparse Laplacian/mass-matrix interpolation fills target gaps. CPU linear algebra, libigl bindings and scientific Python. Viewer is incidental to the method.

**Commercial scope.** MIT sample code. Preserve notice for reuse. Audit libigl build, Python stack and sample data independently. A paid or third-party plug-in has its own terms.

**Disposition.** First transfer experiment on a separate garment with an aligned donor. [Upstream snapshot](https://github.com/rin-23/RobustSkinWeightsTransferCode/tree/a60263c17f38625b98a62bea09c91f61f7b865f0) · [LICENSE](https://github.com/rin-23/RobustSkinWeightsTransferCode/blob/a60263c17f38625b98a62bea09c91f61f7b865f0/LICENSE) · [src/utils.py](https://github.com/rin-23/RobustSkinWeightsTransferCode/blob/a60263c17f38625b98a62bea09c91f61f7b865f0/src/utils.py)

### Robust Weight Transfer for Blender

Artist-operated implementation of the inpainting workflow. Blender-compatible native dependencies introduce packaging friction. Compare outputs against the reference on the same donor/masks.

**Commercial scope.** Project includes GPLv3 text and a GPL-2.0-or-later source header. Check exact release, bundled wheels and file-level notices. Internal DCC evaluation is the intended route.

**Disposition.** Alternative when an artist needs interactive control. [Upstream snapshot](https://github.com/sentfromspacevr/robust-weight-transfer/tree/74b7d8dd8122194fb1530440edf2ce1aa4d7370c) · [LICENSE](https://github.com/sentfromspacevr/robust-weight-transfer/blob/74b7d8dd8122194fb1530440edf2ce1aa4d7370c/LICENSE) · [__init__.py](https://github.com/sentfromspacevr/robust-weight-transfer/blob/74b7d8dd8122194fb1530440edf2ce1aa4d7370c/__init__.py)

### UniRig

Research implementation for diverse skeleton topologies and skin weights. Python 3.11/PyTorch, compiled CUDA components. README specifies ≥8 GB VRAM for generation. Its separate training figures do not size inference. End-to-end memory/time here unknown.

**Commercial scope.** Code MIT. The HF model tree is labeled MIT and contains skeleton and skin files. Its model card and release notes differ in coverage. Distinguish Articulation-XL2.0 checkpoints from the Rig-XL/VRoid research results. Verify individual weights, base models, training/example assets and terms.

**Disposition.** Deferred GPU trial on unseen anatomy. [Upstream snapshot](https://github.com/VAST-AI-Research/UniRig/tree/6793c6640ff01c8fb389f3993434124bb43d2933) · [LICENSE](https://github.com/VAST-AI-Research/UniRig/blob/6793c6640ff01c8fb389f3993434124bb43d2933/LICENSE)

### Make-It-Animatable

CVPR humanoid method with weight, joint and pose-to-rest prediction. Pinned main uses Python, pretrained components and an FBX conversion path. Training settings cite A100 80 GB. The paper timing does not include our import, conversion, review or validation.

**Commercial scope.** MIT code, HF v1 weights page labeled Apache-2.0. Mixamo files, example data, 3DBiCar and FBX2glTF are separate. V2 introduces a Hunyuan3D backbone and a separate branch/model review. No commercial dataset or v2 clearance inferred.

**Disposition.** Deferred humanoid initial-fit comparison, exclude avian benchmark. [Upstream snapshot](https://github.com/jasongzy/Make-It-Animatable/tree/edbe5b8ddda1cc4b45e54b8ccf383a264591de29) · [LICENSE](https://github.com/jasongzy/Make-It-Animatable/blob/edbe5b8ddda1cc4b45e54b8ccf383a264591de29/LICENSE)

### libigl

Mature geometry kernels for cotangent Laplacians, mass matrices, proximity and constrained solves. C++/Eigen CPU, Python bindings optional. Memory depends on matrix sparsity and factorization. Strong fit behind an adapter with an exact module list.

**Commercial scope.** Core primarily MPL-2.0 with file-level obligations. CMake distinguishes copyleft and restricted dependency groups, including CGAL/CoMISo/TetGen configurations. Inspect actual targets, bindings and transitive licenses.

**Disposition.** Prefer existing solver bindings if justified by a garment trial. [Upstream snapshot](https://github.com/libigl/libigl/tree/f6ba2fab979df8904e86810c2a490b31fb6c37c6) · [LICENSE.MPL2](https://github.com/libigl/libigl/blob/f6ba2fab979df8904e86810c2a490b31fb6c37c6/LICENSE.MPL2) · [LICENSE.GPL](https://github.com/libigl/libigl/blob/f6ba2fab979df8904e86810c2a490b31fb6c37c6/LICENSE.GPL) · [CMakeLists.txt](https://github.com/libigl/libigl/blob/f6ba2fab979df8904e86810c2a490b31fb6c37c6/CMakeLists.txt)

### Trimesh

Well-documented CPU Python/NumPy geometry queries for components, sections, incidence and winding. Optional query backends affect feature availability and performance. Disable automatic processing for index-sensitive diagnosis.

**Commercial scope.** MIT code, optional extras and native dependencies reviewed separately. Keep the analyzed mesh as a sidecar. Generic round-trip can change scene, skin or morph semantics.

**Disposition.** Second-line diagnostic or targeted repair when the Workshop lacks a query. [Upstream snapshot](https://github.com/mikedh/trimesh/tree/28802bd988de46663ed599de475f72f3315f5d7c) · [LICENSE.md](https://github.com/mikedh/trimesh/blob/28802bd988de46663ed599de475f72f3315f5d7c/LICENSE.md)

### QuadriFlow

Research quadrangulator combining orientation/position fields and global constraints. CPU native build, optional threading/solvers. Blender offers an accessible authoring path. Quads can cross intended moving boundaries.

**Commercial scope.** README calls it MIT. The actual file has three BSD-style conditions plus a grant concerning voluntarily supplied enhancements. Exact terms govern evaluation. Review third-party modules and any optional proprietary Gurobi build.

**Disposition.** Trial for new unrigged topology. Resolve license discrepancy before embedding or redistributing. [Upstream snapshot](https://github.com/hjwdzh/QuadriFlow/tree/810b7a0967c35b0dc85b4464e3835e26a756c967) · [LICENSE.txt](https://github.com/hjwdzh/QuadriFlow/blob/810b7a0967c35b0dc85b4464e3835e26a756c967/LICENSE.txt) · [README.md](https://github.com/hjwdzh/QuadriFlow/blob/810b7a0967c35b0dc85b4464e3835e26a756c967/README.md)

### Instant Meshes

Interactive field-aligned remeshing with artist-guided orientation and position fields. CPU field solve, desktop graphics for interactive guidance. Target density and guides affect elbow flow, shrinkage and poles.

**Commercial scope.** Three BSD-style conditions plus an enhancement grant in the pinned text. Verify submodules, binaries and example scans separately.

**Disposition.** Compare only where field guidance saves artist work. [Upstream snapshot](https://github.com/wjakob/instant-meshes/tree/7b3160864a2e1025af498c84cfed91cbfb613698) · [LICENSE.txt](https://github.com/wjakob/instant-meshes/blob/7b3160864a2e1025af498c84cfed91cbfb613698/LICENSE.txt)

### Mesh2Motion

Interactive web rig positioning, body templates and animation export. Browser rendering plus human landmark placement. Good low-compute comparator. Reimport the exported GLB and measure names, bind pose and contacts.

**Commercial scope.** Application code MIT. Project states CC0 for its 3D models, blend files, rigs and animations. Check the exact clip/asset and provenance, dependencies and any third-party uploads. Browser use does not authorize uploading client meshes to a service.

**Library acquisition, 2026-11-29.** Twenty-one human files at this snapshot are pinned in the [asset catalog](../../library/catalog.json) by Git blob: model, skeleton, the project-made base and mannequin-female variations, and seventeen clips. `src/lib/RigConfig.ts` records per-variation licenses. Sophia (CC-SA 4.0), Jay, Sintel and Bunny (CC-BY) and the third-party PSX variations (credited, no separate license statement) are excluded. The clips ship with `EXT_meshopt_compression`, which the library decodes natively (see meshoptimizer below).

**Disposition.** Optional local reference workflow for retargeting. [Upstream snapshot](https://github.com/Mesh2Motion/mesh2motion-app/tree/2609e0345371763c4c390f751d79021285da04b1) · [LICENSE-MIT.MD](https://github.com/Mesh2Motion/mesh2motion-app/blob/2609e0345371763c4c390f751d79021285da04b1/LICENSE-MIT.MD) · [LICENSE-CC0.MD](https://github.com/Mesh2Motion/mesh2motion-app/blob/2609e0345371763c4c390f751d79021285da04b1/LICENSE-CC0.MD)

### glTF Transform

Document-model SDK and CLI for inspection and ordered transformations. CPU Node/JS, optional WASM/native codecs and image tools. Preservation depends on registered extensions and the selected transforms.

**Commercial scope.** MIT, retain notice. Audit codec and CLI dependency tree, extension support and decoder distribution separately. Foundry ID donmccurdy/gltf-transform remains reference-only.

**Disposition.** Preferred candidate for measured offline packaging. [Upstream snapshot](https://github.com/donmccurdy/glTF-Transform/tree/8e2a94a2616d293c4b503d0fb6a4b42e6ec7c62f) · [LICENSE.md](https://github.com/donmccurdy/glTF-Transform/blob/8e2a94a2616d293c4b503d0fb6a4b42e6ec7c62f/LICENSE.md)

### glTF Validator

Standards conformance checks with machine-readable issue codes/paths and sparse accessor checks. CPU CLI/JS. Validate original and final bytes with a pinned build. Missing extension coverage or a warning needs explicit disposition.

**Commercial scope.** Apache-2.0 with bundled notices including Dart dependencies. Preserve applicable terms and notices on distribution. No asset or semantic approval implied.

**Disposition.** First proposed external checker after exact-build review. [Upstream snapshot](https://github.com/KhronosGroup/glTF-Validator/tree/40a561dad1bfaee4f1adbcb3d0fb0718fdf6b200) · [LICENSE](https://github.com/KhronosGroup/glTF-Validator/blob/40a561dad1bfaee4f1adbcb3d0fb0718fdf6b200/LICENSE) · [NOTICES](https://github.com/KhronosGroup/glTF-Validator/blob/40a561dad1bfaee4f1adbcb3d0fb0718fdf6b200/NOTICES)

### Blender MCP (MCP for Blender)

Community live-session bridge into Blender, including general Python execution and optional external services. Requires Blender, an add-on and a local server. Interactive mutation is harder to replay than a headless named operation.

**Commercial scope.** Current pinned repo GPL-3.0-or-later from 2.4.0. Earlier versions through 2.3.4 used MIT. Check separate opt-in terms and asset sources. A prior license badge is insufficient.

**Disposition.** Study only. Prefer fixed, offline Blender scripts behind the runner. [Upstream snapshot](https://github.com/ahujasid/mcp-for-blender/tree/3b8cb5d047408a1cc0d5430deea6d2d85ec67073) · [LICENSE](https://github.com/ahujasid/mcp-for-blender/blob/3b8cb5d047408a1cc0d5430deea6d2d85ec67073/LICENSE) · [LICENSE-MIT](https://github.com/ahujasid/mcp-for-blender/blob/3b8cb5d047408a1cc0d5430deea6d2d85ec67073/LICENSE-MIT) · [TERMS_AND_CONDITIONS.md](https://github.com/ahujasid/mcp-for-blender/blob/3b8cb5d047408a1cc0d5430deea6d2d85ec67073/TERMS_AND_CONDITIONS.md)

### Agent Skills

Portable SKILL.md format, name/description, optional scripts and references. Load detailed resources on demand. Host capability detection still matters. No inference or server required by the format itself.

**Commercial scope.** Specification project distinguishes Apache-2.0 code and CC-BY-4.0 documentation. Write original skill text and check any bundled utilities separately.

**Disposition.** Preferred knowledge packaging once report contract is stable. [Upstream snapshot](https://github.com/agentskills/agentskills/tree/83021e2be457a9b6679148719c1f6074f0ad975e) · [LICENSE](https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/LICENSE) · [README.md](https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/README.md)

### Model Context Protocol

Negotiated protocol for tools, resources and transports. Local stdio for a host process or authenticated Streamable HTTP for an expressly configured remote host. Tool metadata cannot enforce access.

**Commercial scope.** Pinned project in MIT to Apache-2.0 transition. New spec/code contributions Apache-2.0, un-relicensed contributions retain MIT, non-spec documentation CC-BY-4.0. Choose a dated protocol and exact SDK.

**Disposition.** Optional transport over the existing operation contract. [Upstream snapshot](https://github.com/modelcontextprotocol/modelcontextprotocol/tree/1f91d4918d3ac1bcba1ecfa06832c2ef1429994c) · [LICENSE](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/1f91d4918d3ac1bcba1ecfa06832c2ef1429994c/LICENSE)

### MCP Python SDK

Typed Python transport/dispatch. CPU process overhead small compared to geometry jobs, but library major and negotiated features affect client compatibility.

**Commercial scope.** MIT code with dependency audit required for redistribution. Foundry ID modelcontextprotocol/python-sdk is reference-only.

**Disposition.** Defer until two hosts need the same tool and CLI is stable. [Upstream snapshot](https://github.com/modelcontextprotocol/python-sdk/tree/77001c96f9507be0f4d009b83210a384a5e08bda) · [LICENSE](https://github.com/modelcontextprotocol/python-sdk/blob/77001c96f9507be0f4d009b83210a384a5e08bda/LICENSE)

### meshoptimizer

CPU C++ tooling for simplification, cache-oriented reordering and encoding, with decoder costs depending on path. Excellent narrow comparator after measuring data/vertex bottlenecks. Preserve all morph/skin index correspondence.

**Commercial scope.** MIT code, preserve notices. Review any WASM decoder shipped to clients, packaging and compression extension separately.

**Library decoder, 2026-11-29.** [library/meshopt.py](../../library/meshopt.py) is an original pure-Python reading of the published vertex-codec format (version 0, ATTRIBUTES mode, NONE/OCTAHEDRAL/QUATERNION/EXPONENTIAL filters) used only to read CC0 donor clips. No meshoptimizer code or binary is vendored. Verified by decoded inverse-bind matrices inverting the rest skeleton (spread 1e-6), unit quaternions across 15,800 keys and rest-pose translations within 2e-4. A byte comparison with the reference JavaScript decoder was not run, because installing it was declined in this session. Encoding and client delivery remain deferred.

**Disposition.** Defer compression until the vendored loader and physical device prove a net gain. [Upstream snapshot](https://github.com/zeux/meshoptimizer/tree/2111560a8f647c51d0707b5e677019753e6ea080) · [LICENSE.md](https://github.com/zeux/meshoptimizer/blob/2111560a8f647c51d0707b5e677019753e6ea080/LICENSE.md)

### glTF 2.0 specification

Normative asset, accessor, skin, animation and relative morph semantics. No compute to consult. It defines legal encodings more broadly than this client supports.

**Commercial scope.** Apache-2.0 tooling, CC-BY-4.0 specification source markup, other Khronos/vendor terms by file. Review any copied schemas, extensions or fixtures separately.

**Disposition.** Specification reference for all adapters. [Upstream snapshot](https://github.com/KhronosGroup/glTF/tree/da88a3bbbe168cc728eddf71fa5e1915cc2c0629) · [LICENSE.adoc](https://github.com/KhronosGroup/glTF/blob/da88a3bbbe168cc728eddf71fa5e1915cc2c0629/LICENSE.adoc)

### Three.js

Client runtime already uses vendored r149 with its matching GLTFLoader. Newer upstream docs are background only. Character evaluation runs with the pinned client copy and shader hooks.

**Commercial scope.** MIT core, retain notices where distributed. Check loaders, decoders and assets separately. Existing Foundry ID mrdoob/three.js.

**Disposition.** Keep client version. No upgrade proposed. [Upstream snapshot](https://github.com/mrdoob/three.js/tree/064d0510baa2df97aed6efbfb496c6c09e3ae131) · [LICENSE](https://github.com/mrdoob/three.js/blob/064d0510baa2df97aed6efbfb496c6c09e3ae131/LICENSE)

## Evidence outside the source trees

- Blender distinguishes GPL program distribution from a creator's commercial use of original artwork. Check licenses for borrowed assets and third-party extensions at the file level. [Blender Foundation](https://www.blender.org/about/license/) · [Rigify manual](https://docs.blender.org/manual/en/5.2/addons/rigify/metarigs.html)
- UniRig's published method covers skeleton generation and skin. Compare the model card, file tree and README before selecting a checkpoint. Some descriptions refer to different training sets and different release dates. Make-It-Animatable's paper and runnable distribution likewise describe different versions. A model page label is evidence about that repository only. [UniRig paper/project](https://zjp-shadow.github.io/works/UniRig/) · [UniRig model card](https://huggingface.co/VAST-AI/UniRig) · [actual model tree](https://huggingface.co/VAST-AI/UniRig/tree/main) · [MIA weights](https://huggingface.co/jasongzy/Make-It-Animatable) · [MIA paper](https://arxiv.org/abs/2411.18197)
- BBW and pose-space deformation are methodological references for offline weight fitting and driven morphs. No paper figures, sample meshes or supplemental code are bundled. Commercial incorporation of a particular implementation follows its own license and dependencies. [BBW](https://igl.ethz.ch/projects/bbw/) · [pose-space deformation](https://doi.org/10.1145/344779.344862) · [weight inpainting](https://doi.org/10.1145/3610543.3626180)
- The authoritative loader is the client's vendored copy. Current loader documentation explains optional decoder registration but does not establish support in this build. [Client imports](https://github.com/sonomaserena/astral-bloom/blob/c49456d44232a47af3c5405168947296b741fe3d/prototype/world/index.html) · [GLTFLoader](https://threejs.org/docs/pages/GLTFLoader.html) · [glTF spec](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html)

## Admission record for a later dependency review

Record candidate ID, component/file, version and digest, intended operation, execution location, redistribution boundary, root license and exceptions, transitive binaries/data/weights, notice destination, network and privilege requirements, maintenance/advisory check, comparator, quality and maximum resource budget, verification evidence, decision-maker and date. For models, also record exact weight revision/hash, model and data terms and input/output restrictions. A trial that cannot close a material gap remains deferred. Refer to [Software Foundry's assessment template](https://github.com/sonomaserena/software-foundry/blob/8102727c0f4fc5bf4c50e037527a28a3d1952d9a/templates/project-assessment.json) for the general evaluation.
