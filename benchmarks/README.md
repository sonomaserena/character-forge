# Astral Bloom replay results

The three JSON files here are complete CLI evaluation reports from Linux x86_64 and CPython 3.12.14. Each contains the case and input digests, measured structural checks, full motion and transition detail, and a content-derived report ID. The checkouts use the client revisions in the [case index](../docs/foundation/cases.json). The Workshop counts an edge when it exceeds twice its rest length and a triangle when it falls below one tenth of its rest area. The suite permits up to 25 of each per sample.

| Exact candidate | Structural inspection | Measured motion outcome |
|---|---|---|
| [Mrs. Birdsong](birdsong-replacement.json) | Pass, 2,299,028 bytes, 12,051 triangles, 24 bones | Fail. 11 of 24 motions and 4 of 7 transitions failed across 23 transition samples. Wave stretched 70 edges and crushed 0 triangles. Knitting stretched 35 and crushed 1. |
| [The Angler](angler-replacement.json) | Pass, 1,654,748 bytes, 12,450 triangles, 24 bones | Pass. All 23 motions, 6 transitions and 20 transition samples passed. Seated fishing stretched 10 edges and crushed 1 triangle. |
| [Button with modular wings](button-modular.json) | Pass, 8,349 body triangles plus 2,736 per wing, 13,821 assembled | Pass. All 10 Workshop checks passed. The complete detail matched the client manifest, including 22 motions, 7 transitions, 47 body/wing samples including rest and 5 held-prop samples. Full flight stretched 1 body edge and crushed 0 triangles. Left/right wing clipping counts were 6/5. |

Both humanoid archives lack model digests. Fresh measurements reproduced their full rows against the exact replacement bytes. Birdsong's validated manifest coexists with a reproducible failure on the compacted model. Her replacement remains blocked. Both humanoids received the Workshop's nonblocking facing warning. Angler's known seated cardigan and fishing grip still need visual and runtime review. Button's result applies to the recorded body/wing pair. Physical-device behavior, runtime skinning parity and production approval are outside these measurements.

## Verification results

All 13 CharacterForge regressions passed, including live replay of all three reports, refusal of stale model and solver bytes, wrong revision, cache tampering and client-local cache writes. Missing wings, missing Birdsong bytes and manifest-only evidence returned incomplete. Both skill paths resolved to identical instructions. All 11 selected Workshop tests passed, including the shifted pebble and sunken wing controls.

Fresh uncached evaluations and cached reads reproduced all three report files byte for byte. Inspection agreed with the structural section of every evaluation. Both pinned client worktrees were clean afterward. Paid credits spent were zero.

## Regression commands

Supply the two pinned local checkouts in the environment variables below. Tests create disposable local copies for changed-input and missing-file scenarios.

```sh
CF_HUMANOIDS="$HUMANOID_CHECKOUT" CF_BUTTON="$BUTTON_CHECKOUT" python -m unittest discover -v -s tests
(cd "$BUTTON_CHECKOUT/workshop/tests" && PYTHONDONTWRITEBYTECODE=1 python -m unittest test_articulation.SkeletonTests test_articulation.BirdTests test_articulation.ProceduralWingTests)
```

The next implementation milestone is read-only comparison. Start by reporting the failing edge and face IDs for Birdsong's knitting and arm raise, locating them on matched sleeve/torso views, and testing a true bridge against two close disconnected surfaces. This gives a later topology or weight correction a specific region, hypothesis and opposing-pose regression test.
