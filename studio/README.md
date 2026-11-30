# CharacterForge Studio

Open the CF-06B review candidate, orbit the body or inspect its face, and play its eight embedded clips. Select an expression to hold its midpoint. Play continues from the displayed time and Replay starts at zero. Body poses are static and independent of the face tracks. Open a self-contained local GLB to inspect another model. Reload the page to return to C3.

## Run from a private checkout

With Python 3 and npm installed, run from the repository root on the Studio branch:

```sh
cd studio
npm ci --ignore-scripts --no-audit --no-fund
python3 serve.py
```

Open **http://127.0.0.1:8765/** on that computer. Stop with Ctrl-C. The launcher binds loopback and stages only the viewer, its dependencies, pose data and the single GLB in a temporary directory. After npm installation it works offline. Imports are read and hashed on the device. The loader accepts embedded resources and rejects external resource requests.

The lockfile pins the npm distribution of Three.js 0.149.0. The renderer, GLTFLoader, OrbitControls and BufferGeometryUtils come from that same package, MIT © 2010–2023 three.js authors. The launcher serves the package license at /THREE-LICENSE.txt and rewrites module import paths for native browser loading.

## Open on iPhone or iPad

- **Existing authorized Codespace** — check out this branch there, run the commands above, and forward port 8765 in the Ports panel. Confirm its visibility is **Private** before copying its HTTPS URL. Open the URL in Safari while signed in to the GitHub account that owns the Codespace. Stop forwarding when finished. This session's GitHub integration received HTTP 403 when listing Codespaces, so availability and a live URL could not be verified.
- **Existing SSH access to your computer** — run the viewer on the computer, then use an iOS SSH client with local port forwarding. Connect to that computer using your usual SSH key and verified host key. Bind the phone-side listener to 127.0.0.1:8765 and set the remote destination to 127.0.0.1:8765. Keep the SSH connection active and open http://127.0.0.1:8765/ in Safari. This requires a reachable, authorized SSH host and a client that keeps the forward active while Safari is foregrounded.

## Review

The registered candidate is 416,520 bytes, 10,420 triangles, SHA-256 `f4f1853ccfb03cbb709e52abd13a30c8b4b685076b16db5a001467f74ee59b84`. Its felt material requests client colour. Studio uses the skin_preview sRGB swatch from controls.json on the loaded instance. The production felt shader, wrist crush and posed intersections remain open. Previous motion replay covered the body only.

[Browser validation and screenshots](evidence/README.md)
