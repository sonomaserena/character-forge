"""Stage only the viewer's static files and serve them on loopback."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
three = here / "node_modules/three"
with TemporaryDirectory() as temp:
    root = Path(temp)
    for name in ("index.html", "studio.css", "viewer.js", "poses.json"):
        copyfile(here / name, root / name)
    copyfile(here.parent / "library/facial-construction/C3-face.glb", root / "C3-face.glb")
    copyfile(three / "LICENSE", root / "THREE-LICENSE.txt")
    copyfile(three / "build/three.module.js", root / "three.js")
    for path in ("controls/OrbitControls.js", "loaders/GLTFLoader.js", "utils/BufferGeometryUtils.js"):
        # Resolve npm bare specifiers locally, including on pre-import-map Safari.
        module = (three / "examples/jsm" / path).read_text()
        (root / Path(path).name).write_text(module.replace("'three'", "'./three.js'")
                                            .replace("../utils/BufferGeometryUtils", "./BufferGeometryUtils"))
    with ThreadingHTTPServer(("127.0.0.1", 8765), partial(SimpleHTTPRequestHandler, directory=temp)) as server:
        print("CharacterForge Studio · http://127.0.0.1:8765", flush=True)
        server.serve_forever()
