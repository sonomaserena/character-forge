# CF-07A review · 30 November 2026

CharacterForge main `e22815b19a868027a5cc240e04a1dbb705ba9434` adds the Studio specification to the CF-06B baseline. The launcher served the original C3-face.glb from the checkout. Its SHA-256 matched the spec both on disk and in the browser.

| Browser check | Observed result |
| --- | --- |
| Desktop, 1280 × 900 | Full-body render, face and back camera positions, reset to initial camera and all eight named clips passed. |
| Portrait, 390 × 844 and 768 × 1024 | Model loaded, controls operated and page fit viewport width. Synthetic one-finger drag changed the camera position and two-finger spread moved it closer. |
| Timeline | Replayed each clip, observed advancing time, paused and scrubbed. Happy selection held its midpoint. Wink at 0.40 s closed the right eye, left the left eye open and set smile to 0.42. Blink at 0.35 s closed both eyes. Switching to Neutral cleared all inspected eye, brow and mouth weights. Blink kept playing with loop enabled and finished after disabling loop. |
| File picker | Loaded the exact asset locally. An altered, parseable GLB appeared as an unverified local import with body diagnostics disabled. A four-byte invalid file produced an error and retained the previous scene. |
| Browser errors | No uncaught page exceptions in the successful runs. |

Tests used Playwright with Linux Chromium 156.0.8078.79 and SwiftShader WebGL. Phone and tablet sizes used Chromium mobile viewport and touch emulation. Safari, physical-device performance, background SSH forwarding and authenticated Codespaces access remain untested.

## Body pose comparison

The source is Astral Bloom `4ef6a3095f365208345fa358f4ac4c450b7a6ae8`, workshop/fixes/humanoid_check.py. From spec_for('birdsong'), poses.json takes the pose dictionaries for “wave”, “seated, hands on knees”, “looking over her glasses” and “raising a teacup”. Rest is the empty dictionary. Units are local radians in the original +Y up, +Z forward skeleton. Studio restores each joint's loaded local quaternion, then postmultiplies the local XYZ turn. Rest translations and scales come from the GLB.

For each selection, the browser test read all 24 joint world matrices multiplied by their inverse binds. It compared each element against workshop/geometry.py skin_matrices on the same file and source dictionaries, transposing the column-major Three.js storage for comparison. Maximum absolute difference over 1,920 elements across the five states was **3.33 × 10⁻¹⁶** on each viewport. This measures body transformations only. The diagnostic states also support viewing embedded facial motion.

## Captures

[Desktop · full body at rest](desktop.png) · [Phone portrait · face camera holding Happy](phone.png)

The phone capture includes the entire scrollable page at 390 px width.
